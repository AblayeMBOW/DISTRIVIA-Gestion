"""Billetage de caisse en direct : le contenu du tiroir, coupure par coupure, suit chaque opération en espèces.
Ouverture, billets reçus et rendus, dépense, banque, échange de monnaie, comptage, contrepassation, deux postes, clôture,
arrêté PDF, reprise du fonds, droits, téléphone. Base isolée (faux Firebase) ; aucune donnée réelle."""
import asyncio, sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from harness import *
R = []
NB = lambda t: (t or "").replace("\u202f", " ").replace("\xa0", " ")
def chk(n, ok, d=""): R.append((n, bool(ok))); print("OK  " if ok else "FAIL", n, "" if ok else d)
SHOTS = os.environ.get("DISTRIVIA_SHOTS")

SEED = """async()=>{ const p={id:nid(),name:'Gobelet carton',family:'Emballage',price:500,cost:300,stock:0,alert:2}; S.products.push(p); stockMove(p,900,'creation','','init');
  const c={id:nid(),matricule:nextMatricule(),name:'Awa Traiteur',dial:'+221',local:'771112233',phone:'+221 771112233',tier:'detail',remise:0,customPrices:{},created:today()}; S.clients.push(c);
  const L=[]; for(let i=0;i<4;i++){ const o={id:nid(),num:'CMD-90'+i,date:today(),clientId:c.id,payMode:'comptant',dueDate:null,lines:[{productId:p.id,qty:13,price:500}],status:'pending',delivered:false,payments:[],createdBy:'test',tvaApplicable:false}; S.orders.push(o); L.push(o.id); }
  await save(); tab='cash'; render(); return { ids:L, p:p.id, c:c.id }; }"""

async def ouvrir(ctx, log):
    g = await ctx.new_page(); log.attach(g, "gestion"); await g.goto(url("gestion")); await owner_login(g)
    if await g.locator("#su-name").count():
        await g.fill("#su-name","Ablaye"); await g.fill("#su-login","admin"); await g.fill("#su-pass","test1234"); await g.fill("#su-pass2","test1234"); await g.click("#su-go"); await g.wait_for_timeout(1200)
    return g

async def main():
    serve(); log = Log()
    async with async_playwright() as pw:
        await asyncio.gather(ordinateur(pw, log), telephone(pw, log))
    errs = [x for x in log.items if x[1] == "pageerror"]
    chk("Aucune erreur dans l'application", not errs, json.dumps(errs)[:800])
    ko = [n for n, ok in R if not ok]; print(f"\n{len(R)-len(ko)}/{len(R)}"); sys.exit(1 if ko else 0)

async def ordinateur(pw, log):
    b, ctx = await new_ctx(pw, un_processus=True); g = await ouvrir(ctx, log); E = g.evaluate; d = await E(SEED); I = d["ids"]
    w = lambda t=1300: g.wait_for_timeout(t)
    etat = lambda: E("()=>{ const s=BIL.etat(cashSession()); return { live:s.live, total:s.total, theo:s.theo, reste:s.aDetailler, ecart:s.ecart, faux:s.faux } }")
    async def shot(n):
        if SHOTS: await g.screenshot(path=os.path.join(SHOTS, n+".png"))
    async def grille(i, v):
        for k, n in v.items(): await g.fill(f"[data-bil-q='{i}|{k}']", str(n))
    toast = lambda: g.inner_text("#toast")

    # ---------- règles ----------
    r = await E("""()=>[ BIL.composer({5000:1,2000:3},6000), BIL.composer({5000:1,1000:2},3000), BIL.composer({1000:9},1500), BIL.composer({'500p':2,100:5},700), BIL.garder({10000:3,1000:12,100:5},12500) ]""")
    chk("Monnaie : 6 000 F avec 1×5 000 et 3×2 000 = 3×2 000", r[0] == {"2000": 3}, str(r[0]))
    chk("Monnaie impossible : rien n'est inventé", r[1] is None and r[2] is None, str(r[1:3]))
    chk("Pièce de 500 et pièces de 100", r[3] == {"500p": 1, "100": 2}, str(r[3]))
    chk("Fonds gardé : la petite monnaie reste, les 10 000 partent à la banque", r[4] == {"garde": {"1000": 12, "100": 5}, "verse": {"10000": 3}}, str(r[4]))

    # ---------- ouverture ----------
    await g.click("#c2-open"); await w(400); await grille("cob", {"1000": 10, "500": 6, "500p": 4, "100": 20})
    chk("Ouverture : le fonds suit les billets comptés", await g.input_value("#co-float") == "17000")
    await g.click("#co-ok"); await w(); e = await etat()
    chk("Tiroir à l'ouverture", e["total"] == 17000 and e["reste"] == 0 and e["live"] == {"1000":10,"500":6,"500p":4,"100":20}, str(e))

    # ---------- encaissement : billets touchés, monnaie proposée ----------
    await E(f"()=>openPayment({I[0]})"); await w()
    await g.click("[data-bil='recu:10000']")
    t = NB(await g.inner_text("#bil-z"))
    chk("6 500 F payés avec un billet de 10 000 : monnaie proposée", "3 × 1 000, 1 × 500" in t and NB(await g.inner_text("#chg-val")) == "3 500 F" and await g.input_value("#py-amt") == "6500", t)
    await shot("encaisser")
    await g.click("#py-ok"); await w(1500)
    p = await E(f"()=>S.orders.find(o=>o.id==={I[0]}).payments[0]"); e = await etat()
    chk("Billets gardés avec le versement", p["bil"] == {"e":{"10000":1},"s":{"1000":3,"500":1}} and p["change"] == 3500, json.dumps(p))
    chk("Confirmation : billets à rendre", "3 × 1 000" in NB(await g.inner_text("#modal .modal")))
    chk("Tiroir en direct après l'encaissement", e["live"] == {"10000":1,"1000":7,"500":5,"500p":4,"100":20} and e["total"] == e["theo"] == 23500, str(e))

    # rendu choisi par le caissier, puis versement partiel
    await E(f"()=>{{ closeModal(); openPayment({I[1]}); }}"); await w()
    await g.click("[data-bil='recu:5000']"); await g.click("[data-bil='recu:2000']")
    chk("Deux billets reçus : 7 000 F remis", await g.input_value("#chg-recv") == "7000")
    await g.click("[data-bil='autre']"); await g.click("[data-bil='rendre0']"); await g.click("[data-bil='pieces']"); 
    for _ in range(4): await g.click("[data-bil='rendre:100']")
    chk("Rendu incomplet signalé", "au lieu de 500 F" in NB(await g.inner_text("#bil-z")))
    await g.click("[data-bil='rendre:100']"); await g.click("#py-ok"); await w(1500); e = await etat()
    chk("Rendu en pièces de 100 choisi par le caissier", e["live"] == {"10000":1,"5000":1,"2000":1,"1000":7,"500":5,"500p":4,"100":15} and e["reste"] == 0, str(e))
    await E(f"()=>{{ closeModal(); openPayment({I[2]}); }}"); await w(); await g.click("[data-bil='recu:2000']")
    chk("Un billet de 2 000 sur 6 500 F : versement partiel", await g.input_value("#py-amt") == "2000")
    await g.click("#py-ok"); await w(1500); e = await etat(); chk("Partiel : tiroir juste", e["live"]["2000"] == 2 and e["reste"] == 0, str(e))
    # montant tapé au clavier : accepté, à préciser ensuite
    await E(f"()=>{{ closeModal(); openPayment({I[2]}); }}"); await w(); await g.click("[data-bil='recu:1000']"); await g.fill("#chg-recv", "4500")
    chk("Montant tapé : les billets touchés sont oubliés", await g.locator("#bil-z i").count() == 0)
    await g.click("#py-ok"); await w(1500); e = await etat(); await E("()=>{ closeModal(); render(); }")
    chk("Sans billets indiqués : encaissé, 4 500 F à préciser", e["reste"] == 4500 and e["theo"] - e["total"] == 4500, str(e))
    chk("Panneau : montant à préciser annoncé", "4 500 F à préciser" in NB(await g.inner_text(".bil-p")), await g.inner_text(".bil-p"))
    await g.click("[data-bil='detailler']"); await w(400); await grille("ent", {"5000": 1}); await g.click("#bil-ok"); await w(300)
    chk("Plus que le montant : refusé", "ne correspondent pas" in await toast())
    await g.click(".bil-d summary"); await grille("sor", {"500": 1}); await w(1000); await g.click("#bil-ok"); await w(1500); e = await etat()
    chk("Billets précisés après coup : tiroir à jour", e["reste"] == 0 and e["live"]["5000"] == 2 and e["live"]["500"] == 4, str(e))

    # ---------- comptoir ----------
    await E("()=>openPOS()"); await w(500); await E(f"()=>{{ const p=S.products.find(p=>p.id==={d['p']}); for(let i=0;i<3;i++) posAdd(p); posRender(); }}"); await w(300)
    await g.click("[data-bil='recu:2000']"); await shot("comptoir"); await g.click("#pos-go"); await w(1500)
    p = await E("()=>S.orders.at(-1).payments[0]"); chk("Comptoir : billets et monnaie enregistrés", p["bil"]["e"] == {"2000":1} and p["bil"]["s"] == {"500":1}, json.dumps(p))
    await E("()=>openPOS()"); await w(500); await E(f"()=>{{ const p=S.products.find(p=>p.id==={d['p']}); posAdd(p); posRender(); }}"); await w(300)
    await g.click("[data-bil='recu:500']"); await E(f"()=>{{ posAdd(S.products.find(p=>p.id==={d['p']})); posRender(); }}"); await w(300); await g.click("[data-bil='recu:500']")
    chk("Comptoir redessiné : billets déjà touchés gardés", await g.input_value("#chg-recv") == "1000" and await g.inner_text("[data-bil='recu:500'] i") == "2")
    await g.click("#pos-go"); await w(1500); e = await etat(); chk("Tiroir égal au théorique", e["total"] == e["theo"] and e["reste"] == 0, str(e))
    await E("()=>{ closeModal(); render(); }")

    # ---------- dépense, banque, échange ----------
    a = await etat()
    await g.click("#c2-out"); await w(500); await g.fill("#ox-amt", "3500"); await g.click("#bil-out summary"); await grille("out", {"2000": 1}); await g.click("#ox-ok"); await w(300)
    chk("Dépense : billets qui ne font pas le montant, refusé", "font 2 000 F" in NB(await toast()))
    await g.click("[data-bil='proposer']"); await shot("sortie"); await w(1000); await g.click("#ox-ok"); await w(1500); e = await etat()
    chk("Dépense de 3 500 F : billets proposés sortis du tiroir", e["total"] == a["total"]-3500 and e["live"]["2000"] == a["live"]["2000"]-1 and e["reste"] == 0, str(e))
    await g.click("#c2-bank"); await w(500); await g.fill("#tk-amt", "10000"); await g.click("#bil-out summary"); await grille("out", {"10000": 1}); await g.click("#tk-ok"); await w(1500); e = await etat()
    chk("Versement en banque du billet de 10 000", "10000" not in e["live"] and e["reste"] == 0, str(e))
    await g.click("[data-bil='echanger']"); await w(500); await grille("don", {"5000": 1}); await grille("rec", {"1000": 4}); await g.click("#bil-ok"); await w(300)
    chk("Échange inégal refusé", "même valeur" in await toast())
    n5, n1, tot = e["live"]["5000"], e["live"]["1000"], e["total"]
    await grille("rec", {"1000": 5}); await w(1000); await g.click("#bil-ok"); await w(1500); e = await etat()
    chk("Échange de 5 000 F contre 5×1 000 : même total, autres coupures", e["total"] == tot and e["live"]["5000"] == n5-1 and e["live"]["1000"] == n1+5 and e["reste"] == 0, str(e))

    # ---------- contrepassation : mêmes billets en sens inverse ----------
    a = await etat(); pid = await E(f"()=>S.orders.find(o=>o.id==={I[1]}).payments[0].id")
    await E(f"()=>cancelPayment({I[1]},{pid})"); await w(400); await g.fill("#mt-motif", "Erreur de saisie"); await g.click("#mt-ok"); await w(1500); await E("()=>closeModal()"); e = await etat()
    chk("Versement contrepassé : les billets ressortent", e["total"] == a["total"]-6500 and e["live"].get("5000",0) == a["live"]["5000"]-1 and e["live"]["100"] == a["live"]["100"]+5 and e["reste"] == 0, str(e))

    # ---------- comptage avec écart ----------
    await g.click("[data-bil='compter']"); await w(400); c = dict(e["live"]); c["1000"] -= 1; await grille("cpt", c)
    chk("Comptage : manquant de 1 000 F montré avant d'enregistrer", "Manquant 1 000 F" in NB(await g.inner_text("#bil-cg")))
    await shot("compter"); await g.fill("#bil-note", "Relève de midi"); await g.click("#bil-ok"); await w(1500); f = await etat()
    chk("Après comptage : le tiroir vaut ce qui a été compté, écart gardé", f["live"] == c and f["ecart"] == -1000 and f["reste"] == 0, str(f))

    # ---------- deux postes en même temps ----------
    h = await ctx.new_page(); log.attach(h, "poste2"); await h.goto(url("gestion")); await h.wait_for_timeout(2500)
    if await h.locator("#sl-go").count(): await owner_login(h)
    op = lambda k: f"async()=>{{ const s=cashSession(); s.bil=(s.bil||[]).concat([{{id:nid(),ts:now(),by:'Poste 2',k:'echange',{k}}}]); await save(); }}"
    await asyncio.gather(E(op("e:{'500':2},s:{'1000':1}")), h.evaluate(op("e:{'200':5},s:{'1000':1}"))); await w(2500)
    x = await etat(); y = await h.evaluate("()=>BIL.etat(cashSession()).live")
    chk("Deux échanges au même moment sur deux postes : aucun perdu, même tiroir", x["live"] == y and x["live"]["1000"] == c["1000"]-2 and x["live"]["200"] == 5 and x["total"] == f["total"], str(x)+str(y))
    await h.close()

    # ---------- évolution ----------
    await E("()=>{ closeModal(); render(); }"); await w(900); await shot("panneau"); await g.click(".bil-a [data-bil^='suivi']"); await w(500); t = NB(await g.inner_text("#modal .modal"))
    chk("Évolution : ouverture, encaissement, échange, comptage et écart", all(k in t for k in ["Ouverture","Encaissement CMD-900","3 × 1 000","Monnaie échangée","Relève de midi","Manquant 1 000 F","Versement en banque"]), t[:1500])
    fin = await E("()=>{ const L=BIL.evolution(cashSession()); return BIL.total(L.at(-1).apres) }"); chk("Évolution : la dernière ligne vaut le tiroir", fin == x["total"], str(fin)); await shot("evolution")

    # ---------- rechargement ----------
    await g.reload(); await w(2500); await E("()=>{ tab='cash'; render(); }"); z = await etat(); chk("Après rechargement : même tiroir", z == x, str(z))

    # ---------- clôture ----------
    await g.click("#c2-close"); await w(500); await g.click("#cc-ok"); await w(300)
    chk("Clôture sans compter : refusée", "Comptez les espèces" in await toast() and await E("()=>!!cashSession()"))
    await grille("ccb", z["live"]); chk("Clôture : manquant de 1 000 F retrouvé", "Manquant 1 000 F" in NB(await g.inner_text("#cc-gap")), await g.inner_text("#cc-gap"))
    await g.fill("#cc-keep", "9000"); t = NB(await g.inner_text("#cc-garde")); chk("Clôture : billets à garder et à verser", "Gardez" in t and "Versez "+NB(f"{z['total']-9000:,}".replace(",", " "))+" F" in t, t)
    # horloge arrêtée : la clôture et l'essai de réouverture tombent dans la même minute, quelle que soit la vitesse de la machine
    await E("()=>{ const D=Date, fige=D.now(); window.__D=D; window.Date=class extends D{ constructor(...a){ if(a.length) super(...a); else super(fige); } }; }")
    await shot("cloture"); await w(1000); await g.click("#cc-ok"); await w(1500)
    s = await E("()=>S.cashSessions.at(-1)"); val = lambda q: sum(int(k.replace("p",""))*n for k, n in q.items())
    chk("Session clôturée : billetage, bilan et fonds gardé enregistrés", s["closedAt"] and s["billet"] == z["live"] and val(s["keepBillet"]) == 9000 and s["gap"] == -1000 and s["bilan"]["p"] == z["live"], json.dumps(s))
    # textes écrits dans le PDF (le fichier, lui, est compressé)
    LIRE = """()=>{ const L=[], o=DOC.pdf; DOC.pdf=x=>{ const D=o(x), t=D.doc.text; D.doc.text=function(s){ L.push([].concat(s).join(' ')); return t.apply(this,arguments); }; return D; }; try{ const n=pdfCashClosing(S.cashSessions.at(-1)).getNumberOfPages(); return L.concat('pages:'+n).join(' | '); }finally{ DOC.pdf=o; } }"""
    pdf = NB(await E(LIRE))
    chk("Arrêté PDF : billetage, évolution et comptages, sur une page", all(k in pdf for k in ["Billetage","Ouverture","Sortis","Corrigés","Prévu","Compté","Gardé","À verser","Billet de 1 000","Pièce de 500","Relève de midi","manquant de 1 000 F","pages:1"]), pdf[:3000])
    if SHOTS:
        import base64; open(os.path.join(SHOTS, "arrete.pdf"), "wb").write(base64.b64decode((await E("()=>pdfCashClosing(S.cashSessions.at(-1)).output('datauristring')")).split(",")[1]))
        open(os.path.join(SHOTS, "ancien.pdf"), "wb").write(base64.b64decode((await E("()=>pdfCashClosing({id:1,openedAt:'2026-12-01 08:00',closedAt:'2026-12-01 19:00',openedBy:'A',closedBy:'B',countedAmount:5000,expectedCash:5000,gap:0,billet:{1000:5}}).output('datauristring')")).split(",")[1]))
    await E("()=>showCashHistory()"); await w(300); await g.click("#modal [data-bil^='suivi']"); await w(400); t = NB(await g.inner_text("#modal .modal")); chk("Évolution consultable après la clôture", "Prévu" in t and "Compté" in t and "CMD-900" in t, t[:300])

    # ---------- lendemain ----------
    await E("()=>{ closeModal(); openCashSession(); }"); await w(400); await g.click("#co-ok"); await w(300)
    chk("Rouvrir dans la même minute que la clôture : refusé (les opérations compteraient deux fois)", "dans une minute" in await toast() and not await E("()=>!!cashSession()"))
    # cinq minutes plus tard
    await E("()=>{ const D=window.__D; window.Date=class extends D{ constructor(...a){ if(a.length) super(...a); else super(D.now()+3e5); } }; closeModal(); openCashSession(); }"); await w(1300)
    chk("Ouverture suivante : billets gardés repris", await g.input_value("#co-float") == "9000" and "vérifiez" in await g.inner_text("#modal"))
    await g.fill("#co-float", "8000"); await g.click("#co-ok"); await w(1500); e = await etat(); chk("Fonds corrigé à la main : billets inconnus, à préciser", e["live"] == {} and e["reste"] == 8000, str(e))
    # sortie de billets inconnus : jamais de tiroir négatif silencieux
    await E("async()=>{ const s=cashSession(); s.bil=[{id:nid(),ts:now(),by:'x',k:'echange',e:{'1000':5},s:{'5000':1}}]; await save(); render(); }"); await w(400)
    chk("Coupure négative : recomptage demandé", "À recompter" in await g.inner_text(".bil-p"))
    # total seul à la clôture
    await g.click("#c2-close"); await w(400); await g.click("[data-bil='global']"); await g.fill("#cc-counted", "8000"); await g.click("#cc-ok"); await w(1500)
    s = await E("()=>S.cashSessions.at(-1)"); pdf = await E(LIRE)
    chk("Total seul : accepté, l'arrêté dit « billetage non saisi »", s["closedAt"] and s["billet"] is None and "Billetage non saisi" in pdf, json.dumps(s))

    # ---------- droits ----------
    r = await E("""()=>{ const s={id:1,openedAt:now(),openedBy:'x',openingFloat:0,closedAt:null}, u=me(), garde=u.role; u.role='vendeur'; u.perms={cash_expense:true}; try{ return [can('orders_pay'), BILV.panneau(s)] }finally{ u.role=garde; } }""")
    chk("Sans le droit d'encaisser : lecture seule", r[0] is False and "compter" not in r[1] and "echanger" not in r[1] and "suivi" in r[1])
    await b.close()

async def telephone(pw, log):
    b, ctx = await new_ctx(pw, mobile=True); g = await ouvrir(ctx, log); E = g.evaluate; d = await E(SEED); w = g.wait_for_timeout
    async def large(n):
        r = await E("()=>{ const m=document.querySelector('#modal .modal'); return [document.documentElement.scrollWidth-innerWidth, m?m.scrollWidth-m.clientWidth:0, [...document.querySelectorAll('#modal [data-bil],.bil-p button')].filter(b=>b.offsetParent&&b.getBoundingClientRect().height<40&&!b.classList.contains('vt-link')&&!b.classList.contains('sm')).length] }")
        chk("Téléphone, "+n+" : aucun débordement, boutons assez grands", r[0] <= 0 and r[1] <= 0 and r[2] == 0, str(r))
        if SHOTS: await g.screenshot(path=os.path.join(SHOTS, "tel-"+n+".png"))
    await E("()=>openCashSession()"); await w(500); await large("ouverture")
    for k, n in {"1000": 8, "500": 6, "100": 10}.items(): await g.fill(f"[data-bil-q='cob|{k}']", str(n))
    await g.tap("#co-ok"); await w(1500); await E(f"()=>openPayment({d['ids'][0]})"); await w(1300); await g.tap("[data-bil='recu:10000']"); await w(200); await large("encaisser")
    await g.tap("#py-ok"); await w(1500); await E("()=>{ closeModal(); render(); document.querySelector('.bil-p').scrollIntoView(); }"); await w(300); await large("panneau")
    e = await E("()=>BIL.etat(cashSession()).live"); chk("Téléphone : tiroir suivi", e == {"10000":1,"1000":5,"500":5,"100":10}, str(e))
    await g.tap("[data-bil='compter']"); await w(500)
    for _ in range(3): await g.tap("[data-bil='pas:cpt|1000|1']")
    chk("Téléphone : appuis rapides sur + tous comptés", await g.input_value("[data-bil-q='cpt|1000']") == "3"); await large("compter")
    await E("()=>{ closeModal(); BILV.suivi(cashSession().id); }"); await w(400); await large("evolution")
    await E("()=>{ closeModal(); closeCashSession(); }"); await w(400); await large("cloture"); await b.close()

asyncio.run(main())
