/* DISTRIVIA — écoute d'une collection qui grandit sans fin (chantier 4, étape 4). Copie identique dans Gestion et le Workspace.
   Avant : à chaque ouverture, tous les documents étaient relus, même les demandes traitées depuis des années.
   Maintenant, après une première ouverture inchangée, l'appareil garde une copie ; aux ouvertures suivantes on n'écoute que :
   - les documents récents (champ de date des 30 jours avant la copie, et tout ce qui suit) ;
   - les documents encore à traiter, quel que soit leur âge (« ouverts »).
   L'écran reçoit toujours la liste entière. Un document à traiter dans la copie mais plus sur le serveur est relu, seul.
   Limite : un ancien document déjà traité, puis modifié ou supprimé par un autre poste, se voit au plus tard après COMPLET_JOURS.
   La copie appartient à un compte ; sans copie, périmée ou illisible, tout est écouté comme avant. */
window.ECOUTE = (function(){
  "use strict";
  const NOM = "distrivia-ecoute", COMPLET_JOURS = 7, RECENT_JOURS = 30, JOUR = 864e5;
  let ouverte = null;
  const uid = () => { try{ const u = firebase.auth().currentUser; return u ? u.uid : null; }catch(e){ return null; } };
  const ouvrir = () => ouverte || (ouverte = new Promise((ok, ko) => {
    const r = indexedDB.open(NOM, 1); r.onupgradeneeded = () => r.result.createObjectStore("copies");
    r.onsuccess = () => ok(r.result); r.onerror = () => ko(r.error); r.onblocked = () => ko(new Error("bloquée"));
  }).catch(e => { ouverte = null; throw e; }));
  const demander = async (mode, fn) => { const db = await ouvrir(); return new Promise((ok, ko) => { const t = db.transaction("copies", mode), q = fn(t.objectStore("copies")); t.oncomplete = () => ok(q && q.result); t.onerror = t.onabort = () => ko(t.error); }); };
  const auPlus = (p, ms) => Promise.race([p, new Promise((_, ko) => setTimeout(() => ko(new Error("copie muette")), ms))]);
  const garder = async (coll, c) => uid()!==c.uid ? null : demander("readwrite", s => s.put(c, coll)).catch(() => oublier(coll));     // plus de place : pas de copie
  const oublier = coll => demander("readwrite", s => coll ? s.delete(coll) : s.clear()).catch(() => {});

  const vrai = (d, [f, op, v]) => op==="in" ? v.includes(d[f]) : d[f]===v;
  /* db : Firestore ; o = { champ:"created", ouverts:[["status","in",["new"]]] } ; cb(lignes) comme une écoute ordinaire → fonction d'arrêt */
  function ecouter(db, coll, o, cb, erreur){
    const arrets = []; let fini = false; const ref = db.collection(coll), qui = uid();
    const lignes = m => cb([...m].map(([id, d]) => Object.assign({ _id:id }, d)));
    const arret = () => { fini = true; arrets.splice(0).forEach(f => f()); };
    function tout(){                                     // comme avant, et la première réponse devient la copie
      let copie = false;
      arrets.push(ref.onSnapshot(s => { if(fini) return; const m = new Map(s.docs.map(d => [d.id, d.data()])); lignes(m);
        if(!copie && qui && !(s.metadata && s.metadata.fromCache)){ copie = true; garder(coll, { uid:qui, le:Date.now(), docs:m }); } }, e => erreur && erreur(e)));
    }
    (async () => {
      let c = null; try{ c = await auPlus(demander("readonly", s => s.get(coll)), 3000); }catch(e){}
      if(fini) return;
      if(!c || !qui || c.uid!==qui || !(c.docs instanceof Map) || !(Math.abs(Date.now()-c.le) < COMPLET_JOURS*JOUR)) return tout();
      const depuis = new Date(c.le-RECENT_JOURS*JOUR).toISOString(), parts = {}, relus = new Map();
      const anciens = new Map([...c.docs].filter(([, d]) => !(d[o.champ]>=depuis)));       // le reste vient des écoutes
      const Q = [["recents", ref.where(o.champ, ">=", depuis)], ...o.ouverts.map((f, i) => ["ouverts"+i, ref.where(...f)])];
      const present = id => Q.some(([k]) => parts[k].has(id));
      const emettre = () => { const m = new Map(anciens); Q.forEach(([k]) => parts[k].forEach((d, id) => m.set(id, d))); lignes(m); };
      // traité, reporté ou supprimé depuis la copie : un seul document à relire
      async function relire(){
        const ids = [...anciens].filter(([id, d]) => o.ouverts.some(f => vrai(d, f)) && !present(id) && !relus.has(id)).map(x => x[0]); if(!ids.length) return;
        ids.forEach(id => relus.set(id, 1));
        await Promise.all(ids.map(async id => { try{ const s = await ref.doc(id).get(); if(s.exists) anciens.set(id, s.data()); else anciens.delete(id); }catch(e){} relus.delete(id); }));
        if(!fini) garder(coll, { uid:qui, le:c.le, docs:new Map([...c.docs].filter(([id, d]) => d[o.champ]>=depuis || anciens.has(id)).map(([id, d]) => [id, anciens.get(id) || d])) });
      }
      Q.forEach(([k, q]) => arrets.push(q.onSnapshot(s => {
        if(fini) return; const avant = parts[k]; parts[k] = new Map(s.docs.map(d => [d.id, d.data()]));
        if(avant) avant.forEach((d, id) => { if(!parts[k].has(id) && k!=="recents" && !(d[o.champ]>=depuis)) anciens.set(id, d); });      // plus « à traiter » : relu juste après
        if(Q.every(([x]) => parts[x])) auPlus(relire(), 4000).catch(() => {}).then(() => { if(!fini) emettre(); });
      }, e => { console.warn("écoute "+coll+" :", e && e.code || e); if(!fini){ arrets.splice(0).forEach(f => f()); tout(); } })));
    })();
    return arret;
  }
  return { ecouter, oublier };
})();
