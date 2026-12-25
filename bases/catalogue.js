/* ============================================================
   DISTRIVIA Gestion — passer des essais à la vraie base
   Un fichier emporte le catalogue et les réglages de la base d'essais ; la vraie base le reprend une seule fois, tant
   qu'elle n'a ni produit, ni vente, ni achat. Liste STRICTE de ce qui passe : tout champ absent d'ici reste aux essais
   (stock, mouvements, clients, commandes, paiements, prix négociés, comptes, journal…).
   Chargé AVANT le script principal : rien n'est lu dans l'application au chargement.
   ============================================================ */
const CATB = (function(){
  "use strict";
  const FORMAT = "distrivia-catalogue";
  const PRODUIT = ["name","family","price","cost","alert","min","maxStock","img","sku","unit","brand","barcode","description","packs","tiers","defPack","place"];
  const REGLAGES = ["tvaRate","tvaEnabled","pricesTTC","ninea","rccm","loyaltyEnabled","loyaltyRate","loyaltyPer","priceTiers","company","warehouses","portalUrl","gestionUrl"];
  const VENTES = ["orders","quotes","purchases","stockMoves","cashMoves","cashSessions","expenses","clients"];
  const pl = n => n+" produit"+(n>1?"s":"");
  const copie = v => JSON.parse(JSON.stringify(v));
  const prendre = (o, champs) => { const r = {}; champs.forEach(k => { if(o && o[k]!==undefined) r[k] = copie(o[k]); }); return r; };

  // Fiches fermées (remplacées par une autre unité) : elles n'existent que pour l'historique des essais
  const extraire = s => ({ format:FORMAT, version:1, base:DISTRIVIA_BASE.nom, le:new Date().toISOString(),
    produits:(s.products||[]).filter(p => p && p.active!==false && p.replacedBy==null).map(p => prendre(p, PRODUIT)), reglages:prendre(s.settings, REGLAGES) });

  /* motif de refus, ou "" */
  function refus(s, f){
    if(!f || f.format!==FORMAT || f.version!==1 || !Array.isArray(f.produits)) return "Ce fichier n'est pas un catalogue DISTRIVIA. Utilisez celui téléchargé depuis la base d'essais.";
    if(!f.produits.length) return "Ce fichier ne contient aucun produit.";
    if(f.produits.some(p => !p || !String(p.name||"").trim() || !(+p.price>=0))) return "Ce fichier est abîmé : un produit n'a pas de nom ou de prix. Téléchargez-le de nouveau.";
    return vide(s) ? "" : "Cette base contient déjà des produits ou des opérations : la reprise n'est possible que sur une base vide.";
  }
  const vide = s => !(s.products||[]).length && VENTES.every(k => !(s[k]||[]).length);
  function appliquer(s, f, nid){
    const r = refus(s, f); if(r) throw new Error(r);
    s.settings = Object.assign({}, s.settings, prendre(f.reglages, REGLAGES));
    f.produits.forEach(p => s.products.push(Object.assign(prendre(p, PRODUIT), { id:nid(), stock:0, history:[] })));
    return f.produits.length;
  }

  /* ---------- écran Sauvegarde ---------- */
  function panneau(){
    const B = DISTRIVIA_BASE; if(!FB.ok || window.DISTRIVIA_TENANT) return "";
    if(B.nom==="essais") return `<div class="panel"><h3>Préparer la vraie base</h3>
      <p>Emportez le catalogue et les réglages dans un fichier, à reprendre dans la vraie base. Le stock repart à zéro. Clients, commandes, achats et paiements d'essai restent ici.</p>
      <div class="row" style="margin-top:10px"><button class="btn" id="cb-sortir">Télécharger le catalogue et les réglages</button></div></div>`;
    return vide(S) ? `<div class="panel"><h3>Reprendre le catalogue des essais</h3>
      <p>Choisissez le fichier téléchargé depuis la base d'essais (écran Sauvegarde). Vous verrez son contenu avant d'enregistrer.</p>
      <div class="row" style="margin-top:10px"><button class="btn" id="cb-entrer">Choisir le fichier</button><input type="file" id="cb-fichier" accept=".json" style="display:none"></div></div>` : "";
  }
  function brancher(){
    const s = el("cb-sortir"), e = el("cb-entrer"), f = el("cb-fichier");
    if(s) s.onclick = ()=>{
      const d = extraire(S); if(!d.produits.length) return toast("Aucun produit à emporter");
      const a = document.createElement("a"); a.href = URL.createObjectURL(new Blob([JSON.stringify(d)], { type:"application/json" }));
      a.download = "distrivia-catalogue-"+today()+".json"; a.click(); setTimeout(()=>URL.revokeObjectURL(a.href), 5000);
      toast(pl(d.produits.length)+" dans le fichier ✓");
    };
    if(e) e.onclick = ()=>f.click();
    if(f) f.onchange = async ()=>{
      const x = f.files[0]; f.value = ""; if(!x) return;
      let d = null; try{ d = JSON.parse(await x.text()); }catch(_){}
      const r = refus(S, d); if(r) return toast(r);
      const n = d.produits.length, sans = d.produits.filter(p => !(+p.cost>0)).length;
      confirmAction({ title:"Reprendre "+pl(n)+" ?", okLabel:"Reprendre",
        message:`Stock à zéro pour tous : faites ensuite un inventaire. Les coûts viennent des essais, relisez-les${sans?` (${sans} sans coût)`:""}. Les réglages de l'entreprise sont repris aussi.` }, async ()=>{
        const y = refus(S, d); if(y) return toast(y);          // un autre appareil a pu commencer entre-temps
        appliquer(S, d, nid); migrate(); log("Catalogue repris de la base d'essais : "+pl(n));
        await save(); render(); toast(pl(n)+" repris ✓");
      });
    };
  }

  /* ---------- Mon profil ---------- */
  function profil(){
    const B = DISTRIVIA_BASE; if(!B.prete || window.DISTRIVIA_TENANT) return "";
    const portail = ((S.settings&&S.settings.portalUrl)||"https://ablayembow.github.io/DISTRIVIA-PORTAIL/").replace(/\/?$/, "/"), q = "?base="+B.nom;
    const L = (h, t) => `<a class="btn ghost" href="${esc(h)}" target="_blank" rel="noopener">${t}</a>`;
    return `<section class="panel mp-large"><div class="mp-h"><h3>Base ouverte</h3><div style="flex:0 1 320px;min-width:min(100%,270px)">${B.bascule()}</div></div>
      <p class="muted">${B.essais ? "Vous êtes dans les essais : rien ici ne touche la vraie activité." : "Vous êtes dans la vraie base : ventes, stock et paiements comptent. Entraînez-vous dans la base d'essais."} Chaque base a ses propres comptes : la première fois, il faut s'y connecter.</p>
      <div class="row" style="margin-top:10px;align-items:center"><span>Ouvrir aussi, dans la même base :</span>${L(new URL("../DISTRIVIA-WORKSPACE/"+q, location.href).href, "Workspace")}${L(portail+q, "Portail")}</div></section>`;
  }
  return { extraire, refus, appliquer, vide, panneau, brancher, profil };
})();
