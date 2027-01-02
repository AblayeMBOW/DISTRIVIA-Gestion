/* DISTRIVIA Gestion — accueil et habillage (02/01/2027).
   Le bandeau « la journée » (quatre étapes vivantes), les courbes du tableau de bord, la connexion et les dessins de produits.
   Aucun calcul propre : tout passe par DistriviaCalcul et par les fonctions de Gestion. Styles : design/habillage.css. */
window.DESIGN = (function(){
  const CI = { nuit:["#0B1F38","#17395F"], aube:["#1B3D63","#8C5A52"], jour:["#1D4F80","#3D78AC"], soir:["#16304F","#A35A3E"] };
  const ciel = () => { const m = SCENES.moment(); return { m, st:`--c1:${CI[m][0]};--c2:${CI[m][1]}`, h:SCENES.decor(m) }; };
  const pl = (n,a,b) => qn(n)+" "+(n>1?b:a);
  const jour = (d,k) => { const x=new Date(d+"T12:00:00Z"); x.setUTCDate(x.getUTCDate()+k); return x.toISOString().slice(0,10); };

  /* ---------- Connexion : la même rue que l'accueil, à l'heure qu'il est ---------- */
  function cote(){
    const c = ciel(), b=330;
    const sc = SCENES.svg("sc-quai",640,360,`<g transform="translate(20 ${b}) scale(1.75)">${SCENES.depot(0,0,7)}</g>${SCENES.fourgon(330,b,280,true)}`,' preserveAspectRatio="xMidYMax meet"');
    return `<aside class="lg-cote" style="${c.st}" aria-hidden="true"><div class="lg-mot"><div class="wordmark">DISTRIVIA</div><div class="bar"></div><p>Ventes, stock, livraisons et caisse,<br>au même endroit.</p></div>${c.h}${sc}<i class="lg-sol"></i></aside>`;
  }

  /* ---------- La journée : où en sont les commandes, maintenant ---------- */
  function etapes(){
    const O = S.orders.filter(o=>o.status!=="cancelled"), du = voitChiffre("creances"), E = [];
    const ouvertes = O.filter(o=>!o.delivered), st = { prep:0, ready:0, road:0 }; ouvertes.forEach(o=>st[flowStage(o)]++);
    if(can("orders_create")){ const n = FB.ok ? orderEntries().filter(e=>e.stage==="validate").length : 0;
      E.push({ k:"boutique", go:"validate", l:"À valider", n, s:n?"reçues du Portail":"rien n'attend" }); }
    E.push({ k:"depot", go:"prep", l:"À préparer", n:st.prep, s:st.ready?pl(st.ready,"prête à partir","prêtes à partir"):st.prep?"au dépôt":"quai vide" });
    E.push({ k:"route", go:"road", l:"En livraison", n:st.road, s:st.road?"sur la route":"camion au dépôt" });
    const A = O.filter(o=>DistriviaCalcul.orderReceivable(o)>0);
    if(du || can("orders_pay")) E.push({ k:"caisse", go:"collect", l:"À encaisser", n:A.length, s:A.length?(du?fmt(A.reduce((a,o)=>a+DistriviaCalcul.orderReceivable(o),0)):"déjà livrées"):"tout est réglé" });
    return E;
  }
  const etapesHTML = () => etapes().map(e=>`<button class="jr-et" data-jr="${e.go}" aria-label="${esc(e.l+" : "+e.n+", "+e.s)}">${SCENES.etape(e.k,e.n)}<span class="jr-t"><b>${qn(e.n)}</b><span>${e.l}</span><small>${e.s}</small></span></button>`).join("");
  function aller(k){
    exitRecord(); searchQ=""; tab="orders";
    if((k==="prep"||k==="road") && can("orders_deliver")) return flowGo(k);
    flowTab=""; ordStage = k==="prep"||k==="road" ? "deliver" : k; ordQ=""; render(); window.scrollTo(0,0);
  }
  const salut = () => { const n=String(me().name||"").trim().split(/\s+/)[0]; return SCENES.salut()+(n?", "+esc(n):""); };
  const date = () => { const d=new Date().toLocaleDateString("fr-FR",{weekday:"long",day:"numeric",month:"long",year:"numeric"}); return d[0].toUpperCase()+d.slice(1); };
  function bande(){
    const c=ciel(), a=[];
    if(can("orders_create")) a.push(`<button class="btn jr-b1" data-jr="new">+ Nouvelle commande</button>`);
    if(can("cash_view")) a.push(`<button class="btn jr-b2" data-jr="cash">${cashSession()?"Caisse ouverte":"Ouvrir la caisse"}</button>`);
    return `<section class="jr" style="${c.st}" data-ciel="${c.m}" aria-label="La journée">${c.h}
      <div class="jr-h"><div><h2>${salut()}</h2><p>${date()}</p></div><div class="jr-a">${a.join("")}</div></div>
      <div class="jr-e">${etapesHTML()}</div></section>`;
  }
  /* Téléphone : même scène, deux étapes par ligne ; « chiffres » = les pastilles déjà calculées par l'accueil */
  function bandeTel(chiffres){
    const c=ciel();
    return `<div class="mg-hero jr jr-tel" style="${c.st}" data-ciel="${c.m}"><div class="jr-ciel">${c.h}<div class="mg-hi">${SCENES.salut()},</div><div class="mg-name">${esc(String(me().name||"").split(" ")[0])}</div><div class="jr-d">${date()}</div></div>
      <div class="jr-e">${etapesHTML()}</div><div class="mg-quick">${chiffres}</div></div>`;
  }

  /* ---------- Une seule lecture des commandes pour les courbes et les comparaisons ---------- */
  let _s=null;
  function series(){
    if(_s && _s.at>Date.now()-400) return _s;
    const J={}, M={}, cu=coutsProduits(), tx=tvaRate(), P=(o,k)=>o[k]||(o[k]={ca:0,marge:0,enc:0});
    S.orders.forEach(o=>{
      DistriviaCalcul.revenueEvents(o,cu,tx).forEach(e=>{ const d=String(e.date||"").slice(0,10), g=e.ht-e.cost; [P(J,d),P(M,d.slice(0,7))].forEach(x=>{ x.ca+=e.amount; x.marge+=g; }); });
      DistriviaCalcul.moneyEvents(o).forEach(p=>{ const d=String(p.date||"").slice(0,10), a=+p.amount||0; P(J,d).enc+=a; P(M,d.slice(0,7)).enc+=a; });
    });
    return _s={ at:Date.now(), J, M };
  }
  /* Mois précédent arrêté au même jour : comparer 2 jours de janvier à 31 jours de décembre donnait « -100 % » chaque début de mois */
  function moisPrecedent(){
    const t=today(), d=new Date(+t.slice(0,4), +t.slice(5,7)-2, 1, 12), m=d.getFullYear()+"-"+String(d.getMonth()+1).padStart(2,"0"), fin=m+"-"+t.slice(8,10), r={ ca:0, marge:0, enc:0, jusquau:fin };
    const J=series().J; for(const k in J) if(k>=m+"-01" && k<=fin){ r.ca+=J[k].ca; r.marge+=J[k].marge; r.enc+=J[k].enc; }
    return r;
  }
  const MOIS=["janv.","févr.","mars","avr.","mai","juin","juil.","août","sept.","oct.","nov.","déc."];
  const mois6 = () => { const t=today(), L=[]; for(let i=5;i>=0;i--){ const d=new Date(+t.slice(0,4), +t.slice(5,7)-1-i, 1, 12); L.push(d.getFullYear()+"-"+String(d.getMonth()+1).padStart(2,"0")); } return L; };
  /* Six barres, le mois en cours en couleur : assez pour voir le sens, le détail est au clic */
  function mini(k){
    const M=series().M, L=mois6(), v=L.map(m=>Math.max(0,(M[m]||{})[k]||0)), max=Math.max(...v); if(!max) return "";
    return `<span class="k-mini" role="img" aria-label="Six derniers mois : ${L.map((m,i)=>MOIS[+m.slice(5)-1]+" "+fmt(v[i])).join(", ")}">${v.map((x,i)=>`<i style="height:${Math.max(6,Math.round(x/max*100))}%" title="${MOIS[+L[i].slice(5)-1]} : ${fmt(x)}"></i>`).join("")}</span>`;
  }

  /* ---------- Activité : livré (barres) et encaissé (ligne) ---------- */
  let per="30j"; const PER=[["30j","30 jours"],["12s","12 semaines"],["12m","12 mois"]];
  function points(){
    const t=today(), J=series().J, M=series().M, L=[], Z={ca:0,enc:0}, fd=d=>d.slice(8,10)+"/"+d.slice(5,7), som=(a,b)=>{ const r={ca:0,enc:0}; for(let d=a; d<=b; d=jour(d,1)){ const x=J[d]; if(x){ r.ca+=x.ca; r.enc+=x.enc; } } return r; };
    if(per==="30j"){ for(let i=29;i>=0;i--){ const d=jour(t,-i), x=J[d]||Z; L.push({ l:fd(d), t:new Date(d+"T12:00:00").toLocaleDateString("fr-FR",{weekday:"long",day:"numeric",month:"long"}), ca:x.ca, enc:x.enc }); } return { L, av:som(jour(t,-59),jour(t,-30)), pas:5, ref:"30 jours précédents" }; }
    if(per==="12s"){ for(let i=11;i>=0;i--){ const b=jour(t,-7*i), a=jour(b,-6), x=som(a,b); L.push({ l:fd(a), t:"Du "+fd(a)+" au "+fd(b), ca:x.ca, enc:x.enc }); } return { L, av:som(jour(t,-167),jour(t,-84)), pas:2, ref:"12 semaines précédentes" }; }
    const n=+t.slice(0,4)*12+ +t.slice(5,7)-1, mk=k=>Math.floor(k/12)+"-"+String(k%12+1).padStart(2,"0"); for(let i=11;i>=0;i--){ const m=mk(n-i), x=M[m]||Z; L.push({ l:MOIS[+m.slice(5)-1], t:new Date(m+"-15T12:00:00").toLocaleDateString("fr-FR",{month:"long",year:"numeric"}), ca:x.ca, enc:x.enc }); }
    return { L, av:null, pas:1, ref:"" };
  }
  const abr = v => v>=1e6 ? (v/1e6).toLocaleString("fr-FR",{maximumFractionDigits:1})+" M" : v>=1e3 ? Math.round(v/1e3)+" k" : String(Math.round(v));
  const rond = v => { if(v<=0) return 1; const p=Math.pow(10,Math.floor(Math.log10(v))), k=v/p; return (k<=1?1:k<=1.5?1.5:k<=2?2:k<=3?3:k<=4?4:k<=6?6:k<=8?8:10)*p; };
  function corps(){
    const vE=voitChiffre("caisse"), { L, av, pas, ref }=points(), tot=L.reduce((a,x)=>a+x.ca,0), enc=L.reduce((a,x)=>a+x.enc,0), max=rond(Math.max(...L.map(x=>Math.max(x.ca, vE?x.enc:0)))), n=L.length;
    const y=v=>100-Math.max(0,v)/max*100, pts=L.map((x,i)=>((i+.5)/n*100).toFixed(2)+","+y(x.enc).toFixed(2)), pct=av&&av.ca>0?Math.round((tot-av.ca)/av.ca*100):null;
    return `<div class="ac-h"><div><h3>Activité</h3><div class="ac-v"><b>${fmt(tot)}</b><span>livrés</span>${pct===null?"":`<span class="delta ${pct>0?"up":pct<0?"down":"flat"}" title="${ref} : ${fmt(av.ca)}">${pct>0?"▲ +"+pct+" %":pct<0?"▼ "+pct+" %":"= stable"}</span><small>par rapport aux ${ref}</small>`}</div></div>
      <div class="seg" role="group" aria-label="Période">${PER.map(([k,l])=>`<button class="${per===k?"on":""}" data-ac="${k}" aria-pressed="${per===k}">${l}</button>`).join("")}</div></div>
    ${tot<=0&&enc<=0?`<div class="vide">${ART.draw("camion")}<b>Aucune livraison sur la période</b><span>La courbe se remplit dès la première commande livrée.</span></div>`:`<div class="ac-g"><div class="ac-y" aria-hidden="true">${[1,.5,0].map(k=>`<span>${abr(max*k)}</span>`).join("")}</div>
      <div class="ac-z" role="img" aria-label="${esc("Livré : "+fmt(tot)+(vE?" ; encaissé : "+fmt(enc):""))}"><div class="ac-b">${L.map((x,i)=>`<div class="ac-c" data-i="${i}" data-t="${esc(x.t)}" data-ca="${esc(fmt(x.ca))}" ${vE?`data-enc="${esc(fmt(x.enc))}"`:""}><i style="height:${(100-y(x.ca)).toFixed(1)}%"></i></div>`).join("")}</div>
      ${vE?`<svg class="ac-l" viewBox="0 0 100 100" preserveAspectRatio="none" aria-hidden="true"><polyline points="${pts.join(" ")}" vector-effect="non-scaling-stroke"/></svg>`:""}<div class="ac-x" aria-hidden="true">${L.map((x,i)=>`<span>${(n-1-i)%pas===0?x.l:""}</span>`).join("")}</div><div class="ac-i" id="ac-i" hidden></div></div></div>
    <div class="ac-k"><span><i class="k1"></i>Livré, retours déduits</span>${vE?`<span><i class="k2"></i>Encaissé : ${fmt(enc)}</span>`:""}</div>`}`;
  }
  const activite = () => `<div class="panel ac" id="ac">${corps()}</div>`;

  /* ---------- Dessins de produits : la photo si elle existe, sinon le dessin du type de produit ---------- */
  const fond = n => { let k=0; for(const c of String(n||"")) k=(k*31+c.charCodeAt(0))%9973; return "pv"+k%6; };
  const produit = (p, cl, x) => !p ? "" : `<span class="pv ${cl||""} ${p.img?"":fond(ART.kind(p.name))}" ${p.img?"":x||""}>${p.img?`<img ${x||""} src="${esc(PHOTOS.src(p.img))}" alt="" loading="lazy">`:ART.draw(ART.kind(p.name))}</span>`;
  function vignettes(lignes, max){
    const L=(lignes||[]).map(l=>({ name:l.name||(l.productId!=null?prodName(l.productId):""), p:S.products.find(p=>p.id===l.productId) })).filter(l=>l.name), n=max||3;
    return L.length ? `<span class="o-v" aria-hidden="true">${L.slice(0,n).map(l=>produit(l.p||{ name:l.name })).join("")}${L.length>n?`<em>+${L.length-n}</em>`:""}</span>` : "";
  }
  /* Initiales sur un pastel : toujours le même pour un même nom */
  const sceau = n => `<span class="sceau ${fond(n)}" aria-hidden="true" data-i="${esc(initials(String(n||"?").replace(/^(restaurant|h[oô]tel|pharmacie|clinique|cabinet|boulangerie|traiteur|dibiterie)\s+/i,"")))}"></span>`;
  /* Fiche commande : le camion est à l'étape réelle de la livraison */
  function suivi(o){
    if(o.status==="cancelled") return "";
    const st=flowStage(o), n=o.delivered?4:st==="road"?3:st==="ready"?2:1, p=prepOf(o), part=!o.delivered&&(o.shipments||[]).length>0;
    const E=[["Commandée",frDate(o.date)],["Préparée",o.delivered||n>=2?(p&&p.by?"par "+esc(p.by):""):"à faire"],["En route",n===3&&o.dlv&&o.dlv.driver?esc(o.dlv.driver):part?"en partie livrée":""],["Livrée",o.delivered&&o.deliveredDate?frDate(o.deliveredDate):""]];
    return `<div class="sv">${SCENES.route(n,4,!!o.delivered)}<ol>${E.map(([t,s],i)=>`<li class="${i<n?"fait":""}" ${i===n-1?'aria-current="step"':""}><b>${t}</b><span>${s||"&nbsp;"}</span></li>`).join("")}</ol></div>`;
  }
  const coche=`<svg class="sc-dessin" viewBox="0 0 120 120" aria-hidden="true"><circle cx="60" cy="62" r="34" fill="#5F8F62"/><path d="M60 28A34 34 0 0 1 60 96Z" fill="#3F6B46" opacity=".45"/><path d="M44 63L55 74L77 50" fill="none" stroke="#fff" stroke-width="8" stroke-linecap="round" stroke-linejoin="round"/></svg>`;
  const etat = (k,n) => `<span class="pd" aria-hidden="true">${k==="active"?ART.draw("carton"):k==="done"?coche:SCENES.etape(k==="validate"?"boutique":k==="deliver"?"depot":"caisse",Math.min(n,8))}</span>`;
  const vide = (k,t,s) => `<div class="vide">${ART.draw(k)}<b>${t}</b>${s?`<span>${s}</span>`:""}</div>`;

  /* ---------- Après chaque affichage ---------- */
  const DV={ orders:"carton", clients:"lettre", products:"carton", suppliers:"camion", logistics:"camion", cash:"papier", quotes:"bloc", weborders:"carton", marketing:"lettre", hr:"chaise", messages:"lettre" };
  let cle="";
  /* Entrée en douceur, seulement quand l'écran change : un enregistrement ne doit pas faire clignoter la page */
  function entree(){
    const k=(route?route.type+route.id:tab+"/"+flowTab), z=document.querySelector(".gmain main, .mg-content"); if(z && k!==cle) z.classList.add("pg-in"); cle=k;
    document.querySelectorAll(".oempty:not([data-vd]), .empty:not([data-vd])").forEach(e=>{ e.dataset.vd="1"; e.insertAdjacentHTML("afterbegin", `<span class="vd">${ART.draw(DV[tab]||"carton")}</span>`); });
  }
  document.addEventListener("click", e=>{ const t=e.target.closest&&e.target.closest("[data-jr],[data-ac]"); if(!t) return;
    if(t.dataset.ac){ per=t.dataset.ac; const z=document.getElementById("ac"); if(z){ z.innerHTML=corps(); const b=z.querySelector(`[data-ac="${per}"]`); if(b) b.focus(); } return; }
    const k=t.dataset.jr;
    if(k==="new"){ exitRecord(); flowTab=""; tab="orders"; render(); const b=document.getElementById("ord-new"); if(b) b.click(); return; }
    if(k==="cash"){ exitRecord(); flowTab=""; tab="cash"; render(); window.scrollTo(0,0); return; }
    aller(k); });
  const bulle=e=>{ const c=e.target.closest&&e.target.closest(".ac-c"), b=document.getElementById("ac-i"); if(!b) return; if(!c){ b.hidden=true; return; }
    b.hidden=false; b.innerHTML=`<b>${esc(c.dataset.t)}</b><span><i class="k1"></i>Livré ${esc(c.dataset.ca)}</span>${c.dataset.enc!=null?`<span><i class="k2"></i>Encaissé ${esc(c.dataset.enc)}</span>`:""}`;
    const z=b.parentNode, x=c.offsetLeft+c.offsetWidth/2, w=b.offsetWidth; b.style.left=Math.max(0,Math.min(z.clientWidth-w,x-w/2))+"px"; };
  document.addEventListener("pointerover", bulle); document.addEventListener("pointerdown", bulle);

  return { suivi, sceau, cote, bande, bandeTel, etapes, activite, mini, moisPrecedent, produit, vignettes, etat, vide, entree, points:k=>{ const a=per; if(k) per=k; const r=points(); per=a; return r; } };
})();
