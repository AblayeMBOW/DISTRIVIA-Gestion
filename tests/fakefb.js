/* Faux Firebase compat (tests locaux) — Firestore en mémoire persisté dans localStorage,
   partagé entre les 3 apps (même origine) avec notifications inter-onglets. */
(function(){
  // Deux projets Firebase = deux bases et deux listes de comptes. La base de l'adresse habituelle garde les noms d'origine.
  const BASE=window.DISTRIVIA_BASE||{}, PROJET=(window.DISTRIVIA_FIREBASE||{}).projectId||"distrivia-group", SUF=BASE.prete && BASE.nom==="essais" ? ":"+PROJET : "";
  const KEY="__fakefs__"+SUF;
  const load=()=>{ try{ return JSON.parse(localStorage.getItem(KEY)||"{}"); }catch(e){ return {}; } };
  const save=db=>{ localStorage.setItem(KEY, JSON.stringify(db)); };
  const listeners=new Set();
  const clone=v=>v===undefined?undefined:JSON.parse(JSON.stringify(v));
  // mise à jour comme Firestore : chemins « a.b » et arrayUnion / arrayRemove appliqués à la valeur enregistrée
  function applique(doc, p){ Object.keys(p).forEach(k=>{ const c=k.split("."), der=c.pop(); let o=doc; c.forEach(x=>{ if(!o[x] || typeof o[x]!=="object") o[x]={}; o=o[x]; });
    const v=p[k]; if(v && v.__union){ const a=Array.isArray(o[der])?o[der]:[]; o[der]=a.concat(v.__union.filter(x=>!a.includes(x))); } else if(v && v.__retrait) o[der]=(Array.isArray(o[der])?o[der]:[]).filter(x=>!v.__retrait.includes(x)); else o[der]=clone(v); }); }
  window.__fsWrites=[];
  // documents lus par collection, comptés comme Firestore les facture : un par document renvoyé ou modifié
  window.__fsLus={}; const lus=(coll,n)=>{ window.__fsLus[coll]=(window.__fsLus[coll]||0)+n; };
  /* Coupure de réseau d'UN onglet, gardée si la page est rechargée : __reseau(false) puis __reseau(true).
     __reponsePerdue() : la prochaine écriture est bien faite, mais sa réponse n'arrive pas et le serveur devient injoignable
     (téléphone toujours « connecté », comme avec un réseau très faible). */
  const ss=k=>{ try{ return sessionStorage.getItem(k)==="1"; }catch(e){ return false; } }, coupe=()=>ss("__fakefs_coupe__"), panne=()=>{ if(coupe()) throw {code:"unavailable"}; };
  window.__reseau=on=>{ sessionStorage.setItem("__fakefs_coupe__", on?"0":"1"); sessionStorage.setItem("__fakefs_radio__", on?"0":"1"); if(on) setTimeout(notify,0); window.dispatchEvent(new Event(on?"online":"offline")); };
  Object.defineProperty(navigator, "onLine", { configurable:true, get:()=>!ss("__fakefs_radio__") });
  window.__reponsePerdue=()=>sessionStorage.setItem("__fakefs_perte__","1");
  function notify(){ listeners.forEach(l=>{ try{ l(); }catch(e){ console.error(e); } }); }
  window.addEventListener("storage", e=>{ if(e.key===KEY) notify(); });
  // un horodatage du serveur est relu comme un Timestamp (toDate, toMillis)
  const relire=d=>{ const c=clone(d); if(c && typeof c==="object") Object.keys(c).forEach(k=>{ const v=c[k]; if(v && v.__ts) c[k]={ __ts:v.__ts, seconds:Math.floor(v.__ts/1000), nanoseconds:v.__ts%1000*1e6, toDate:()=>new Date(v.__ts), toMillis:()=>v.__ts }; }); return c; };
  function docSnap(coll,id,data){ return { id, exists: data!==undefined, data:()=>relire(data), metadata:{hasPendingWrites:false}, ref:docRef(coll,id) }; }
  function docRef(coll,id){
    return {
      id, _coll:coll, path: coll+"/"+id,
      async get(){ panne(); const db=load(); return docSnap(coll,id,(db[coll]||{})[id]); },
      async set(data,opt){ if(coupe()) await new Promise(()=>{}); if(window.__fsHorsLigne) await window.__fsHorsLigne; const db=load(); db[coll]=db[coll]||{}; db[coll][id]= opt&&opt.merge ? Object.assign({},db[coll][id]||{},clone(data)) : clone(data); db.__ver=db.__ver||{}; db.__ver[coll+"/"+id]=(db.__ver[coll+"/"+id]||0)+1; save(db); window.__fsWrites.push(["set",coll,id]); setTimeout(notify,0); },
      async update(p){ if(coupe()) await new Promise(()=>{}); const db=load(); if(!db[coll]||!db[coll][id]) throw {code:"not-found"}; if(window.__fsRefus && window.__fsRefus(coll,id,p,db[coll][id])) throw {code:"permission-denied"}; applique(db[coll][id],p); db.__ver=db.__ver||{}; db.__ver[coll+"/"+id]=(db.__ver[coll+"/"+id]||0)+1; save(db); window.__fsWrites.push(["update",coll,id]); setTimeout(notify,0); },
      async delete(){ const db=load(); if(db[coll]) delete db[coll][id]; db.__ver=db.__ver||{}; db.__ver[coll+"/"+id]=(db.__ver[coll+"/"+id]||0)+1; save(db); setTimeout(notify,0); },
      onSnapshot(cb,err){ let last; const f=()=>{ if(coupe()) return; const d=(load()[coll]||{})[id]; const s=JSON.stringify(d); if(s===last) return; last=s; cb(docSnap(coll,id,d)); }; listeners.add(f); setTimeout(f,0); return ()=>listeners.delete(f); },
    };
  }
  function query(coll,filters,lim,tri,apres){
    const val=x=>x && x.__ts ? x.__ts : x;
    const run=()=>{ const all=load()[coll]||{}; let rows=Object.entries(all).filter(([id,d])=>filters.every(([f,op,v])=> op==="=="? d[f]===v : op==="array-contains"? (Array.isArray(d[f]) && d[f].includes(v)) : op==="in"? (Array.isArray(v) && v.includes(d[f])) : op===">"? (typeof d[f]===typeof v && d[f]>v) : op===">="? (typeof d[f]===typeof v && d[f]>=v) : true)); if(tri) rows=rows.filter(([,d])=>d[tri[0]]!==undefined).sort(([,a],[,b])=>{ const x=val(a[tri[0]]), y=val(b[tri[0]]); return (x<y?-1:x>y?1:0)*(tri[1]==="desc"?-1:1); }); if(apres){ const i=rows.findIndex(([id])=>id===apres); rows=rows.slice(i+1); } if(lim) rows=rows.slice(0,lim);
      const docs=rows.map(([id,d])=>docSnap(coll,id,d)); return { docs, empty:!docs.length, size:docs.length, forEach:fn=>docs.forEach(fn), metadata:{hasPendingWrites:false}, docChanges:()=>docs.map(d=>({type:"added",doc:d})) }; };
    return {
      where(f,op,v){ return query(coll,filters.concat([[f,op,v]]),lim,tri,apres); },
      limit(n){ return query(coll,filters,n,tri,apres); },
      orderBy(f,sens){ return query(coll,filters,lim,[f,sens||"asc"],apres); },
      startAfter(d){ return query(coll,filters,lim,tri,d.id); },
      async get(){ panne(); if(window.__fsLecture) window.__fsLecture(coll); const r=run(); lus(coll, r.docs.length||1); return r; },
      onSnapshot(cb,err){ let last, prev={}; const f=()=>{ if(coupe()) return; const r=run(); const s=JSON.stringify(r.docs.map(d=>[d.id,d.data()])); if(s===last) return; last=s;
          const cur={}; r.docs.forEach(d=>cur[d.id]=JSON.stringify(d.data()));
          const ch=[]; r.docs.forEach(d=>{ if(prev[d.id]!==cur[d.id]) ch.push({type:prev[d.id]===undefined?"added":"modified",doc:d}); });
          Object.keys(prev).forEach(id=>{ if(cur[id]===undefined) ch.push({type:"removed",doc:docSnap(coll,id,undefined)}); });
          prev=cur; r.docChanges=()=>ch; lus(coll, ch.filter(c=>c.type!=="removed").length); cb(r); }; listeners.add(f); setTimeout(f,0); return ()=>listeners.delete(f); },
    };
  }
  function collection(name){
    const q=query(name,[],0);
    return Object.assign(q,{ doc:id=>docRef(name,id||("auto"+Date.now().toString(36)+Math.random().toString(36).slice(2,8))),
      async add(data){ const r=docRef(name,"auto"+Date.now().toString(36)+Math.random().toString(36).slice(2,8)); await r.set(data); return r; } });
  }
  const docByPath = p => { const i=String(p).lastIndexOf("/"); return docRef(String(p).slice(0,i), String(p).slice(i+1)); };
  const fs={ collection, doc: docByPath, enablePersistence:()=>Promise.resolve(),
    async runTransaction(fn){ panne();
      // Concurrence optimiste comme Firestore : si un document lu a changé avant la validation, on rejoue.
      for(let attempt=0; attempt<8; attempt++){
        const reads={}, writes=[];
        const t={
          get:async r=>{ const db=load(); const k=r._coll+"/"+r.id; reads[k]=((db.__ver||{})[k])||0; return docSnap(r._coll,r.id,(db[r._coll]||{})[r.id]); },
          set:(r,d,o)=>{ writes.push(["set",r,d,o]); return t; }, update:(r,d)=>{ writes.push(["update",r,d]); return t; }, delete:r=>{ writes.push(["delete",r]); return t; } };
        const out=await fn(t);
        await new Promise(res=>setTimeout(res, Math.random()*30));
        // Validation + écriture atomiques ENTRE les onglets, comme le serveur Firestore : sans ce verrou, deux pages
        // pouvaient lire la même version du stockage partagé et écrire chacune « par-dessus » (artefact du simulateur).
        const commitPhase=()=>{ const db=load(); db.__ver=db.__ver||{};
          if(Object.keys(reads).some(k=>(db.__ver[k]||0)!==reads[k])) return false;
          writes.forEach(([op,r,d,o])=>{ const k=r._coll+"/"+r.id; db[r._coll]=db[r._coll]||{};
            if(op==="set") db[r._coll][r.id]= o&&o.merge ? Object.assign({},db[r._coll][r.id]||{},clone(d)) : clone(d);
            else if(op==="update") Object.assign(db[r._coll][r.id],clone(d));
            else delete db[r._coll][r.id];
            db.__ver[k]=(db.__ver[k]||0)+1; });
          save(db); return true; };
        const done = (navigator.locks && navigator.locks.request) ? await navigator.locks.request("__fakefb_tx__", async ()=>commitPhase()) : commitPhase();
        if(!done){ window.__txRetries=(window.__txRetries||0)+1; continue; }
        if(ss("__fakefs_perte__")){ sessionStorage.removeItem("__fakefs_perte__"); sessionStorage.setItem("__fakefs_coupe__","1"); throw {code:"unavailable"}; }
        setTimeout(notify,0);
        window.__txCount=(window.__txCount||0)+1; window.__txWrites=(window.__txWrites||[]); window.__txWrites.push(writes.length);
        return out;
      }
      throw {code:"aborted"};
    },
    batch(){ const w=[]; return { set:(r,d,o)=>w.push(()=>r.set(d,o)), update:(r,d)=>w.push(()=>r.update(d)), delete:r=>w.push(()=>r.delete()), async commit(){ for(const x of w) await x(); } }; } };
  /* ---- Auth simulée : comptes e-mail persistés (localStorage partagé, comme un vrai navigateur) ---- */
  const AK="__fakeauth__"+SUF;
  const accts=()=>{ try{ return JSON.parse(localStorage.getItem(AK)||"{}"); }catch(e){ return {}; } };
  const saveAccts=a=>localStorage.setItem(AK, JSON.stringify(a));
  window.__fakeVerify=email=>{ const a=accts(); if(a[email]){ a[email].verified=true; saveAccts(a); } };
  window.__resetMails=[];
  function makeAuth(appName, persist){
    const CK="__fakeauth_cur__"+SUF+":"+appName;
    let user=null; const cbs=new Set();
    const mk=(email)=>{ const a=accts()[email]; if(!a) return null; const u={ uid:a.uid, email, isAnonymous:false, emailVerified:!!a.verified, displayName:a.name||null,
        async reload(){ const b=accts()[email]; u.emailVerified=!!(b&&b.verified); }, async getIdToken(){ return "tok"; },
        async sendEmailVerification(){ (window.__verifyMails=window.__verifyMails||[]).push(email); },
        async updateProfile(p){ const b=accts(); b[email].name=p.displayName; saveAccts(b); },
        async updatePassword(np){ if(np.length<6) throw {code:"auth/weak-password"}; const b=accts(); b[email].pass=np; saveAccts(b); },
        async reauthenticateWithCredential(c){ if(accts()[email].pass!==c.pass) throw {code:"auth/wrong-password"}; } }; return u; };
    if(persist){ try{ const cur=localStorage.getItem(CK); if(cur) user= cur.startsWith("anon:") ? {uid:cur.slice(5), isAnonymous:true} : mk(cur); }catch(e){} }
    const setUser=u=>{ user=u; if(persist){ if(u) localStorage.setItem(CK, u.isAnonymous?("anon:"+u.uid):u.email); else localStorage.removeItem(CK); } cbs.forEach(c=>c(user)); };
    // comme Firebase : la session d'une même application est partagée entre les onglets de la même adresse
    if(persist) window.addEventListener("storage", e=>{ if(e.key!==CK) return; const v=e.newValue; user = !v ? null : (v.startsWith("anon:") ? {uid:v.slice(5), isAnonymous:true} : mk(v)); cbs.forEach(c=>c(user)); });
    return {
      get currentUser(){ return user; },
      onAuthStateChanged(cb){ cbs.add(cb); setTimeout(()=>cb(user),0); return ()=>cbs.delete(cb); },
      async signInAnonymously(){ setUser({uid:"anon-"+Math.random().toString(36).slice(2,8), isAnonymous:true}); return {user}; },
      async createUserWithEmailAndPassword(e,p){ e=String(e).toLowerCase(); const a=accts(); if(a[e]) throw {code:"auth/email-already-in-use"}; if(String(p).length<6) throw {code:"auth/weak-password"};
        a[e]={uid:"u"+Math.random().toString(36).slice(2,12), pass:p, verified:false}; saveAccts(a); setUser(mk(e)); return {user}; },
      async signInWithEmailAndPassword(e,p){ e=String(e).toLowerCase(); const a=accts()[e]; if(!a||a.pass!==p) throw {code:"auth/invalid-credential"}; setUser(mk(e)); return {user}; },
      async sendPasswordResetEmail(e){ window.__resetMails.push(String(e).toLowerCase()); },
      async signOut(){ setUser(null); }, setPersistence:()=>Promise.resolve() };
  }
  const apps={ "[DEFAULT]": { name:"[DEFAULT]", options:{projectId:PROJET}, _auth:null } };
  apps["[DEFAULT]"]._auth=makeAuth("[DEFAULT]", true);
  const authFn=()=>apps["[DEFAULT]"]._auth; authFn.Auth={Persistence:{LOCAL:"local",NONE:"none"}};
  authFn.EmailAuthProvider={ credential:(email,pass)=>({email,pass}) };
  const fsFn=()=>fs; fsFn.Timestamp={ fromMillis:ms=>({ __ts:ms }) }; fsFn.FieldValue={ serverTimestamp:()=>({ __ts:Date.now() }), arrayUnion:(...v)=>({ __union:v }), arrayRemove:(...v)=>({ __retrait:v }) };
  /* ---- Cloud Functions simulées : la VRAIE fonction serveur (functions/commit.js + politique.js) exécutée
     contre la base simulée, comme le SDK administrateur (hors règles), dans une transaction. Les campagnes
     vérifient ainsi que la politique serveur ne bloque aucune opération légitime de l'application. ---- */
  let srvLoaded = null;
  function loadServer(){
    if(srvLoaded !== null) return srvLoaded;
    try{
      ["functions/habilitations.js","functions/politique.js","functions/commit.js"].forEach(f=>{
        const x=new XMLHttpRequest(); x.open("GET", f, false); x.send(null);
        if(x.status!==200) throw new Error(f+" "+x.status);
        (0,eval)(x.responseText);
      });
      srvLoaded = !!window.DistriviaCommit;
    }catch(e){ srvLoaded = false; }
    return srvLoaded;
  }
  window.__fnCalls = [];
  /* fonctions des employés (functions/employes.js) : simulées seulement si la campagne les active
     (window.__fnEmployes) ; sinon « non déployées », comme en production aujourd'hui */
  const EMP = { creerEntreprise:"creerEntreprise", inviterEmploye:"inviter", accepterInvitation:"accepterInvitation", modifierEmploye:"modifierEmploye", creerRole:"creerRole", noterConnexion:"noterConnexion" };
  let empLoaded = null;
  function loadEmp(){
    if(empLoaded !== null) return empLoaded;
    try{ if(!loadServer()) throw new Error("serveur"); const x=new XMLHttpRequest(); x.open("GET","functions/employes.js",false); x.send(null); if(x.status!==200) throw new Error(x.status); (0,eval)(x.responseText); empLoaded = !!window.DistriviaEmployes; }
    catch(e){ empLoaded = false; }
    return empLoaded;
  }
  function hashSync(s){ let h1=0xdeadbeef, h2=0x41c6ce57; for(let i=0;i<s.length;i++){ const c=s.charCodeAt(i); h1=Math.imul(h1^c,2654435761); h2=Math.imul(h2^c,1597334677); }
    h1=Math.imul(h1^(h1>>>16),2246822507)^Math.imul(h2^(h2>>>13),3266489909); h2=Math.imul(h2^(h2>>>16),2246822507)^Math.imul(h1^(h1>>>13),3266489909);
    return (h2>>>0).toString(16).padStart(8,"0")+(h1>>>0).toString(16).padStart(8,"0"); }
  const outilsSim = { maintenant: () => Date.now(), jeton: () => { const a=new Uint8Array(24); crypto.getRandomValues(a); return btoa(String.fromCharCode(...a)).replace(/\+/g,"-").replace(/\//g,"_").replace(/=+$/,""); }, hash: s => hashSync("distrivia-invitation-v1:"+s) };
  window.__revoques = []; window.__bloques = {};
  const authSim = { revoquer: async uid => { window.__revoques.push(uid); }, activer: async (uid, v) => { window.__bloques[uid] = !v; } };
  function functionsFor(app){
    return { useEmulator(){}, httpsCallable(name){
      return async data => {
        if(EMP[name] && window.__fnEmployes && loadEmp()){
          const u = apps["[DEFAULT]"]._auth.currentUser;
          const ctx = u ? { uid:u.uid, email:u.email||"", provider: u.isAnonymous ? "anonymous" : "password" } : null;
          const store = { runTransaction: fn => fs.runTransaction(t => fn({ get: p=>t.get(docByPath(p)), set:(p,d)=>{ t.set(docByPath(p), d); }, delete: p=>{ t.delete(docByPath(p)); } })) };
          const E = window.DistriviaEmployes, d = JSON.parse(JSON.stringify(data||{}));
          try{ const r = name==="modifierEmploye" ? await E.modifierEmploye(store, authSim, ctx, d, outilsSim) : await E[EMP[name]](store, ctx, d, outilsSim);
               window.__fnCalls.push({ ok:true, fn:name }); return { data:r }; }
          catch(e){ window.__fnCalls.push({ ok:false, fn:name, code:e.code, message:e.message }); const x=new Error(e.message); x.code="functions/"+(e.code||"internal"); x.details=e.details||null; throw x; }
        }
        if(name!=="erpCommit" || !loadServer()){ const e=new Error("not-found"); e.code="functions/not-found"; throw e; }
        // simulation d'une fonction non déployée vue depuis un navigateur (404 sans en-têtes CORS → erreur réseau)
        if(window.__fnUnreachable){ window.__fnCalls.push({ ok:false, code:"internal", unreachable:true }); const e=new Error("internal"); e.code="functions/internal"; throw e; }
        const u = apps["[DEFAULT]"]._auth.currentUser;
        const ctx = u ? { uid:u.uid, email:u.email||"", provider: u.isAnonymous ? "anonymous" : "password" } : null;
        const store = { runTransaction: fn => fs.runTransaction(t => fn({ get: p=>t.get(docByPath(p)), set:(p,d)=>{ t.set(docByPath(p), d); }, delete: p=>{ t.delete(docByPath(p)); } })) };
        try{ const r = await window.DistriviaCommit.erpCommit(store, ctx, JSON.parse(JSON.stringify(data))); window.__fnCalls.push({ ok:true, rev:r.rev, conflict:!!r.conflict }); return { data:r }; }
        catch(e){ window.__fnCalls.push({ ok:false, code:e.code, message:e.message }); const x=new Error(e.message); x.code="functions/"+(e.code||"internal"); x.details=e.details||null; throw x; }
      };
    } };
  }
  apps["[DEFAULT]"].functions = () => functionsFor(apps["[DEFAULT]"]);
  window.firebase={
    functions: () => functionsFor(apps["[DEFAULT]"]),
    initializeApp(cfg, name){ if(cfg && cfg.projectId!==PROJET) throw new Error("initialisé sur "+cfg.projectId+" au lieu de "+PROJET); if(!name) return apps["[DEFAULT]"]; const a={ name, options:cfg, _auth:makeAuth(name, !String(name).startsWith("prov-")), auth(){ return a._auth; }, firestore:fsFn, async delete(){ delete apps[name]; } }; apps[name]=a; return a; },
    app(){ return apps["[DEFAULT]"]; }, auth:authFn, firestore:fsFn };
})();
