"""Une journée complète à travers les trois applications, sur la même base : le client commande sur le Portail avec « Ma liste »,
Gestion reçoit un achat en partie, prépare, livre en deux fois, encaisse en deux fois, règle le fournisseur, vend au comptoir,
reprend de la marchandise ; le client et l'équipe suivent. Chaque chiffre est calculé à la main, puis cherché sur tous les écrans qui le montrent.
DISTRIVIA_SHOTS=dossier pour les captures."""
import asyncio, sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from harness import *
SHOTS = os.environ.get("DISTRIVIA_SHOTS"); R = []
def chk(n, ok, d=""): R.append((n, bool(ok))); print("OK  " if ok else "FAIL", n, ("" if ok else json.dumps(d, ensure_ascii=False)[:1200]), flush=True)
N = lambda s: re.sub(r"[\u202f\xa0]", " ", s or "")
plat = lambda s: re.sub(r"\s+", " ", N(s))
DEPART = r"""async()=>{
 Object.assign(S.settings,{tvaEnabled:true,tvaRate:18,ninea:'0099887 2V3'});
 const P=(name,family,price,cost,unit,x)=>{ const p=Object.assign({id:nid(),name,family,price,cost,stock:0,alert:5,unit,active:true},x||{}); S.products.push(p); return p; };
 const a=P('Gobelet carton 25 cl','Restauration',35,18,'pièce',{packs:[{id:'c',name:'carton',size:1000,price:32000}],defPack:'c'}), b=P('Savon liquide 5 L','Hygiène',6500,4000,'bidon'), c=P('Gants nitrile','Médical',4200,2500,'boîte');
 stockMove(a,3000,'creation','','Départ'); stockMove(b,20,'creation','','Départ');
 const f={id:nid(),name:'Dakar Grossiste',zone:'Local Sénégal',delay:4}; S.suppliers.push(f); await save(); render(); return [a.id,b.id,c.id,f.id]; }"""
ETAT = r"""()=>{ const t=today(), r0=Math.round, k=kpis(), c=controlKpis(t,t), r=rpData(t,t), a=monthActuals(monthKey()), cl=closingData(t,t), x=CPT.resultat(t,t), D=PIL.lire(), b=CPT.bilan(t);
 const prods=o=>S.products.map(p=>{ const z=Object.values(o).find(y=>y.id===p.id||(y.p&&y.p.id===p.id)); return z?[z.qty,r0(z.ca)]:[0,0]; });
 return { ca:{bord:k.caMonth,controle:c.ca,rapport:r.ca,objectifs:a.ca,cloture:cl.ca,pilotage:DistriviaCalcul.revenue(S.orders,t,t).ca}, ht:{controle:c.ht,rapport:r.ht,cloture:cl.ventesHT,compta:x.ventes}, tva:cl.tva,
  marge:{bord:r0(k.margeMonth),controle:r0(c.marge),rapport:r0(r.margin),objectifs:r0(a.marge)},
  encaisse:{bord:k.encMonth,controle:c.encaisse,rapport:r.enc,objectifs:a.encaissement,cloture:cl.encaisse,caisse:cashTotals(cashMovesBetween(null,null),0).encaisse,module:DistriviaCalcul.collected(S.orders,t,t).received},
  du:{bord:k.credit,rapport:rpCredit().total,pilotage:D.creances.reduce((s,z)=>s+z.m,0),compta:(CPT.soldes(t)['411']||0)},
  caisse:{bord:soldeCaisse(),session:cashTotals(sessionMovements(cashSession().openedAt,null),cashSession().openingFloat).cashTheo},
  produits:{rapport:prods(r.byProd),fiches:S.products.map(p=>{ const q=productStats(p); return [q.q30,q.ca90]; })}, familles:r0(Object.values(r.byFam).reduce((s,v)=>s+v,0)),
  stock:S.products.map(p=>p.stock), mouvements:S.products.map(p=>S.stockMoves.filter(z=>z.productId===p.id).reduce((q,z)=>q+z.qty,0)), libre:S.products.map(availableQty), reserve:S.products.map(reservedQty),
  bilan:b.totalActif===b.totalPassif, stockBilan:CPT.soldes(t)['311']||0, stockBord:r0(k.stockValue), neufs:[r.newClients,a.newClients] }; }"""
def egaux(d, v, tol=0): return all(abs(x - v) <= tol for x in d.values())
def compare(quand, e, a):
    chk(f"{quand} : ventes de {a['ca']} F sur les 6 écrans qui les montrent", egaux(e["ca"], a["ca"]), e["ca"])
    chk(f"{quand} : hors TVA et TVA de {a['tva']} F, celle de la marchandise livrée", abs(e["tva"]-a["tva"]) <= 2 and egaux(e["ht"], a["ca"]-a["tva"], 2), [e["ht"], e["tva"]])
    chk(f"{quand} : même marge partout", len(set(e["marge"].values())) == 1, e["marge"])
    chk(f"{quand} : argent reçu {a['enc']} F partout, sans compter un avoir utilisé", egaux(e["encaisse"], a["enc"]), e["encaisse"])
    chk(f"{quand} : les clients doivent {a['du']} F partout", egaux(e["du"], a["du"]), e["du"])
    chk(f"{quand} : {a['caisse']} F d'espèces au tableau de bord et à la Caisse", egaux(e["caisse"], a["caisse"]), e["caisse"])
    chk(f"{quand} : quantités et montants par produit = ce qui est parti moins les retours", e["produits"]["rapport"] == a["prod"] and e["produits"]["fiches"] == a["prod"] and e["familles"] == a["ca"] == sum(p[1] for p in a["prod"]), e["produits"])
    chk(f"{quand} : stock {a['stock']}, égal à la somme des mouvements", e["stock"] == a["stock"] == e["mouvements"], [e["stock"], e["mouvements"]])
    chk(f"{quand} : seule la marchandise encore à livrer est réservée", e["reserve"] == a["res"] and e["libre"] == [s-r for s, r in zip(a["stock"], a["res"])], [e["reserve"], e["libre"]])
    chk(f"{quand} : bilan équilibré, stock du bilan = valeur du stock du tableau de bord", e["bilan"] and abs(e["stockBilan"]-e["stockBord"]) <= 2, [e["stockBilan"], e["stockBord"]])
    chk(f"{quand} : un seul nouveau client, le client comptoir n'en est pas un", e["neufs"] == [1, 1], e["neufs"])

async def main():
    serve(); log = Log()
    async with async_playwright() as pw:
        br, ctx = await new_ctx(pw, un_processus=True); g = await ctx.new_page(); log.attach(g, "gestion"); E = g.evaluate; g.set_default_timeout(8000)
        g.on("dialog", lambda d: asyncio.create_task(d.accept()))
        async def w(ms=500): await g.wait_for_timeout(ms)
        async def tab(t): await g.bring_to_front(); await E("t=>{ closeModal(); if(route) exitRecord(); tab=t; render(); }", t); await w(350)
        async def shot(n, p=None):
            if SHOTS: await (p or g).screenshot(path=os.path.join(SHOTS, n + ".png"), full_page=True)
        async def fiche(oid): await g.bring_to_front(); await E("id=>{ closeModal(); goRecord('order',id); }", oid); await w()
        await g.goto(url("gestion")); await owner_login(g)
        await g.fill("#su-name","Ablaye"); await g.fill("#su-login","ablaye"); await g.fill("#su-pass","test1234"); await g.fill("#su-pass2","test1234"); await g.click("#su-go"); await w(1300)
        go, sa, ga, _ = await E(DEPART)

        # ----- le matin : caisse, arrivage -----
        await tab("cash"); await g.click("#c2-open"); await w(300)
        for k, n in {"5000": 4, "1000": 20, "500": 10, "100": 50}.items(): await g.fill(f"[data-bil-q='cob|{k}']", str(n))
        await g.click("#co-ok"); await w(1000)
        await tab("suppliers"); await g.click(".ord-head [data-ach='nouveau']"); await w(300); await g.select_option("#pu-sup", str(_))
        for i, (n, q, c) in enumerate([("gants", 40, 2950), ("savon", 30, 4720)]):
            await g.fill("#pu-prod", n); await g.press("#pu-prod", "Enter"); await w(150); await g.fill(f"[data-pl-qty='{i}']", str(q)); await g.fill(f"[data-pl-cost='{i}']", str(c))
        await g.click("[data-ach='frais:saisie']"); await w(200); await g.fill("#fr-amount","10000"); await g.click("#fr-ok"); await w(300); await g.click("#pu-add"); await w(1000)
        await g.click(".rectoolbar [data-rcvpu]"); await w(300); await g.fill("[data-rq='1']","25"); await g.fill("[data-rq='2']","30"); await g.click("#rc-ok"); await w(1000)
        chk("Arrivage en partie : 25 boîtes de gants sur 40 et 30 bidons entrés en stock", await E("()=>S.products.map(p=>p.stock)") == [3000, 50, 25])

        # ----- le client commande sur le Portail -----
        p = await ctx.new_page(); log.attach(p, "portail"); P = p.evaluate; p.set_default_timeout(8000); pw_ = p.wait_for_timeout
        await p.goto(url("portail")); await pw_(900); await P("()=>{ go('client-auth'); switchAuth('signup'); }"); await pw_(300)
        for k, v in {"#a-name": "Resto Ngor", "#a-phone": "+221771112233", "#a-email": "ngor@test.sn", "#a-pass": "secret12"}.items(): await p.fill(k, v)
        await P("()=>doSignup('client')"); await pw_(1300); await P("()=>{ window.__fakeVerify('ngor@test.sn'); return recheckVerified(); }"); await pw_(700)
        await p.goto(url("portail") + "?liste=2%20cartons%20gobelets%0A10%20savon%0A15%20boites%20gants"); await pw_(1300)
        await p.locator("#cv-side [data-limettre]").click(); await pw_(400); await P("()=>{ go('client'); setTab('new'); }"); await pw_(600)
        await p.fill("#o-zone","Ngor"); await P("()=>submitOrder()"); await pw_(500); await p.locator("#modal .btn", has_text="Envoyer").last.click(); await pw_(900)
        await tab("orders"); await g.locator("[data-webaccept]").first.click(); await w(350); await g.click("#cf-yes"); await w(1300)
        oid = await E("()=>S.orders[0].id")
        r = await E("()=>S.orders.map(o=>[o.num,orderTotal(o),o.lines.map(l=>l.qty)])"); chk("Commande du Portail acceptée : 2 cartons, 10 bidons, 15 boîtes, 192 000 F", r == [["CMD-0001", 192000, [2000, 10, 15]]], r)

        # ----- préparation, départ, livraison en partie, acompte -----
        await E("id=>openGuide(id)", oid); await w(450)
        for _ in range(4):
            if await g.locator("[data-gd='all']").count(): await g.click("[data-gd='all']"); await w(800)
        await g.click("[data-sc='ok']"); await w(1000)
        await E("()=>flowGo('ready')"); await w(); await g.check(".fl-pick input"); await g.select_option("#fl-driver", index=1); await g.click("#fl-depart"); await w(1000); await g.click(".fl-act .btn.b"); await w()
        await g.fill(f"[data-dq='{go}']","1000"); await g.fill(f"[data-dq='{sa}']","0"); await g.fill(f"[data-dq='{ga}']","15"); await remettre(g); await w(1100)
        await fiche(oid); t = plat(await g.inner_text("#root")); auj = await E("()=>frDate(today())")
        chk("Fiche de la commande : « Livrée en partie 16/27 » (1 carton et 15 boîtes sur 2, 10 et 15), date écrite en français", "Livrée en partie 16/27" in t and (auj + " : 1 carton") in t, t[:1500]); await shot("fiche")
        await E("id=>openPayment(id)", oid); await w(450)
        for _ in range(5): await g.click("[data-bil='recu:10000']")
        await g.click("#py-ok"); await w(1200)
        pu = await E("()=>S.purchases[0].id"); await E("id=>{ closeModal(); goRecord('purchase',id); }", pu); await w(450); await g.locator("[data-cpt^='regler:']").first.evaluate("b=>b.click()"); await w(350)
        await g.fill("#rg-m","20000"); await g.click("#modal button:has-text('Espèces')"); await g.click("#rg-ok"); await w(1000)
        await tab("cash"); await E("()=>openCashOut()"); await w(350); await g.fill("#ox-amt","5000"); await g.fill("#ox-lbl","Gasoil"); await g.click("#ox-ok"); await w(1000)
        await E("()=>openPOS()"); await w(450); await g.click(f"[data-padd='{sa}']"); await g.click(f"[data-padd='{sa}']"); await w(200); await g.click("[data-bil='recu:10000']"); await g.click("[data-bil='recu:5000']"); await g.click("#pos-go"); await w(1200)
        compare("Midi", await E(ETAT), dict(ca=108000, tva=16475, enc=63000, du=45000, caisse=88000, prod=[[1000, 32000], [2, 13000], [15, 63000]], stock=[2000, 48, 10], res=[1000, 10, 0]))
        await tab("clients"); t = plat(await g.inner_text("#tbl-clients")); chk("Midi, liste des clients : 95 000 F d'achats et 45 000 F de crédit en cours", "95 000 F" in t and "45 000 F" in t, t[:900])
        t = await E("()=>distriviaAlerts(S,today()).map(a=>a.title).join(' | ')"); chk("Midi : pas de fausse alerte « commandes non livrables » pour des gants déjà livrés", "non livrables" not in t, t)
        await tab("dash"); t = plat(await g.inner_text("#root")); await shot("bord-midi")
        chk("Midi, tableau de bord : 88 000 F en caisse, 45 000 F à encaisser et la relance du client", "88 000 F" in t and "45 000 F" in t and "Relances clients" in t and "À encaisser (1)" in t, t[:1500])

        # ----- ce que voient le client et l'équipe -----
        async def cote_client(quand, du, plus_tard, recu, reste):
            await g.bring_to_front(); await E("()=>_publishPortalInvoicesNow()"); await w(600); await p.bring_to_front(); await p.goto(url("portail")); await pw_(1000)
            await P("()=>{ go('client'); setTab('invoices'); }"); await pw_(700); t = plat(await p.inner_text("#acct-body")); await shot("portail-paiements-" + quand, p)
            f = await P("()=>{ const s=_csCache, x=finSummary(s.data,s.proofs); return [x.owed,x.later,x.echu,x.nonEchu,x.encours]; }")
            chk(f"{quand}, Portail : {du} F à régler maintenant, {plus_tard} F après livraison, et le compte tombe juste", f == [du, plus_tard, 0, du, du + plus_tard], f)
            if plus_tard: chk(f"{quand}, Portail : la ligne de la commande annonce 45 000 F maintenant, pas 142 000 F", await p.locator(".es-due-m b.ck-num").first.inner_text() and "45 000" in N(await p.locator(".es-due-m b.ck-num").first.inner_text()), t[:900])
            r = await P("()=>{ SKV.aller('stock'); return [..._csCache.orders].map(o=>[o.ref,o.deliveryNote||'',(o.back||[]).length]); }"); await pw_(600); await shot("portail-stock-" + quand, p)
            s = plat(await p.inner_text("#acct-body")); chk(f"{quand}, Portail : Mon stock montre {recu}", all(x in s for x in recu), s[:1500])
            if reste: chk(f"{quand}, Portail : avancement compté comme la commande, {reste}", any(reste in x[1] for x in r), r)
        ws = await ctx.new_page(); log.attach(ws, "workspace"); W = ws.evaluate; ws.set_default_timeout(8000)
        async def cote_equipe(quand, ca, enc, du, tete):
            await ws.bring_to_front(); await ws.goto(url("workspace")); await ws.wait_for_timeout(1300)
            if await ws.locator("#lg-login").count(): await ws.fill("#lg-login", OWNER); await ws.fill("#lg-pass","proprio123"); await ws.click("#lg-go"); await ws.wait_for_timeout(2000)
            await W("()=>{ view='dashboard'; render(); }"); await ws.wait_for_timeout(500); t = plat(await ws.inner_text("#content")); await shot("workspace-" + quand, ws)
            chk(f"{quand}, Workspace : ventes {ca}, encaissé {enc}, impayés {du}, produits en tête {tete}", all(x in t for x in [ca, enc, du]) and all(x in t for x in tete), t[:1500])
            o = await W("()=>['ca_month','enc_month','orders_month'].map(s=>objectiveAutoCurrent({source:s}))"); chk(f"{quand}, Workspace : les objectifs automatiques donnent les mêmes chiffres", o[:2] == [int(ca.replace(" ", "")), int(enc.replace(" ", ""))], o)
        await cote_client("Midi", 45000, 97000, ["1 carton", "15 boîtes"], "16 article(s) sur 27")
        await cote_equipe("Midi", "108 000", "63 000", "45 000", ["63 000", "32 000", "13 000"])

        # ----- l'après-midi : le reste, le solde, deux retours, un avoir utilisé -----
        await g.bring_to_front(); await E("id=>{ closeModal(); openDelivery(id); }", oid); await w(400); await remettre(g); await w(1100)
        await E("id=>openPayment(id)", oid); await w(400); await g.click("#modal button:has-text('Wave')"); await g.click("#py-ok"); await w(1100)
        await E("id=>{ closeModal(); openReturn(id); }", oid); await w(400); await g.fill("[data-rti='1']","2"); await g.fill("#rt-reason","Erreur"); await g.click("#rt-ok"); await w(1100)
        await E("id=>{ closeModal(); openReturn(id); }", oid); await w(400); await g.fill("[data-rti='2']","1"); await g.fill("#rt-reason","Abîmé"); await g.select_option("#rt-refund","credit"); await g.select_option("#rt-stock","0"); await g.click("#rt-ok"); await w(1100)
        o2 = await E("""async p=>{ const o={id:nid(),num:'CMD-'+String(S.orderSeq++).padStart(4,'0'),date:today(),clientId:S.orders[0].clientId,payMode:'comptant',lines:[{productId:p,qty:1,price:6500}],status:'pending',delivered:false,payments:[],createdBy:me().name,deliveryMode:'pickup'}; S.orders.push(o); await save(); return o.id; }""", sa)
        await E("id=>{ closeModal(); openDelivery(id); }", o2); await w(400); await remettre(g); await w(1100)
        await E("id=>openPayment(id)", o2); await w(400); await g.click("#modal button:has-text('Avoir')"); await w(200); await g.fill("#py-amt","4200"); await g.click("#py-ok"); await w(1100)
        compare("Soir", await E(ETAT), dict(ca=194300, tva=29640, enc=205000, du=2300, caisse=75000, prod=[[2000, 64000], [11, 71500], [14, 58800]], stock=[1000, 39, 10], res=[0, 0, 0]))
        f = await E("()=>S.orders.flatMap(o=>(o.invoices||[]).map(x=>x.lines.reduce((a,l)=>a+l.amt,0)))"); chk("Soir : une facture automatique par livraison, 95 000, 13 000, 97 000 et 6 500 F", sorted(f) == [6500, 13000, 95000, 97000], f)
        r = await E("()=>[CPT.soldes(today())['571'],S.orders.flatMap(o=>(o.invoices||[])).length,S.orders.map(o=>o.num)]"); chk("Soir : compte de caisse de la comptabilité = 75 000 F", r[0] == 75000, r)
        for v in ("control", "reports", "dash", "accounting", "pilotage"): await tab(v); await w(400); await shot("soir-" + v)
        await cote_client("Soir", 2300, 0, ["2 cartons", "9 bidons", "14 boîtes"], "")
        await cote_equipe("Soir", "194 300", "205 000", "2 300", ["71 500", "64 000", "58 800"])

        # ----- fermeture de la caisse -----
        await tab("cash"); await E("()=>closeCashSession()"); await w(450); t = plat(await g.inner_text("#modal")); chk("Fermeture : 75 000 F attendus dans le tiroir", "75 000 F" in t, t[:700])
        err = [x for x in log.items if x[1] == "pageerror"]; chk("Aucune erreur JavaScript dans les trois applications", not err, err); await br.close()
    ko = [n for n, ok in R if not ok]; print(f"\n{len(R)-len(ko)}/{len(R)} vérifications réussies"); sys.exit(1 if ko else 0)
asyncio.run(main())
