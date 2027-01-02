/* DISTRIVIA — commandes groupées de quartier (02/01/2027). Copie identique dans Gestion et le Portail : mêmes paliers, mêmes prix.
   Règle R = { pal:[{ m:montant du groupe au prix catalogue, r:remise en % }], min:participants }. Un palier compte quand les DEUX conditions sont remplies.
   La remise de groupe part du prix catalogue et ne se cumule avec rien : chaque client garde le prix le plus bas entre le sien et celui du groupe. */
var GROUPES=(function(){
  "use strict";
  var n0=function(v){ return +v||0; };
  var paliers=function(R){ return ((R&&R.pal)||[]).filter(function(p){ return n0(p.m)>0&&n0(p.r)>0; }).slice().sort(function(a,b){ return a.m-b.m; }); };
  var atteint=function(R,total){ var x=null; paliers(R).forEach(function(p){ if(n0(total)>=n0(p.m)) x=p; }); return x; };
  return {
    CODE:/^[A-HJ-NP-Z2-9]{8}$/, paliers:paliers,
    /* remise obtenue, en % : 0 tant qu'il manque un palier ou un participant */
    remise:function(R,total,n){ var p=atteint(R,total); return p&&n>=Math.max(1,n0(R.min)) ? n0(p.r) : 0; },
    montant:atteint,
    suivant:function(R,total){ return paliers(R).filter(function(p){ return n0(total)<n0(p.m); })[0]||null; },
    prix:function(liste,r){ return Math.round(n0(liste)*(1-n0(r)/100)); },
    somme:function(m){ return Object.keys(m||{}).reduce(function(a,k){ return a+n0(m[k]&&m[k].v); },0); }
  };
})();
if(typeof window!=="undefined") window.GROUPES=GROUPES;
