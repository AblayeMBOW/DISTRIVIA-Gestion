// Jeu d'essai : ventes fictives réalistes : 6 commandes sur 7 livrées et soldées, historique de livraison, mouvements de stock.
"use strict";
let seed=7; const r=()=>(seed=(seed*1103515245+12345)%2147483648)/2147483648, ri=(a,b)=>a+Math.floor(r()*(b-a+1));
module.exports=(nO, nCli=400, nProd=250)=>{ seed=7; let id=1; const S={version:20,seq:1,orderSeq:1,settings:{warehouses:[{id:"principal",name:"Entrepôt principal"}]},users:[],logs:[],orders:[],clients:[],products:[],suppliers:[],purchases:[],expenses:[],quotes:[],campaigns:[],employees:[],announcements:[],promos:[],cashMoves:[],cashSessions:[],stockMoves:[]};
 const uid=()=>"u"+Array.from({length:18},()=>ri(0,9)).join("");
 for(let i=0;i<nProd;i++) S.products.push({id:id++,name:"Produit d'essai "+i,family:"Emballage alimentaire",price:ri(5,400)*100,cost:ri(3,250)*100,stock:ri(0,900),alert:20,unit:"Paquet",description:"x".repeat(180),img:i<60?"data:image/jpeg;base64,"+"A".repeat(24000):null});
 for(let i=0;i<nCli;i++) S.clients.push({id:id++,uid:uid(),name:"Client fictif "+i,matricule:"CLI-"+i,phone:"+221 77 000 00 00",email:"c"+i+"@exemple.sn",zone:"Dakar",type:"Restaurant",tier:"detail",remise:0,points:0,customPrices:{}});
 const t0=Date.UTC(2026,0,1), jours=365;
 for(let i=0;i<nO;i++){ const d=new Date(t0+i/nO*jours*864e5), day=d.toISOString().slice(0,10), ts=d.toISOString().slice(0,16).replace("T"," "), num="CMD-"+String(i+1).padStart(4,"0"), oid=id++;
  const lines=Array.from({length:ri(2,6)},()=>{const p=S.products[ri(0,nProd-1)]; return {productId:p.id,qty:ri(1,40),price:p.price,cost:p.cost,packId:null,packQty:1};});
  const tot=lines.reduce((a,l)=>a+l.qty*l.price,0), ouvert=i>nO-Math.min(300,nO*0.1);
  S.orders.push({id:oid,uid:uid(),num,clientId:S.clients[ri(0,nCli-1)].id,date:day,createdTs:ts,createdBy:"Vendeur",lines,status:ouvert?"pending":"paid",delivered:!ouvert,deliveredDate:ouvert?null:day,payMode:"credit",dueDate:day,deliveryMode:"Livraison",tvaApplicable:true,trackToken:"t".repeat(24),blNum:"BL-"+i,
   payments:ouvert?[]:[{id:id++,date:day,ts,amount:tot,method:"Wave",by:"Caissier",ref:""}],returns:[],dlv:{planned:day,history:ouvert?[]:["preparee","expediee","livree"].map(state=>({state,ts,by:"Livreur"}))},shipments:ouvert?[]:[{id:id++,date:day,ts,by:"Livreur",lines:lines.map(l=>({productId:l.productId,qty:l.qty})),proof:{name:"Réceptionnaire",sig:true}}]});
  if(!ouvert) lines.forEach(l=>S.stockMoves.push({id:id++,date:day,ts,productId:l.productId,qty:-l.qty,type:"vente",ref:num,note:"",wh:"principal",by:"Livreur"}));
  if(i%6===0) S.expenses.push({id:id++,date:day,ts,amount:ri(1,90)*1000,label:"Carburant",category:"Transport",method:"Espèces",by:"Caissier"});
 }
 S.seq=id; S.orderSeq=nO+1; return S; };
