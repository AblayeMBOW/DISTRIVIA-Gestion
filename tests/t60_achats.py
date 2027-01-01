"""Chantier 16 — achats : frais (transport, douane) répartis par produit, réception en plusieurs fois, coût rendu et marge hors TVA.
Saisie, réception, frais tardifs, clôture, annulation, comptabilité sans double compte, fusion entre postes, droits, ancien achat, téléphone.
DISTRIVIA_SHOTS=dossier pour les captures."""
import asyncio, sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from harness import *
SHOTS = os.environ.get("DISTRIVIA_SHOTS"); R = []
def chk(n, ok, d=""): R.append((n, bool(ok))); print("OK  " if ok else "FAIL", n, ("" if ok else str(d)[:900]), flush=True)
def nb(t): return re.sub(r"[\s\u00a0\u202f]", "", t)

SEED = r"""async()=>{
  S.settings.tvaEnabled=true; S.settings.tvaRate=18;
  const P=(name,stock,cost,price,x)=>{ const p=Object.assign({id:nid(),name,family:'Restauration',price,cost,stock:0,alert:1,unit:'carton'},x||{}); S.products.push(p); if(stock) stockMove(p,stock,'creation','','init'); return p.id; };
  const a=P('Gobelets 25 cl',100,1000,3540), b=P('Boîtes kraft',0,0,5900), c=P('Serviettes blanches',0,0,12,{unit:'pièce',packs:[{id:'k1',name:'carton de 1000',size:1000,price:11800}],defPack:'k1'});
  const f1={id:nid(),name:'Shenzhen Pack',zone:'Chine',contact:'',cat:'Emballages',delay:30,terms:''}, f2={id:nid(),name:'Dakar Papier',zone:'Local Sénégal',contact:'',cat:'',delay:0,terms:''}; S.suppliers.push(f1,f2);
  S.expenses.push({id:nid(),label:'Transitaire port',category:'Douane / transit',amount:44000,method:'Espèces',date:today(),by:'test',ts:now()});
  await save(); render(); return {a,b,c,f1:f1.id,f2:f2.id,e:S.expenses[S.expenses.length-1].id}; }"""

async def main():
    serve(); log = Log()
    async with async_playwright() as pw:
        br, ctx = await new_ctx(pw); g = await ctx.new_page(); log.attach(g, "gestion"); E = g.evaluate
        g.on("dialog", lambda d: asyncio.create_task(d.accept()))
        await g.goto(url("gestion")); await owner_login(g)
        if await g.locator("#su-name").count():
            await g.fill("#su-name","Ablaye"); await g.fill("#su-login","ablaye"); await g.fill("#su-pass","test1234"); await g.fill("#su-pass2","test1234"); await g.click("#su-go"); await g.wait_for_timeout(1500)
        await E("()=>{ tab='users'; render(); }"); await g.wait_for_timeout(300)
        await g.fill("#u-name","Magasinier"); await g.fill("#u-login","magasin"); await g.fill("#u-pass","magasin2026x"); await g.check("#perm-stock_receive"); await g.click("#u-save"); await g.wait_for_timeout(1300)
        I = await E(SEED); A, B, C = I["a"], I["b"], I["c"]
        prod = lambda i: E(f"()=>{{ const p=S.products.find(p=>p.id==={i}); return {{stock:p.stock,cost:p.cost}}; }}")
        achat = lambda i=-1: E(f"()=>{{ const p=S.purchases.slice().sort((a,b)=>a.id-b.id).at({i}); return p?JSON.parse(JSON.stringify(p)):null; }}")
        async def tab(t): await E(f"()=>{{ closeModal(); if(route) exitRecord(); tab='{t}'; render(); }}"); await g.wait_for_timeout(200)
        async def shot(n, p=None):
            if SHOTS: await (p or g).wait_for_timeout(1900); await (p or g).screenshot(path=os.path.join(SHOTS, n + ".png"), full_page=True)
        async def w(ms=700): await g.wait_for_timeout(ms)
        txt = lambda s="#root": g.inner_text(s)

        # ----- saisie -----
        await tab("suppliers"); chk("Liste vide : explique et propose un premier achat", "Aucun achat pour l'instant" in await txt("#ach-zone"))
        await g.click(".ord-head [data-ach='nouveau']"); await w(300)
        await g.select_option("#pu-sup", str(I["f1"])); chk("Arrivée prévue = date + délai du fournisseur", await g.input_value("#pu-eta") == await E("()=>{const d=new Date();d.setUTCDate(d.getUTCDate()+30);return d.toISOString().slice(0,10)}"), await g.input_value("#pu-eta"))
        await g.fill("#pu-ref", "Conteneur 20 pieds"); await g.fill("#pu-prod", "gobel"); await w(100)
        chk("Recherche : le produit et son stock", "Gobelets" in await txt("#pu-drop") and "100 cartons en stock" in await txt("#pu-drop"), await txt("#pu-drop"))
        await g.press("#pu-prod", "Enter"); await w(100); await g.fill("[data-pl-qty='0']", "200"); await g.fill("[data-pl-cost='0']", "1200")
        await g.fill("#pu-prod", "kraft"); await g.press("#pu-prod", "Enter"); await w(100); await g.fill("[data-pl-qty='1']", "100"); await g.fill("[data-pl-cost='1']", "2000")
        chk("Total en direct : 440 000", "440000F" in nb(await txt("#pu-sum")), await txt("#pu-sum"))
        await g.click("[data-ach='frais:saisie']"); await w(150); await g.fill("#fr-amount", "110000"); t = nb(await txt("#ach-fr"))
        chk("Frais selon la valeur : 60 000 et 50 000, coût rendu 1 500 et 2 500", all(x in t for x in ["60000F", "50000F", "1500F", "2500F"]), t)
        await shot("frais"); await g.click("[data-ach='frbase:volume']"); await w(100)
        chk("Volume : rien n'est réparti tant qu'il manque une mesure", await g.is_disabled("#fr-ok") and "volume de chaque produit" in await txt("#fr-info"), await txt("#fr-info"))
        await g.fill(f"[data-fr-dim='1|vol']", "10"); await g.fill("[data-fr-dim='2|vol']", "1"); t = nb(await txt("#ach-fr"))
        chk("Volume : 100 000 et 10 000", "100000F" in t and "1700F" in t and "2100F" in t, t)
        await g.click("[data-ach='frbase:main']"); await w(100); await g.fill("[data-fr-part='1']", "100000"); chk("À la main : dit ce qui reste à répartir", "10 000" in (await txt("#fr-info")).replace("\u202f"," ").replace("\u00a0"," ") and await g.is_disabled("#fr-ok"), await txt("#fr-info"))
        await w(1200); await g.click("[data-ach='frbase:valeur']"); await w(100); await g.click("#fr-ok"); await w(200)
        t = nb(await txt("#ach-saisie")); chk("Saisie : à payer 550 000, coût rendu et marge hors TVA par produit", "550000F" in t and "Coûtrendu1500Fdont300Fdefrais" in t and "Marge50%horsTVA" in t, t)
        await shot("saisie")
        await g.reload(); await g.wait_for_timeout(2500); await tab("suppliers"); chk("Page rechargée : la saisie est proposée", "Un achat n'est pas enregistré" in await txt("#ach-zone"))
        await g.click("[data-ach='reprendre']"); await w(300); chk("Saisie reprise avec ses frais", "550000F" in nb(await txt("#pu-sum")) and await g.input_value("#pu-ref") == "Conteneur 20 pieds")
        await g.click("#pu-add"); await w(1200); p = await achat()
        chk("Achat enregistré : 550 000 dont 110 000 de frais, rien en stock", p["amount"] == 550000 and p["fees"][0]["amount"] == 110000 and p["status"] == "Commandé" and (await prod(A))["stock"] == 100 and "/purchase/" in g.url, json.dumps(p))
        P = p["id"]; await g.wait_for_timeout(300)

        # ----- réception partielle -----
        await g.click(".rectoolbar [data-rcvpu]"); await w(200); chk("Réception : préremplie avec tout ce qui est attendu", await g.input_value("[data-rq='1']") == "200" and await g.input_value("[data-rq='2']") == "100")
        await g.fill("[data-rq='1']", "100"); await g.fill("[data-rq='2']", "0"); t = await txt("#ach-rc"); chk("Réception : reste et effet annoncés avant de valider", "Reste attendu : 100 cartons" in t and "Reçu en partie" in t and "Entrer 1 produit" in t, t)
        await g.fill("#rc-ref", "BL-9"); await shot("reception"); await g.click("#rc-ok"); await w(1200); p = await achat(); a = await prod(A)
        chk("Reçu en partie : 100 entrés au coût rendu, coût moyen 1 250", p["status"] == "Reçu en partie" and not p["stockApplied"] and a == {"stock": 200, "cost": 1250} and (await prod(B))["stock"] == 0, json.dumps([p, a]))
        chk("Les lignes commandées ne sont pas réécrites", [l["qty"] for l in p["lines"]] == [200, 100] and "rcvQty" not in p["lines"][0])
        chk("Fiche : reçu et reste", "Reçu en partie" in await txt() and "Conteneur 20 pieds" in await txt()); await shot("fiche-partielle")

        # ----- frais arrivé après coup, payé en caisse -----
        await g.click("[data-ach='frais:%d']:visible" % P); await w(200); await g.click("[data-ach='frtype:douane']"); await w(100); av = await E("()=>controlKpis('','').charges")
        await g.select_option("#fr-exp", str(I["e"])); await w(150); chk("Sortie de caisse choisie : montant repris", await g.input_value("#fr-amount") == "44000"); await g.click("#fr-ok"); await w(1200); a = await prod(A)
        chk("Frais tardif : le coût est corrigé comme s'il avait été connu (1 310)", a["cost"] == 1310, a)
        chk("Charges : la sortie de caisse n'est pas comptée deux fois", av - await E("()=>controlKpis('','').charges") == 44000 and await E("()=>closingData('','').depenses") == av - 44000)
        ec = await E("()=>{ const E=buildEntries('',''); let d=0,c=0; E.forEach(e=>e.lines.forEach(l=>{d+=l.debit;c+=l.credit})); return { d, c, neg:E.some(e=>e.lines.some(l=>l.debit<0||l.credit<0)), dep:E.find(e=>e.num.startsWith('DEP')).lines, ac:E.filter(e=>e.journal==='AC').map(e=>e.lines.find(l=>l.account==='401').credit) }; }")
        chk("Écritures équilibrées : marchandise arrivée 120 000, transport 110 000, douane en frais sur achats sans deuxième dette", round(ec["d"]) == round(ec["c"]) and not ec["neg"] and sorted(ec["ac"]) == [110000, 120000] and ec["dep"][0]["account"] == "6015", json.dumps(ec))

        # ----- le reste arrive -----
        await tab("suppliers"); await g.click(f".orow [data-rcvpu='{P}']"); await w(200); chk("Deuxième arrivée : seul le reste est proposé", await g.input_value("[data-rq='1']") == "100" and await g.input_value("[data-rq='2']") == "100"); await g.click("#rc-ok"); await w(1200); p = await achat(); a, bb = await prod(A), await prod(B)
        chk("Achat complet : coûts moyens 1 413,33 et 2 700", p["status"] == "Reçu" and p["stockApplied"] and a == {"stock": 300, "cost": 1413.33} and bb == {"stock": 100, "cost": 2700}, json.dumps([p["status"], a, bb]))
        await E("()=>{ ACHV.etat.vue='recus'; render(); }"); await E(f"()=>document.querySelector('[data-delpu=\"{P}\"]').click()"); await w(200); chk("Achat reçu : suppression refusée", await E("()=>S.purchases.length") == 1 and "impossible" in await g.inner_text("#toast"))
        await E(f"()=>goRecord('purchase',{P})"); await w(400); await shot("fiche-complete"); t = nb(await txt()); chk("Fiche : prix fournisseur, frais, coût rendu 1 620, marge 46 %", all(x in t for x in ["1200F", "420F", "1620F", "46%"]), t)
        await E(f"()=>goRecord('product',{A})"); await w(400); await g.click("[data-rectab='Achats']"); t = nb(await txt()); chk("Fiche produit : achat avec ses frais et son coût rendu", "1620F" in t and "420F" in t, t)
        await E("()=>{ const p=S.products.find(p=>p.id===%d); applyChanges(p,{cost:1500},'Coût'); }" % A); r = await E("()=>{ const p=S.purchases.find(p=>p.id===%d), v=ACH.poserFrais(p,{id:'fx',type:'autre',amount:44000,tva:0,base:'valeur'}); return { v, c:S.products.find(p=>p.id===%d).cost, d:S.products.find(p=>p.id===%d).cost }; }" % (P, A, B))
        chk("Coût changé à la main : jamais écrasé, et c'est dit ; l'autre produit est corrigé", r["c"] == 1500 and "Gobelets 25 cl" in r["v"]["main"] and r["d"] == 2900, r)
        r = await E("()=>{ const p=S.purchases.find(p=>p.id===%d), h=S.products.map(x=>x.history&&x.history.length); ACH.valoriser(p); ACH.valoriser(p); return [h, S.products.map(x=>x.history&&x.history.length), S.products.find(p=>p.id===%d).cost]; }" % (P, B)); chk("Recalcul répété : ne change plus rien", r[0] == r[1] and r[2] == 2900, r)

        # ----- règle du coût moyen, au hasard : frais connu avant ou après = même coût -----
        r = await E(r"""()=>{ const garde=JSON.stringify(S); let pire=0, g=7; const h=n=>{ g=(g*16807)%2147483647; return g%n; };
          const jouer=(sc,tot)=>{ S=JSON.parse(garde); S.purchases=[]; S.products=sc.P.map((x,i)=>({id:9000+i,name:'P'+i,price:9000,cost:x.c,stock:x.s,unit:'pièce',history:[]}));
            const A=sc.L.map((L,j)=>({id:9100+j,num:'T'+j,supplierId:1,amount:0,status:'Commandé',date:'2026-01-01',lines:L.map((l,i)=>({k:String(i+1),...l})),fees:[]})); S.purchases=A;
            if(!tot) sc.F.forEach(f=>ACH.poserFrais(A[f.j],{...f.f}));
            let t=0; sc.E.forEach(e=>{ if(e.r){ const p=A[e.j], q={}; ACH.attendu(p).forEach((x,i)=>q[x.k]=Math.min(x.reste,e.q[i%e.q.length])); const N=now; ACH.receptionner(p,q); (p.receipts||[]).slice(-1).forEach(r=>{ if(!r.vt){ r.vt=1; r.ts='2026-01-01 '+String(10+Math.floor(t/60)).padStart(2,'0')+':'+String(t%60).padStart(2,'0'); t++; } }); } else if(tot){ const f=sc.F[e.f]; ACH.poserFrais(A[f.j],{...f.f}); } });
            return S.products.map(p=>p.cost); };
          for(let n=0;n<120;n++){ const sc={P:[0,1,2].map(()=>({c:500+h(3000),s:h(60)})), L:[0,1].map(()=>[0,1,2].map(i=>({productId:9000+i,qty:20+h(80),cost:400+h(4000)}))), F:[0,1,2].map(i=>({j:h(2),f:{id:'f'+i,type:'autre',amount:1000+h(90000),tva:0,base:h(2)?'valeur':'quantite'}})), E:[]};
            for(let k=0;k<4;k++) sc.E.push({r:1,j:h(2),q:[1+h(40),1+h(40),1+h(40)]}); sc.F.forEach((f,i)=>sc.E.splice(h(sc.E.length+1),0,{f:i})); const x=jouer(sc,0), y=jouer(sc,1); x.forEach((v,i)=>pire=Math.max(pire,Math.abs(v-y[i]))); }
          S=JSON.parse(garde); return pire; }"""); chk("120 suites tirées au hasard : frais avant ou après la réception, même coût (à 0,2 F près)", r < .2, r)

        # ----- achat local, TVA comprise ; plus que commandé ; annulation -----
        await tab("suppliers"); await E(f"()=>ACHV.nouveau(ACHV.neuf({I['f2']}))"); await w(300); chk("Fournisseur local : prix proposés TVA comprise", await g.input_value("#pu-tva") == "ttc")
        await g.fill("#pu-prod", "serv"); await g.press("#pu-prod", "Enter"); await w(100); await g.fill("[data-pl-qty='0']", "10"); await g.fill("[data-pl-cost='0']", "5900"); chk("Saisi au carton : TVA récupérable 9 000 sortie du coût", "9000F" in nb(await txt("#pu-sum")) and "Coûtrendu5000F" in nb(await txt("#pu-lines")), await txt("#pu-lines"))
        await g.click("#pu-add"); await w(1200); p = await achat(); Q = p["id"]; chk("Carton : 10 000 pièces à 5,90", p["lines"][0]["qty"] == 10000 and abs(p["lines"][0]["cost"] - 5.9) < 1e-9 and p["amount"] == 59000, json.dumps(p))
        await g.click(".rectoolbar [data-rcvpu]"); await w(200); chk("Réception comptée en cartons", await g.input_value("[data-rq='1']") == "10"); await g.fill("[data-rq='1']", "4"); await g.click("#rc-ok"); await w(1200); c = await prod(C); chk("4 cartons : 4 000 pièces à 5 F hors TVA", c == {"stock": 4000, "cost": 5}, c)
        await g.click("[data-rectab='Réceptions']"); await g.click("[data-ach^='rcann:']"); await w(200); await g.fill("#mt-motif", "Erreur de comptage"); await g.click("#mt-ok"); await w(1200); c = await prod(C); p = await achat()
        chk("Réception annulée : stock et coût d'avant, tout est de nouveau attendu, trace gardée", c == {"stock": 0, "cost": 0} and p["status"] == "En transit" and p["receipts"][0]["void"]["motif"] == "Erreur de comptage" and await E(f"()=>ACH.resteTotal(ACH.parId({Q}))") == 10000, json.dumps([c, p]))
        await g.click(".rectoolbar [data-rcvpu]"); await w(200); await g.select_option("[data-ru='1']", "1"); chk("Compté en pièces", await g.input_value("[data-rq='1']") == "10000"); await g.fill("[data-rq='1']", "10500"); await g.click("#rc-ok"); await w(300)
        chk("Plus que commandé : confirmation demandée", "500 pièces en trop" in await txt("#confirm"), await txt("#confirm")); await g.click("#cf-yes"); await w(1200); c = await prod(C); chk("Surplus offert : le coût baisse", c["stock"] == 10500 and abs(c["cost"] - 50000/10500) < 1e-4, c)

        # ----- clôture : le reste n'arrivera pas -----
        r = await E(f"""()=>{{ const garde=JSON.stringify(S), out={{}}; [false,true].forEach(b=>{{ S=JSON.parse(garde); const x={{id:nid(),name:'X',price:2000,cost:0,stock:0,unit:'pièce'}}; S.products.push(x);
            const p={{id:nid(),num:'ACH-C',supplierId:{I['f1']},amount:110000,status:'Commandé',date:today(),lines:[{{k:'1',productId:x.id,qty:100,cost:1000}}],fees:[{{id:'f',type:'transport',amount:10000,tva:0,base:'valeur'}}]}}; S.purchases.push(p); ACH.receptionner(p,{{'1':50}}); const c1=x.cost; ACH.clore(p,b);
            out[b]=[c1,x.cost,p.amount,p.status,ACH.resteTotal(p)]; ACH.rouvrir(p); out[b].push(x.cost,p.amount,p.status,ACH.resteTotal(p)); }}); S=JSON.parse(garde); return out; }}""")
        chk("Clos, manque non facturé : 60 000 à payer, frais sur ce qui est arrivé (1 200)", r["false"][:5] == [1100, 1200, 60000, "Reçu", 0], r); chk("Clos, manque payé quand même : coût 2 200, total inchangé", r["true"][:5] == [1100, 2200, 110000, "Reçu", 0], r); chk("Rouvert : tout revient", all(r[k][5:] == [1100, 110000, "Reçu en partie", 50] for k in r), r)

        # ----- ancien achat (avant ce chantier) -----
        r = await E(f"""()=>{{ const garde=JSON.stringify(S); const x={{id:nid(),name:'Vieux',price:2000,cost:1000,stock:0,unit:'pièce'}}; S.products.push(x); stockMove(x,100,'creation','',''); stockMove(x,100,'achat','ACH-V','');
          const p={{id:nid(),num:'ACH-V',supplierId:{I['f1']},amount:130000,status:'Reçu',stockApplied:true,received:true,receivedAt:'2026-12-01',date:'2026-11-01',tvaDeductible:false,lines:[{{productId:x.id,qty:100,cost:1000}}]}}; S.purchases.push(p); const h=JSON.stringify(p); ACH.recaler(); const intact=h===JSON.stringify(p), e=ACH.ecart(p);
          ACH.poserFrais(p,{{id:'f',type:'transport',amount:e,tva:0,base:'valeur',sansTotal:true}}); const out={{intact,e,cost:x.cost,amount:p.amount,reste:ACH.ecart(p),st:p.status,stock:x.stock}}; S=JSON.parse(garde); return out; }}""")
        chk("Ancien achat : inchangé à l'ouverture ; ses 30 000 F compris dans le total peuvent entrer dans le coût", r == {"intact": True, "e": 30000, "cost": 1150, "amount": 130000, "reste": 0, "st": "Reçu", "stock": 200}, r)

        # ----- deux postes en même temps -----
        r = await E(f"""()=>{{ const garde=JSON.stringify(S); const x={{id:nid(),name:'Z',price:2000,cost:1000,stock:0,unit:'pièce'}}; S.products.push(x); stockMove(x,100,'creation','',''); const p={{id:nid(),num:'ACH-Z',supplierId:{I['f1']},amount:200000,status:'Commandé',date:today(),lines:[{{k:'1',productId:x.id,qty:100,cost:2000}}],fees:[]}}; S.purchases.push(p);
          const base=JSON.stringify(S), pid=p.id, xid=x.id, sur=fn=>{{ S=JSON.parse(base); fn(S.purchases.find(y=>y.id===pid)); return JSON.parse(JSON.stringify(S)); }}, fus=(a,b)=>{{ const m=DistriviaMerge.mergeStates(JSON.parse(base),a,b), q=m.state.purchases.find(y=>y.id===pid), z=m.state.products.find(y=>y.id===xid); return {{ rej:m.rejectedPayments.map(y=>y.kind), n:(q.receipts||[]).length, st:q.status, amount:q.amount, stock:z.stock, cost:z.cost, mv:m.state.stockMoves.filter(y=>y.productId===xid).reduce((t,y)=>t+y.qty,0) }}; }};
          const out={{ double:fus(sur(q=>ACH.toutRecevoir(q)),sur(q=>ACH.toutRecevoir(q))), moities:fus(sur(q=>ACH.receptionner(q,{{'1':50}})),sur(q=>ACH.receptionner(q,{{'1':50}}))), frais:fus(sur(q=>ACH.poserFrais(q,{{id:'a',amount:10000,tva:0,base:'valeur'}})),sur(q=>ACH.poserFrais(q,{{id:'b',amount:5000,tva:0,base:'valeur'}}))) }}; S=JSON.parse(garde); return out; }}""")
        d = r["double"]; chk("Même arrivée reçue sur deux postes : une seule entrée en stock, et c'est signalé", d["rej"] == ["recep"] and d["n"] == 1 and d["stock"] == 200 == d["mv"] and d["cost"] == 1500 and d["st"] == "Reçu", d)
        d = r["moities"]; chk("Deux moitiés reçues sur deux postes : les deux comptent, achat complet, coût juste", d["rej"] == [] and d["n"] == 2 and d["stock"] == 200 == d["mv"] and abs(d["cost"] - 1500) < .05 and d["st"] == "Reçu", d)
        chk("Un frais ajouté sur chaque poste : le total compte les deux", r["frais"]["amount"] == 215000, r["frais"])

        r = await E(f"""()=>{{ const garde=JSON.stringify(S), xid={A}, vend=()=>{{ S=JSON.parse(garde); stockMove(S.products.find(p=>p.id===xid),-3,'comptoir','X',''); return JSON.parse(JSON.stringify(S)); }}, a=vend(), b=vend(); b.stockMoves[b.stockMoves.length-1].ref='Y'; const q=m=>m.state.products.find(p=>p.id===xid).stock, d=JSON.parse(garde);
          const out=[q({{state:d}})-q(DistriviaMerge.mergeStates(d,a,b)), q({{state:d}})-q(DistriviaMerge.mergeStates(d,a,a))]; S=JSON.parse(garde); return out; }}"""); chk("Même quantité vendue sur deux postes : 6 sortis ; même envoi rejoué : 3 seulement", r == [6, 3], r)

        # ----- changement d'unité avec un achat en partie reçu -----
        r = await E(f"""()=>{{ const garde=JSON.stringify(S); const x={{id:nid(),name:'U',family:'Restauration',price:2000,cost:0,stock:0,unit:'carton'}}; S.products.push(x); const p={{id:nid(),num:'ACH-U',supplierId:{I['f1']},amount:100000,status:'Commandé',date:today(),lines:[{{k:'1',productId:x.id,qty:100,cost:1000}}],fees:[]}}; S.purchases.push(p); ACH.receptionner(p,{{'1':40}});
          const id=splitUnit(x.id,{{name:'carton de 10',size:10,unit:'pièce',price:210,title:'U'}}), np=S.products.find(y=>y.id===id); const a=[np.stock,np.cost,ACH.resteTotal(p)]; ACH.poserFrais(p,{{id:'f',amount:10000,tva:0,base:'valeur'}}); a.push(np.cost); ACH.toutRecevoir(p); a.push(np.stock,p.status,np.cost); S=JSON.parse(garde); return a; }}"""); chk("Unité changée en cours d'achat : reste, coût et frais suivent", r == [400, 100, 600, 110, 1000, "Reçu", 110], r)

        # ----- modification, scan, export -----
        await tab("suppliers"); await E(f"()=>ACHV.nouveau(ACHV.neuf({I['f1']}))"); await w(300); await g.fill("#pu-prod", "kraft"); await g.press("#pu-prod", "Enter"); await w(100); await g.fill("[data-pl-qty='0']", "10"); chk("Dernier prix payé proposé", await g.input_value("[data-pl-cost='0']") == "2000"); await g.click("#pu-add"); await w(1200); M = (await achat())["id"]
        await E(f"()=>openScan('purch',{{id:{M}}})"); await w(300); await E(f"()=>{{ SCAN_MODES.purch.add(S.products.find(p=>p.id==={B}),true); scanLine({B}).qty=6; scanDraw(); }}"); await g.click("[data-sc=ok]"); await w(300); t = await txt("#confirm"); chk("Scan : l'écart est annoncé, le reste demeure attendu", "6 reçu(s) sur 10" in t and "demeure attendu" in t, t); await g.click("#cf-yes"); await w(1200)
        p = await achat(); chk("Scan : réception partielle comptée par scan", p["status"] == "Reçu en partie" and p["receipts"][0]["scanned"] and p["receipts"][0]["lines"][0]["qty"] == 6, json.dumps(p))
        await E(f"()=>goRecord('purchase',{M})"); await w(300); await g.click(".rectoolbar [data-ach='modifier:%d']" % M); await w(300); await g.fill("[data-pl-qty='0']", "3"); await w(100); chk("Modifier : jamais moins que ce qui est reçu", await E("()=>purchaseDraft.lines[0].qty") == 6)
        await g.fill("[data-pl-qty='0']", "8"); await g.fill("[data-pl-cost='0']", "2500"); av = (await prod(B))["cost"]; await g.click("#pu-add"); await w(1200); p = await achat(); ap = (await prod(B))["cost"]; chk("Prix corrigé après réception : total et coût suivent, historique tenu", p["amount"] == 20000 and ap > av and any(c[0] == "Produits" for c in p["history"][-1]["ch"]), json.dumps([p, av, ap]))
        await tab("suppliers"); await E("()=>{ ACHV.etat.vue='cours'; render(); }"); await shot("liste"); await g.fill("#ach-q", "kraft"); await w(150); chk("Recherche par produit", await g.locator(".orow").count() == 1, await txt("#ach-liste"))
        await E("()=>{ ACHV.etat.q=''; const p=ACH.parId(%d); p.eta='2026-01-01'; render(); }" % M); chk("Retard signalé", "de retard" in await txt("#ach-liste")); await E("()=>document.querySelector('#ach-zone').innerHTML")

        # ----- écrans voisins, sombre, téléphone -----
        await tab("logistics"); t = await txt(); chk("Logistique : reste à recevoir et réceptions", "2 cartons Boîtes kraft" in t and "Réceptions effectuées" in t, t[-1500:])
        await tab("products"); chk("Produits & Stock : panneau « À recevoir »", "À recevoir" in await txt("#ach-arrive")); await E("async()=>{ await save(); }")
        if SHOTS:
            await E("()=>{ document.documentElement.dataset.theme='dark'; }"); await E(f"()=>goRecord('purchase',{P})"); await w(400); await shot("fiche-sombre"); await E("()=>{ delete document.documentElement.dataset.theme; }")
        b2, c2 = await new_ctx(pw, mobile=True); m = await c2.new_page(); log.attach(m, "mobile"); await m.goto(url("gestion")); await owner_login(m)
        if await m.locator("#su-name").count(): await m.fill("#su-name","Ablaye"); await m.fill("#su-login","ablaye"); await m.fill("#su-pass","test1234"); await m.fill("#su-pass2","test1234"); await m.click("#su-go"); await m.wait_for_timeout(1500)
        J = await m.evaluate(SEED); await m.evaluate(f"()=>{{ tab='suppliers'; render(); ACHV.nouveau(ACHV.neuf({J['f1']})); }}"); await m.wait_for_timeout(300)
        for n, q in [("gobel", "200"), ("kraft", "100")]: await m.fill("#pu-prod", n); await m.press("#pu-prod", "Enter"); await m.wait_for_timeout(100)
        await m.fill("[data-pl-qty='0']", "200"); await m.fill("[data-pl-cost='0']", "1200"); await m.fill("[data-pl-qty='1']", "100"); await m.fill("[data-pl-cost='1']", "2000")
        larg = lambda: m.evaluate("()=>[document.documentElement.scrollWidth, innerWidth]"); x = await larg(); chk("Téléphone : saisie sans débordement, barre du total visible", x[0] <= x[1] and await m.is_visible(".vt-bar"), x); await shot("tel-saisie", m)
        await m.click(".vt-bar .btn"); await m.wait_for_timeout(1200); x = await larg(); chk("Téléphone : fiche sans débordement", x[0] <= x[1], x); await shot("tel-fiche", m)
        await m.click("[data-ach^='frais:']:visible"); await m.wait_for_timeout(200); await m.fill("#fr-amount", "110000"); x = await larg(); chk("Téléphone : frais sans débordement", x[0] <= x[1], x); await shot("tel-frais", m); await m.click("#fr-ok"); await m.wait_for_timeout(1000)
        await m.click(".rectoolbar [data-rcvpu]"); await m.wait_for_timeout(200); x = await m.evaluate("()=>[document.documentElement.scrollWidth, innerWidth, Math.min(...[...document.querySelectorAll('.ach-rq button')].map(b=>b.getBoundingClientRect().height))]"); chk("Téléphone : réception sans débordement, boutons de 44 px", x[0] <= x[1] and x[2] >= 43.5, x); await shot("tel-reception", m)
        await m.fill("[data-rq='1']", "50"); await m.click("#rc-ok"); await m.wait_for_timeout(1000); await m.click("#mg-back"); await m.wait_for_timeout(400); x = await larg(); chk("Téléphone : liste sans débordement", x[0] <= x[1] and await m.locator(".orow").count() == 1, x); await shot("tel-liste", m); await b2.close()

        # ----- droits -----
        await deconnecter(g); await w(600); await g.fill("#sl-id","magasin"); await g.fill("#sl-pass","magasin2026x"); await g.click("#sl-go"); await g.wait_for_timeout(1800); await tab("products"); t = await txt("#ach-arrive")
        chk("Magasinier : voit ce qui doit arriver, aucun montant ni lien vers la fiche", "Boîtes kraft" in t and not re.search(r"\d\s?F\b", t) and await g.locator("#ach-arrive a").count() == 0, t)
        await E(f"()=>goRecord('purchase',{M})"); await w(400); chk("Magasinier : la fiche de l'achat reste fermée", "Accès non autorisé" in await txt()); await tab("products"); await g.click(f"#ach-arrive [data-rcvpu='{M}']"); await w(200); t = await txt("#ach-rc"); chk("Magasinier : réception sans aucun prix", not re.search(r"\d\s?F\b", t), t)
        await g.click("#rc-ok"); await w(1500); e = await E(f"()=>{{ const f=JSON.parse(localStorage.getItem('__fakefs__')); for(const k of Object.keys(f.erp_shards)) if(k.startsWith('purchases.')){{ const o=JSON.parse(f.erp_shards[k].items).find(x=>x.id==={M}); if(o) return o; }} }}")
        chk("Magasinier : sa réception est enregistrée pour tous, l'achat est complet", e and e["status"] == "Reçu" and e["receipts"][-1]["by"] == "Magasinier", json.dumps(e))
        bad = [x for x in log.items if x[1] == "pageerror"]; chk("Aucune erreur JavaScript", not bad, bad[:3]); await br.close()
    ko = [n for n, ok in R if not ok]; print(f"\n{len(R)-len(ko)}/{len(R)} réussis"); print("échecs:", len(ko))
asyncio.run(main())
