/* DISTRIVIA — jours de passage par zone. Fichier IDENTIQUE dans Gestion et le Portail : la date annoncée au client est
   celle que Gestion propose à l'équipe.
   P = { h: heure limite de la veille (0 à 23), sans:["AAAA-MM-JJ"] jours sans tournée, z:[{ n: nom, q:[quartiers], j:[jours, 0 = dimanche] }] }
   Dates et heures en temps universel, l'heure de Dakar. */
const PASSAGES = (function(){
  "use strict";
  const sobre = s => " "+String(s||"").normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase().replace(/[^a-z0-9]+/g, " ").trim()+" ";
  const plus = (d, n) => new Date(Date.parse(d+"T00:00:00Z")+n*864e5).toISOString().slice(0, 10), jour = d => new Date(d+"T00:00:00Z").getUTCDay();
  /* La zone d'une adresse : le nom de quartier le plus long contenu en mots entiers (« Ouest Foire » avant « Foire »). */
  function zone(P, texte){
    const t = sobre(texte); let m = null, l = 2;
    ((P&&P.z)||[]).forEach(z => [z.n, ...(z.q||[])].forEach(q => { const s = sobre(q); if(s.length>l && t.includes(s)){ m = z; l = s.length; } }));
    return m;
  }
  const passe = (P, z, d) => (z.j||[]).includes(jour(d)) && !((P.sans)||[]).includes(d);
  /* Premier passage à partir du jour d, d compris. "" si aucun dans les 60 jours. */
  function aPartir(P, z, d){ if(z && (z.j||[]).length) for(let i = 0; i<60; i++){ const x = plus(d, i); if(passe(P, z, x)) return x; } return ""; }
  /* Pour une commande passée maintenant : demain au plus tôt, après-demain une fois l'heure limite passée. */
  function prochain(P, z, maintenant){ const n = maintenant||new Date(), h = P&&P.h!=null ? +P.h : 16; return aPartir(P, z, plus(n.toISOString().slice(0, 10), n.getUTCHours()<h ? 1 : 2)); }
  return { zone, aPartir, prochain, passe, sobre, plus, jour };
})();
