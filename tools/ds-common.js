/* DISTRIVIA — code commun aux 3 applications (P1) : formats d'affichage et placement des messages.
   Source unique : distrivia-gestion/tools/ds-common.js — injecté par tools/apply_common.py dans chaque index.html.
   Affichage uniquement : ces fonctions ne modifient jamais une valeur stockée (Firebase, sauvegardes, exports CSV).
   Montants : arrondis au franc, milliers séparés par une espace insécable, devise « FCFA » attachée par une
   espace insécable → le montant ne peut pas être coupé en fin de ligne. Le signe négatif est un tiret ASCII.
   Dates : jj/mm/aaaa. Une date « AAAA-MM-JJ » est lue telle quelle (aucun objet Date, donc aucun décalage de fuseau).
   Un horodatage complet (avec heure, Z ou décalage) est converti dans le fuseau de l'entreprise (Africa/Dakar, UTC+0). */
var DS_NBSP = " ", DS_TZ = "Africa/Dakar";
function dsNum(n){ var v = Math.round(+n || 0); if(!isFinite(v)) v = 0; return (v < 0 ? "-" : "") + String(Math.abs(v)).replace(/\B(?=(\d{3})+(?!\d))/g, DS_NBSP); }
function dsMoney(n){ return dsNum(n) + DS_NBSP + "FCFA"; }
function dsParts(d){
  if(d == null || d === "") return null;
  if(d instanceof Date || typeof d === "number"){ var x = new Date(d); if(isNaN(x)) return null; return dsZoned(x); }
  var s = String(d).trim(), m = s.match(/^(\d{4})-(\d{2})-(\d{2})(?:[T ](\d{2}):(\d{2}))?(?::\d{2}(?:\.\d+)?)?(Z|[+-]\d{2}:?\d{2})?$/);
  if(!m) return null;
  if(m[6] && m[4] != null){ var z = new Date(s); return isNaN(z) ? null : dsZoned(z); }   // horodatage absolu → heure de Dakar
  return { y:m[1], m:m[2], d:m[3], H:m[4] || null, M:m[5] || null };                      // date ou heure « murale » : lue telle quelle
}
function dsZoned(x){
  try{ var o = {}; new Intl.DateTimeFormat("en-GB", {timeZone:DS_TZ, year:"numeric", month:"2-digit", day:"2-digit", hour:"2-digit", minute:"2-digit", hourCycle:"h23"}).formatToParts(x).forEach(function(p){ o[p.type] = p.value; });
       return { y:o.year, m:o.month, d:o.day, H:o.hour, M:o.minute }; }
  catch(e){ var i = x.toISOString(); return { y:i.slice(0,4), m:i.slice(5,7), d:i.slice(8,10), H:i.slice(11,13), M:i.slice(14,16) }; }
}
function dsDate(d){ var p = dsParts(d); return p ? p.d + "/" + p.m + "/" + p.y : (d == null ? "" : String(d)); }
function dsDateTime(d){ var p = dsParts(d); if(!p) return d == null ? "" : String(d); return p.d + "/" + p.m + "/" + p.y + (p.H != null ? " à " + p.H + ":" + p.M : ""); }
/* Montant pour carte d'indicateur : chiffres + devise en plus petit (HTML, à insérer tel quel). */
function dsMoneyHTML(n){ return dsNum(n) + '<span class="ds-cur">' + DS_NBSP + 'FCFA</span>'; }
/* Carte d'indicateur commune. o = {label, value (HTML déjà échappé), trend, dir:'up'|'down'|'flat', state:'ok'|'warn'|'bad', airy, go, attrs} */
function dsKpi(o){
  var c = "ds-kpi" + (o.airy ? " ds-kpi--airy" : "") + (o.state ? " is-" + o.state : "");
  return '<div class="' + c + '"' + (o.go ? ' data-go="' + o.go + '" role="button" tabindex="0"' : "") + (o.attrs ? " " + o.attrs : "") + '>'
    + '<div class="ds-kpi-l">' + o.label + '</div><div class="ds-kpi-v">' + o.value + '</div>'
    + (o.trend ? '<div class="ds-kpi-t' + (o.dir ? " " + o.dir : "") + '">' + o.trend + '</div>' : "") + '</div>';
}
/* Ajustement des valeurs KPI : une valeur ne passe jamais à la ligne. Si elle ne tient pas dans sa carte, toutes les
   valeurs de la même rangée sont réduites ensemble (même taille dans la rangée), sans descendre sous 15 px. */
var DS_KPI_V = ".ds-kpi-v,.cards>.card>.v,.stat>.v,.cs-kpi>.v,.rp-kv,.cash-kpis>.ck>.v";
function dsFitKpis(root){
  var all = (root || document).querySelectorAll(DS_KPI_V), groups = new Map();
  for(var i = 0; i < all.length; i++){ var v = all[i], row = v.parentElement && v.parentElement.parentElement; if(!row || !v.offsetParent) continue; if(!groups.has(row)) groups.set(row, []); groups.get(row).push(v); }
  groups.forEach(function(vs){
    vs.forEach(function(v){ v.style.fontSize = ""; });
    var base = parseFloat(getComputedStyle(vs[0]).fontSize) || 24, size = base;
    vs.forEach(function(v){ var box = v.parentElement, cs = getComputedStyle(box), avail = box.clientWidth - parseFloat(cs.paddingLeft) - parseFloat(cs.paddingRight); var need = v.scrollWidth; if(need > avail && avail > 0) size = Math.min(size, Math.max(15, Math.floor(base * avail / need * 10) / 10)); });
    if(size < base) vs.forEach(function(v){ v.style.fontSize = size + "px"; });
  });
}
var dsFitQueued = false;
function dsFitSoon(){ if(dsFitQueued) return; dsFitQueued = true; requestAnimationFrame(function(){ dsFitQueued = false; try{ dsFitKpis(); }catch(e){} }); }
/* Messages de confirmation (toasts) : jamais au-dessus d'un bouton, d'un onglet ou d'une action principale.
   Le message est placé dans la première bande libre (bas de l'écran au-dessus des barres fixes, puis haut sous l'en-tête,
   puis bandes intermédiaires) ; il ne capte aucun clic et se replace au défilement. */
var DS_ACTIONS = 'button,a[href],[role=tab],[role=button],input:not([type=hidden]),select,textarea,.btn,[data-tab],[data-mggo],[onclick]';
function dsRectsHit(r, list){ var n = 0; for(var i = 0; i < list.length; i++){ var b = list[i]; if(r.left < b.right && r.right > b.left && r.top < b.bottom && r.bottom > b.top) n++; } return n; }
function dsVisibleActions(t){
  var out = [], els = document.querySelectorAll(DS_ACTIONS), H = innerHeight, W = innerWidth;
  for(var i = 0; i < els.length; i++){ var e = els[i]; if(e === t || t.contains(e)) continue; var r = e.getBoundingClientRect(); if(r.width < 2 || r.height < 2 || r.bottom < 0 || r.top > H || r.right < 0 || r.left > W) continue;
    var x = Math.min(W - 1, Math.max(0, r.left + r.width / 2)), y = Math.min(H - 1, Math.max(0, r.top + r.height / 2)), top = document.elementFromPoint(x, y);
    if(top && (top === e || e.contains(top) || top.contains(e))) out.push(r); }
  return out;
}
var DS_CHROME = 'header,[role=banner],.topbar,.m-top,.mg-top,.mp-top,nav,[role=navigation],.bottom-nav,.bottomnav,.tabbar';
function dsPlaceToast(t){
  if(!t || t.style.display === "none") return;
  var H = innerHeight, m = 12, safeB = 0, safeT = 0, chrome = [];
  // barres d'en-tête et de navigation (fixes, collantes ou simplement en haut/bas de l'écran) : jamais recouvertes
  var bars = new Set(document.querySelectorAll(DS_CHROME));
  document.querySelectorAll("body *").forEach(function(e){ if(e === t || bars.has(e)) return; var p = getComputedStyle(e).position; if(p === "fixed" || p === "sticky") bars.add(e); });
  bars.forEach(function(e){ if(e === t || t.contains(e)) return; var cs = getComputedStyle(e); if(cs.display === "none" || cs.visibility === "hidden") return;
    var r = e.getBoundingClientRect(); if(r.height < 8 || r.width < 40 || r.bottom <= 0 || r.top >= H || r.height > H * .4) return;
    chrome.push(r);
    if(r.bottom >= H - 2) safeB = Math.max(safeB, H - r.top); else if(r.top <= 2) safeT = Math.max(safeT, r.bottom); });
  t.style.top = "auto"; t.style.bottom = (safeB + m) + "px";
  var h = t.offsetHeight, acts = dsVisibleActions(t).concat(chrome), r0 = t.getBoundingClientRect();
  var cand = [H - safeB - m - h, safeT + m], step = Math.max(24, Math.round(h / 2));
  for(var y = H - safeB - m - h - step; y > safeT + m; y -= step) cand.push(y);
  var best = cand[0], bestHit = Infinity;
  for(var i = 0; i < cand.length; i++){ var y0 = cand[i], r = {left:r0.left, right:r0.right, top:y0, bottom:y0 + h}; var hit = dsRectsHit(r, acts); if(hit < bestHit){ bestHit = hit; best = y0; } if(hit === 0) break; }
  t.style.bottom = "auto"; t.style.top = Math.round(best) + "px"; t.dataset.dsHits = String(bestHit);
}
function dsToastShown(t){ try{ dsPlaceToast(t); }catch(e){} }
(function(){
  var start = function(){
    try{ new MutationObserver(dsFitSoon).observe(document.body, {childList:true, subtree:true}); }catch(e){}
    addEventListener("resize", dsFitSoon); dsFitSoon();
    var q = false, re = function(){ var t = document.getElementById("toast"); if(q || !t || t.style.display === "none") return; q = true; requestAnimationFrame(function(){ q = false; dsToastShown(t); }); };
    addEventListener("scroll", re, {passive:true, capture:true}); addEventListener("resize", re);
  };
  if(document.readyState === "loading") document.addEventListener("DOMContentLoaded", start); else start();
})();
