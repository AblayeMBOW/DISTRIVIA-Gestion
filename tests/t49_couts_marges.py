"""Gestion : coûts d'achat, marges et valeur du stock dans Produits & Stock, la fiche produit (ordinateur et téléphone),
la fiche client, l'historique, la recherche, la logistique et les négociations, selon les droits.
Base isolée (faux Firebase) ; aucune donnée réelle. Prouve l'AFFICHAGE, pas un contrôle du serveur."""
import asyncio, sys, os, re
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from harness import *
R = []
def chk(n, ok, d=""): R.append((n, bool(ok))); print("OK  " if ok else "FAIL", n, ("" if ok else d))
# droits, puis ce qui doit être visible : cout (coût, marge unitaire), prix (valeur du stock), marge (marge totale)
PROFILS = { "livreur": (["orders_deliver", "logistics"], ""), "vendeur": (["orders_create", "clients_manage"], ""), "magasinier": (["stock_receive"], ""),
    "caissier": (["cash_view"], ""), "superviseur": (["monitoring"], ""), "acheteur": (["suppliers"], "cout"),
    "gestionnaire": (["products_manage"], "cout prix"), "comptable": (["accounting", "logistics"], "cout prix marge"), "controleur": (["control"], "cout prix marge") }
# Montants uniques : coût 1 737, dernier achat 1 777, ancien coût 1 717, achat 88 850, valeur du stock 1737 x 40 = 69 480,
# marge du produit et du client (3000-1737) x 10 = 12 630 (commande dispensée de TVA) ; marge unitaire au catalogue hors TVA 3000/1,18 - 1737 = 805 (32 %).
SEED = r"""async()=>{ const p={id:nid(),name:'Barquette',family:'Restauration',price:3000,cost:1737,stock:0,alert:5}; S.products.push(p); stockMove(p,50,'creation','','init');
  p.history=[{ts:now(),by:'Ablaye',ch:[['cost',1717,1737]]},{ts:now(),by:'Ablaye',ch:[['price',2900,3000]]}];
  const c={id:nid(),matricule:nextMatricule(),name:'Boutique Test',dial:'+221',local:'771234567',tier:'detail',remise:0,customPrices:{},created:today(),zone:'Médina',address:'Rue 1'}; S.clients.push(c);
  const f={id:nid(),name:'Usine Test',zone:'Chine',cat:'Emballage'}; S.suppliers.push(f);
  const L=[{productId:p.id,qty:50,cost:1777}];
  S.purchases.push({id:nid(),num:'ACH-0001',supplierId:f.id,ref:'REF1',amount:88850,status:'Commandé',date:today(),by:'Ablaye',lines:L});
  S.purchases.push({id:nid(),num:'ACH-0002',supplierId:f.id,ref:'REF2',amount:88850,status:'Reçu',receivedAt:today(),stockApplied:true,date:today(),by:'Ablaye',lines:L});
  const o={id:nid(),num:'CMD-0001',date:today(),clientId:c.id,payMode:'credit',dueDate:'',lines:[{productId:p.id,qty:10,price:3000,name:p.name}],status:'pending',delivered:false,payments:[],createdBy:'test',tvaApplicable:false}; S.orders.push(o);
  recordShipment(o,{[p.id]:10},'Ablaye'); await save(); }"""
LIRE = r"""()=>{ const T=h=>{ const d=document.createElement('div'); d.innerHTML=h; return d.textContent; };
  const p=S.products[0], c=S.clients[0], out={};
  out.liste=T(vProducts()); out.fiche=T(recProductPage(p.id)); out.client=T(recClientPage(c.id)); out.logistique=T(vLogistics());
  searchQ='ACH'; out.recherche=T(globalSearchHTML()); searchQ='';
  webDevis=[{_id:'n1',ref:'NEG-1',client_name:'Boutique Test',items:[{name:'Barquette',qty:1}],note:'Prix proposé : 1500 F'}]; openNegoDialog('n1'); out.nego=document.getElementById('modal').textContent; closeModal();
  const m=isMobileG; isMobileG=()=>true; openProductDetail(p.id); out.mobile=document.getElementById('modal').textContent; closeModal(); isMobileG=m;
  // colonnes : autant de cellules que de titres
  const bad=[]; [['liste',vProducts()],['fiche',recProductPage(p.id)],['logistique',vLogistics()]].forEach(([n,h])=>{ const d=document.createElement('div'); d.innerHTML=h;
    d.querySelectorAll('table').forEach(t=>{ const r=[...t.rows].map(x=>[...x.cells].reduce((a,y)=>a+y.colSpan,0)); const colspan=[...t.rows].some(x=>[...x.cells].some(y=>y.colSpan>1)); if(!colspan && new Set(r).size>1) bad.push(n+' '+r.join('/')); }); });
  out.colonnes=bad; return out; }"""
def nb(t): return re.sub(r"[\s\u00a0\u202f]", "", t)

async def verifier(g, nom, vus):
    o = await g.evaluate(LIRE); col = o.pop("colonnes"); o = {k: nb(v) for k, v in o.items()}
    cout, prix, marge = "cout" in vus, "prix" in vus, "marge" in vus
    att = [("liste", "1737", cout), ("liste", "32%", cout), ("liste", "valeurdustock", prix),
        ("fiche", "1737", cout), ("fiche", "1717", cout), ("fiche", "1777", cout), ("fiche", "805", cout), ("fiche", "69480", prix), ("fiche", "12630", marge),
        ("mobile", "1737", cout), ("mobile", "32%", cout), ("mobile", "69480", prix), ("mobile", "12630", marge),
        ("client", "12630", marge), ("client", "Margebrute", marge), ("logistique", "88850", cout), ("recherche", "88850", cout), ("nego", "MargehorsTVApar", cout)]
    faux = [(e, t, "attendu" if v else "en trop") for e, t, v in att if (t in o[e]) != v]
    chk(f"{nom} : voit {vus or 'aucun coût ni marge'}", not faux, str(faux))
    rest = [(e, t) for e, t in [("liste", "Barquette"), ("liste", "3000"), ("fiche", "3000"), ("fiche", "2900"), ("fiche", "ACH-0001"), ("mobile", "3000"), ("client", "BoutiqueTest"), ("logistique", "ACH-0001"), ("nego", "Prixcatalogue")] if t not in o[e]]
    chk(f"{nom} : prix de vente, stock et achats en quantité restent visibles", not rest, str(rest))
    chk(f"{nom} : colonnes des tableaux alignées", not col, str(col))

async def main():
    serve(); log = Log()
    async with async_playwright() as pw:
        b, ctx = await new_ctx(pw); g = await ctx.new_page(); log.attach(g, "gestion")
        await g.goto(url("gestion")); await owner_login(g)
        if await g.locator("#su-name").count():
            await g.fill("#su-name", "Ablaye"); await g.fill("#su-login", "ablaye"); await g.fill("#su-pass", "test1234"); await g.fill("#su-pass2", "test1234"); await g.click("#su-go"); await g.wait_for_timeout(1500)
        for l, (perms, _) in PROFILS.items():
            await g.evaluate("()=>{ tab='users'; render(); }"); await g.wait_for_timeout(300)
            await g.fill("#u-name", "Test " + l); await g.fill("#u-login", l); await g.fill("#u-pass", l + "2026x")
            for k in perms: await g.check("#perm-" + k)
            await g.click("#u-save"); await g.wait_for_timeout(1300)
        await g.evaluate(SEED)
        await verifier(g, "administrateur", "cout prix marge")
        for l, (_, vus) in PROFILS.items():
            await deconnecter(g); await g.wait_for_timeout(600)
            await g.fill("#sl-id", l); await g.fill("#sl-pass", l + "2026x"); await g.click("#sl-go"); await g.wait_for_timeout(1800)
            chk(f"{l} connecté", await g.evaluate("()=>me()&&me().login") == l)
            await verifier(g, l, vus)
            if l == "vendeur":
                await g.evaluate("()=>{ tab='products'; render(); }"); await g.wait_for_timeout(300); await g.screenshot(path="/tmp/produits-vendeur.png")
                await g.evaluate("()=>goRecord('product', S.products[0].id)"); await g.wait_for_timeout(600); await g.screenshot(path="/tmp/fiche-vendeur.png")
                await g.evaluate("()=>{ location.hash=''; }"); await g.wait_for_timeout(500)
        await b.close()
    bad = [x for x in log.items if x[1] == "pageerror"]
    chk("Aucune erreur JavaScript", not bad, str(bad[:3]))
    print(f"\n{sum(1 for _,o in R if o)}/{len(R)} réussis")
asyncio.run(main())
