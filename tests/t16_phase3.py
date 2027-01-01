import asyncio, sys, json
sys.path.insert(0, __import__("os").path.dirname(__import__("os").path.abspath(__file__)))
from harness import *
R=[]
def chk(n, ok, d=""): R.append((n,bool(ok))); print("OK  " if ok else "FAIL", n, d)
async def main():
    serve(); log=Log()
    async with async_playwright() as pw:
        b, ctx = await new_ctx(pw)
        # base existante (produits avec stock, sans mouvements) → reprise en solde d'ouverture
        s0 = await ctx.new_page(); await s0.goto(url("gestion")); await s0.wait_for_timeout(400)
        await s0.evaluate("""async()=>{ const st={version:9,users:[{id:1,name:'Ablaye',login:'ablaye',role:'admin',perms:{},active:true}],products:[{id:2,name:'Gobelet',family:'R',price:5000,cost:3000,stock:30,alert:5},{id:3,name:'Gants',family:'M',price:12000,cost:8000,stock:0,alert:5}],
          clients:[{id:4,matricule:'CLI-0001',name:'Teranga',tier:'detail',remise:0,customPrices:{}}],orders:[],expenses:[],suppliers:[],purchases:[],campaigns:[],employees:[],announcements:[],promos:[],quotes:[],cashMoves:[],cashSessions:[],objectives:{},settings:{tvaRate:18},logs:[],seq:10,orderSeq:1,poSeq:1,invoiceSeq:1,clientSeq:2};
          const f={}; f.distrivia={etat:{blob:JSON.stringify(st),rev:5}}; localStorage.setItem('__fakefs__',JSON.stringify(f));
          await firebase.auth().createUserWithEmailAndPassword(window.__OWNER,'proprio123'); await firebase.auth().signOut(); }""")
        await s0.close()
        g = await ctx.new_page(); log.attach(g,"gestion"); await g.goto(url("gestion")); await owner_login(g); await g.wait_for_timeout(1500)
        mv = await g.evaluate("()=>S.stockMoves")
        chk("Reprise : solde d'ouverture créé pour le stock existant, quantités inchangées", len(mv)==1 and mv[0]["type"]=="ouverture" and mv[0]["qty"]==30 and await g.evaluate("()=>S.products[0].stock")==30, json.dumps(mv)[:120])
        # commande → livraison → annulation
        await g.evaluate("""async()=>{ S.orders.push({id:nid(),num:'CMD-'+String(S.orderSeq++).padStart(4,'0'),date:today(),clientId:4,payMode:'comptant',lines:[{productId:2,qty:8,price:5000}],status:'pending',delivered:false,payments:[]}); await save(); }""")
        r = await g.evaluate("()=>{ const p=S.products[0]; return {res:reservedQty(p), dispo:availableQty(p)}; }")
        chk("Réservé / disponible calculés sur les commandes non livrées", r=={"res":8,"dispo":22}, json.dumps(r))
        await g.evaluate("async()=>{ await deliverOrder(S.orders[0].id); }"); await g.wait_for_timeout(500)
        r = await g.evaluate("()=>({stock:S.products[0].stock, last:S.stockMoves.slice(-1)[0], res:reservedQty(S.products[0])})")
        chk("Livraison : stock 30 → 22 et mouvement « vente » tracé", r["stock"]==22 and r["last"]["type"]=="vente" and r["last"]["qty"]==-8 and r["last"]["ref"]=="CMD-0001" and r["res"]==0, json.dumps(r["last"]))
        await g.evaluate("()=>{ tab='products'; render(); }"); await g.wait_for_timeout(300)
        # inventaire
        await g.evaluate("()=>openInventory(2)"); await g.wait_for_timeout(300)
        await g.fill("#inv-qty","20"); await g.select_option("#inv-why","Casse / produit abîmé"); await g.click("#inv-ok"); await g.wait_for_timeout(800)
        r = await g.evaluate("()=>({stock:S.products[0].stock, last:S.stockMoves.filter(m=>m.qty).slice(-1)[0]})")
        chk("Inventaire : écart -2 enregistré avec motif", r["stock"]==20 and r["last"]["type"]=="inventaire" and r["last"]["qty"]==-2 and "Casse" in r["last"]["note"], json.dumps(r["last"]))
        # entrepôt + transfert
        await g.fill("#wh-new","Dépôt Pikine"); await g.click("#wh-add"); await g.wait_for_timeout(700)
        chk("Entrepôts : second entrepôt créé", await g.evaluate("()=>warehouses().length")==2)
        await g.evaluate("()=>openTransfer(2)"); await g.wait_for_timeout(300)
        await g.fill("#tr-qty","5"); await g.click("#tr-ok"); await g.wait_for_timeout(800)
        r = await g.evaluate("()=>({stock:S.products[0].stock, wh:stockByWh(S.products[0])})")
        chk("Transfert : 5 vers Pikine, stock total inchangé (20)", r["stock"]==20 and r["wh"].get("principal")==15 and r["wh"].get("depot-pikine")==5, json.dumps(r))
        # annulation d'une commande livrée → retour
        await g.evaluate("""async()=>{ const o=S.orders[0]; o.lines.forEach(l=>{ const p=S.products.find(p=>p.id===l.productId); if(p) stockMove(p, +l.qty, 'annulation', o.num, 'test'); }); o.status='cancelled'; o.delivered=false; await save(); }""")
        r = await g.evaluate("()=>({stock:S.products[0].stock, sum:Object.values(stockByWh(S.products[0])).reduce((a,b)=>a+b,0)})")
        chk("Cohérence : stock = somme des mouvements par entrepôt", r["stock"]==28 and r["sum"]==28, json.dumps(r))
        # produit créé par le formulaire avec stock initial
        await g.evaluate("()=>{ addOpen.products=true; tab='products'; render(); }"); await g.wait_for_timeout(300)
        await g.fill("#p-name","Serviettes"); await g.fill("#p-cost","1000"); await g.fill("#p-price","1500"); await g.fill("#p-stock","40")
        btn = await g.evaluate("()=>{ const b=[...document.querySelectorAll('button')].find(b=>/Ajouter le produit|Enregistrer le produit|Créer le produit/.test(b.textContent)); return b?b.id:null; }")
        if btn: await g.click("#"+btn); await g.wait_for_timeout(800)
        r = await g.evaluate("()=>{ const p=S.products.find(p=>p.name==='Serviettes'); return p?{stock:p.stock, mv:S.stockMoves.filter(m=>m.productId===p.id).map(m=>m.type+':'+m.qty)}:null; }")
        chk("Création produit : stock initial tracé (« creation »)", r and r["stock"]==40 and r["mv"]==["creation:40"], json.dumps(r))
        # fiche produit
        await g.evaluate("()=>{ goRecord('product', 2); }"); await g.wait_for_timeout(600)
        if await g.locator("[data-rectab='Stock']").count(): await g.click("[data-rectab='Stock']"); await g.wait_for_timeout(200)   # fiche en onglets
        txt = await g.evaluate("()=>document.querySelector('main').innerText")
        chk("Fiche produit : stock par entrepôt + journal des mouvements", "Dépôt Pikine" in txt and "Mouvements de stock" in txt and "Inventaire / ajustement" in txt)
        await g.screenshot(path=__import__("os").path.join(__import__("os").path.dirname(__import__("os").path.abspath(__file__)),"shots","gestion-fiche-produit.png"), full_page=True)
        # Workspace + persistance des blocs
        fs = await g.evaluate("()=>JSON.parse(localStorage.getItem('__fakefs__'))")
        chk("Stockage : mouvements enregistrés dans des blocs dédiés", any(k.startswith("stockMoves.") for k in fs.get("erp_shards",{})))
        # IndexedDB
        idb = await g.evaluate("""async()=>{ const v=await localStore.get(KEY+'-cache'); const inLS=!!window.localStorage.getItem(KEY+'-cache'); return {idb: !!v, ls: inLS}; }""")
        chk("Hors ligne : copie locale dans IndexedDB (plus dans localStorage)", idb["idb"] and not idb["ls"], json.dumps(idb))
        w = await ctx.new_page(); log.attach(w,"workspace"); await w.goto(url("workspace")); await w.wait_for_timeout(2500)
        chk("Workspace : lit les mouvements de stock", await w.evaluate("()=>(gestionState.stockMoves||[]).length")>=6)
        await w.evaluate("()=>{ view='decisions'; render(); }"); await w.wait_for_timeout(500)
        await w.fill("#dc-title","Remise 5 % restaurants dès 10 cartons"); await w.fill("#dc-why","Concurrence au Plateau"); await w.click("#dc-save"); await w.wait_for_timeout(1500)
        await w.fill("#dc-title","Remise 7 % restaurants dès 10 cartons"); await w.select_option("#dc-repl", index=1); await w.wait_for_timeout(1400); await w.click("#dc-save"); await w.wait_for_timeout(1500)
        d = await w.evaluate("()=>decisions().map(x=>[x.title,x.status])")
        chk("Décisions : enregistrée, puis remplacée sans être effacée", len(d)==2 and ["Remise 5 % restaurants dès 10 cartons","remplacée"] in d and ["Remise 7 % restaurants dès 10 cartons","en vigueur"] in d, json.dumps(d, ensure_ascii=False))
        await w.screenshot(path=__import__("os").path.join(__import__("os").path.dirname(__import__("os").path.abspath(__file__)),"shots","workspace-decisions.png"))
        # Portail : carnet d'adresses
        b2, ctx2 = await new_ctx(pw); p = await ctx2.new_page(); log.attach(p,"portail")
        await p.goto(url("portail")); await p.wait_for_timeout(300); await p.evaluate("(d)=>localStorage.setItem('__fakefs__', d)", json.dumps(fs)); await p.reload(); await p.wait_for_timeout(1500)
        await p.evaluate("()=>{ go('client-auth'); switchAuth('signup'); }"); await p.wait_for_timeout(300)
        await p.fill("#a-name","Awa"); await p.fill("#a-phone","+221771112233"); await p.fill("#a-email","awa@test.sn"); await p.fill("#a-pass","secret12")
        await p.evaluate("()=>doSignup('client')"); await p.wait_for_timeout(1500)
        await p.evaluate("()=>{ window.__fakeVerify('awa@test.sn'); return recheckVerified(); }"); await p.wait_for_timeout(600)
        await p.evaluate("()=>{ cart=[{name:'Gobelet',family:'R',qty:2}]; setTab('new'); }"); await p.wait_for_timeout(800)
        await p.fill("#o-zone","Plateau, rue 10 x 13"); await p.evaluate("async()=>{ await _doSubmitOrder(); }"); await p.wait_for_timeout(1200)
        await p.evaluate("()=>setTab('profile')"); await p.wait_for_timeout(800)
        chk("Portail : adresse mémorisée et visible dans le profil", "Plateau, rue 10 x 13" in await p.evaluate("()=>document.body.innerText"))
        await p.evaluate("()=>{ cart=[{name:'Gobelet',family:'R',qty:1}]; setTab('new'); }"); await p.wait_for_timeout(800)
        chk("Portail : adresse proposée à la commande suivante", await p.locator("#o-addr").count()==1 and "Plateau" in await p.input_value("#o-zone"))
        await b2.close(); await b.close()
    print("\n--- erreurs ---")
    for x in log.items:
        if "404" not in x[2] and "Auth" not in x[2] and "ERR_FAILED" not in x[2]: print(x[:3])
    print(f"\n{sum(ok for _,ok in R)}/{len(R)} réussis")
asyncio.run(main())
