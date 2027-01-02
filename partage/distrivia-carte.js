/* ============================================================
   DISTRIVIA — carte de Dakar et calcul de trajet (02/01/2027). Fichier IDENTIQUE dans Gestion et le Portail.
   Carte dessinée par l'application à partir de carte/base.json et carte/rues-X-Y.json (tools/carte-dakar.py de Gestion) :
   aucun service de carte, aucune clé, et la position du camion ou du client n'est envoyée à personne d'autre.
   Données © OpenStreetMap et Overture Maps (licence ODbL) : la mention affichée sur la carte est obligatoire.
   Position = { la, lo }. Unité interne : 0,00001 degré depuis le coin sud-ouest.
   ============================================================ */
const CARTE = (function(){
  "use strict";
  const K = 1e5, CX = Math.cos(14.76*Math.PI/180), M = 1.1132, NS = "carte/";     // M : mètres par unité du nord au sud
  /* Vitesses moyennes supposées (km/h), circulation ordinaire ; les heures chargées les réduisent. Ce sont des hypothèses. */
  const VIT = [65, 35, 25, 22, 20, 16], HORS = 12, DETOUR = 1.35;
  const charge = h => h>=7 && h<10 ? .7 : h>=16 && h<20 ? .65 : h>=21 || h<6 ? 1.15 : 1;
  let D = null, enCours = null, G = null; const rues = {};

  function charger(){
    if(D) return Promise.resolve(D);
    return enCours = enCours || fetch(NS+"base.json").then(r => { if(!r.ok) throw new Error("carte "+r.status); return r.json(); }).then(j => {
      const n = j.n, X = new Int32Array(n.length/2), Y = new Int32Array(n.length/2); let x = 0, y = 0; for(let i = 0; i<X.length; i++){ x += n[2*i]; y += n[2*i+1]; X[i] = x; Y[i] = y; }
      j.X = X; j.Y = Y; delete j.n; D = j; return D; }).catch(e => { enCours = null; throw e; });
  }
  const u = p => [(p.lo-D.o[0])*K, (p.la-D.o[1])*K], deU = (x, y) => ({ la:D.o[1]+y/K, lo:D.o[0]+x/K });
  const ok = p => !!p && isFinite(p.la) && isFinite(p.lo) && Math.abs(p.la)<=90 && Math.abs(p.lo)<=180;
  const dedans = p => ok(p) && p.lo>=-17.56 && p.lo<=-17.10 && p.la>=14.62 && p.la<=14.90;
  const metres = (a, b) => Math.hypot((a.lo-b.lo)*CX, a.la-b.la)*K*M;
  /* tracé complet d'un tronçon, du carrefour a au carrefour b */
  function points(e){ let x = D.X[e[0]], y = D.Y[e[0]]; const P = [x, y], d = e[5]; if(d) for(let i = 0; i<d.length; i += 2){ x += d[i]; y += d[i+1]; P.push(x, y); } P.push(D.X[e[1]], D.Y[e[1]]); return P; }
  const long = P => { let s = 0; for(let i = 2; i<P.length; i += 2) s += Math.hypot((P[i]-P[i-2])*CX, P[i+1]-P[i-1]); return s*M; };

  /* ---------- trajet ---------- */
  function graphe(){
    if(G) return G; const A = Array.from(D.X, () => []), L = new Float32Array(D.e.length), cases = new Map();
    D.e.forEach((e, i) => { const P = points(e); L[i] = long(P); A[e[0]].push(i); if(!e[3]) A[e[1]].push(i);
      const vu = new Set(); for(let k = 2; k<P.length; k += 2){ const n = Math.max(1, Math.ceil(Math.max(Math.abs(P[k]-P[k-2]), Math.abs(P[k+1]-P[k-1]))/400)); for(let t = 0; t<=n; t++){ const c = Math.floor((P[k-2]+(P[k]-P[k-2])*t/n)/400)+"_"+Math.floor((P[k-1]+(P[k+1]-P[k-1])*t/n)/400); if(!vu.has(c)){ vu.add(c); (cases.get(c)||cases.set(c, []).get(c)).push(i); } } } });
    return G = { A, L, cases };
  }
  /* Point le plus proche sur le réseau : tronçon, distance, et part du tronçon déjà parcourue */
  function accroche(p){
    const g = graphe(), [x, y] = u(p), cx = Math.floor(x/400), cy = Math.floor(y/400); let m = null;
    for(let r = 1; r<=12 && !(m && m.d<(r-1)*400*M); r = r<3 ? r+1 : r*2){ const vu = new Set(); for(let i = -r; i<=r; i++) for(let j = -r; j<=r; j++) (g.cases.get((cx+i)+"_"+(cy+j))||[]).forEach(k => { if(vu.has(k)) return; vu.add(k);
      const P = points(D.e[k]); let s = 0; for(let q = 2; q<P.length; q += 2){ const dx = (P[q]-P[q-2])*CX, dy = P[q+1]-P[q-1], l2 = dx*dx+dy*dy, t = l2 ? Math.max(0, Math.min(1, (((x-P[q-2])*CX)*dx+(y-P[q-1])*dy)/l2)) : 0, d = Math.hypot((x-P[q-2])*CX-t*dx, y-P[q-1]-t*dy)*M, l = Math.sqrt(l2)*M;
        if(!m || d<m.d) m = { d, e:k, s:s+t*l, q, x:P[q-2]+(P[q]-P[q-2])*t, y:P[q-1]+(P[q+1]-P[q-1])*t }; s += l; } }); }
    return m;
  }
  function trajet(a, b, quand){
    if(!D || !ok(a) || !ok(b)) return null; const f = charge(new Date(quand||Date.now()).getUTCHours()), direct = metres(a, b);
    const loin = () => ({ m:direct*DETOUR, s:direct*DETOUR/(HORS*1.6*f/3.6), pts:[a, b], direct:true });
    if(!dedans(a) || !dedans(b) || direct<60) return loin();
    const g = graphe(), P = accroche(a), Q = accroche(b); if(!P || !Q || P.d+Q.d>direct*1.5) return loin();
    const v = c => VIT[c]*f/3.6, EP = D.e[P.e], EQ = D.e[Q.e], n = D.X.length, T = new Float64Array(n).fill(Infinity), de = new Int32Array(n).fill(-1), fait = new Uint8Array(n), H = [];
    const pousse = (t, i) => { H.push([t, i]); let k = H.length-1; while(k){ const p = (k-1)>>1; if(H[p][0]<=H[k][0]) break; [H[p], H[k]] = [H[k], H[p]]; k = p; } };
    const tire = () => { const r = H[0], z = H.pop(); if(H.length){ H[0] = z; let k = 0; for(;;){ let c = 2*k+1; if(c>=H.length) break; if(c+1<H.length && H[c+1][0]<H[c][0]) c++; if(H[k][0]<=H[c][0]) break; [H[c], H[k]] = [H[k], H[c]]; k = c; } } return r; };
    const pose = (i, t, e) => { if(t<T[i]){ T[i] = t; de[i] = e; pousse(t, i); } };
    pose(EP[1], (g.L[P.e]-P.s)/v(EP[2]), -2); if(!EP[3]) pose(EP[0], P.s/v(EP[2]), -3);
    let fin = Infinity, bout = -1; const arrive = () => { const x = T[EQ[0]]+Q.s/v(EQ[2]), y = EQ[3] ? Infinity : T[EQ[1]]+(g.L[Q.e]-Q.s)/v(EQ[2]); if(x<fin){ fin = x; bout = 0; } if(y<fin){ fin = y; bout = 1; } };
    if(P.e===Q.e && (!EP[3] || Q.s>=P.s)){ fin = Math.abs(Q.s-P.s)/v(EP[2]); bout = 2; }
    while(H.length){ const [t, i] = tire(); if(fait[i]) continue; fait[i] = 1; if(t>=fin) break; if(i===EQ[0]||i===EQ[1]) arrive(); for(const k of g.A[i]){ const e = D.e[k], j = e[0]===i ? e[1] : e[0]; if(!fait[j]) pose(j, t+g.L[k]/v(e[2]), k); } }
    if(bout<0) return loin();
    const moitie = (S, e, vers) => { const R = points(D.e[e]), o = []; if(vers) for(let q = S.q; q<R.length; q += 2) o.push([R[q], R[q+1]]); else for(let q = S.q-2; q>=0; q -= 2) o.push([R[q], R[q+1]]); return o; };
    let L = []; if(bout<2){ let i = EQ[bout]; L = moitie(Q, Q.e, bout===1).reverse(); const C = []; while(de[i]>=0){ const e = D.e[de[i]], R = points(e), o = []; for(let q = 0; q<R.length; q += 2) o.push([R[q], R[q+1]]); if(e[1]!==i) o.reverse(); C.push(o); i = e[1]===i ? e[0] : e[1]; } L = moitie(P, P.e, i===EP[1]&&de[i]===-2).concat(...C.reverse(), L); }
    else { const R = points(EP), sens = Q.s>=P.s, lo = sens ? P.q : Q.q, hi = sens ? Q.q : P.q; for(let q = lo; q<hi; q += 2) L.push([R[q], R[q+1]]); if(!sens) L.reverse(); }
    const pts = [a, deU(P.x, P.y), ...L.map(c => deU(c[0], c[1])), deU(Q.x, Q.y), b]; let m = 0; for(let i = 1; i<pts.length; i++) m += metres(pts[i-1], pts[i]);
    return { m, s:fin+(P.d+Q.d)*DETOUR/(HORS*f/3.6), pts };
  }
  /* Quartier cité dans une adresse : le nom le plus long contenu en mots entiers. Position approximative. */
  const sobre = s => " "+String(s||"").normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase().replace(/œ/g, "oe").replace(/[^a-z0-9]+/g, " ").trim()+" ";
  function quartier(texte){ if(!D) return null; const t = sobre(texte); let m = null, l = 4; D.q.forEach(q => { const s = sobre(q[0]).replace(/^ dakar (?=.)/, " ").replace(/^ parcelles assainies $/, " parcelles "); if(s.length>l && s!==" dakar " && t.includes(s)){ m = q; l = s.length; } }); return m ? Object.assign(deU(m[2], m[3]), { n:m[0] }) : null; }

  /* ---------- dessin ---------- */
  const CLAIR = { eau:"#C9DCE8", terre:"#F4F1EA", vert:"#DDE7D3", rue:"#FFFFFF", bord:"#DAD3C5", R:["#E9A37C","#F2C29F","#F7DDBB","#FFFFFF","#FFFFFF","#FFFFFF"], texte:"#3F4B59", halo:"#FFFFFFD9", trajet:"#0F2A4A" };
  const SOMBRE = { eau:"#0B1B2D", terre:"#18202A", vert:"#1B2C27", rue:"#2A3543", bord:"#10161D", R:["#8A5235","#70503F","#55493F","#364253","#323D4C","#2C3644"], texte:"#B9C3CE", halo:"#0E1217CC", trajet:"#8FC1F0" };
  const LARG = [5, 4, 3.4, 2.8, 2.2, 1.6]; let PL = null;
  function plan(){
    if(PL) return PL; const po = L => { const p = new Path2D(); L.forEach(P => P.forEach(R => { let x = 0, y = 0; for(let i = 0; i<R.length; i += 2){ x += R[i]; y += R[i+1]; i ? p.lineTo(x, y) : p.moveTo(x, y); } p.closePath(); })); return p; };
    const R = LARG.map(() => new Path2D()); D.e.forEach(e => { const P = points(e), p = R[e[2]]; p.moveTo(P[0], P[1]); for(let i = 2; i<P.length; i += 2) p.lineTo(P[i], P[i+1]); });
    return PL = { m:po(D.m), w:po(D.w), v:po(D.v2), R };
  }
  function carreau(k, apres){
    if(rues[k]!==undefined) return rues[k]; rues[k] = null;
    fetch(NS+"rues-"+k+".json").then(r => r.ok ? r.json() : Promise.reject()).then(j => { const p = new Path2D(); j.N = []; j.r.forEach(([n, d]) => { let x = 0, y = 0; const P = []; for(let i = 0; i<d.length; i += 2){ x += d[i]; y += d[i+1]; P.push(x, y); i ? p.lineTo(x, y) : p.moveTo(x, y); } if(n && P.length>3) j.N.push([j.noms[n-1], P]); }); rues[k] = { p, N:j.N }; apres(); }).catch(() => { setTimeout(() => { delete rues[k]; }, 15000); });
    return null;
  }
  const calme = () => !!(window.matchMedia && matchMedia("(prefers-reduced-motion: reduce)").matches);

  /* Une carte dans un élément. textes = { plus, moins, centre, plein, reduire, label } */
  function creer(hote, o){
    o = o||{}; const T = Object.assign({ plus:"Agrandir", moins:"Réduire", centre:"Recentrer", plein:"Plein écran", reduire:"Quitter le plein écran", label:"Carte de Dakar" }, o.textes);
    const I = d => `<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${d}</svg>`;
    hote.classList.add("carte"); hote.innerHTML = `<canvas role="img" tabindex="0"></canvas><div class="carte-m"></div><div class="carte-b"><button type="button" data-ct="plus">${I('<path d="M12 5v14M5 12h14"/>')}</button><button type="button" data-ct="moins">${I('<path d="M5 12h14"/>')}</button><button type="button" data-ct="centre" hidden>${I('<circle cx="12" cy="12" r="4"/><path d="M12 2v4M12 18v4M2 12h4M18 12h4"/>')}</button><button type="button" data-ct="plein">${I('<path d="M8 3H3v5M16 3h5v5M8 21H3v-5M16 21h5v-5"/>')}</button></div><small class="carte-c">© <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noopener">OpenStreetMap</a>, Overture</small>`;
    if(o.plein===false) hote.querySelector('[data-ct="plein"]').hidden = true;
    const cv = hote.querySelector("canvas"), couche = hote.querySelector(".carte-m"), X = cv.getContext("2d"), marques = new Map(); let W = 0, H = 0, x = 0, y = 0, z = .02, main = false, cadre = null, traits = [], img = 0, mort = false, anime = 0;
    const libelle = () => { cv.setAttribute("aria-label", T.label); [["plus"],["moins"],["centre"],["plein"]].forEach(([k]) => { const b = hote.querySelector(`[data-ct="${k}"]`), t = k==="plein" && hote.classList.contains("plein") ? T.reduire : T[k]; b.title = t; b.setAttribute("aria-label", t); }); }; libelle();
    const sx = ux => W/2+(ux-x)*CX*z, sy = uy => H/2-(uy-y)*z, bouge = () => { main = true; hote.querySelector('[data-ct="centre"]').hidden = !cadre; redessine(); };
    const borne = () => { z = Math.max(.006, Math.min(1.6, z)); const B = [(D.o[2]-D.o[0])*K, (D.o[3]-D.o[1])*K]; x = Math.max(0, Math.min(B[0], x)); y = Math.max(0, Math.min(B[1], y)); };
    function redessine(){ if(!img && !mort) img = requestAnimationFrame(() => { img = 0; dessine(); }); }
    function dessine(){
      if(mort || !D || !W) return; borne(); const C = document.documentElement.getAttribute("data-theme")==="dark" ? SOMBRE : CLAIR, r = Math.min(2, window.devicePixelRatio||1), P = plan();
      X.setTransform(1, 0, 0, 1, 0, 0); X.fillStyle = C.eau; X.fillRect(0, 0, cv.width, cv.height);
      X.setTransform(z*CX*r, 0, 0, -z*r, (W/2-x*CX*z)*r, (H/2+y*z)*r); X.lineJoin = X.lineCap = "round"; X.fillStyle = C.terre; X.fill(P.m, "evenodd"); X.fillStyle = C.vert; X.fill(P.v, "evenodd"); X.fillStyle = C.eau; X.fill(P.w, "evenodd");
      const g = Math.max(.55, Math.min(3.2, .55+z*7)), vus = [];
      if(z>.13){ const pas = D.pas*K, a = x-W/2/z/CX, b = x+W/2/z/CX, c = y-H/2/z, d = y+H/2/z; D.c.forEach(k => { const [i, j] = k.split("-").map(Number); if((i+1.2)*pas<a || (i-.2)*pas>b || (j+1.2)*pas<c || (j-.2)*pas>d) return; const q = carreau(k, redessine); if(q) vus.push(q); });
        if(z>.3){ X.strokeStyle = C.bord; X.lineWidth = (1.1*g+1.4)/z; vus.forEach(q => X.stroke(q.p)); } X.strokeStyle = C.rue; X.lineWidth = Math.max(.9, 1.1*g)/z; vus.forEach(q => X.stroke(q.p)); }
      for(let i = 5; i>=0; i--){ if(i===5 && z<.045) continue; X.strokeStyle = C.bord; X.lineWidth = (LARG[i]*g*.8+1.6)/z; if(z>.03 || i<3) X.stroke(P.R[i]); }
      for(let i = 5; i>=0; i--){ if(i===5 && z<.045) continue; X.strokeStyle = C.R[i]; X.lineWidth = LARG[i]*g*.8/z; X.stroke(P.R[i]); }
      traits.forEach(t => { const p = new Path2D(); t.pts.forEach((q, i) => { const [a, b] = u(q); i ? p.lineTo(a, b) : p.moveTo(a, b); }); X.setLineDash(t.pointille ? [7/z, 7/z] : []); X.strokeStyle = C.halo; X.lineWidth = 9/z; X.stroke(p); X.globalAlpha = t.pale ? .45 : 1; X.strokeStyle = t.c||C.trajet; X.lineWidth = (t.l||5)/z; X.stroke(p); X.globalAlpha = 1; X.setLineDash([]); });
      // noms : quartiers, puis rues, sans chevauchement
      X.setTransform(r, 0, 0, r, 0, 0); X.textAlign = "center"; X.textBaseline = "middle"; X.lineWidth = 3.5; X.strokeStyle = C.halo; X.fillStyle = C.texte; const pris = [...marques.values()].map(m => { const [a, b] = u(m.p); return [sx(a)-22, sy(b)-40, sx(a)+22, sy(b)+14]; });
      const libre = b => !pris.some(p => b[0]<p[2] && b[2]>p[0] && b[1]<p[3] && b[3]>p[1]) && pris.push(b), police = getComputedStyle(hote).fontFamily;
      D.q.forEach(q => { if(q[1]>1 && z<.045 || q[1]>2 && z<.16) return; const a = sx(q[2]), b = sy(q[3]); if(a<0 || b<0 || a>W || b>H) return; X.font = (q[1]===1 ? "600 13px " : "500 12px ")+police; const l = X.measureText(q[0]).width/2+6; if(!libre([a-l, b-9, a+l, b+9])) return; X.strokeText(q[0], a, b); X.fillText(q[0], a, b); });
      if(z>.11){ X.font = "500 11px "+police; const rue = (n, P) => { let m = 0, k = 0; for(let i = 2; i<P.length; i += 2){ const l = Math.hypot((P[i]-P[i-2])*CX, P[i+1]-P[i-1])*z, a = sx((P[i]+P[i-2])/2), b = sy((P[i+1]+P[i-1])/2); if(l>m && a>0 && b>0 && a<W && b<H){ m = l; k = i; } } if(!k) return; const l = X.measureText(n).width; if(l>m*1.25) return; const a = sx((P[k]+P[k-2])/2), b = sy((P[k+1]+P[k-1])/2); let an = Math.atan2(-(P[k+1]-P[k-1]), (P[k]-P[k-2])*CX); if(an>Math.PI/2) an -= Math.PI; if(an<-Math.PI/2) an += Math.PI; const w = Math.abs(Math.cos(an))*l/2+8, h = Math.abs(Math.sin(an))*l/2+8; if(!libre([a-w, b-h, a+w, b+h])) return; X.save(); X.translate(a, b); X.rotate(an); X.strokeText(n, 0, 0); X.fillText(n, 0, 0); X.restore(); };
        const deja = new Set(); D.e.forEach(e => { if(!e[4] || deja.has(e[4])) return; const a = sx(D.X[e[0]]), b = sy(D.Y[e[0]]); if(a<-300 || b<-300 || a>W+300 || b>H+300) return; const n = pris.length; rue(D.noms[e[4]-1], points(e)); if(pris.length>n) deja.add(e[4]); }); if(z>.3) vus.forEach(q => q.N.forEach(([n, P]) => { if(!deja.has(n)){ const k = pris.length; rue(n, P); if(pris.length>k) deja.add(n); } })); }
      marques.forEach(m => { const [a, b] = u(m.p); m.el.style.transform = `translate(${sx(a).toFixed(1)}px,${sy(b).toFixed(1)}px)`; });
    }
    function taille(){ const b = hote.getBoundingClientRect(), r = Math.min(2, window.devicePixelRatio||1); if(!b.width || !b.height) return; const neuf = !W; W = b.width; H = b.height; cv.width = Math.round(W*r); cv.height = Math.round(H*r); if((neuf || !main) && cadre) cadrer(cadre); else redessine(); }
    function cadrer(P, doux){
      cadre = P.filter(ok); if(!D || !W || !cadre.length) return; const U = cadre.map(u), a = Math.min(...U.map(p => p[0])), b = Math.max(...U.map(p => p[0])), c = Math.min(...U.map(p => p[1])), d = Math.max(...U.map(p => p[1])), m = Math.min(70, W/5), h = Math.min(70, H/5);
      z = Math.min(.45, (W-2*m-40)/Math.max(1, (b-a)*CX), (H-2*h)/Math.max(1, d-c)); x = (a+b)/2+20/CX/z; y = (c+d)/2+12/z; main = false; hote.querySelector('[data-ct="centre"]').hidden = true; redessine();
    }
    /* marque : { p, html, classe, titre, clic }. Un déplacement glisse de l'ancienne à la nouvelle position. */
    function marque(id, m){
      let e = marques.get(id); if(!m){ if(e){ e.el.remove(); marques.delete(id); redessine(); } return; } if(!ok(m.p)) return marque(id, null);
      if(!e){ e = { el:document.createElement(m.clic ? "button" : "div"), p:m.p }; if(m.clic) e.el.type = "button"; couche.appendChild(e.el); marques.set(id, e); e.el.addEventListener("click", ev => { ev.stopPropagation(); if(e.clic) e.clic(id); }); }
      e.clic = m.clic; const cl = "carte-p "+(m.classe||""); if(e.el.className!==cl) e.el.className = cl; if(e.html!==m.html) e.el.innerHTML = e.html = m.html||""; if(m.titre){ e.el.title = m.titre; e.el.setAttribute("aria-label", m.titre); if(!m.clic) e.el.setAttribute("role", "img"); }
      const loin = metres(e.p, m.p); e.de = { ...e.p }; e.vers = m.p; e.t0 = performance.now(); e.ms = !m.glisse || calme() || loin>3000 || loin<1 ? 0 : m.glisse; if(!e.ms) e.p = m.p; else if(!anime) anime = requestAnimationFrame(avance); redessine();
    }
    function avance(t){ anime = 0; if(mort) return; let reste = false; marques.forEach(e => { if(!e.ms) return; const k = Math.min(1, Math.max(0, (t-e.t0)/e.ms)); e.p = { la:e.de.la+(e.vers.la-e.de.la)*k, lo:e.de.lo+(e.vers.lo-e.de.lo)*k }; if(k<1) reste = true; else e.ms = 0; }); dessine(); if(reste) anime = requestAnimationFrame(avance); }
    const zoom = (f, px, py) => { const a = px==null ? W/2 : px, b = py==null ? H/2 : py, ux = x+(a-W/2)/CX/z, uy = y-(b-H/2)/z; z = Math.max(.006, Math.min(1.6, z*f)); x = ux-(a-W/2)/CX/z; y = uy+(b-H/2)/z; bouge(); };
    // gestes : un doigt fait défiler la page tant que la carte n'est pas en plein écran (touch-action, distrivia-carte.css)
    const D2 = new Map(); let dep = 0; const lieu = e => { const b = cv.getBoundingClientRect(); return [e.clientX-b.left, e.clientY-b.top]; };
    cv.addEventListener("pointerdown", e => { D2.set(e.pointerId, lieu(e)); dep = 0; try{ cv.setPointerCapture(e.pointerId); }catch(x){} });
    cv.addEventListener("pointermove", e => { const a = D2.get(e.pointerId); if(!a) return; const b = lieu(e); if(D2.size===1){ dep += Math.hypot(b[0]-a[0], b[1]-a[1]); if(dep>4){ x -= (b[0]-a[0])/CX/z; y += (b[1]-a[1])/z; bouge(); } } else { dep = 99; const c = [...D2].find(d => d[0]!==e.pointerId)[1], l0 = Math.hypot(a[0]-c[0], a[1]-c[1]), l1 = Math.hypot(b[0]-c[0], b[1]-c[1]); x -= (b[0]-a[0])/2/CX/z; y += (b[1]-a[1])/2/z; if(l0>10) zoom(l1/l0, (b[0]+c[0])/2, (b[1]+c[1])/2); } D2.set(e.pointerId, b); });
    const leve = e => { const a = D2.get(e.pointerId); D2.delete(e.pointerId); if(a && e.type==="pointerup" && dep<=6 && o.clic && D) o.clic(deU(x+(a[0]-W/2)/CX/z, y-(a[1]-H/2)/z)); }; cv.addEventListener("pointerup", leve); cv.addEventListener("pointercancel", leve);
    cv.addEventListener("wheel", e => { if(!hote.classList.contains("plein") && !e.ctrlKey && !o.molette) return; e.preventDefault(); const p = lieu(e); zoom(Math.exp(-e.deltaY*.0015), p[0], p[1]); }, { passive:false });
    cv.addEventListener("dblclick", e => { const p = lieu(e); zoom(1.8, p[0], p[1]); });
    cv.addEventListener("keydown", e => { const k = e.key, d = 60/z; if(k==="+"||k==="=") zoom(1.4); else if(k==="-") zoom(1/1.4); else if(k==="ArrowLeft") x -= d; else if(k==="ArrowRight") x += d; else if(k==="ArrowUp") y += d; else if(k==="ArrowDown") y -= d; else return; e.preventDefault(); bouge(); });
    let place = null; const plein = v => { if(v===hote.classList.contains("plein")) return;
      // sorti de la page le temps du plein écran : un parent animé (transform) le garderait dans son cadre
      if(v){ place = document.createComment("carte"); hote.replaceWith(place); document.body.appendChild(hote); } else if(place){ place.isConnected ? place.replaceWith(hote) : hote.remove(); place = null; } hote.classList.toggle("plein", v); document.documentElement.classList.toggle("carte-pleine", v); libelle(); taille(); };
    hote.addEventListener("click", e => { const b = e.target.closest("[data-ct]"); if(!b) return; const k = b.dataset.ct; if(k==="plus") zoom(1.5); else if(k==="moins") zoom(1/1.5); else if(k==="centre") cadrer(cadre); else plein(!hote.classList.contains("plein")); });
    const echap = e => { if(e.key==="Escape" && hote.classList.contains("plein")){ e.stopPropagation(); plein(false); } }; document.addEventListener("keydown", echap, true);
    const ro = new ResizeObserver(taille); ro.observe(hote); const mo = new MutationObserver(redessine); mo.observe(document.documentElement, { attributes:true, attributeFilter:["data-theme"] });
    charger().then(() => { hote.classList.add("prete"); taille(); if(cadre) cadrer(cadre); else { x = 13000; y = 11500; z = .03; redessine(); } if(o.pret) o.pret(); }).catch(() => { hote.classList.add("absente"); if(o.absente) o.absente(); });
    return { cadrer, marque, trait:L => { traits = L||[]; redessine(); }, centre:() => deU(x, y), suivi:() => !main, plein, taille, textes:t => { Object.assign(T, t); libelle(); }, aller:(p, zz) => { if(D && ok(p)){ [x, y] = u(p); if(zz) z = zz; bouge(); } }, ids:() => [...marques.keys()],
      fin:() => { mort = true; plein(false); ro.disconnect(); mo.disconnect(); document.removeEventListener("keydown", echap, true); cancelAnimationFrame(img); cancelAnimationFrame(anime); } };
  }
  return { charger, creer, trajet, quartier, metres, dedans, ok, sobre, prete:() => !!D };
})();
if(typeof window!=="undefined") window.CARTE = CARTE;
