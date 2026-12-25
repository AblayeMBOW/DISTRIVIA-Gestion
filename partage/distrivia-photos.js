/* ============================================================
   DISTRIVIA — photos des produits rangées à part (chantier 4, étape 2)
   Avant : chaque photo était écrite dans la base ET dans le catalogue public, un seul document limité à 1 Mo, plein vers
   35 photos. Maintenant, la fiche du produit ne porte qu'un repère « photo:<empreinte> » ; l'image est dans son propre
   document public, portal_public/photo-<empreinte>, lu une seule fois par appareil, quand elle paraît à l'écran.
   L'empreinte vient du contenu : une photo ne change jamais sous le même repère, la copie de l'appareil reste donc juste.
   Fichier identique dans Gestion (source) et le Portail. Rien n'est lu au chargement.
   ============================================================ */
const PHOTOS = (function(){
  "use strict";
  const REPERE = /^photo:([0-9a-f]{40})$/, VIDE = "data:image/gif;base64,R0lGODlhAQABAIAAAAAAAP///yH5BAEAAAAALAAAAAABAAEAAAIBRAA7";
  const IMAGE = /^data:image\/(jpeg|png|webp);base64,[A-Za-z0-9+\/=]+$/, MAX = 900000;
  let lireDoc = null, ecrireDoc = null, enCours = {}, suivi = null;
  const mem = new Map();                                                 // empreinte → image, pour ne pas clignoter à chaque affichage

  /* ---------- copie sur l'appareil ---------- */
  let ouverte = null;
  const ouvrir = () => ouverte || (ouverte = new Promise((ok, ko) => {
    const r = indexedDB.open("distrivia-photos", 1);
    r.onupgradeneeded = () => { r.result.createObjectStore("photos"); r.result.createObjectStore("envois"); };
    r.onsuccess = () => ok(r.result); r.onerror = () => ko(r.error);
  }).catch(e => { ouverte = null; throw e; }));
  const tx = (magasin, mode, fn) => ouvrir().then(db => new Promise((ok, ko) => {
    const t = db.transaction(magasin, mode), q = fn(t.objectStore(magasin)); t.oncomplete = () => ok(q && q.result); t.onerror = t.onabort = () => ko(t.error); }));

  const cle = ref => { const m = REPERE.exec(ref||""); return m ? m[1] : null; };
  async function empreinte(image){
    const b = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(image));
    return [...new Uint8Array(b)].slice(0, 20).map(x => x.toString(16).padStart(2, "0")).join("");
  }
  /* image d'un repère : mémoire, appareil, puis serveur. null si le serveur ne l'a pas ; rejette si le réseau manque */
  function charger(h){
    if(mem.has(h)) return Promise.resolve(mem.get(h));
    return enCours[h] || (enCours[h] = (async () => {
      let v = null;
      try{ v = await tx("photos", "readonly", s => s.get(h)) || await tx("envois", "readonly", s => s.get(h)); }catch(e){}
      if(!v && lireDoc){
        const d = await lireDoc("photo-"+h); v = d && IMAGE.test(d.image||"") ? d.image : null;
        if(v) tx("photos", "readwrite", s => s.put(v, h)).catch(()=>{});
      }
      if(v) mem.set(h, v);
      return v;
    })().finally(() => { delete enCours[h]; }));
  }
  /* adresse à mettre dans src : lien ou image directe tels quels ; un repère donne l'image, ou une image vide remplie ensuite */
  function src(img){ const h = cle(img); return h ? mem.get(h) || VIDE+"#photo:"+h : img || ""; }
  const donnees = img => { const h = cle(img); return h ? charger(h) : Promise.resolve(img || null); };

  /* ---------- remplissage : seulement les photos visibles, ou presque ---------- */
  const attendue = i => { const m = /#photo:([0-9a-f]{40})$/.exec(i.getAttribute("src")||""); return m && m[1]; };
  function remplir(i){
    const h = attendue(i); if(!h) return;
    charger(h).then(v => { if(v && attendue(i)===h) i.src = v; }).catch(()=>{});
  }
  function suivre(){
    if(suivi) return;
    const vue = window.IntersectionObserver ? new IntersectionObserver(L => L.forEach(e => { if(e.isIntersecting){ vue.unobserve(e.target); remplir(e.target); } }), { rootMargin:"300px" }) : null;
    const voir = n => { if(n.nodeType!==1) return; (n.tagName==="IMG" ? [n] : n.querySelectorAll('img[src*="#photo:"]')).forEach(i => { if(attendue(i)) vue ? vue.observe(i) : remplir(i); }); };
    suivi = new MutationObserver(L => L.forEach(m => m.type==="attributes" ? voir(m.target) : m.addedNodes.forEach(voir)));
    suivi.observe(document.documentElement, { childList:true, subtree:true, attributes:true, attributeFilter:["src"] });
    voir(document.documentElement);
    window.addEventListener("online", () => voir(document.documentElement));
  }

  /* ---------- Gestion : ranger et envoyer ---------- */
  /* image → repère. Elle est gardée sur l'appareil avant tout envoi ; si l'appareil ne peut rien garder, elle doit d'abord
     arriver au serveur, sinon on rejette : un repère sans image nulle part serait une photo perdue. */
  async function ranger(image){
    if(!IMAGE.test(image||"") || image.length>MAX) throw new Error("photo");
    const h = await empreinte(image);
    try{ await tx("envois", "readwrite", s => s.put(image, h)); }
    catch(e){ if(!(await envoyerUne(h, image))) throw e; }
    mem.set(h, image);
    return "photo:"+h;
  }
  const envoyerUne = async (h, image) => { try{ return (await ecrireDoc("photo-"+h, { image, updated:Date.now() }))===true; }catch(e){ return false; } };
  let envoi = null, relance = null;
  /* envoie ce qui attend ; → nombre de photos encore en attente */
  function envoyer(){
    return envoi || (envoi = (async () => {
      let reste = 0;
      for(const h of await tx("envois", "readonly", s => s.getAllKeys())){
        const image = await tx("envois", "readonly", s => s.get(h)); if(!image) continue;
        if(navigator.onLine!==false && ecrireDoc && await envoyerUne(h, image)){
          await tx("photos", "readwrite", s => s.put(image, h)); await tx("envois", "readwrite", s => s.delete(h));
        } else reste++;
      }
      return reste;
    })().catch(() => 0).then(n => { clearTimeout(relance); if(n) relance = setTimeout(envoyer, 60000); return n; }).finally(() => { envoi = null; }));
  }
  /* photos encore écrites dans les fiches : envoyées d'abord, remplacées par leur repère seulement une fois arrivées.
     → [{ id, avant, apres }] ; l'appelant vérifie que la fiche porte toujours « avant » */
  async function sortir(produits){
    const out = [];
    for(const p of produits||[]){
      const avant = p && p.img; if(!IMAGE.test(avant||"") || avant.length>MAX) continue;
      const h = await empreinte(avant); if(!(await envoyerUne(h, avant))) break;
      tx("photos", "readwrite", s => s.put(avant, h)).catch(()=>{}); mem.set(h, avant);
      out.push({ id:p.id, avant, apres:"photo:"+h });
    }
    return out;
  }
  function brancher(o){ lireDoc = o.lire || null; ecrireDoc = o.ecrire || null; suivre(); if(ecrireDoc) window.addEventListener("online", envoyer); }
  return { brancher, src, donnees, ranger, envoyer, sortir, estRepere:x => !!cle(x) };
})();
