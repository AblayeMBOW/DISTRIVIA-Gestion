"""Portail : choix du format (pièce, paquet, carton) et prix selon la quantité (24/12/2026).
Bout en bout avec Gestion : mêmes prix au franc près des deux côtés, stock commun aux formats, panier, commande, devis, renouvellement,
catalogue sans formats ou publié par une version antérieure de Gestion, 360 à 1440 px. Faux Firebase : aucune donnée réelle."""
import asyncio, sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from harness import *
R = []
def chk(n, ok, d=""): R.append((n, bool(ok))); print("OK  " if ok else "FAIL", n, "" if ok else d)
N = lambda s: s.replace("\u202f", " ").replace("\xa0", " ")
SHOTS = os.environ.get("DISTRIVIA_SHOTS")
SEED = r"""async()=>{
  const P=(name,stock,price,cost,x)=>{ const p=Object.assign({id:nid(),name,family:'Restauration & take-away',price,cost,stock:0,alert:1},x||{}); S.products.push(p); if(stock) stockMove(p,stock,'creation','','init'); return p.id; };
  const a=P('Gobelet carton 25cl',3450,20,9,{unit:'pièce',sku:'GOB-25',packs:[{id:'pq',name:'paquet de 50',size:50,price:900},{id:'ct',name:'carton de 1000',size:1000,price:13000}],defPack:'ct',tiers:[{u:'ct',min:3,price:12500},{u:'pq',min:5,price:850},{u:'pq',min:10,price:800}]});
  const n=P('Serviettes blanches',40,1500,900,{unit:'paquet',tiers:[{u:'',min:10,price:1300}]});
  const z=P('Boîte kraft simple',20,5000,3000), e=P('Couvert bambou',300,60,20,{unit:'pièce',packs:[{id:'ct',name:'carton',size:500,price:25000}],defPack:'ct'});
  const C=(name,email,x)=>{ const c=Object.assign({id:nid(),matricule:nextMatricule(),name,email,dial:'+221',local:'771112233',tier:'detail',remise:0,customPrices:{},created:today(),zone:'Plateau'},x||{}); S.clients.push(c); return c.id; };
  const ids={ awa:C('Awa Traiteur','awa@test.sn'), rem:C('Remise Dakar','rem@test.sn',{remise:5}), neg:C('Nego Carton','neg@test.sn',{remise:5,customPrices:{[a+':ct']:12000,[z]:4500}}), bas:C('Nego Base','bas@test.sn',{customPrices:{[a]:12}}) };
  const o={id:nid(),num:'CMD-'+String(S.orderSeq++).padStart(4,'0'),date:today(),clientId:ids.awa,payMode:'comptant',dueDate:'',status:'pending',delivered:false,payments:[],createdBy:'test',tvaApplicable:false,
    lines:[{productId:a,qty:100,price:18,pack:{id:'pq',name:'paquet de 50',size:50}},{productId:a,qty:1000,price:13,pack:{id:'ct',name:'carton de 1000',size:1000}},{productId:a,qty:7,price:20}]}; S.orders.push(o);
  await save(); return Object.assign({a,n,z,e},ids);
}"""
GRID = "[['a','',[1,2,49]],['a','pq',[1,4,5,9,10,20]],['a','ct',[1,2,3]],['n','',[1,9,10]],['z','',[1,5]],['e','',[1]],['e','ct',[1,2]]]"
SET = "(f)=>{ const d=JSON.parse(localStorage.getItem('__fakefs__')); (new Function('d',f))(d); localStorage.setItem('__fakefs__',JSON.stringify(d)); }"
NEW = "(t)=>Object.values((JSON.parse(localStorage.getItem('__fakefs__'))||{})[t]||{}).filter(o=>o.status==='new')"
COMPTE = """([mail,uid])=>{ const a=JSON.parse(localStorage.getItem('__fakeauth__')||'{}'); a[mail]={uid,pass:'secret12',verified:true,name:uid}; localStorage.setItem('__fakeauth__',JSON.stringify(a));
 const db=JSON.parse(localStorage.getItem('__fakefs__')||'{}'); (db.portal_clients=db.portal_clients||{})[uid]={uid,name:uid,email:mail,phone:'+221 77 111 22 33',details:{zone:'Médina'},kind:'client'}; localStorage.setItem('__fakefs__',JSON.stringify(db)); }"""

async def connexion(p, mail):
    await p.evaluate("()=>{ if(session) logout(); go('client-auth'); switchAuth('login'); }"); await p.fill("#a-email", mail); await p.fill("#a-pass", "secret12"); await p.keyboard.press("Enter")
    await p.wait_for_function("()=>view==='client'"); await p.wait_for_function("()=>myPricing!==null"); await p.wait_for_timeout(400)

async def campagne(pw, mob, log):
    T = "Téléphone : " if mob else "Ordinateur : "
    b, ctx = await new_ctx(pw); g = await ctx.new_page(); log.attach(g, "gestion"); g.on("dialog", lambda d: asyncio.create_task(d.accept()))
    await g.goto(url("gestion")); await owner_login(g)
    if await g.locator("#su-name").count():
        await g.fill("#su-name","Ablaye"); await g.fill("#su-login","ablaye"); await g.fill("#su-pass","test1234"); await g.fill("#su-pass2","test1234"); await g.click("#su-go"); await g.wait_for_timeout(1500)
    I = await g.evaluate(SEED); A, Z, E_ = I["a"], I["z"], I["e"]
    await until(lambda: g.evaluate("()=>{ const f=JSON.parse(localStorage.getItem('__fakefs__')); return !!(f.portal_public&&f.portal_public.catalog&&f.portal_public.catalog.products.length>=4&&Object.values(f.portal_clientdata||{}).filter(x=>x.pricing).length>=4); }"))
    fs = json.dumps(await g.evaluate("()=>localStorage.getItem('__fakefs__')"))
    if mob:                                              # un vrai contexte de téléphone, avec les données publiées par Gestion
        b2, c2 = await new_ctx(pw, mobile=True); p = await c2.new_page(); await p.goto(url("portail")); await p.evaluate(f"()=>localStorage.setItem('__fakefs__',{fs})")
    else: b2 = None; p = await ctx.new_page(); await p.goto(url("portail"))
    log.attach(p, "portail"); P = p.evaluate
    async def shot(n):
        if SHOTS: await p.wait_for_timeout(250); await p.screenshot(path=os.path.join(SHOTS, ("tel-" if mob else "ordi-") + n + ".png"))
    async def cart(): return await P("()=>cart.map(l=>[l.name,l.packId==null?null:l.packId,l.qty])")
    for m, u in (("awa@test.sn","uAwa"),("rem@test.sn","uRem"),("neg@test.sn","uNeg"),("bas@test.sn","uBas")): await P(COMPTE, [m, u])
    await p.reload(); await p.wait_for_function("()=>catalogLoaded"); await p.wait_for_timeout(300)

    # ----- carte et fiche, sans compte -----
    await P("()=>srGo('')"); await p.wait_for_timeout(300); card = p.locator(f"[data-card='{A}']"); S = N(await card.inner_text())
    chk(T+"carte : format proposé en premier, son prix et le prix par quantité", "Carton de 1000" in S and "13 000 F / carton" in S and "Dès 3 : 12 500 F" in S, S)
    chk(T+"carte : trois formats au choix, aucun sur un produit simple", await card.locator("[data-fmt]").all_inner_texts() == ["Pièce","Paquet","Carton"] and await p.locator(f"[data-card='{Z}'] [data-fmt]").count() == 0)
    await shot("1-catalogue")
    await card.locator("[data-fmt='pq']").click(); S = N(await card.inner_text())
    chk(T+"carte : paquet choisi sur place, prix et libellé suivent", "900 F / paquet" in S and "Paquet de 50" in S and await card.locator("[data-fmt='pq']").get_attribute("aria-pressed") == "true", S)
    await card.locator(".prod-add").click(); await p.wait_for_timeout(100); chk(T+"carte : le paquet est ajouté, pas le carton", await cart() == [["Gobelet carton 25cl","pq",1]], str(await cart()))
    await card.locator("[data-fmt='']").click(); chk(T+"carte : la pièce a sa propre quantité", await card.locator(".prod-add").count() == 1 and "20 F / pièce" in N(await card.inner_text()))
    await P(f"()=>openProduct('{A}')"); await p.wait_for_timeout(200)
    await p.click(".pd-info [data-fmt='ct']"); S = N(await p.inner_text("#pd-root"))
    chk(T+"fiche : prix par pièce de chaque format", "13 F / pièce" in S and "18 F / pièce" in S, S[:600])
    chk(T+"fiche : stock commun, 3 cartons moins 1 paquet", "Plus que 3" in S and await P("()=>pdMax(pdCur(pdId))") == 3, S[:600])
    await p.fill("#pd-qty", "3"); await p.keyboard.press("Enter"); await p.wait_for_timeout(120); S = N(await p.inner_text("#pd-root"))
    chk(T+"fiche : 3 cartons au prix de quantité", "Prix dès 3" in S and "37 500 F" in S, S[:700]); await shot("2-fiche")
    await p.click(".pd-info [data-fmt='pq']"); await p.wait_for_timeout(60)
    await p.click(".pd-tiers [data-pdtier='9']"); await p.wait_for_timeout(100); S = N(await p.inner_text("#pd-root"))
    chk(T+"fiche : seuil touché, le paquet déjà au panier est compté", await p.input_value("#pd-qty") == "9" and "800 F" in S and "Prix dès 10" in S, S[:700])
    await p.locator("[data-pdadd]:visible").first.click(); await p.wait_for_timeout(100); chk(T+"fiche : ajout dans la même ligne", await cart() == [["Gobelet carton 25cl","pq",10]], str(await cart()))
    chk(T+"stock commun : 3450 pièces moins 10 paquets, il reste 2 cartons et 59 paquets", await P(f"()=>[pdMax(fv(pdFind('{A}'),'ct')),pdMax(fv(pdFind('{A}'),'pq')),pdMax(fv(pdFind('{A}'),''))]") == [2, 59, 2950])
    chk(T+"recherche par le nom d'un format", await P(f"()=>srSearch('paquet de 50').items.some(p=>p.id==={A})"))

    # ----- mêmes prix que Gestion, au franc près -----
    for m, k in (("awa@test.sn","awa"),("rem@test.sn","rem"),("neg@test.sn","neg"),("bas@test.sn","bas")):
        await connexion(p, m); cid = I[k]
        po = await P(f"(I)=>{GRID}.map(([p,f,Q])=>Q.map(q=>unitPriceFor(fv(pdFind(I[p]),pdFind(I[p]).packs&&fmts(pdFind(I[p])).length?f:undefined),q)))", I)
        ge = await g.evaluate(f"(I)=>{GRID}.map(([p,f,Q])=>Q.map(q=>{{ const x=S.products.find(y=>y.id===I[p]); return priceFor(x,S.clients.find(c=>c.id==={cid}),packOf(x,f),q).price; }}))", I)
        chk(T+f"{k} : 20 prix identiques dans Gestion et le Portail", po == ge, f"{po} / {ge}")
    chk(T+"mes tarifs : une ligne par format", (await P("()=>{ const d=document.createElement('div'); d.innerHTML=myPricesHTML(); return d.textContent; }")).count("Gobelet carton 25cl") == 3)

    # ----- panier -----
    await connexion(p, "awa@test.sn"); await P(f"()=>{{ cart=[]; cartSave(); cartPut(fv(pdFind('{A}'),'ct'),2); cartPut(fv(pdFind('{A}'),'pq'),4); cartPut(pdFind('{Z}'),2); go('client'); setTab('new'); }}"); await p.wait_for_timeout(500)
    await P("()=>ckSetQty(1,'10')"); await p.wait_for_timeout(100); S = N(await p.inner_text("#ck-lines"))
    chk(T+"panier : 10 paquets ne laissent que 2 cartons, le seuil de 3 n'est pas proposé en un appui", "Dès 3 : 12 500 F" in S and await p.locator("[data-cktier]").count() == 0, S)
    await P("()=>ckSetQty(1,'4')"); await p.wait_for_timeout(100)
    await p.click("[data-cktier='1|5']"); await p.wait_for_timeout(150); S = N(await p.inner_text("#ck-lines")); chk(T+"panier : « Passer à 5 » applique le prix", "4 250 F" in S and "Prix dès 5" in S, S); await shot("3-panier")
    await p.select_option("[data-ckfmt='1']", label="Carton de 1000"); await p.wait_for_timeout(150)
    chk(T+"panier : même format deux fois, une seule ligne bornée au stock", (await cart())[0] == ["Gobelet carton 25cl","ct",3] and len(await cart()) == 2 and "Quantité ajustée" in await p.inner_text("#ck-lines"), str(await cart()))
    await p.select_option("[data-ckfmt='0']", label="Pièce"); await p.wait_for_timeout(150); chk(T+"panier : carton changé en pièce, quantité gardée", (await cart())[0] == ["Gobelet carton 25cl","",3], str(await cart()))
    await P("()=>{ cart[0].qty=3000; cart.push({name:cart[0].name,family:'',qty:1,packId:'ct',fmt:'carton de 1000'}); cartSave(); ckRefresh(); }"); await p.wait_for_timeout(100)
    chk(T+"panier : formats cumulés au-delà du stock, envoi bloqué", await p.locator("#ck-order").is_disabled() and "Stock insuffisant : 0" in await p.inner_text("#ck-lines"))
    for w in ([360, 390] if mob else [768, 1024, 1440]):
        await p.set_viewport_size({"width": w, "height": 844 if mob else 900}); await p.wait_for_timeout(200); q = []
        for v in ("go('client');setTab('new')", "srGo('')", f"openProduct('{A}')"):
            await P(f"()=>{{ {v}; }}"); await p.wait_for_timeout(250); q.append(await P("()=>document.documentElement.scrollWidth-innerWidth"))
        chk(T+f"{w} px : aucun débordement (panier, catalogue, fiche)", max(q) <= 1, str(q))

    # ----- commande et devis reçus par Gestion -----
    await P(f"()=>{{ cart=[]; cartSave(); cartPut(fv(pdFind('{A}'),'ct'),1); cartPut(fv(pdFind('{A}'),'pq'),10); cartPut(fv(pdFind('{A}'),''),30); cartPut(pdFind('{Z}'),1); go('client'); setTab('new'); }}"); await p.wait_for_timeout(400)
    await p.fill("#o-zone", "Plateau"); await P("()=>submitOrder()"); await p.wait_for_timeout(600); await shot("4-confirmation"); await p.locator("#modal .btn", has_text="Envoyer").last.click()
    O = await until(lambda: P(NEW, "portal_orders")); o = O[0]
    chk(T+"commande : format exact sur chaque article", [(i["productId"], i.get("packId"), i["qty"], i["estPrice"]) for i in o["items"]] == [(A,"ct",1,13000),(A,"pq",10,800),(A,"",30,20),(Z,None,1,5000)] and "(paquet de 50)" in o["items"][1]["name"], json.dumps(o["items"]))
    r = await g.evaluate("(o)=>{ const c=findWebClient(o), L=webOrderLines(o,c).lines; return { t:L.reduce((a,l)=>a+lineAmt(l),0), u:L.map(l=>[l.productId,l.qty]) }; }", o)
    chk(T+"Gestion : mêmes quantités, même total que le client", r["t"] == o["estTotal"] == 26600 and r["u"] == [[A,1000],[A,500],[A,30],[Z,1]], f"{r} {o['estTotal']}")
    await P(f"()=>{{ closeModal(); cart=[]; cartPut(fv(pdFind('{A}'),'pq'),2); ckForm={{zone:'x'}}; return _doSubmitDevis(); }}"); d = (await P(NEW, "portal_devis"))[0]
    chk(T+"devis : format transmis", d["items"][0]["packId"] == "pq" and d["items"][0]["productId"] == A and d["estTotal"] == 1800, json.dumps(d))

    # ----- renouveler une commande saisie dans Gestion en trois formats -----
    k = await P("()=>Object.keys(_ordersCache).find(k=>k.startsWith('g:'))") or await P("async()=>{ await loadClientSnapshot(true); return Object.keys(_ordersCache).find(k=>k.startsWith('g:')); }")
    await P("(k)=>renewOpen(k)", k); await p.wait_for_function("()=>rn&&rn.ready"); await p.wait_for_timeout(200); S = N(await p.inner_text("#rn")); await shot("5-renouveler")
    chk(T+"renouveler : trois formats retrouvés, total juste", await P("()=>rnOrderLines().map(x=>[x.s.p.packId,x.s.q,x.s.pu])") == [["pq",2,900],["ct",1,13000],["",7,20]] and "14 940 F" in S, S)
    chk(T+"renouveler : sans les nouveaux champs, le nom suffit", await P("()=>rnProd({name:'Gobelet carton 25cl (paquet de 50)'}).packId==='pq' && rnProd({name:'Gobelet carton 25cl (pièce)'}).packId===''"))
    await p.click("[data-rn='cart']"); await p.wait_for_timeout(300); chk(T+"renouveler : mis au panier dans les mêmes formats", [x[1:] for x in await cart()] == [["pq",2],["ct",1],["",7]], str(await cart()))

    # ----- le catalogue change -----
    await P(SET, "d.portal_public.catalog.products.forEach(p=>{ if(p.packs&&p.packs.length===3){ p.packs=p.packs.filter(k=>k.id!=='pq'); } })"); await P("()=>loadCatalog(true).then(ckRefresh)"); await p.wait_for_timeout(300)
    chk(T+"format retiré : ligne signalée, envoi bloqué, autre format proposé", "Ce format n'est plus proposé" in await p.inner_text("#ck-lines") and await p.locator("#ck-order").is_disabled() and await P("()=>rnLine.length===1&&rnProd({name:'Gobelet carton 25cl',productId:%d,packId:'pq'})===null" % A))
    await p.select_option("[data-ckfmt='0']", label="Pièce"); await p.wait_for_timeout(150); chk(T+"format retiré : remplacé par la pièce, lignes réunies", [x[1:] for x in await cart()] in ([["",9],["ct",1]], [["ct",1],["",9]]), str(await cart()))
    await P("()=>{ cart=[{name:'Gobelet carton 25cl',family:'',qty:2}]; ckRefresh(); }"); await p.wait_for_timeout(200)
    chk(T+"ancien panier sans format : format affiché, vérification demandée", "Vérifiez le format" in await p.inner_text("#ck-lines") and (await cart())[0][1] == "ct")
    await P(SET, "d.portal_public.catalog.products.forEach(p=>{ delete p.stockU; })"); await P("()=>loadCatalog(true)")
    chk(T+"Gestion sans stock exact : seulement les cartons entiers, jamais plus", await P(f"()=>[fv(pdFind('{A}'),'').stock,fv(pdFind('{A}'),'ct').stock]") == [3000, 3])
    await P(SET, "d.portal_public.catalog.products.forEach(p=>{ if(p.packs){ p.stock=0; p.stockU=120; } })"); await P("()=>loadCatalog(true)"); await P("()=>{ for(const k in fmtSel) delete fmtSel[k]; srGo(''); }"); await p.wait_for_timeout(200)
    S = N(await p.locator(f"[data-card='{A}']").inner_text()); chk(T+"plus de carton entier : la carte propose la pièce, pas une rupture", "20 F / pièce" in S and "Rupture" not in S, S)
    await P(SET, "d.portal_public.catalog.products.forEach(p=>{ delete p.packs; delete p.tiers; delete p.defPack; delete p.stockU; p.stock=5; })"); await P("()=>loadCatalog(true).then(()=>srGo(''))"); await p.wait_for_timeout(200)
    chk(T+"catalogue sans formats : aucun choix affiché", await p.locator("[data-fmt]").count() == 0 and await P("()=>typeof catCardHTML(catalogProducts[0])==='string'"))
    if b2: await b2.close()
    await b.close()

async def main():
    serve(); log = Log()
    async with async_playwright() as pw: await asyncio.gather(campagne(pw, False, log), campagne(pw, True, log))
    err = [x for x in log.items if x[1] == "pageerror"]; chk("Aucune erreur JavaScript", not err, str(err[:3]))
    ko = [n for n, ok in R if not ok]; print(f"\n{len(R)-len(ko)}/{len(R)} réussis"); sys.exit(1 if ko else 0)
asyncio.run(main())
