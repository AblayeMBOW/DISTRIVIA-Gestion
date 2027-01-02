"""Chantier 17 — prévoir les achats : ventes par jour, stock libre, achats en route, délais, fêtes, arrêt des usines chinoises,
date limite et quantité ; historique mince signalé, estimations, réglages, préparation d'un achat, droits, téléphone.
DISTRIVIA_SHOTS=dossier pour les captures."""
import asyncio, sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from harness import *
SHOTS = os.environ.get("DISTRIVIA_SHOTS"); R = []
def chk(n, ok, d=""): R.append((n, bool(ok))); print("OK  " if ok else "FAIL", n, ("" if ok else str(d)[:900]), flush=True)
def nb(t): return re.sub(r"[\s\u00a0\u202f]", "", t)

# outils posés dans la page : un état neuf par essai, l'état d'origine est toujours remis
OUTILS = r"""()=>{
  const J=n=>{ const d=new Date(today()+'T00:00:00Z'); d.setUTCDate(d.getUTCDate()+n); return d.toISOString().slice(0,10); }; window.__J=J;
  window.__essai=(fn)=>{ const garde=JSON.stringify(S); try{ S.orders=[]; S.purchases=[]; S.products=[]; S.stockMoves=[]; S.suppliers=[{id:1,name:'F1',zone:'Turquie',delay:30}]; S.settings.prev={}; 
      const o={ J, prod:(x)=>{ const p=Object.assign({id:nid(),name:'P',family:'Sacs',price:100,cost:50,stock:0,alert:0,unit:'pièce'},x); S.products.push(p); return p; },
        vente:(p,j,q,x)=>{ const l={productId:p.id,qty:q,price:100}; const c=Object.assign({id:nid(),num:'C',date:J(j),clientId:1+(-j%5),lines:[l],status:'pending',delivered:true,payments:[]},x||{}); S.orders.push(c); return c; },
        entree:(p,j,q)=>S.stockMoves.push({id:nid(),date:J(j),ts:J(j)+' 08:00',productId:p.id,qty:q,type:'achat',wh:'principal'}),
        ana:p=>{ const r=PREV.analyser(p,PREV.contexte()); return r; } };
      return fn(o); } finally { S=JSON.parse(garde); } }; }"""

SEED = r"""async()=>{
  const J=__J; S.settings.tvaEnabled=true; S.settings.tvaRate=18; let id=0;
  const P=(name,family,stock,cost,price,x)=>{ const p=Object.assign({id:nid(),name,family,price,cost,stock:0,alert:1,unit:'carton'},x||{}); S.products.push(p); if(stock) stockMove(p,stock,'creation','','init'); return p; };
  const a=P('Gobelets 25 cl','Boissons',200,1000,1800), b=P('Boîtes kraft','Restauration',260,1500,2600), c=P('Serviettes blanches','Restauration',90000,4,8,{unit:'pièce',packs:[{id:'k1',name:'carton de 1000',size:1000,price:7800}],defPack:'k1'}), d=P('Sacs papier','Sacs',60,900,1500), e=P('Pailles bambou','Boissons',12,700,1300), f=P('Film alimentaire','Restauration',5,1200,2100,{alert:10});
  const s1={id:nid(),name:'Shenzhen Pack',zone:'Chine',contact:'',cat:'Emballages',delay:45,terms:''}, s2={id:nid(),name:'Dakar Papier',zone:'Local Sénégal',contact:'',cat:'',delay:5,terms:''}; S.suppliers.push(s1,s2);
  const A=(s,j,L)=>S.purchases.push({id:nid(),num:'ACH-'+String(S.poSeq++).padStart(4,'0'),supplierId:s.id,amount:L.reduce((t,l)=>t+l.qty*l.cost,0),status:'Reçu',stockApplied:true,received:true,receivedAt:J(j+s.delay),date:J(j),lines:L,fees:[]});
  A(s1,-160,[{productId:a.id,qty:500,cost:950},{productId:b.id,qty:300,cost:1450}]); A(s2,-60,[{productId:d.id,qty:200,cost:880}]); A(s1,-140,[{productId:c.id,qty:100000,cost:3.8,pack:{id:'k1',name:'carton de 1000',size:1000}}]);
  const cl=[1,2,3,4,5].map(i=>{ const c={id:nid(),matricule:nextMatricule(),name:['Restaurant Teranga','Hôtel Almadies','Traiteur Fann','Boutique Keur Massar','Café Plateau'][i-1],dial:'',local:'',customPrices:{},created:J(-200)}; S.clients.push(c); return c.id; });
  const V=(j,i,L)=>S.orders.push({id:nid(),num:'CMD-'+String(S.orderSeq++).padStart(4,'0'),date:J(-j),clientId:cl[i%5],lines:L.map(([p,q])=>({productId:p.id,qty:q,price:p.price})),status:'pending',delivered:true,deliveredDate:J(-j),payments:[]});
  for(let j=88;j>=1;j-=2){ V(j,j/2,[[a,8],[b,6]]); if(j%4===0) V(j,j/4,[[c,4000]]); if(j%6===0) V(j,j/6,[[d,12]]); }
  S.stockMoves.forEach(m=>{ m.date=J(-170); });
  await save(); render(); return {a:a.id,b:b.id,c:c.id,d:d.id,e:e.id,f:f.id,s1:s1.id,s2:s2.id}; }"""

async def main():
    serve(); log = Log()
    async with async_playwright() as pw:
        br, ctx = await new_ctx(pw); g = await ctx.new_page(); log.attach(g, "gestion"); E = g.evaluate
        g.on("dialog", lambda d: asyncio.create_task(d.accept()))
        await g.goto(url("gestion")); await owner_login(g)
        async def compte(p):
            if await p.locator("#su-name").count():
                await p.fill("#su-name","Ablaye"); await p.fill("#su-login","ablaye"); await p.fill("#su-pass","test1234"); await p.fill("#su-pass2","test1234"); await p.click("#su-go"); await p.wait_for_timeout(1500)
        await compte(g)
        await E("()=>{ tab='users'; render(); }"); await g.wait_for_timeout(300)
        await g.fill("#u-name","Magasinier"); await g.fill("#u-login","magasin"); await g.fill("#u-pass","magasin2026x"); await g.check("#perm-stock_receive"); await g.click("#u-save"); await g.wait_for_timeout(1300)
        await E(OUTILS); w = lambda ms=700: g.wait_for_timeout(ms); txt = lambda s="#root": g.inner_text(s)
        async def shot(n, p=None):
            if SHOTS: await (p or g).wait_for_timeout(1900); await (p or g).screenshot(path=os.path.join(SHOTS, n + ".png"), full_page=True)

        # ----- date et quantité : valeurs calculées à la main -----
        r = await E("""()=>__essai(o=>{ const out={}; for(const st of [200,600]){ S.orders=[]; S.products=[]; const p=o.prod({stock:st}); for(let j=-89;j<=0;j++) o.vente(p,j,10); const r=o.ana(p); out[st]=[r.rate,r.reco.j,r.reco.A,r.reco.q,r.rupture,r.trou&&r.trou.jours,r.sur]; } return out; })""")
        chk("10 par jour, délai 30 j, stock 200 : commander aujourd'hui 530, 10 jours sans stock annoncés", r["200"] == [10, 0, 30, 530, 20, 10, "solide"], r)
        chk("Stock 600 : dernier jour utile dans 24 jours, 460 à commander", r["600"][:5] == [10, 24, 54, 460, 60] and not r["600"][5], r)
        r = await E("""()=>__essai(o=>{ const p=o.prod({stock:600}); for(let j=-89;j<=0;j++) o.vente(p,j,10); const a=o.ana(p); o.vente(p,0,0); S.orders.push({id:nid(),num:'X',date:o.J(0),clientId:1,lines:[],status:'pending',payments:[]});
            S.purchases.push({id:nid(),num:'A1',supplierId:1,status:'Reçu en partie',date:o.J(-5),eta:o.J(20),amount:0,lines:[{k:'1',productId:p.id,qty:300,cost:50}],fees:[],receipts:[{id:'r',date:o.J(-1),ts:'x',lines:[{k:'1',productId:p.id,qty:200}]}]}); const b=o.ana(p); S.purchases[0].eta=o.J(-3); const c=o.ana(p); return [a.reco.j,b.reco.j,b.route[0].q,c.route[0].retard,c.reco.j]; })""")
        chk("Achat reçu en partie : seul le reste (100) compte, 10 jours de répit ; en retard : compté mais signalé", r == [24, 34, 100, True, 34], r)

        # ----- règle vérifiée au hasard, par une simulation écrite à part -----
        r = await E(r"""()=>__essai(o=>{ let g=11, ko=[], n=0; const h=m=>{ g=(g*16807)%2147483647; return g%m; };
          for(let t=0;t<150;t++){ S.orders=[]; S.products=[]; S.purchases=[]; const zone=h(2)?'Chine':'Turquie'; S.suppliers=[{id:1,name:'F',zone,delay:1+h(90)}];
            S.settings.prev={secu:h(20),couv:7+h(80),fetes:{tabaski:{h:{'*':h(200)}},korite:{h:{Sacs:-h(60)}},ramadan:{h:{'*':-h(50)}},magal:{h:{'*':h(150)}},fin:{h:{'*':h(90)}}},prod:{}};
            const s=[1,1,12,50][h(4)], p=o.prod({stock:h(4000),alert:h(2)*h(300),packs:s>1?[{id:'k',name:'c',size:s}]:[],defPack:s>1?'k':undefined}); S.settings.prev.prod[p.id]={n:30*(1+h(40)),u:'pièce'};
            if(h(2)) S.purchases.push({id:5,num:'A',supplierId:1,status:'Commandé',date:o.J(0),eta:o.J(1+h(150)),amount:0,lines:[{k:'1',productId:p.id,qty:1+h(2000),cost:1}],fees:[]});
            const X=PREV.contexte(), R=X.R, a=PREV.analyser(p,X), c=a.reco; if(!c) continue; n++;
            const dem=i=>a.rate*(1+PREV.effet(X.E,X.T+i,'Sacs')), mini=i=>{ let z=0; for(let k=1;k<=R.secu;k++) z+=dem(i+k); return Math.max(p.alert,z); }, arr=i=>(a.route[0]&&a.route[0].i===i?a.route[0].q:0);
            const jeu=q=>{ let u=p.stock, pire=1e9; for(let i=1;i<=c.A+R.couv;i++){ u+=arr(i)+(i===c.A?q:0); u=i<c.A?Math.max(0,u-dem(i)):u-dem(i); if(i>=c.A) pire=Math.min(pire,u-mini(i)); } return pire; };
            if(jeu(c.q)<-1e-6) ko.push(['trop peu',t,jeu(c.q)]); if(c.q>s && jeu(c.q-s)>=0) ko.push(['trop',t,c.q,s]); if(c.q%s) ko.push(['format',t]);
            // un jour de plus et la livraison arriverait après le premier jour sous la marge
            const liv=j=>j+a.dl.j+PREV.arret(a.s,X.T+j,a.dl.j,R); if(liv(c.j)!==c.A) ko.push(['arrivée',t,liv(c.j),c.A]);
            let u=p.stock, J=-1; for(let i=1;i<=500&&J<0;i++){ u=Math.max(0,u+arr(i)-dem(i)); if(i>=Math.max(1,liv(0))&&u<mini(i)) J=i; } if(c.j>0 && !(c.A<=J && Array.from({length:J-c.j},(_,k)=>c.j+1+k).every(j=>liv(j)>J))) ko.push(['date',t,c.j,c.A,J]); }
          return {n,ko:ko.slice(0,4)}; })""")
        chk("150 cas au hasard (fêtes, formats, achats en route, usines arrêtées) : assez, jamais un format de trop, date la plus tardive possible", r["n"] > 90 and not r["ko"], r)

        # ----- ventes par jour -----
        r = await E("""()=>__essai(o=>{ const out={}, p=o.prod({stock:0}); o.entree(p,-89,300); for(let j=-89;j<-59;j++) o.vente(p,j,10); S.stockMoves.push({id:nid(),date:o.J(-60),ts:'',productId:p.id,qty:-300,type:'vente'}); p.stock=0; let r=o.ana(p); out.rupture=[r.rate,r.vides];
            S.orders.forEach((c,i)=>{ if(i===0) c.status='cancelled'; }); r=o.ana(p); out.annule=r.q; S.orders[1].returns=[{id:1,lines:[{i:0,productId:p.id,qty:4}],amount:0}]; out.ret=netLines(S.orders[1])[0].qty;
            S.settings.prev={depuis:o.J(-10)}; r=o.ana(p); out.depuis=[r.rate,r.sur]; return out; })""")
        chk("59 jours sans stock écartés : 10 par jour, pas 3,3", abs(r["rupture"][0] - 10) < .4 and r["rupture"][1] in (59, 60), r)
        chk("Commande annulée non comptée ; date de départ : les essais d'avant ne comptent plus", r["annule"] == 290 and r["depuis"] == [0, "rien"], r)
        r = await E("""()=>__essai(o=>{ const p=o.prod({stock:900}), out={}; o.entree(p,-2,900); o.vente(p,-1,100); let r=o.ana(p); out.une=[Math.round(r.rate*100)/100,r.sur]; S.settings.prev={prod:{[p.id]:{n:300,u:'pièce',le:today()}}}; r=o.ana(p); out.melange=[Math.round(r.rate*1000)/1000,r.sur]; S.orders=[]; r=o.ana(p); out.seule=[r.rate,r.sur];
            for(let j=-89;j<=0;j++) o.vente(p,j,20); S.stockMoves[0].date=o.J(-89); r=o.ana(p); out.apres=[Math.round(r.rate*10)/10,r.sur]; return out; })""")
        chk("Une seule grosse vente : jamais 100 par jour, « peu de ventes »", r["une"] == [7.14, "mince"], r)
        chk("Estimation 300 par mois : seule, puis mêlée aux ventes, puis presque effacée par 90 jours de ventes", r["seule"] == [10, "estime"] and r["melange"] == [round((300+100)/44, 3), "estime"] and r["apres"] == [17.5, "solide"], r)
        r = await E("""()=>__essai(o=>{ const p=o.prod({unit:'carton'}); stockMove(p,100,'creation','','init'); S.stockMoves[0].date=o.J(-59); for(let j=-59;j<=0;j++) o.vente(p,j,2); S.settings.prev={prod:{}}; const a=o.ana(p).rate; const id=splitUnit(p.id,{name:'carton de 50',size:50,unit:'pièce',price:3,title:'P2'}), np=S.products.find(x=>x.id===id); const b=o.ana(np); return [a,b.rate,np.stock,b.libre]; })""")
        chk("Produit passé du carton à la pièce : ses ventes suivent (2 cartons = 100 pièces par jour)", abs(r[0]-2) < .1 and abs(r[1]-r[0]*50) < 1e-6 and r[2] == 5000, r)
        r = await E("""()=>__essai(o=>{ const p=o.prod({stock:100}); S.orders.push({id:nid(),num:'R',date:o.J(-1),clientId:1,lines:[{productId:p.id,qty:130,price:1}],status:'pending',payments:[]}); for(let j=-59;j<-1;j++) o.vente(p,j,2); const r=o.ana(p); return [r.libre,r.reco.j,r.reco.q>=30+45*2,r.rupture]; })""")
        chk("Commandes prises au-delà du stock : le manque est ajouté à l'achat, à commander aujourd'hui", r[0] == -30 and r[1] == 0 and r[2] and r[3] == 0, r)

        # ----- fêtes -----
        r = await E("""()=>{ const R=PREV.reglages(), d=(id,y)=>PREV.evenements({...R,fetes:{},perso:[]},PREV.jour(y+'-01-01'),PREV.jour(y+'-12-31')).filter(e=>e.id===id&&e.date.startsWith(y)).map(e=>e.date); return { t26:d('tabaski','2026'), t27:d('tabaski','2027'), m27:d('magal','2027'), g27:d('gamou','2027'), k27:d('korite','2027'), r30:d('ramadan','2030'), loin:d('tabaski','2035').length }; }""")
        chk("Dates : Tabaski le 28 mai 2026 (annoncée au Sénégal), le 17 mai 2027 ; Magal le 23 juillet 2027 ; deux Ramadans en 2030 ; rien ne s'arrête après le tableau", r == {"t26": ["2026-05-28"], "t27": ["2027-05-17"], "m27": ["2027-07-23"], "g27": ["2027-08-15"], "k27": ["2027-03-10"], "r30": ["2030-01-06", "2030-12-27"], "loin": 1}, r)
        r = await E("""()=>__essai(o=>{ const p=o.prod({stock:100}), q=o.prod({stock:100,family:'Autre'}); for(let j=-59;j<=0;j++){ o.vente(p,j,10); o.vente(q,j,10); } S.settings.prev={perso:[{id:'t1',nom:'Fête test',date:o.J(50),annuel:false,avant:9,h:{Sacs:100}}]}; const a=o.ana(p).reco, b=o.ana(q).reco; S.settings.prev.perso[0].h={}; const c=o.ana(p).reco; return [a.q,b.q,c.q,a.fete,a.fetes.map(e=>e.nom),b.fetes.length]; })""")
        chk("Fête à +100 % sur 10 jours, une seule famille : 100 de plus, et c'est dit ; sans hausse indiquée, rien n'est ajouté", r == [630, 530, 530, 100, ["Fête test"], 0], r)
        r = await E("""()=>__essai(o=>{ const p=o.prod({stock:5000}); S.settings.prev={perso:[{id:'t1',nom:'F',date:o.J(-20),annuel:true,avant:9,h:{'*':100}}]}; for(let j=-85;j<=0;j++) o.vente(p,j,j>=-29&&j<=-20?20:10); const X=PREV.contexte(), e=X.E.filter(x=>x.id==='t1').pop(); const m=PREV.mesurer(e,X); return [PREV.analyser(p,X).rate, m&&m.pct, m&&m.fam]; })""")
        chk("Une fête passée ne gonfle pas le rythme normal ; sa hausse réelle est mesurée (+100 %)", abs(r[0]-10) < 1e-6 and r[1] == 100, r)
        r = await E("""()=>{ const R=PREV.reglages(), j=PREV.jour, s={zone:'Chine'}; return [PREV.arret(s,j('2027-01-20'),40,R), PREV.arret(s,j('2027-02-10'),40,R), PREV.arret(s,j('2027-03-01'),40,R), PREV.arret({zone:'Turquie'},j('2027-01-20'),40,R), PREV.arret(s,j('2026-12-01'),40,R)]; }""")
        chk("Nouvel An chinois (6 février 2027) : arrêt compté seulement pour la Chine et si la fabrication tombe dessus", r == [26, 12, 0, 0, 0], r)

        # ----- écran -----
        await E("()=>{ ACHV.etat.sec='prevoir'; tab='suppliers'; render(); }"); await w(300); t = await txt("#ach-zone"); chk("Base vide : l'écran s'ouvre sans erreur", "À commander" in t and "Aucune vente enregistrée" in t, t[:600])
        I = await E(SEED); await w(500); t = await txt("#prv-zone"); await shot("a-commander")
        # selon la date du jour (usines chinoises arrêtées autour du Nouvel An), un produit passe de « Dans les 30 jours » à « Plus tard » : il doit être dans l'une des listes
        lus = []
        for v in ("now", "mois", "tard"): await g.click(f"[data-prv='vue:{v}']"); await w(250); lus.append(await txt("#prv-zone"))
        await E("()=>{ PREVV.etat.vue=''; render(); }"); await w(250)
        chk("Par fournisseur, avec date et quantité", "Shenzhen Pack" in t and "Commander" in t and "Voir le calcul" in t and any("Gobelets 25 cl" in x and "Shenzhen Pack" in x for x in lus), t[:1500])
        chk("Tabaski et les autres fêtes : sans hausse, dit « non comptée »", "Tabaski" in t and "Grand Magal de Touba" in t and "Hausse non indiquée : non comptée" in t)
        chk("Fête : dernière date pour commander chez chaque fournisseur", "Commander avant le" in await txt(".prv-f"))
        await g.click(".prv-fc:has-text('Tabaski') [data-prv]"); await w(200); await g.fill("#pf-h", "60"); await shot("fete"); await g.click("[data-prv='fok']"); await w(1200)
        P = await E("()=>S.settings.prev"); t = await txt(".prv-f"); chk("Hausse de Tabaski enregistrée et affichée", P["fetes"]["tabaski"]["h"] == {"*": 60} and "Ventes +60 %" in t.replace("\u00a0", " "), json.dumps(P) + t[:500])
        await g.click(".prv-fc:has-text('Korité') [data-prv]"); await w(200); await g.fill("#pf-h", "beaucoup"); await g.click("[data-prv='fok']"); await w(200); chk("Hausse illisible refusée, fenêtre gardée", await g.locator("#prv-fm").count() == 1)
        ref = await E("()=>PREV.prochaines(PREV.contexte()).find(x=>x.e.id==='korite').e.ref"); await g.fill("#pf-h", "−20"); await g.fill("#pf-date", await E(f"()=>PREV.plus('{ref}',-1)")); await w(1200); await g.click("[data-prv='fok']"); await w(1200)
        P = await E("()=>S.settings.prev.fetes.korite"); chk("Baisse et date corrigée après l'annonce de la lune", P["h"] == {"*": -20} and P["d"][ref] < ref and "environ" not in await txt(".prv-fc:has-text('Korité')"), P)
        await g.click("[data-prv='fete:']"); await w(200); await g.fill("#pf-nom", "Salon <b>Dakar</b>"); await g.fill("#pf-date", await E("()=>__J(40)")); await g.fill("#pf-h", "25"); await g.click("[data-prv='fok']"); await w(1200); chk("Temps fort ajouté, texte affiché sans être interprété", "Salon <b>Dakar</b>" in await txt(".prv-f"))
        await g.click("[data-prv='vue:vide']"); await w(300); t = await txt("#prv-vides"); chk("À renseigner : seulement les produits sans vente", "Pailles bambou" in t and "Film alimentaire" in t and "Gobelets" not in t, t); await shot("a-renseigner")
        await g.fill(f"[data-prv-e='{I['e']}']", "30"); await g.click("[data-prv='estimer']"); await w(1200); x = await E(f"()=>{{ const p=S.products.find(p=>p.id==={I['e']}), r=PREV.analyser(p,PREV.contexte()); return [r.rate,r.sur,S.settings.prev.prod[p.id].n]; }}"); chk("Estimation enregistrée : 1 par jour", x == [1, "estime", 30], x)

        # ----- calcul détaillé, préparation -----
        await E(f"()=>PREVV.voir({I['c']})"); await w(300); t = await txt("#prv-m"); chk("Détail : ventes, stock, délai, quantité au format d'achat, courbe", all(k in t for k in ["Ventes", "Stock libre", "Délai", "Quantité", "cartons de 1000"]) and await g.locator("#prv-m svg path.a").count() == 1 and "NaN" not in t and "undefined" not in t, t); await shot("calcul")
        await g.fill("#pv-n", "2"); await g.select_option("#pv-f", str(I["s2"])); await w(1200); await g.click("[data-prv^='noter:']"); await w(1200); x = await E(f"()=>{{ const r=PREV.analyser(S.products.find(p=>p.id==={I['c']}),PREV.contexte()); return [S.settings.prev.prod[{I['c']}].n,r.s.name]; }}"); chk("Estimation saisie en cartons, gardée en pièces ; fournisseur choisi à la main", x == [2000, "Dakar Papier"], x)
        await E(f"()=>{{ const j=PREV.tout().O.find(r=>r.p.id==={I['a']}).reco.j; PREVV.etat.vue=j<=7?'now':j<=30?'mois':'tard'; render(); }}"); await w(200); n0 = await E("()=>S.purchases.length"); G = g.locator(".prv-g:has-text('Shenzhen Pack'):has-text('Gobelets 25 cl')").first; await G.locator("input[type=checkbox]").first.scroll_into_view_if_needed()
        for i in range(await G.locator("input[type=checkbox]").count()): await G.locator("input[type=checkbox]").nth(i).check()
        att = await E(f"()=>PREV.tout().O.filter(r=>r.s&&r.s.id==={I['s1']}).map(r=>[r.p.id,r.reco.q])"); await G.locator("[data-prv^='preparer:']").click(); await w(400)
        d = await E("()=>purchaseDraft&&{ s:purchaseDraft.supplierId, eta:purchaseDraft.eta, prev:PREV.date(PREV.arrivee(ACH.fourn(purchaseDraft),PREV.delai(ACH.fourn(purchaseDraft)),PREV.jour(today()),PREV.reglages())), aff:document.getElementById('pu-eta').value, L:purchaseDraft.lines.map(l=>[l.productId,l.qty,l.cost]) }"); chk("Préparer l'achat : saisie remplie (fournisseur, quantités, dernier prix payé, arrivée prévue), rien d'enregistré", d and d["s"] == I["s1"] and d["eta"] == d["prev"] == d["aff"] and all([a[0], a[1]] in att for a in d["L"]) and [a for a in d["L"] if a[0] == I["a"]][0][2] == 950 and await E("()=>S.purchases.length") == n0 and await g.locator("#ach-saisie").count() == 1, json.dumps([d, att])); await shot("achat-prepare")
        av = await E(f"()=>PREV.analyser(S.products.find(p=>p.id==={I['a']}),PREV.contexte()).reco.date"); await w(1200); await g.click("#pu-add"); await w(1300); x = await E(f"()=>{{ const r=PREV.analyser(S.products.find(p=>p.id==={I['a']}),PREV.contexte()); return [S.purchases.length,r.route.length,r.reco&&r.reco.date]; }}")
        chk("Achat enregistré : il compte comme en route, le produit n'est plus à commander tout de suite", x[0] == n0+1 and x[1] == 1 and (not x[2] or x[2] > av), [x, av])

        # ----- réglages, tableau de bord, fiche -----
        await E("()=>{ exitRecord(); tab='suppliers'; ACHV.etat.sec='prevoir'; render(); }"); await w(200); await g.click("[data-prv='reglages']"); await w(200); await shot("reglages"); await g.fill("#pr-s", "14"); await g.fill("#pr-c", "60"); await g.fill("#pr-d", await E("()=>__J(-20)")); await g.click("[data-prv='regok']"); await w(1200)
        x = await E("()=>{ const R=PREV.reglages(); return [R.secu,R.couv,R.depuis===__J(-20),PREV.tout().L.filter(r=>r.sur==='solide').length]; }"); chk("Réglages : marge, couverture, ventes comptées depuis une date", x == [14, 60, True, 0], x)
        await E("async()=>{ S.settings.prev.depuis=''; await save(); tab='dash'; render(); }"); await w(300); t = await txt("#prv-dash"); chk("Tableau de bord : à commander, sans aucun montant", "Quantité" in t and not re.search(r"\d\s?F\b", t), t)
        await E(f"()=>goRecord('product',{I['d']})"); await w(300); t = await txt(); x = await E(f"()=>PREVV.phrase(S.products.find(p=>p.id==={I['d']}))"); chk("Fiche produit : même quantité que l'écran", bool(x) and "À commander" in t and "45 jours de ventes" not in t, [x, t[:600]])
        r = await E("""()=>{ const b=JSON.parse(JSON.stringify(S)), l=JSON.parse(JSON.stringify(S)), d=JSON.parse(JSON.stringify(S)); l.settings.prev.fetes.magal={h:{'*':40},avant:14}; d.settings.prev.fetes.gamou={h:{'*':10},avant:10}; const m=DistriviaMerge.mergeStates(b,l,d).state.settings.prev.fetes; return [m.magal.h['*'],m.gamou.h['*'],m.tabaski.h['*']]; }"""); chk("Deux postes règlent deux fêtes en même temps : les deux sont gardées", r == [40, 10, 60], r)
        ms = await E("""()=>__essai(o=>{ for(let i=0;i<400;i++) o.prod({stock:50}); for(let i=0;i<4000;i++) o.vente(S.products[i%400],-(i%89),5); const t=performance.now(); const A=PREV.tout(); return [performance.now()-t, A.O.length]; })"""); chk("400 produits et 4 000 commandes : moins d'une seconde", ms[0] < 1000 and ms[1] > 300, ms); print("     calcul :", round(ms[0]), "ms")
        if SHOTS: await E("()=>{ document.documentElement.dataset.theme='dark'; tab='suppliers'; exitRecord(); render(); }"); await shot("sombre"); await E(f"()=>PREVV.voir({I['b']})"); await shot("calcul-sombre"); await E("()=>{ closeModal(); delete document.documentElement.dataset.theme; }")

        # ----- téléphone -----
        b2, c2 = await new_ctx(pw, mobile=True); m = await c2.new_page(); log.attach(m, "mobile"); await m.goto(url("gestion")); await owner_login(m); await compte(m); await m.evaluate(OUTILS); K = await m.evaluate(SEED); await m.evaluate("()=>{ ACHV.etat.sec='prevoir'; tab='suppliers'; render(); }"); await m.wait_for_timeout(500)
        larg = lambda: m.evaluate("()=>[document.documentElement.scrollWidth, innerWidth]"); x = await larg(); chk("Téléphone : écran sans débordement", x[0] <= x[1], x); await shot("tel-ecran", m)
        await m.evaluate("()=>{ PREVV.etat.vue='vide'; render(); }"); x = await larg(); chk("Téléphone : estimations sans débordement", x[0] <= x[1], x); await shot("tel-estimations", m)
        await m.evaluate(f"()=>PREVV.voir({K['a']})"); await m.wait_for_timeout(200); x = await larg(); y = await m.evaluate("()=>{ const q=document.querySelector('.modal'); return [q.scrollWidth,q.clientWidth]; }"); chk("Téléphone : calcul sans débordement", x[0] <= x[1] and y[0] <= y[1], [x, y]); await shot("tel-calcul", m)
        await m.evaluate("()=>{ closeModal(); PREVV.etat.vue=''; render(); }"); await m.click(".prv-fc:has-text('Tabaski') [data-prv]"); await m.wait_for_timeout(200); x = await larg(); y = await m.evaluate("()=>{ const q=document.querySelector('.modal'); return [q.scrollWidth,q.clientWidth]; }"); chk("Téléphone : fête sans débordement", x[0] <= x[1] and y[0] <= y[1], [x, y]); await shot("tel-fete", m); await b2.close()

        # ----- droits -----
        await deconnecter(g); await w(600); await g.fill("#sl-id","magasin"); await g.fill("#sl-pass","magasin2026x"); await g.click("#sl-go"); await g.wait_for_timeout(1800); await E("()=>{ tab='suppliers'; render(); }"); await w(300)
        chk("Magasinier : pas d'accès à l'écran", await g.locator("#prv-zone").count() == 0); await E("()=>{ tab='dash'; render(); }"); await w(300); t = await txt("#prv-dash"); chk("Magasinier : quantités sans montant ni bouton d'achat", "Quantité" in t and "Préparer" not in t and not re.search(r"\d\s?F\b", t), t)
        bad = [x for x in log.items if x[1] == "pageerror"]; chk("Aucune erreur JavaScript", not bad, bad[:3]); await br.close()
    ko = [n for n, ok in R if not ok]; print(f"\n{len(R)-len(ko)}/{len(R)} réussis"); print("échecs:", len(ko))
asyncio.run(main())
