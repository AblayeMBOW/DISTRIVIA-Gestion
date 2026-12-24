"""Paiement partiel d'une commande : on n'encaisse jamais plus que ce que le client a remis.
Cause corrigée (24/12/2026) : le « montant remis » n'était pas relié au « montant encaissé », prérempli avec tout le reste dû ;
remettre 10 000 F sur 30 000 F soldait la commande. Vérifié à la Caisse, au comptoir, sur téléphone, puis sur le Portail
et dans le Workspace. Base isolée (faux Firebase) ; aucune donnée réelle."""
import asyncio, sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from harness import *
R = []
NB = lambda t: (t or "").replace("\u202f", " ").replace("\xa0", " ")
def chk(n, ok, d=""): R.append((n, bool(ok))); print("OK  " if ok else "FAIL", n, "" if ok else d)
SHOTS = os.environ.get("DISTRIVIA_SHOTS")

SEED = """async()=>{ const p={id:nid(),name:'Gobelet carton',family:'Emballage',price:5000,cost:3000,stock:0,alert:2}; S.products.push(p); stockMove(p,200,'creation','','init');
  const c={id:nid(),matricule:nextMatricule(),name:'Awa Traiteur',email:'awa@test.sn',dial:'+221',local:'771112233',phone:'+221 771112233',tier:'detail',remise:0,customPrices:{},created:today()}; S.clients.push(c);
  S.cashSessions=(S.cashSessions||[]).concat([{id:nid(),openedAt:now(),openedBy:me().name,openingFloat:0}]);
  const L=[]; for(let i=0;i<6;i++){ const o={id:nid(),num:'CMD-90'+i,date:today(),clientId:c.id,payMode:'comptant',dueDate:null,lines:[{productId:p.id,qty:6,price:5000}],status:'pending',delivered:false,payments:[],createdBy:'test',tvaApplicable:false}; S.orders.push(o); L.push(o.id); }
  recordShipment(S.orders.find(o=>o.id===L[0]),{[p.id]:6},'');
  await save(); tab='cash'; render(); return { ids:L, p:p.id, c:c.id }; }"""

async def ouvrir(pw, mobile, log):
    b, ctx = await new_ctx(pw, mobile=mobile)
    g = await ctx.new_page(); log.attach(g, "gestion")
    await g.goto(url("gestion")); await owner_login(g)
    if await g.locator("#su-name").count():
        await g.fill("#su-name","Ablaye"); await g.fill("#su-login","admin"); await g.fill("#su-pass","test1234"); await g.fill("#su-pass2","test1234"); await g.click("#su-go"); await g.wait_for_timeout(1200)
    return b, ctx, g, await g.evaluate(SEED)

async def caisse(pw, log):
    b, ctx, g, d = await ouvrir(pw, False, log); E = g.evaluate; I = d["ids"]
    etat = lambda i: E(f"()=>{{ const o=S.orders.find(o=>o.id==={i}); return [orderPaid(o), orderDue(o), o.payments.length, o.status] }}")
    async def fenetre(i, opts="{}"):
        await E("()=>closeModal()"); await E(f"()=>openPayment({i},{opts})"); await g.wait_for_timeout(1300)
    async def taper(sel, v):
        await g.click(sel); await g.keyboard.press("Control+A"); await g.keyboard.type(str(v))
    async def valider(): await g.click("#py-ok"); await g.wait_for_timeout(1400)
    rest = lambda: g.inner_text("#py-rest")

    # le cas signalé : 10 000 F remis sur 30 000 F, montant encaissé non modifié
    await fenetre(I[0]); await taper("#chg-recv", 10000)
    chk("Remis 10 000 : le montant encaissé devient 10 000", await g.input_value("#py-amt") == "10000", await g.input_value("#py-amt"))
    chk("Reste 20 000 annoncé et montant écrit sur le bouton", "20 000 F" in NB(await rest()) and "10 000 F" in NB(await g.inner_text("#py-ok")), await rest())
    if SHOTS: await g.screenshot(path=os.path.join(SHOTS, "encaisser-partiel.png"))
    await valider(); r = await etat(I[0])
    chk("Versement de 10 000 F : reste dû 20 000 F, commande non soldée", r == [10000, 20000, 1, "delivered"], str(r))
    t = NB(await g.locator("#modal").inner_text()); chk("Confirmation : versement partiel et reste dû", "versement partiel" in t and "20 000 F" in t and "soldée" not in t, t)
    if SHOTS: await g.screenshot(path=os.path.join(SHOTS, "encaisser-confirmation.png"))
    # deuxième versement, puis solde avec rendu de monnaie
    await fenetre(I[0]); await taper("#py-amt", 5000); await valider(); r = await etat(I[0])
    chk("Deuxième versement saisi directement : reste 15 000 F", r == [15000, 15000, 2, "delivered"], str(r))
    await fenetre(I[0]); await taper("#chg-recv", 20000)
    chk("Remis plus que le reste dû : 15 000 encaissés, 5 000 à rendre", await g.input_value("#py-amt") == "15000" and NB(await g.inner_text("#chg-val")) == "5 000 F")
    await valider(); r = await etat(I[0]); p = await E(f"()=>S.orders.find(o=>o.id==={I[0]}).payments.at(-1)")
    chk("Troisième versement : commande soldée, monnaie tracée", r == [30000, 0, 3, "paid"] and p["received"] == 20000 and p["change"] == 5000, str(r)+json.dumps(p))
    # montant remis corrigé, effacé
    await fenetre(I[1]); await taper("#chg-recv", 10000); await taper("#chg-recv", 30000)
    chk("Montant remis corrigé à la hausse : tout le reste dû revient", await g.input_value("#py-amt") == "30000")
    await taper("#chg-recv", 10000); await g.fill("#chg-recv", "")
    chk("Montant remis effacé : le montant choisi revient", await g.input_value("#py-amt") == "30000")
    # contradiction : refus, rien d'enregistré
    await taper("#chg-recv", 10000); await taper("#py-amt", 25000); await valider(); r = await etat(I[1])
    chk("Encaisser plus que le montant remis : refusé, rien d'enregistré", r[2] == 0 and "remis que" in await g.inner_text("#toast"), str(r))
    await g.click("[data-pyq='0.5']"); await valider(); r = await etat(I[1])
    chk("Bouton Moitié : 15 000 F, reste 15 000 F, commande toujours à livrer", r == [15000, 15000, 1, "pending"], str(r))
    # mobile money, reçu et à confirmer
    await fenetre(I[2]); await taper("#chg-recv", 8000); await g.click("[data-pm='Wave']")
    chk("Passage à Wave : le montant partiel est gardé", await g.input_value("#py-amt") == "8000")
    await valider(); r = await etat(I[2]); chk("Wave 8 000 F : reste 22 000 F", r[:2] == [8000, 22000], str(r))
    await fenetre(I[2]); await g.click("[data-pm='Wave']"); await taper("#py-amt", 2000); await g.check("#py-pend"); await valider(); r = await etat(I[2])
    chk("Wave à confirmer : reste dû inchangé, annoncé « à confirmer »", r[:2] == [8000, 22000] and "à confirmer" in await g.locator("#modal").inner_text(), str(r))
    # paiement partiel déclaré par le client
    await fenetre(I[3], "{amount:12000, method:'Wave', proofId:'pr-1'}"); await valider(); r = await etat(I[3])
    chk("Paiement partiel déclaré sur le Portail : 12 000 F, reste 18 000 F", r[:2] == [12000, 18000], str(r))
    # contrepassation puis nouveau versement (remise en ordre d'une commande soldée par erreur)
    await fenetre(I[4]); await valider(); await E("()=>closeModal()")
    pid = await E(f"()=>S.orders.find(o=>o.id==={I[4]}).payments[0].id")
    await E(f"()=>openOrderDetail({I[4]})"); await g.wait_for_timeout(1300); await g.click(f"[data-cancelpay='{pid}']"); await g.wait_for_timeout(1300)
    await g.fill("#mt-motif", "Versement partiel soldé par erreur"); await g.click("#mt-ok"); await g.wait_for_timeout(1400)
    await fenetre(I[4]); await taper("#chg-recv", 10000); await valider(); r = await etat(I[4])
    chk("Correction d'une commande soldée par erreur : 10 000 F payés, 20 000 F dus", r[:2] == [10000, 20000], str(r))
    # après rechargement
    await E("()=>closeModal()"); await g.reload(); await g.wait_for_timeout(2500); r = [ (await etat(i))[:2] for i in I[:5] ]
    chk("Après rechargement : mêmes montants", r == [[30000,0],[15000,15000],[8000,22000],[12000,18000],[10000,20000]], str(r))
    tot = await E("()=>cashMovesBetween(null,null).ins.reduce((a,m)=>a+m.amount,0)")
    chk("Caisse : total égal à l'argent reçu (75 000 F)", tot == 75000, str(tot))

    # ---------- Portail ----------
    await E("()=>_publishPortalInvoicesNow()"); await g.wait_for_timeout(500)
    p = await ctx.new_page(); log.attach(p, "portail"); await p.goto(url("portail")); await p.wait_for_timeout(1200)
    await p.evaluate("()=>{ go('client-auth'); switchAuth('signup'); }"); await p.wait_for_timeout(300)
    await p.fill("#a-name", "Awa"); await p.fill("#a-phone", "+221771112233"); await p.fill("#a-email", "awa@test.sn"); await p.fill("#a-pass", "secret12")
    await p.evaluate("()=>doSignup('client')"); await p.wait_for_timeout(1500)
    await p.evaluate("()=>{ window.__fakeVerify('awa@test.sn'); return recheckVerified(); }"); await p.wait_for_timeout(800)
    await p.evaluate("()=>{ go('client'); setTab('orders'); }"); await p.wait_for_timeout(1500)
    t = NB(await p.inner_text("#acct-body"))
    chk("Portail, commandes : restes à payer 15 000, 22 000, 18 000 et 20 000", all(x+" F reste à payer" in t for x in ["15 000","22 000","18 000","20 000"]), t[:900])
    await p.evaluate("()=>{ finTab='invoices'; setTab('invoices'); }"); await p.wait_for_timeout(1200)
    data = await p.evaluate("async()=>{ const s=await loadClientSnapshot(true); return s.data.invoices.map(o=>[o.num,o.paid,o.due,o.st]).sort() }")
    chk("Portail, finances : une seule commande soldée, les autres « partielles »", data == [["CMD-900",30000,0,"paid"],["CMD-901",15000,15000,"partial"],["CMD-902",8000,22000,"partial"],["CMD-903",12000,18000,"partial"],["CMD-904",10000,20000,"partial"]], json.dumps(data))
    await p.evaluate("()=>openPayDecl('CMD-904')"); await p.wait_for_timeout(1300)
    await p.fill("#pd-a", "5000"); await p.fill("#pd-r", "TXW1"); await p.select_option("#pd-m", "Wave"); await p.click("#pd-ok"); await p.wait_for_timeout(1500)
    pr = await p.evaluate("()=>Object.values(JSON.parse(localStorage.getItem('__fakefs__')).portal_payproofs||{}).map(x=>[x.orderNum,x.amount,x.status])")
    chk("Portail : un paiement partiel de 5 000 F se déclare, sans rien solder", pr == [["CMD-904",5000,"submitted"]] and (await etat(I[4]))[1] == 20000, json.dumps(pr))

    # ---------- Workspace ----------
    w = await ctx.new_page(); log.attach(w, "workspace"); await w.goto(url("workspace")); await w.wait_for_timeout(2500)
    if await w.locator("#lg-login").count():
        await w.fill("#lg-login", OWNER); await w.fill("#lg-pass", "proprio123"); await w.click("#lg-go"); await w.wait_for_timeout(2000)
    r = await w.evaluate("async()=>{ await loadGestion(); return gestionState.orders.filter(o=>/^CMD-90/.test(o.num)).map(o=>[o.num,DistriviaCalcul.orderPaid(o),DistriviaCalcul.orderDue(o)]).sort() }")
    chk("Workspace : mêmes montants payés et restes dus que Gestion", r == [["CMD-900",30000,0],["CMD-901",15000,15000],["CMD-902",8000,22000],["CMD-903",12000,18000],["CMD-904",10000,20000],["CMD-905",0,30000]], json.dumps(r))
    await b.close()

async def comptoir(pw, log, mobile):
    b, ctx, g, d = await ouvrir(pw, mobile, log); E = g.evaluate; tag = "Téléphone" if mobile else "Comptoir"
    async def pos(client):
        await E("()=>{ closeModal(); openPOS(); }"); await g.wait_for_timeout(600)
        await E(f"()=>{{ posState.view='cart'; posState.clientId={d['c'] if client else 'null'}; const p=S.products.find(p=>p.id==={d['p']}); posAdd(p); posAdd(p); posRender(); }}"); await g.wait_for_timeout(1300)
    async def taper(sel, v):
        await g.click(sel); await g.keyboard.press("Control+A"); await g.keyboard.type(str(v))
    last = lambda: E("()=>{ const o=S.orders.at(-1); return [orderTotal(o), orderPaid(o), orderDue(o), o.payMode] }")
    n = lambda: E("()=>S.orders.length")
    n0 = await n()
    await pos(True); await taper("#chg-recv", 4000)
    chk(tag+" : remis 4 000 sur 10 000, reste 6 000 à crédit annoncé", await g.input_value("#pos-paid") == "4000" and "6 000 F" in NB(await g.inner_text("#pos-reste")) and "4 000 F" in NB(await g.inner_text("#pos-go")))
    if SHOTS: await g.screenshot(path=os.path.join(SHOTS, "comptoir-"+("tel" if mobile else "pc")+".png"))
    await g.click("#pos-go"); await g.wait_for_timeout(1500); r = await last()
    chk(tag+" : 4 000 F encaissés, 6 000 F dus", r == [10000, 4000, 6000, "credit"] and await n() == n0+1, str(r))
    if mobile:
        await E(f"()=>{{ closeModal(); openPayment({d['ids'][1]}); }}"); await g.wait_for_timeout(1300)
        await taper("#chg-recv", 10000); await g.tap("#py-ok"); await g.wait_for_timeout(1400)
        r = await E(f"()=>orderDue(S.orders.find(o=>o.id==={d['ids'][1]}))"); chk("Téléphone : encaissement partiel, reste 20 000 F", r == 20000, str(r))
        chk("Téléphone : aucun débordement", await E("()=>document.documentElement.scrollWidth<=innerWidth"))
        return await b.close()
    await pos(True); await taper("#chg-recv", 4000); await g.click("[data-pm='Wave']"); await g.wait_for_timeout(1300); await g.click("#pos-go"); await g.wait_for_timeout(1500); r = await last()
    chk("Comptoir : versement partiel gardé en passant à Wave", r[:3] == [10000, 4000, 6000], str(r))
    await pos(True); await taper("#pos-paid", 3000); await g.click("#pos-go"); await g.wait_for_timeout(1600)
    if await n() == n0+2: await g.click("#pos-go"); await g.wait_for_timeout(1500)
    r = await last(); chk("Comptoir : montant payé saisi directement, 7 000 F dus", r[:3] == [10000, 3000, 7000], str(r))
    await pos(True); await taper("#chg-recv", 15000); await g.click("#pos-go"); await g.wait_for_timeout(1500); r = await last(); p = await E("()=>S.orders.at(-1).payments[0]")
    chk("Comptoir : payé en entier, 5 000 F à rendre", r[:3] == [10000, 10000, 0] and p["change"] == 5000, str(r))
    n1 = await n(); await pos(False); await taper("#chg-recv", 4000); await g.click("#pos-go"); await g.wait_for_timeout(1300)
    chk("Client non identifié : paiement insuffisant refusé avec explication", await n() == n1 and "remis que" in await g.inner_text("#toast"), await g.inner_text("#toast"))
    await E(f"()=>{{ posState.clientId={d['c']}; posRender(); }}"); await g.wait_for_timeout(1300); await g.click("#pos-go"); await g.wait_for_timeout(1500); r = await last()
    chk("Client choisi ensuite : 4 000 F encaissés, 6 000 F dus", r[:3] == [10000, 4000, 6000], str(r))
    await b.close()

async def main():
    serve(); log = Log()
    async with async_playwright() as pw:
        await asyncio.gather(caisse(pw, log), comptoir(pw, log, False), comptoir(pw, log, True))
    errs = [x for x in log.items if x[1] == "pageerror"]
    chk("Aucune erreur dans les applications", not errs, json.dumps(errs)[:600])
    ko = [n for n, ok in R if not ok]; print(f"\n{len(R)-len(ko)}/{len(R)}"); sys.exit(1 if ko else 0)
asyncio.run(main())
