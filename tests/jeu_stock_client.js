/* Jeu de démonstration inventé : un restaurant, 5 mois de livraisons, quelques comptages, deux paniers. */
function jeuStock(cle, opt){
 opt=opt||{}; const N=Date.now(), J=864e5, D=n=>new Date(N-n*J).toISOString().slice(0,10), I=n=>new Date(N-n*J).toISOString();
 const P=[
  { id:2,name:"Gobelet carton 25 cl",family:"Restauration & take-away",price:35,unit:"pièce",packs:[{id:"",name:"pièce",size:1,price:35},{id:"c",name:"carton",size:1000,price:32000}],tiers:[{u:"c",min:5,price:30500}],defPack:"c",stock:84,stockU:84000 },
  { id:4,name:"Boîte kraft 1000 ml",family:"Restauration & take-away",price:95,unit:"pièce",packs:[{id:"",name:"pièce",size:1,price:95},{id:"p",name:"paquet",size:50,price:4500},{id:"c",name:"carton",size:300,price:25500}],tiers:[],defPack:"c",stock:61,stockU:18300 },
  { id:6,name:"Sac papier brun",family:"Emballages",price:12500,unit:"paquet de 250",stock:140 },
  { id:8,name:"Serviettes blanches",family:"Hygiène",price:750,unit:"paquet",stock:900 },
  { id:10,name:"Savon liquide mains 5 L",family:"Hygiène",price:6500,unit:"bidon",stock:45 },
  { id:12,name:"Gants nitrile",family:"Médical",price:4200,unit:"boîte",stock:3 },
  { id:14,name:"Essuie-mains rouleau",family:"Hygiène",price:3100,unit:"rouleau",stock:220 },
  { id:16,name:"Couverts bois (lot de 100)",family:"Écologique",price:5400,unit:"lot",stock:75 },
  { id:18,name:"Papier A4",family:"Bureau",price:3500,unit:"rame",stock:400 } ].map(p=>Object.assign({ img:null,promoPct:null,promoPrice:null },p));
 const L=(id,q,pk,px)=>{ const p=P.find(x=>x.id===id), k=p.packs&&p.packs.find(x=>x.id===pk); return k?{ name:p.name+" ("+k.name+")",qty:q,price:px||k.price,pid:id,packId:pk,...(pk===p.defPack?{productId:id}:{}) }:{ name:p.name,qty:q,price:px||p.price,productId:id }; };
 let n=101; const O=(d,lines,x)=>{ const tot=lines.reduce((a,l)=>a+l.qty*l.price,0); return Object.assign({ num:"CMD-0"+(n++),webRef:"",channel:"staff",date:D(d),stage:"paid",deliveryNote:"",deliveredDate:D(d-2),blNum:"",invoiceNum:"",deliveryMode:"delivery",total:tot,paid:tot,due:0,payMode:"comptant",dueDate:null,owed:0,lines,state:"livree",planned:"",track:[],left:[],ships:[{ date:D(d-2),at:I(d-2).slice(0,16).replace("T"," "),lines:lines.map(l=>({ name:l.name,qty:l.qty })) }] },x||{}); };
 const open=(d,lines,plan)=>O(d,lines,{ stage:"shipping",state:"expediee",planned:D(-plan),deliveredDate:"",ships:[],paid:0,due:lines.reduce((a,l)=>a+l.qty*l.price,0),owed:0 });
 const orders=[
  O(122,[L(2,3,"c"),L(4,5,"c"),L(6,4),L(8,60)]), O(92,[L(2,4,"c"),L(4,5,"c"),L(6,4),L(8,60),L(10,4),L(14,24)]),
  O(61,[L(2,3,"c"),L(4,6,"c"),L(6,5),L(8,70),L(12,6),L(16,10)]), O(33,[L(2,4,"c"),L(4,5,"c"),L(6,4),L(8,60),L(10,4),L(14,24),L(16,10,null,5800)]),
  O(12,[L(2,2,"c"),L(8,40),L(12,4),L(18,6)]), open(1,[L(6,5)],3) ].reverse();
 const e=(k,t,q,d)=>({ id:"d"+k+t+d,k:"p"+k,t,q,at:N-d*J }), stock={ v:1,
  ev:opt.vierge?[]:[ e(2,"n",1200,31.2),e(2,"n",1000,10.2),e(2,"n",1850,4.2), e(4,"n",200,31.2),e(4,"n",1010,18.2),e(4,"n",350,4.2), e(8,"n",12,31.2),e(8,"n",14,10.2),e(8,"n",30,4.2), e(12,"n",1,10.2),e(12,"n",3.5,4.2), e(6,"n",1,2.1) ],
  it:{}, set:{ h:30,at:1 },
  bk:opt.vierge?{}:{ b1:{ n:"Base du mois",l:[{ id:2,n:P[0].name,p:"c",q:3,pu:31000 },{ id:4,n:P[1].name,p:"c",q:5,pu:25500 },{ id:8,n:P[3].name,q:60,pu:750 }],freq:"m",start:D(-0),max:0,prix:true,done:0,at:2 }, b2:{ n:"Ménage",l:[{ id:10,n:P[4].name,q:4,pu:6500 },{ id:14,n:P[6].name,q:24,pu:3100 }],freq:"2",start:D(-8),max:110000,prix:true,done:0,at:2 } } };
 const fs={ portal_public:{ catalog:{ products:P, company:{ name:"DISTRIVIA",tagline:"DISTRIBUTION GROUP" }, tiers:[] } },
  portal_clientdata:{ [cle]:{ ownerEmail:"fanta@test.sn",client:{ name:"Chez Fanta",matricule:"CLI-0001",type:"",phone:"+221 770000000",zone:"Point E" },company:{},invoices:[],orders,pricing:null,account:{ encours:62500,avoir:0,creditLimit:0 } } },
  portal_clients:{ demofanta:{ uid:"demofanta",name:"Chez Fanta",email:"fanta@test.sn",phone:"+221770000000",kind:"client",created:I(130),stock,notifRead:[],addresses:[{ id:"a",label:"Restaurant",zone:"Point E",details:"rue de Fatick",phone:"+221770000000" }] } } };
 return { "__fakefs__":JSON.stringify(fs), "__fakeauth__":JSON.stringify({ "fanta@test.sn":{ uid:"demofanta",pass:"secret12",verified:true,name:"Chez Fanta" } }) };
}
