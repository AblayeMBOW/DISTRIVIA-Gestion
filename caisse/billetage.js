/* DISTRIVIA Gestion — billetage en direct : règles, sans écran (les écrans sont dans ecrans.js).
   Le contenu du tiroir n'est jamais écrit : il est déduit. Ouverture (openingBillet) + billets de chaque opération en espèces
   (champ « bil » du versement, de la dépense ou du mouvement) + événements de la session (champ « bil » : liste).
   Tout est en écarts (entrés, sortis), donc l'ordre d'arrivée des postes ne change pas le résultat.
   bil d'une opération : { e:{coupure:nombre} entrés, s:{…} sortis }
   événement de session : { id, ts, by, k:"compte"|"echange"|"detail", e, s, c:{…} compté, g: écart de caisse constaté, note }
   Coupures : « 500 » = billet, « 500p » = pièce. */
const BIL = (() => {
  const BILLETS = ["10000","5000","2000","1000","500"], PIECES = ["500p","250","200","100","50","25","10","5"], TOUTES = BILLETS.concat(PIECES);
  const val = k => parseInt(k, 10)||0, n0 = x => +x||0;
  const total = d => Object.keys(d||{}).reduce((a, k) => a+val(k)*n0(d[k]), 0), vide = d => !Object.keys(d||{}).some(k => n0(d[k]));
  function plus(a, b, m){ const r = { ...(a||{}) }; Object.keys(b||{}).forEach(k => { const n = n0(r[k])+(m||1)*n0(b[k]); if(n) r[k] = n; else delete r[k]; }); return r; }
  const moins = (a, b) => plus(a, b, -1), net = b => b ? moins(b.e, b.s) : {};
  /* un écart signé rangé en entrés et sortis */
  function separer(d){ const e = {}, s = {}; Object.keys(d).forEach(k => { if(d[k]>0) e[k] = d[k]; else if(d[k]<0) s[k] = -d[k]; }); return { e, s }; }
  const cles = (...ds) => TOUTES.filter(k => ds.some(d => d && n0(d[k])));
  const nom = k => qn(val(k)), txt = d => cles(d).map(k => qn(d[k])+" × "+nom(k)+(k==="500p" ? " (pièce)" : "")).join(", ");
  /* petit arrondi inévitable : 5 F est la plus petite pièce suivie */
  const accord = (b, montant) => { const r = total(net(b))-montant; return r===0 || (montant%5!==0 && r>0 && r<5); };

  /* Compose exactement un montant avec les coupures disponibles, grosses coupures d'abord ; null si c'est impossible.
     Prendre moins d'une grosse coupure ne sert qu'à tomber juste avec les suivantes : 10 essais suffisent pour ces valeurs. */
  function composer(dispo, montant){
    if(!(montant>=0) || montant%5) return null;
    const K = TOUTES.filter(k => n0((dispo||{})[k])>0), reste = K.map((k, i) => K.slice(i).reduce((a, x) => a+val(x)*dispo[x], 0)), rate = new Set();
    const chercher = (i, m) => { if(m===0) return {}; if(i>=K.length || reste[i]<m) return null; const c = i+"|"+m; if(rate.has(c)) return null;
      const v = val(K[i]), max = Math.min(dispo[K[i]], Math.floor(m/v)); for(let n = max; n>=0 && n>=max-10; n--){ const r = chercher(i+1, m-n*v); if(r) return n ? { [K[i]]:n, ...r } : r; }
      rate.add(c); return null; };
    return chercher(0, montant);
  }
  /* fonds gardé pour demain : on verse les grosses coupures, la petite monnaie reste dans le tiroir */
  function garder(compte, montant){ const v = composer(compte, total(compte)-montant); return v ? { garde:moins(compte, v), verse:v } : null; }

  const especes = mv => mv.ins.concat(mv.outs).filter(m => m.method==="Espèces");
  const signe = (mv, m) => (mv.ins.includes(m) ? 1 : -1)*m.amount;
  const ordre = (a, b) => String(a.ts||"").replace("T"," ").localeCompare(String(b.ts||"").replace("T"," ")) || n0(a.id)-n0(b.id);
  const comptes = s => (s.bil||[]).filter(x => x.k==="compte").sort(ordre);

  /* État du tiroir d'une session. aDetailler : espèces dont on ne connaît pas les coupures ; ecart : constaté au dernier comptage */
  function etat(s){
    const mv = sessionMovements(s.openedAt, s.closedAt||null), theo = cashTotals(mv, s.openingFloat).cashTheo, o = s.openingBillet||{};
    let e = {}, x = {}, aj = {};
    especes(mv).forEach(m => { if(m.bil){ e = plus(e, m.bil.e); x = plus(x, m.bil.s); } });
    (s.bil||[]).forEach(v => { if(v.k==="compte") aj = plus(aj, net(v)); else { e = plus(e, v.e); x = plus(x, v.s); } });
    const live = plus(moins(plus(o, e), x), aj), tot = total(live), C = comptes(s), der = C[C.length-1]||null, ecart = der ? n0(der.g) : 0;
    return { ouverture:o, entres:e, sortis:x, ajuste:aj, live, total:tot, theo, dernier:der, ecart, aDetailler:theo-tot+ecart, faux:TOUTES.some(k => n0(live[k])<0) };
  }
  /* Suite datée des opérations, avec le contenu du tiroir après chacune (la plus ancienne d'abord) */
  function evolution(s){
    const mv = sessionMovements(s.openedAt, s.closedAt||null), L = especes(mv).map(m => ({ ts:m.ts, id:m.pid||m.id||m.mid, by:m.by, label:m.label, montant:signe(mv, m), b:m.bil||null, op:true }));
    const N = { compte:"Tiroir compté", echange:"Monnaie échangée", detail:"Billets précisés" };
    (s.bil||[]).forEach(v => L.push({ ts:v.ts, id:v.id, by:v.by, label:N[v.k]+(v.note ? " — "+v.note : ""), montant:0, b:v, k:v.k, g:v.g, c:v.c }));
    L.sort(ordre); let cur = s.openingBillet||{};
    L.unshift({ ts:s.openedAt, by:s.openedBy, label:"Ouverture", montant:n0(s.openingFloat), b:s.openingBillet ? { e:s.openingBillet, s:{} } : null, op:true, k:"ouverture", apres:cur });
    L.slice(1).forEach(r => { cur = plus(cur, net(r.b)); r.apres = cur; }); return L;
  }
  /* Opération annulée par une écriture inverse dans la même session : les mêmes billets font le chemin inverse */
  function inverse(op){ const s = cashSession(); return op && op.bil && s && String(op.ts||"").replace("T"," ")>=s.openedAt ? { bil:{ e:op.bil.s||{}, s:op.bil.e||{} } } : {}; }
  return { BILLETS, PIECES, TOUTES, val, total, vide, plus, moins, net, separer, cles, nom, txt, accord, composer, garder, etat, evolution, comptes, inverse };
})();
