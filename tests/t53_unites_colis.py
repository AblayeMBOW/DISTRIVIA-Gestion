"""Chantier 7 — unités et colis (24/12/2026) : vente à la pièce, au paquet et au carton, prix selon la quantité.
Commande, devis, caisse, achat, scan, livraison, retour, documents, Portail, changement d'unité avec ou sans historique.
Règle vérifiée partout : une commande déjà enregistrée ne change ni de quantité, ni de montant, ni de document.
Base de test isolée (faux Firebase, politique serveur réelle)."""
import asyncio, sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from harness import *
R = []
def chk(n, ok, d=""): R.append((n, bool(ok))); print("OK  " if ok else "FAIL", n, ("" if ok else d))
SHOTS = os.environ.get("DISTRIVIA_SHOTS")

SEED = r"""async()=>{
  const P=(name,stock,price,cost,x)=>{ const p=Object.assign({id:nid(),name,family:'Restauration',price,cost,stock:0,alert:1},x||{}); S.products.push(p); if(stock) stockMove(p,stock,'creation','','init'); return p.id; };
  const a=P('Gobelet carton 25cl (carton de 1000)',10,13000,9500,{barcode:'3017620422003',sku:'GOB-25'}), n=P('Serviettes (paquet de 50)',8,1500,900,{barcode:'036000291452'}), z=P('Boîte kraft simple',20,5000,3000);
  const c={id:nid(),matricule:nextMatricule(),name:'Restaurant Teranga',email:'teranga@example.test',dial:'+221',local:'771112233',tier:'detail',remise:0,customPrices:{},created:today(),zone:'Plateau'};
  const g={id:nid(),matricule:nextMatricule(),name:'Grossiste Sandaga',dial:'+221',local:'771112244',tier:'detail',remise:5,customPrices:{[a]:12000},created:today(),zone:'Sandaga'}; S.clients.push(c,g);
  const L=(o)=>Object.assign({id:nid(),num:'CMD-'+String(S.orderSeq++).padStart(4,'0'),date:today(),clientId:c.id,payMode:'comptant',dueDate:'',status:'pending',delivered:false,payments:[],createdBy:'test',tvaApplicable:false},o);
  const o1=L({lines:[{productId:a,qty:3,price:12500},{productId:z,qty:2,price:5000}]}), o2=L({lines:[{productId:a,qty:2,price:13000}]}); S.orders.push(o1,o2);
  const r=recordShipment(o1,{[a]:3,[z]:2},'Moussa'); if(r.err) throw new Error(r.err);
  const q={id:nid(),num:'DEV-0001',date:today(),validity:today(),clientId:c.id,lines:[{productId:a,qty:2,price:12000}],tvaApplicable:false,status:'en attente',createdBy:'test'}; S.quotes.push(q); S.quoteSeq=2;
  const s={id:nid(),name:'Fournisseur test',zone:'Chine',contact:'',cat:'',delay:0,terms:''}; S.suppliers.push(s);
  const pu={id:nid(),num:'ACH-0001',supplierId:s.id,ref:'',amount:47500,status:'Commandé',date:today(),by:'test',lines:[{productId:a,qty:5,cost:9500}],received:false,stockApplied:false}; S.purchases.push(pu); S.poSeq=2;
  await save(); render(); return {a,n,z,c:c.id,g:g.id,o1:o1.id,o2:o2.id,q:q.id,pu:pu.id,s:s.id};
}"""

async def main():
    serve(); log = Log()
    async with async_playwright() as pw:
        b, ctx = await new_ctx(pw)
        g = await ctx.new_page(); log.attach(g, "gestion"); E = g.evaluate
        g.on("dialog", lambda d: asyncio.create_task(d.accept()))
        await g.goto(url("gestion")); await owner_login(g)
        if await g.locator("#su-name").count():
            await g.fill("#su-name","Ablaye"); await g.fill("#su-login","ablaye"); await g.fill("#su-pass","test1234"); await g.fill("#su-pass2","test1234"); await g.click("#su-go"); await g.wait_for_timeout(1500)
        async def tab(t): await E(f"()=>{{ closeModal(); exitRecord(); tab='{t}'; render(); }}"); await g.wait_for_timeout(200)
        async def shot(n):
            if SHOTS: await g.wait_for_timeout(1900); await g.screenshot(path=os.path.join(SHOTS, n + ".png"))
        async def persisted(sec, i):
            return await E(f"""()=>{{ const f=JSON.parse(localStorage.getItem('__fakefs__')); for(const k of Object.keys(f.erp_shards)){{ if(!k.startsWith('{sec}.')) continue; const o=JSON.parse(f.erp_shards[k].items).find(x=>x.id==={i}); if(o) return o; }} return null; }}""")
        async def saved(): await g.wait_for_timeout(1300)
        I = await E(SEED); A, N, Z = I["a"], I["n"], I["z"]
        prod = lambda i: E(f"()=>S.products.find(p=>p.id==={i})")
        # photographie des documents AVANT : ils devront être identiques après
        DOC = "()=>S.orders.slice(0,2).map(o=>[JSON.stringify(o.lines),JSON.stringify(o.shipments||[]),orderTotal(o),orderReceiptHTML(o).replace(/Gobelet[^<]*/g,'G'),invoiceHTML(o).replace(/Gobelet[^<]*/g,'G'),clientInvoicesPayload(S.clients[0]).orders.map(x=>x.total)])"
        avant = json.dumps(await E(DOC))

        # ----- produit sans commande : la fiche change d'unité sur place -----
        await tab("products"); await E(f"()=>openPacks({N})"); await g.click("#pk-split")
        chk("Contenu et format devinés depuis le nom", await g.input_value("#sp-name") == "paquet de 50" and await g.input_value("#sp-size") == "50" and await g.input_value("#sp-price") == "30")
        await g.fill("#sp-price", "40"); await g.click("#sp-ok"); await saved()
        p = await prod(N)
        chk("Jamais vendu : même fiche, stock 8 paquets = 400 pièces", p["stock"] == 400 and p["unit"] == "pièce" and p["price"] == 40 and p["cost"] == 18 and p["packs"][0]["price"] == 1500 and p["packs"][0]["barcode"] == "036000291452" and p["defPack"] == p["packs"][0]["id"], json.dumps(p))
        chk("Valeur du stock inchangée", p["stock"] * p["cost"] == 8 * 900)
        chk("Changement d'unité enregistré côté serveur", (await persisted("products", N) or {}).get("stock") == 400)

        # ----- produit avec commandes : nouvelle fiche, l'ancienne garde son histoire -----
        await E(f"()=>openPacks({A})"); await g.click("#pk-split"); await shot("1-changer-unite")
        chk("Avertissement : commandes existantes non modifiées, réservations gardées", "ne sont pas modifiés" in await g.inner_text("#sp-sum") and "réservés" in await g.inner_text("#sp-sum"), await g.inner_text("#sp-sum"))
        await g.fill("#sp-price", "20"); await g.click("#sp-ok"); await saved()
        old = await prod(A); B = old["replacedBy"]; new = await prod(B); K = new["packs"][0]["id"]
        chk("Ancienne fiche fermée, 2 cartons gardés pour la commande à livrer", old["active"] is False and old["stock"] == 2 and not old["barcode"], json.dumps(old))
        chk("Nouvelle fiche : 5 cartons libres = 5000 pièces, code, référence et prix repris", new["stock"] == 5000 and new["packs"][0]["barcode"] == "3017620422003" and new["sku"] == "GOB-25" and new["packs"][0]["price"] == 13000 and new["cost"] == 9.5, json.dumps(new))
        chk("Anciennes commandes, livraisons, reçus et montants identiques", json.dumps(await E(DOC)) == avant)
        q = (await E(f"()=>S.quotes.find(q=>q.id==={I['q']})")); chk("Devis ouvert : même montant, dans la nouvelle fiche", q["lines"][0]["productId"] == B and q["lines"][0]["qty"] == 2000 and await E(f"()=>quoteTotal(S.quotes.find(q=>q.id==={I['q']}))") == 24000, json.dumps(q))
        chk("Prix négocié du grossiste suivi sur le carton", (await E(f"()=>S.clients.find(c=>c.id==={I['g']}).customPrices")) == {f"{B}:{K}": 12000})
        chk("Stock = somme des mouvements, sur les deux fiches", await E(f"()=>[{A},{B},{N}].every(i=>S.products.find(p=>p.id===i).stock===S.stockMoves.filter(m=>m.productId===i).reduce((a,m)=>a+m.qty,0))"))
        chk("Enregistré côté serveur (deux fiches)", (await persisted("products", A) or {}).get("active") is False and (await persisted("products", B) or {}).get("stock") == 5000)

        # ----- formats et prix selon la quantité, contrôles -----
        await E(f"()=>openPacks({B})"); await g.wait_for_timeout(100)
        await g.click("#pk-add"); await g.fill("#pk-n1", "paquet de 50"); await g.fill("#pk-s1", "1"); await g.fill("#pk-p1", "900"); await g.click("#pk-ok"); await g.wait_for_timeout(1300)
        chk("Contenu de 1 refusé", await g.get_attribute("#pk-s1", "aria-invalid") == "true")
        await g.fill("#pk-s1", "50"); await g.fill("#pk-b1", "3017620422003"); await g.click("#pk-ok"); await g.wait_for_timeout(1300)
        chk("Code-barres d'un autre format refusé", await g.get_attribute("#pk-b1", "aria-invalid") == "true")
        await g.fill("#pk-b1", "96385074")
        chk("Prix à la pièce et économie affichés", "18 F" in (await g.inner_text("[data-pknote='1']")).replace("\u202f", " ") and "−10 %" in await g.inner_text("[data-pknote='1']"), await g.inner_text("[data-pknote='1']"))
        await g.click("#pt-add"); await g.fill("[data-pti='0'] [data-pt=min]", "3"); await g.fill("[data-pti='0'] [data-pt=price]", "13500"); await g.click("#pk-ok"); await g.wait_for_timeout(1300)
        chk("Prix par quantité plus cher que le prix normal : refusé", await g.get_attribute("[data-pti='0'] [data-pt=price]", "aria-invalid") == "true")
        await g.fill("[data-pti='0'] [data-pt=price]", "12500"); await shot("2-formats-et-prix"); await g.click("#pk-ok"); await saved()
        new = await prod(B); P50 = next(k["id"] for k in new["packs"] if k["size"] == 50)
        chk("Deux formats et un prix par quantité enregistrés", len(new["packs"]) == 2 and new["tiers"] == [{"u": K, "min": 3, "price": 12500}] and new["defPack"] == K, json.dumps(new))
        chk("Historique lisible de la fiche", "paquet de 50" in await E(f"()=>historyHTML(S.products.find(p=>p.id==={B}))"))
        pf = lambda c, k, n: E(f"()=>{{ const p=S.products.find(p=>p.id==={B}); return priceFor(p, {c}, packOf(p,'{k}'), {n}).price; }}")
        G = f"S.clients.find(c=>c.id==={I['g']})"
        chk("Prix : carton 13 000, dès 3 : 12 500, pièce 20", [await pf("null", K, 1), await pf("null", K, 3), await pf("null", "", 1)] == [13000, 12500, 20])
        chk("Grossiste : prix négocié 12 000 gardé, remise 5 % sur la pièce", [await pf(G, K, 1), await pf(G, K, 5), await pf(G, "", 1)] == [12000, 12000, 19])
        await E(f"()=>goRecord('product',{B})"); await g.wait_for_timeout(300); await shot("3-fiche-produit")
        await tab("products"); await shot("8-liste-produits"); await E(f"()=>goRecord('product',{B})"); await g.wait_for_timeout(300)
        t = await g.inner_text(".recpage"); chk("Fiche produit : formats, disponible et stock lisibles", "paquet de 50" in t and "carton de 1000" in t and "dès 3" in t, t[:600])

        # ----- commande -----
        await tab("orders"); await g.click("#ord-new"); await g.click("#o-clientq"); await g.click(f"[data-vt-cli='{I['c']}']")
        await g.fill("#o-addsearch", new["name"]); await g.press("#o-addsearch", "Enter"); await g.wait_for_timeout(300)
        chk("Commande : le carton est proposé en premier", await g.input_value("[data-lpack='0']") == K and await g.input_value("[data-lqty='0']") == "1" and await g.input_value("[data-lprice='0']") == "13000")
        chk("Commande : prochain prix par quantité annoncé", "Dès 3" in await g.inner_text(".ln-hint"), await g.inner_text(".oform"))
        await g.fill("[data-lqty='0']", "3"); await g.press("[data-lqty='0']", "Tab"); await g.wait_for_timeout(200)
        chk("Commande : 3 cartons passent à 12 500", await g.input_value("[data-lprice='0']") == "12500")
        await g.fill("#o-addsearch", new["name"] + " — paquet de 50"); await g.press("#o-addsearch", "Enter"); await g.wait_for_timeout(300)
        await g.fill("[data-lqty='1']", "2"); await g.press("[data-lqty='1']", "Tab"); await g.wait_for_timeout(200)
        await g.select_option("[data-lpack='1']", ""); await g.wait_for_timeout(200)
        chk("Commande : passage à la pièce, 2 pièces à 20 F", await g.input_value("[data-lqty='1']") == "2" and await g.input_value("[data-lprice='1']") == "20")
        await g.select_option("[data-lpack='1']", P50); await g.wait_for_timeout(200)
        await g.fill("[data-lprice='1']", "850"); await g.press("[data-lprice='1']", "Tab"); await g.fill("[data-lqty='1']", "4"); await g.press("[data-lqty='1']", "Tab"); await g.wait_for_timeout(200)
        chk("Commande : un prix saisi à la main n'est pas remplacé", await g.input_value("[data-lprice='1']") == "850")
        await shot("4-commande"); await g.click("#o-save"); await saved()
        o3 = await E("()=>S.orders[S.orders.length-1]"); O3 = o3["id"]
        chk("Commande : total 3 × 12 500 + 4 × 850 = 40 900", await E(f"()=>orderTotal(S.orders.find(o=>o.id==={O3}))") == 40900 and [l["qty"] for l in o3["lines"]] == [3000, 200], json.dumps(o3["lines"]))
        chk("Commande : 3 200 pièces réservées, 1 800 disponibles", await E(f"()=>availableQty(S.products.find(p=>p.id==={B}))") == 1800)
        await tab("orders"); t = await g.inner_text(".olist"); chk("Liste : « 3× … (carton de 1000) »", "3× " in t and "(carton de 1000)" in t and "(paquet de 50)" in t, t[:400])
        html = await E(f"()=>orderReceiptHTML(S.orders.find(o=>o.id==={O3}))+invoiceHTML(S.orders.find(o=>o.id==={O3}))"); chk("Reçu et bon de commande : format, 3 et 12 500", "carton de 1000" in html and ">3</td>" in html and "12\u202f500 F" in html.replace("&nbsp;", " "))
        chk("Bons PDF créés", await E(f"()=>{{ const o=S.orders.find(o=>o.id==={O3}); return [pdfDeliveryNote({{...o,blNum:'BL-1'}}), pdfQuote(S.quotes[0])].every(d=>d.output('arraybuffer').byteLength>2000) && pdfLineName(o.lines[0],52).endsWith('(carton de 1000)'); }}"))

        # ----- livraison partielle par scan, retour -----
        await E(f"()=>openDelivery({O3})"); await g.click("#dl-scan"); await g.wait_for_timeout(200)
        async def code(c): await g.fill("#scan-code", c); await g.press("#scan-code", "Enter"); await g.wait_for_timeout(150)
        await code("3017620422003"); await code("3017620422003"); await code("96385074")
        chk("Préparation : le code du carton compte 1000, celui du paquet 50", await E("()=>SCAN.lines[0].qty") == 2050, await g.inner_text("#scan-msg"))
        await code("3017620422003"); await code("3017620422003")
        chk("Préparation : un carton de trop est refusé", await E("()=>SCAN.lines[0].qty") == 3050 and "manque que" in await g.inner_text("#scan-msg"), await g.inner_text("#scan-msg"))
        for _ in range(3): await code("96385074")
        await g.click("[data-sc=ok]"); await g.wait_for_timeout(300); await remettre(g); await saved()
        chk("Livraison : 3 200 pièces sorties, commande livrée", (await prod(B))["stock"] == 1800 and await E(f"()=>S.orders.find(o=>o.id==={O3}).delivered"))
        await E(f"()=>openReturn({O3})"); await g.fill("[data-rti='0']", "1500"); await g.fill("#rt-reason", "Carton abîmé"); await g.click("#rt-ok"); await saved()
        chk("Retour d'un carton et demi : avoir 18 750, stock rendu", await E(f"()=>orderReturned(S.orders.find(o=>o.id==={O3}))") == 18750 and (await prod(B))["stock"] == 3300)
        # retours en plusieurs fois d'un prix qui ne tombe pas juste : la somme des avoirs = le montant de la ligne
        s3 = await E(f"""()=>{{ const l={{productId:{B},qty:3,price:1000/3,pack:{{id:'x',name:'lot de 3',size:3}}}}, o={{lines:[l],returns:[]}}; let t=0; for(let i=0;i<3;i++){{ const d=lineReturned(o,0), a=Math.round((d+1)*l.price)-Math.round(d*l.price); t+=a; o.returns.push({{amount:a,lines:[{{i:0,qty:1}}]}}); }} return [t, orderTotal(o)]; }}""")
        chk("Prix non divisible : trois retours d'une pièce soldent exactement 1 000 F", s3 == [1000, 0], str(s3))

        # ----- devis converti -----
        await tab("quotes"); await E(f"()=>convertQuoteToOrder({I['q']})"); await g.wait_for_timeout(200); await g.click("#cf-yes"); await saved()
        o4 = await E("()=>S.orders[S.orders.length-1]"); chk("Devis converti : 2 cartons à 12 000 gardés", o4["lines"][0]["pack"]["size"] == 1000 and await E("()=>orderTotal(S.orders[S.orders.length-1])") == 24000, json.dumps(o4["lines"]))

        # ----- achat : réception en cartons, coût moyen à la pièce -----
        pu = await E(f"()=>S.purchases.find(p=>p.id==={I['pu']})"); chk("Achat en attente converti : 5 cartons, 47 500 F", pu["lines"][0]["qty"] == 5000 and pu["lines"][0]["cost"] * 5000 == 47500 and pu["lines"][0]["productId"] == B, json.dumps(pu))
        await tab("suppliers"); await g.click(f"[data-rcvpu='{I['pu']}']"); await g.wait_for_timeout(200); await g.click("#rc-ok"); await saved()
        chk("Réception : + 5 000 pièces, coût moyen 9,5 F conservé", (await prod(B))["stock"] == 8300 and (await prod(B))["cost"] == 9.5, json.dumps(await prod(B)))
        await tab("suppliers"); await g.click(".ord-head [data-ach='nouveau']"); await g.wait_for_timeout(200); await g.click("#pu-prod"); await g.click(f"#pu-drop [data-ach='prod:{B}']"); await g.wait_for_timeout(200)
        chk("Achat : saisi au carton, coût du carton proposé", await g.input_value("[data-pl-pack='0']") == K and await g.input_value("[data-pl-cost='0']") == "9500", await g.input_value("[data-pl-cost='0']"))
        await g.fill("[data-pl-qty='0']", "2"); await g.press("[data-pl-qty='0']", "Tab"); await g.fill("[data-pl-cost='0']", "10000"); await g.press("[data-pl-cost='0']", "Tab"); await g.wait_for_timeout(200); await g.select_option("#pu-status", "Reçu"); await g.click("#pu-add"); await saved()
        p = await prod(B); chk("Achat reçu : 2 cartons à 10 000, montant 20 000, coût moyen avec décimales", p["stock"] == 10300 and 9.5 < p["cost"] < 9.7 and p["cost"] != int(p["cost"]) and await E("()=>S.purchases[S.purchases.length-1].amount") == 20000, json.dumps(p))

        # ----- caisse -----
        await E("()=>openPOS()"); await g.wait_for_timeout(300)
        if await g.locator("#cs-open").count() == 0 and await g.locator("#pos-root").count() == 0:
            btn = g.locator("#modal .btn.b, #modal .btn").last; await btn.click(); await g.wait_for_timeout(600)
        if await g.locator("#pos-root").count() == 0:
            await E("()=>{ closeModal(); posState={ clientId:null, lines:[], q:'', fam:'', method:'Espèces', paid:null, view:'products' }; openModal('<div id=\"pos-root\"></div>'); posRender(); }")
        await g.click(f"[data-padd='{B}']"); await g.wait_for_timeout(100)
        await g.fill("[data-pqv='0']", "3"); await g.press("[data-pqv='0']", "Tab"); await g.wait_for_timeout(200)
        await g.click(f"[data-padd='{N}']"); await g.wait_for_timeout(150); await g.select_option("[data-ppk='1']", ""); await g.wait_for_timeout(150)
        await g.fill("[data-pqv='1']", "7"); await g.press("[data-pqv='1']", "Tab"); await g.wait_for_timeout(1300)
        chk("Caisse : 3 cartons à 12 500 + 7 serviettes à 40 = 37 780", await E("()=>posTotal()") == 37780, await g.inner_text(".pos-r"))
        await shot("5-caisse"); await g.click("#pos-go"); await saved()
        o5 = await E("()=>S.orders[S.orders.length-1]"); chk("Vente enregistrée et payée, stock sorti", await E("()=>orderDue(S.orders[S.orders.length-1])") == 0 and [l["qty"] for l in o5["lines"]] == [3000, 7] and (await prod(N))["stock"] == 393 and (await prod(B))["stock"] == 7300, json.dumps(o5))
        chk("Ticket WhatsApp et alertes : pas de fausse remise", not [a for a in await E("()=>distriviaAlerts(S,today()).map(a=>a.title+' '+a.detail)") if "remise(s)" in a and "Serviettes" in a])

        # ----- scan de réception, inventaire, association, étiquettes -----
        await E("()=>{ closeModal(); openScan('recv'); }"); await code("3017620422003"); await code("96385074")
        chk("Réception par scan : 1 carton + 1 paquet = 1 050", await E("()=>SCAN.lines[0].qty") == 1050 and "1 carton de 1000 + 1 paquet de 50" in await g.inner_text("#scan-body"), await g.inner_text("#scan-body"))
        await code(new["name"] + " — carton de 1000"); chk("Format choisi par son nom", await E("()=>SCAN.lines[0].qty") == 2050)
        await E("()=>{ SCAN.lines=[]; scanClose(); openLabels(); }"); await g.wait_for_timeout(200)
        chk("Étiquettes : une ligne par format", await g.locator(f"[data-lb='{B}:{K}']").count() == 1 and await g.locator(f"[data-lb='{B}:{P50}']").count() == 1)
        await g.click("#lb-gen"); await g.wait_for_timeout(150); await g.click("#cf-yes"); await saved()
        codes = await E("()=>S.products.filter(p=>p.active!==false).flatMap(p=>[p.barcode,...packsOf(p).map(k=>k.barcode)])")
        chk("Codes internes : tous remplis, tous différents, valides", all(codes) and len(set(codes)) == len(codes) and await E("(L)=>L.every(bcValid)", codes), json.dumps(codes))

        # ----- Portail -----
        cat = await E("()=>buildPublicCatalog().products"); cb = next(x for x in cat if x["id"] == B)
        chk("Portail : ancienne fiche retirée, carton publié avec son prix et son stock", A not in [x["id"] for x in cat] and cb["price"] == 13000 and cb["unit"] == "carton de 1000" and cb["stock"] == 7, json.dumps(cb))
        chk("Portail : formats et prix par quantité publiés, jamais le coût", len(cb["packs"]) == 3 and cb["tiers"][0]["price"] == 12500 and "cost" not in json.dumps(cat))
        cz = next(x for x in cat if x["id"] == Z); chk("Portail : un produit simple est publié comme avant", set(cz) <= {"id","name","family","price","img","stock","promoPct","promoPrice","barcode"} and cz["price"] == 5000, json.dumps(cz))
        w = await E(f"""()=>webOrderLines({{items:[{{name:'x',productId:{A},qty:2}},{{name:'y',productId:{B},qty:3}},{{name:'y',productId:{B},qty:10,packId:''}},{{name:'Boîte kraft simple',qty:1}}]}}, S.clients[0]).lines.map(l=>[l.productId,l.qty,lineAmt(l)])""")
        chk("Commande du Portail : ancien produit redirigé, 2 et 3 cartons, 10 pièces", w == [[B, 2000, 26000], [B, 3000, 37500], [B, 10, 200], [Z, 1, 5000]], json.dumps(w))
        pl = await E(f"()=>clientInvoicesPayload(S.clients.find(c=>c.id==={I['c']})).orders.find(o=>o.num==='{o3['num']}').lines")
        chk("Portail : le client lit 3 cartons à 12 500 ; seul le format affiché se recommande", pl[0]["qty"] == 3 and pl[0]["price"] == 12500 and pl[0]["productId"] == B and "productId" not in pl[1] and "paquet de 50" in pl[1]["name"], json.dumps(pl))
        chk("Portail : prix négocié du carton transmis", (await E(f"()=>clientPricingPayload({G}).customPrices")) == {str(B): 12000})
        neg = await E(f"()=>{{ webDevis=[{{_id:'n1',kind:'nego',status:'new',client_name:'Restaurant Teranga',items:[{{name:{json.dumps(new['name'])},productId:{B},qty:4,estPrice:11800}}],note:''}}]; openNegoDialog('n1'); return document.getElementById('modal').innerText; }}")
        await g.fill("#ng-price", "11800"); await g.click("#ng-accept"); await saved()
        chk("Négociation : prix accordé au carton, pas à la pièce", (await E(f"()=>S.clients.find(c=>c.id==={I['c']}).customPrices")) == {f"{B}:{K}": 11800}, neg[:300])

        # ----- écrans : aucune erreur, exports, ancienne fiche -----
        rows = await E("()=>tariffGridRows().body.map(r=>r.join('|'))"); chk("Grille tarifaire : formats et prix dès 3", any("carton de 1000, dès 3" in r for r in rows) and any("— pièce" in r for r in rows), json.dumps(rows))
        await E(f"()=>goRecord('product',{A})"); await g.wait_for_timeout(300); t = await g.inner_text(".recpage"); chk("Ancienne fiche : fermée, lien vers la nouvelle", "fermée à la vente" in t.lower() and "Nouvelle fiche" in t, t[:300])
        await E(f"()=>{{ const o=S.orders.find(o=>o.id==={I['o2']}); o.status='cancelled'; o.cancelReason='test'; }}"); await E(f"()=>closedStockToNew({A})"); await saved()
        chk("Commande annulée : ses 2 cartons passent dans la nouvelle fiche", (await prod(A))["stock"] == 0 and (await prod(B))["stock"] == 9300)
        await E(f"()=>{{ const o=S.orders.find(o=>o.id==={I['o2']}); o.status='pending'; delete o.cancelReason; }}")
        apres = json.loads(json.dumps(await E(DOC))); ref = json.loads(avant)
        chk("À la fin : anciennes commandes toujours identiques", [x[:5] for x in apres] == [x[:5] for x in ref])
        for t in ["dash","orders","products","quotes","clients","cash","logistics","suppliers","reports","monitoring","control","accounting"]:
            await tab(t); await g.wait_for_timeout(150)
        chk("Écrans parcourus sans « NaN » ni « undefined »", not await E("()=>/NaN|undefined/.test(document.body.innerText)"))

        # ----- téléphone -----
        await E("()=>{ closeModal(); exitRecord(); }"); await g.set_viewport_size({"width": 390, "height": 844}); await g.reload(); await g.wait_for_timeout(2500)
        if await g.locator("#sl-go").count(): await owner_login(g)
        await E(f"()=>openPacks({B})"); await g.wait_for_timeout(300); await shot("6-formats-telephone")
        chk("Téléphone : fenêtre des formats sans débordement", await E("()=>{ const m=document.querySelector('#modal .modal'); return m.scrollWidth<=m.clientWidth+1 && m.getBoundingClientRect().right<=innerWidth+1; }"))
        await E("()=>{ closeModal(); draft=null; editOrder=null; orderFormOpen=true; tab='orders'; render(); }"); await g.wait_for_timeout(200)
        await g.fill("#o-addsearch", new["name"]); await g.press("#o-addsearch", "Enter"); await g.wait_for_timeout(300); await g.locator(".oform .lines").scroll_into_view_if_needed(); await shot("7-commande-telephone")
        chk("Téléphone : commande sans débordement", await E("()=>document.documentElement.scrollWidth<=innerWidth+1"), str(await E("()=>document.documentElement.scrollWidth")))
        errs = [x for x in log.items if x[1] == "pageerror"]
        chk("Aucune erreur JavaScript", not errs, str(errs[:5]))
        await b.close()
    ko = [n for n, ok in R if not ok]
    print(f"\n{len(R)-len(ko)}/{len(R)} réussis"); print("échecs:", len(ko))
asyncio.run(main())
