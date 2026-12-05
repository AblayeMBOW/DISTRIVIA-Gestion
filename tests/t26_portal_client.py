"""Lot Portail-1 — espace client : tableau de bord (données réelles), espace financier (encours, échu / non échu,
avoirs, relevé), paiement déclaré (jamais validé automatiquement) puis encaissé ou refusé dans Gestion,
notifications lues / non lues persistées, favoris synchronisés, produits habituels, cloisonnement entre clients."""
import asyncio, sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from harness import *
R = []
def chk(n, ok, d=""): R.append((n, bool(ok))); print("OK  " if ok else "FAIL", n, d)
N = lambda s: s.replace(" "," ").replace("\xa0"," ")
SHOTS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "shots")

async def signup(p, name, email):
    await p.evaluate("()=>{ go('client-auth'); switchAuth('signup'); }"); await p.wait_for_timeout(300)
    await p.fill("#a-name", name); await p.fill("#a-phone","+221771112233"); await p.fill("#a-email", email); await p.fill("#a-pass","secret12")
    await p.evaluate("()=>doSignup('client')"); await p.wait_for_timeout(1500)
    await p.evaluate(f"()=>{{ window.__fakeVerify('{email}'); return recheckVerified(); }}"); await p.wait_for_timeout(800)

async def main():
    serve(); log = Log()
    async with async_playwright() as pw:
        b, ctx = await new_ctx(pw)
        g = await ctx.new_page(); log.attach(g, "gestion")
        await g.goto(url("gestion")); await owner_login(g)
        if await g.locator("#su-name").count():
            await g.fill("#su-name","Ablaye"); await g.fill("#su-login","admin"); await g.fill("#su-pass","test1234"); await g.fill("#su-pass2","test1234"); await g.click("#su-go"); await g.wait_for_timeout(1200)
        E = g.evaluate
        nums = await E("""async()=>{
          const D=n=>new Date(Date.now()-n*864e5).toISOString().slice(0,10);
          const p={id:nid(),name:'Gobelet carton 8oz',family:'Restauration & take-away',price:5000,cost:3000,stock:0,alert:5}; S.products.push(p); stockMove(p,300,'creation','','init');
          const c={id:nid(),matricule:nextMatricule(),name:'Awa Traiteur',email:'awa@test.sn',dial:'+221',local:'771112233',phone:'+221 771112233',tier:'detail',remise:0,customPrices:{},creditLimit:300000,payTerms:30,created:D(200)}; S.clients.push(c);
          const c2={id:nid(),matricule:nextMatricule(),name:'Binta Events',email:'binta@test.sn',dial:'+221',local:'772223344',phone:'+221 772223344',tier:'detail',remise:0,customPrices:{},created:D(100)}; S.clients.push(c2);
          const O=(cl,opt)=>{ const o=Object.assign({id:nid(),num:'CMD-'+String(S.orderSeq++).padStart(4,'0'),clientId:cl.id,payMode:'comptant',lines:[{productId:p.id,qty:10,price:5000}],status:'paid',delivered:true,payments:[]},opt); o.deliveredDate=o.deliveredDate||o.date; S.orders.push(o); stockMove(p,-o.lines[0].qty,'vente',o.num); return o; };
          const o1=O(c,{date:D(60),payMode:'credit',dueDate:D(30),status:'partial',payments:[{id:nid(),amount:20000,date:D(50),method:'Wave'}]});
          const o2=O(c,{date:D(20),payments:[{id:nid(),amount:50000,date:D(20),method:'Wave'}]});
          o2.returns=[{id:nid(),num:'AV-0001',date:D(15),ts:Date.now(),by:'Ablaye',reason:'Gobelets abîmés',restock:false,lines:[{i:0,qty:2}],amount:10000,refund:0,credit:10000}];
          const o3=O(c,{date:D(3),payMode:'credit',dueDate:D(-27),status:'unpaid'});
          const o4=O(c2,{date:D(4),payMode:'credit',dueDate:D(-26),status:'unpaid'});
          S.cashSessions=(S.cashSessions||[]).concat([{id:nid(),openedAt:now(),openedBy:me().name,float:0}]);
          await save(); await _publishPortalInvoicesNow(); return [o1.num,o2.num,o3.num,o4.num]; }""")
        O1, O2, O3, O4 = nums
        pubs = await E("()=>Object.keys((JSON.parse(localStorage.getItem('__fakefs__'))||{}).portal_clientdata||{}).length")
        chk("Gestion publie un dossier par client (2 clients)", pubs>=2, str(pubs))
        # ---------- Portail : client Awa
        p = await ctx.new_page(); log.attach(p, "portail")
        await p.goto(url("portail")); await p.wait_for_timeout(1200)
        await signup(p, "Awa", "awa@test.sn")
        await p.evaluate("()=>{ go('client'); setTab('home'); }"); await p.wait_for_timeout(1800)
        P = p.evaluate
        txt = N(await p.inner_text("#acct-body"))
        chk("Tableau de bord par défaut après connexion", await P("()=>acctTab")=="home" and "Achats sur 12 mois" in txt)
        chk("KPI achats 12 mois = 140 000 (retour déduit)", "140 000 FCFA" in txt, txt[:400])
        chk("KPI solde à payer 80 000 / échu 30 000 / avoir 10 000", "80 000 FCFA" in txt and "30 000 FCFA" in txt and "10 000 FCFA" in txt)
        chk("Alerte échéance dépassée affichée", "échéance(s) dépassée(s)" in txt)
        chk("Graphique 6 mois + comparaison période", await p.locator(".cs-bars .cs-bar").count()==6 and ("vs 6 mois précédents" in txt or "première période d'achats" in txt))
        chk("Dernières commandes et derniers paiements réels", O1 in txt and O3 in txt and "Wave" in txt)
        chk("Aucune donnée d'un autre client (CMD de Binta absente)", O4 not in txt)
        await p.screenshot(path=os.path.join(SHOTS,"portail-dashboard.png"), full_page=True)
        # ---------- Finances
        await P("()=>setTab('invoices')"); await p.wait_for_timeout(1200)
        txt = N(await p.inner_text("#acct-body"))
        chk("Situation : encours 80 000, échu 30 000, non échu 50 000, crédit dispo 220 000", all(x in txt for x in ["80 000 FCFA","30 000 FCFA","50 000 FCFA","220 000 FCFA"]), txt[:300])
        chk("Délai de paiement accordé affiché (30 jours)", "30 jours" in txt)
        chk("Échéances dépassées listées avec mention « échue »", "Échéances dépassées" in txt and "échue" in txt)
        await P("()=>{ finTab='avoirs'; renderAcctBody(); }"); await p.wait_for_timeout(900)
        txt = N(await p.inner_text("#acct-body"))
        chk("Avoirs : AV-0001 10 000 avec motif", "AV-0001" in txt and "Gobelets abîmés" in txt)
        await P("()=>{ finTab='statement'; window.__stFrom=new Date(Date.now()-365*864e5).toISOString().slice(0,10); renderAcctBody(); }"); await p.wait_for_timeout(900)
        txt = N(await p.inner_text("#acct-body"))
        clos = await P("()=>statementRows(_csCache.data, window.__stFrom, today()).closing")
        chk("Relevé : solde de clôture = encours − avoir (70 000)", round(clos)==70000 and "70 000 FCFA" in txt, str(clos))
        async with p.expect_download() as dl:
            await P("()=>downloadStatement('csv')")
        d = await dl.value; path = await d.path(); csv = open(path, encoding="utf-8-sig").read()
        chk("Relevé CSV téléchargé (ouverture, mouvements, clôture)", "Solde d'ouverture" in csv and "Solde de clôture" in csv and "Avoir AV-0001" in csv)
        async with p.expect_download() as dl2:
            await P("()=>downloadStatement('pdf')")
        chk("Relevé PDF téléchargé", (await dl2.value).suggested_filename.endswith(".pdf"))
        # ---------- Paiement déclaré
        await P(f"()=>openPayDecl('{O1}')"); await p.wait_for_timeout(900)
        chk("Formulaire prérempli avec le reste dû (30 000)", await p.input_value("#pd-a")=="30000")
        await p.fill("#pd-a","40000"); await p.click("#pd-ok"); await p.wait_for_timeout(1300)
        chk("Montant supérieur au reste dû refusé", "dépasse le reste dû" in await p.inner_text("#pd-err"))
        await p.fill("#pd-a","30000"); await p.select_option("#pd-m","Wave"); await p.fill("#pd-r",""); await p.click("#pd-ok"); await p.wait_for_timeout(1300)
        chk("Référence obligatoire pour Wave", "référence" in (await p.inner_text("#pd-err")).lower())
        await p.fill("#pd-r","TXWAVE123"); await P("()=>{ const x=el('pd-ok'); x.click(); x.click(); }")
        await p.wait_for_timeout(1500)
        proofs = await P("()=>Object.values((JSON.parse(localStorage.getItem('__fakefs__'))||{}).portal_payproofs||{})")
        chk("Une seule déclaration enregistrée malgré le double clic", len(proofs)==1, str(len(proofs)))
        pr = proofs[0] if proofs else {}
        chk("Déclaration « submitted », liée au client et à la commande", pr.get("status")=="submitted" and pr.get("orderNum")==O1 and pr.get("amount")==30000 and pr.get("client_email")=="awa@test.sn")
        txt = N(await p.inner_text("#acct-body"))
        chk("Statut « En vérification » visible ; solde inchangé (non auto-validé)", "En vérification" in txt and await P("()=>finSummary(_csCache.data,_csCache.proofs).encours")==80000)
        await P(f"()=>openPayDecl('{O1}')"); await p.wait_for_timeout(800)
        await p.fill("#pd-a","30000"); await p.fill("#pd-r","TXWAVE123"); await p.click("#pd-ok"); await p.wait_for_timeout(1300)
        chk("Doublon de déclaration bloqué", "déjà été déclaré" in await p.inner_text("#pd-err"))
        await P("()=>closeModal()")
        # ---------- Notifications
        await P("()=>setTab('home')"); await p.wait_for_timeout(1500)
        bell = await P("()=>+(document.getElementById('bell-n')||{}).textContent||0")
        chk("Cloche : notifications non lues comptées", bell>=3, str(bell))
        await P("()=>setTab('notifs')"); await p.wait_for_timeout(1200)
        n_un = await p.locator(".cs-notif.unread").count()
        chk("Centre de notifications : non lues mises en évidence", n_un==bell, f"{n_un}/{bell}")
        await P("()=>{ notifFilter='finance'; renderAcctBody(); }"); await p.wait_for_timeout(900)
        ftxt = N(await p.inner_text("#acct-body"))
        chk("Filtre Finances : échéance dépassée et proche", "Échéance dépassée" in ftxt and "Commande livrée" not in ftxt)
        await P("()=>{ notifFilter='all'; renderAcctBody(); }"); await p.wait_for_timeout(900)
        await p.click("#nt-all"); await p.wait_for_timeout(1200)
        chk("Tout marquer comme lu → compteur à 0", await p.locator(".cs-notif.unread").count()==0 and await P("()=>document.getElementById('bell-n').style.display")=="none")
        uid = await P("()=>session.id")
        doc = await P(f"()=>(JSON.parse(localStorage.getItem('__fakefs__')).portal_clients||{{}})['{uid}']")
        chk("Lecture des notifications enregistrée sur le compte (multi-appareils)", len(doc.get("notifRead",[]))>=bell)
        # ---------- Favoris + produits habituels
        await P("()=>{ loadCatalog(true); }"); await p.wait_for_timeout(800)
        await P("()=>toggleFav('Gobelet carton 8oz')"); await p.wait_for_timeout(1400)
        doc = await P(f"()=>(JSON.parse(localStorage.getItem('__fakefs__')).portal_clients||{{}})['{uid}']")
        chk("Favori synchronisé sur le compte client", "Gobelet carton 8oz" in (doc.get("favorites") or []))
        await P("()=>setTab('new')"); await p.wait_for_timeout(1200)
        chk("Nouvelle commande : « Vos produits habituels » issus des commandes réelles", "Vos produits habituels" in await p.inner_text("#acct-body") and "Gobelet carton 8oz" in await p.inner_text("#acct-body"))
        # mobile
        await p.set_viewport_size({"width":390,"height":844}); await P("()=>setTab('home')"); await p.wait_for_timeout(1400)
        ov = await P("()=>document.documentElement.scrollWidth>window.innerWidth+1")
        chk("Mobile 390 px : tableau de bord sans débordement horizontal", not ov)
        await p.screenshot(path=os.path.join(SHOTS,"portail-dashboard-mobile.png"), full_page=True)
        await P("()=>{ document.documentElement.setAttribute('data-theme','dark'); setTab('invoices'); }"); await p.wait_for_timeout(1200)
        await p.screenshot(path=os.path.join(SHOTS,"portail-finances-dark.png"), full_page=True)
        await P("()=>document.documentElement.setAttribute('data-theme','light')"); await p.set_viewport_size({"width":1440,"height":900})
        # ---------- Gestion : vérification, encaissement, refus
        await E("()=>{ tab='weborders'; render(); }"); await g.wait_for_timeout(1500)
        gt = N(await g.inner_text("main"))
        chk("Gestion : paiement déclaré visible « À vérifier »", "paiements déclarés par les clients" in gt.lower() and "TXWAVE123" in gt and "à vérifier" in gt.lower())
        await g.click("[data-proofok]"); await g.wait_for_timeout(900)
        chk("Encaissement prérempli avec le montant déclaré", await g.input_value("#py-amt")=="30000" and "Montant déclaré par le client" in N(await g.inner_text("#modal")))
        await g.click("[data-pm='Wave']"); await g.click("#py-ok"); await g.wait_for_timeout(2000)
        r = await E(f"()=>{{ const o=S.orders.find(x=>x.num==='{O1}'); return [orderPaid(o), orderDue(o)]; }}")
        st = await E("()=>Object.values(JSON.parse(localStorage.getItem('__fakefs__')).portal_payproofs)[0]")
        chk("Encaissé dans Gestion (payé 50 000, soldé) et justificatif « validated »", r==[50000,0] and st.get("status")=="validated" and st.get("decidedBy"), f"{r} {st.get('status')}")
        await E("()=>{ closeModal&&closeModal(); }")
        # second justificatif (déposé par Awa) puis refus motivé
        await P(f"()=>openPayDecl('{O3}')"); await p.wait_for_timeout(900)
        await p.fill("#pd-a","50000"); await p.select_option("#pd-m","Orange Money"); await p.fill("#pd-r","OM-777"); await p.click("#pd-ok"); await p.wait_for_timeout(1500)
        await E("()=>{ tab='weborders'; render(); }"); await g.wait_for_timeout(1500)
        await g.click("[data-proofko]"); await g.wait_for_timeout(500)
        await g.fill("#pk-r","a"); await g.click("#pk-ok"); await g.wait_for_timeout(1300)
        chk("Refus sans motif bloqué", await g.locator("#pk-r").count()==1)
        await g.fill("#pk-r","Paiement OM non reçu"); await g.click("#pk-ok"); await g.wait_for_timeout(1200)
        allp = await E("()=>Object.values(JSON.parse(localStorage.getItem('__fakefs__')).portal_payproofs).map(x=>[x.orderNum,x.status,x.rejectReason||''])")
        chk("Refus enregistré avec motif ; commande non encaissée", [O3,"rejected","Paiement OM non reçu"] in allp and await E(f"()=>orderPaid(S.orders.find(x=>x.num==='{O3}'))")==0, str(allp))
        await E("()=>_publishPortalInvoicesNow()"); await g.wait_for_timeout(1500)
        # ---------- Retour côté client
        await P("()=>{ _csCache=null; _myDataCache=null; setTab('home'); }"); await p.wait_for_timeout(2000)
        txt = N(await p.inner_text("#acct-body"))
        chk("Client : solde mis à jour après encaissement (50 000, plus d'échu)", "50 000 FCFA" in txt and "échéance(s) dépassée(s)" not in txt)
        await P("()=>setTab('notifs')"); await p.wait_for_timeout(1200)
        txt = N(await p.inner_text("#acct-body"))
        chk("Notifications : paiement confirmé + paiement non confirmé avec motif", "Paiement confirmé" in txt and "Paiement OM non reçu" in txt)
        # ---------- Cloisonnement : Binta ne voit que ses données
        await P("()=>logout()"); await p.wait_for_timeout(800)
        await signup(p, "Binta", "binta@test.sn")
        await P("()=>{ go('client'); setTab('home'); }"); await p.wait_for_timeout(1800)
        txt = N(await p.inner_text("#acct-body"))
        chk("Autre client : ses commandes seulement, aucun justificatif d'Awa", O4 in txt and O1 not in txt and O3 not in txt and await P("()=>(_csCache.proofs||[]).length")==0)
        await P("()=>setTab('invoices')"); await p.wait_for_timeout(1000)
        chk("Autre client : situation propre (50 000, pas d'avoir AV-0001)", "AV-0001" not in await p.inner_text("#acct-body") and "50 000 FCFA" in N(await p.inner_text("#acct-body")))
        await b.close()
    errs = [x for x in log.items if "404" not in x[2] and "Auth" not in x[2] and "ERR_FAILED" not in x[2] and "favicon" not in x[2]]
    print("\n--- erreurs ---"); [print(x[:3]) for x in errs]
    chk("Aucune erreur JavaScript", not [x for x in errs if x[1]=="pageerror"])
    print(f"\n{sum(ok for _,ok in R)}/{len(R)} réussis")
asyncio.run(main())
