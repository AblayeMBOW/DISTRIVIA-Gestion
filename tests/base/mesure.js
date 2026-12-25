// Ce qu'un appareil lit et enregistre avec N commandes fictives : node --max-old-space-size=6000 tests/base/mesure.js 10000
const fs=require("fs"), gen=require("./jeu.js"); const db=new Map(); let R=0,W=0,oct=0;
const ref=p=>({path:p,id:p.split("/").pop(),get:async()=>{R++;const d=db.get(p); if(d) oct+=JSON.stringify(d).length; return {exists:!!d,data:()=>d};}});
const col=n=>({doc:i=>ref(n+"/"+i),get:async()=>{const docs=[...db].filter(([k])=>k.startsWith(n+"/")).map(([k,d])=>{R++;oct+=d.items?d.items.length:0;return {id:k.split("/").pop(),data:()=>d};});return{docs};}});
const F={collection:col,runTransaction:async fn=>{const w=[];const t={get:r=>r.get(),set:(r,d)=>w.push([r.path,d]),delete:r=>w.push([r.path,null])};const o=await fn(t);w.forEach(([p,d])=>{W++;d?db.set(p,d):db.delete(p);});return o;}};
global.firebase={firestore:()=>F}; global.window={}; global.colPath=n=>n; global.ACH={garde:()=>[]};
const src=(h=>{const a=h.indexOf("var DistriviaMerge = (function"),b=h.indexOf("/* Branchement : en mode Firebase");return h.slice(a,b);})(fs.readFileSync(__dirname+"/../../index.html","utf8")); const V=new Function("firebase","window","colPath","ACH",src+";return StoreV2;")(firebase,window,colPath,ACH);
(async()=>{ const n=+process.argv[2]; const S=gen(n), blob=JSON.stringify(S); const ops=S.orders.length+S.stockMoves.length+S.expenses.length+S.orders.reduce((a,o)=>a+o.payments.length,0);
 await V.commit(blob,{blob:null,rev:0},null,true); const meta=db.get("erp/meta");
 const blocs=Object.keys(meta.shards).length; let gros=0; db.forEach((d,k)=>{if(d.items&&d.items.length>gros)gros=d.items.length;});
 R=0;oct=0;let t=Date.now();const f=await V.getFull();const ouv=Date.now()-t,r1=R,o1=oct;
 const S2=JSON.parse(f.blob); S2.orders[S2.orders.length-1].note="x"; t=Date.now(); W=0; const snap=JSON.stringify(S2); await V.commit(snap,f,null,false); const sv=Date.now()-t;
 console.log(JSON.stringify({commandes:n,operations:ops,Mo:+(blob.length/1048576).toFixed(1),blocs,plusGrosBlocKo:Math.round(gros/1024),enTeteKo:Math.round(JSON.stringify(db.get("erp/meta")).length/1024),lecturesOuverture:r1,ouvertureMs:ouv,enregistrerMs:sv,ecritures:W}));
})();
