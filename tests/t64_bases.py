"""Base réelle et base d'essais (chantier 3) : deux projets, et rien ne passe de l'une à l'autre — ni comptes, ni données,
ni saisies en attente, ni paniers, ni liens. Reprise du catalogue vers la vraie base. Tant que la base réelle n'est pas
configurée, l'application se comporte exactement comme avant."""
import asyncio, os, subprocess, sys, tempfile
os.environ["DISTRIVIA_REELLE"] = "1"
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import harness
from harness import *
R = []
def chk(n, ok, d=""): R.append((n, bool(ok))); print("OK  " if ok else "FAIL", n, "" if ok else d)
SHOTS = os.environ.get("DISTRIVIA_SHOTS")
PROJET = "()=>firebase.app().options.projectId"
BRUT = "()=>{ const f=document.createElement('iframe'); f.src='about:blank'; document.body.appendChild(f); const s=f.contentWindow.localStorage, o={}; for(let i=0;i<s.length;i++) o[s.key(i)]=s.getItem(s.key(i)); f.remove(); return o; }"   # stockage vu sans le cloisonnement
async def shot(p, n):
    if SHOTS: await p.bring_to_front(); await p.screenshot(path=os.path.join(SHOTS, n + ".png"))
async def installer(p, qui):
    await owner_login(p)
    await p.fill("#su-name", qui); await p.fill("#su-login", "admin"); await p.fill("#su-pass", "test1234"); await p.fill("#su-pass2", "test1234"); await p.click("#su-go"); await p.wait_for_timeout(1500)
async def client(p, nom):
    await p.evaluate("(n)=>{ S.clients.push({id:nid(),matricule:nextMatricule(),name:n,tier:'detail',remise:0,customPrices:{}}); save(); }", nom); await p.wait_for_timeout(900)

PROFIL = "()=>{ session={kind:'client',id:'c1',name:'Client',email:'client@acme.test'}; view='client'; acctTab='profile'; render(); }"
async def APRES_ACCES(pw, log):
    """Même base sur un appareil neuf : l'administrateur autorise Moussa, pas Awa ; chacun ouvre ensuite les trois applications."""
    b, ctx = await new_ctx(pw); E = { "cases": 0, "apres": [] }; n = lambda p: p.locator(".dv-bases").count()
    g = await ctx.new_page(); log.attach(g, "gestion"); await g.goto(url("gestion")); await g.wait_for_timeout(1200); await installer(g, "Admin")
    await g.evaluate("""async()=>{ for(const l of ['awa','moussa']){ const u={id:nid(),name:l,login:l,role:'employee',perms:{orders_create:true,base_essais:l==='moussa'},active:true}; await provisionStaff(u,l+'2026'); S.users.push(u); } await save(); }"""); await g.wait_for_timeout(900)
    for l in ("awa", "moussa"):
        await deconnecter(g); await g.wait_for_selector("#sl-go"); await g.fill("#sl-id", l); await g.fill("#sl-pass", l + "2026"); await g.click("#sl-go"); await g.wait_for_function("()=>!!(session&&navCur)")
        await g.evaluate("()=>openProfile()"); await g.wait_for_timeout(300); E[l] = [await n(g)]; E["cases"] += await g.locator("[data-cb-acces]").count(); await shot(g, "acces-" + l)
        w = await ctx.new_page(); log.attach(w, "workspace"); await w.goto(url("workspace")); await w.wait_for_timeout(1200)
        if await w.locator("#lg-login").count(): await w.fill("#lg-login", l); await w.fill("#lg-pass", l + "2026"); await w.click("#lg-go")
        await w.wait_for_function("()=>!!session"); await w.wait_for_timeout(500); E[l].append(await n(w))
        p = await ctx.new_page(); log.attach(p, "portail"); await p.goto(url("portail")); await p.wait_for_timeout(1000); await p.evaluate(PROFIL); await p.wait_for_timeout(300); E[l].append(await n(p))
        if l == "moussa":
            await deconnecter(g); await g.wait_for_selector("#sl-go"); await p.reload(); await p.wait_for_timeout(900); await p.evaluate(PROFIL); await p.wait_for_timeout(300); E["apres"] = [await n(g), await n(p)]
        await w.close(); await p.close()
    await b.close(); return E

async def main():
    serve(); log = Log()
    # ---------- fichiers ----------
    pages = [os.path.join(ROOT, "distrivia-" + a, "index.html") for a in ("gestion", "portail", "workspace")]
    r = subprocess.run(["node", os.path.join(ROOT, "distrivia-gestion", "tools", "sync-base.mjs"), "--check", *pages], capture_output=True, text=True)
    chk("Le choix de la base est identique dans les trois applications", r.returncode == 0, r.stdout)
    src = open(os.path.join(ROOT, "distrivia-gestion", "partage", "distrivia-base.js"), encoding="utf-8").read()
    ids = re.findall(r'projectId: "([^"]+)"', src)
    chk("Les bases configurées sont deux projets différents", len(ids) == len(set(ids)) and "distrivia-group" in ids, ids)
    for p in pages:
        h = open(p, encoding="utf-8").read(); app = p.split("distrivia-")[-1].split("/")[0]
        chk(f"{app} : premier script de la page, aucune autre configuration", h.index("<<DISTRIVIA-BASE>>") < h.index("localStorage.getItem") and h.count("AIza") == src.count("AIza"))
        m = json.load(open(os.path.join(os.path.dirname(p), "manifest-essais.json"), encoding="utf-8"))
        chk(f"{app} : version d'essais installable à part", m["start_url"] == "./?base=essais" and m["name"].startswith("ESSAIS"))
    async with async_playwright() as pw:
        b, ctx = await new_ctx(pw)
        async def ouvrir(app, q=""):
            p = await ctx.new_page(); log.attach(p, app); await p.goto(url(app) + q); await p.wait_for_timeout(1300); return p
        # ---------- essais d'abord : l'appareil a déjà servi avant l'ouverture ----------
        e = await ouvrir("gestion", "?base=essais")
        chk("Adresse d'essais : projet d'essais, bandeau et cadre", await e.evaluate(PROJET) == "distrivia-group" and await e.locator("#base-essais").is_visible() and await e.locator("#base-cadre").count() == 1)
        await shot(e, "essais-connexion")
        await installer(e, "Admin essais")
        await e.evaluate("""async()=>{ S.settings.company.phone1='+221 33 000 00 00'; S.settings.loyaltyPer=2500;
          const a={id:nid(),name:'Gobelet essai',family:'Restauration & take-away',price:1000,cost:600,stock:0,alert:3,unit:'paquet',sku:'GOB-1',secretEssai:'x',packs:[{id:'k1',name:'carton',size:10,price:9000}],defPack:'k1',history:[{d:'2026-12-01',a:'essai'}]}; S.products.push(a); stockMove(a,50,'réception','ESSAI');
          S.products.push({id:nid(),name:'Fiche fermée',family:'Autre',price:1,cost:1,stock:0,alert:-1,active:false,replacedBy:a.id});
          await save(); }"""); await client(e, "Client des essais")
        await e.evaluate("()=>{ S.orders.push({id:nid(),num:'CMD-0001',date:today(),clientId:S.clients[0].id,payMode:'comptant',lines:[{productId:S.products[0].id,qty:2,price:1000}],status:'pending',payments:[],trackToken:'JETON'}); return save(); }"); await e.wait_for_timeout(700)
        # une saisie d'essai reste en attente, sans réseau
        await e.evaluate("()=>__reseau(false)"); await client(e, "Essai en attente"); await e.wait_for_timeout(600)
        idb = "async()=>(await indexedDB.databases()).map(d=>d.name).filter(n=>/distrivia/.test(n)).sort()"
        # ---------- vraie base, même appareil, en même temps ----------
        g = await ouvrir("gestion")
        chk("Adresse habituelle : projet réel, ni bandeau ni cadre", await g.evaluate(PROJET) == SIMULE and await g.locator("#base-essais, #base-cadre").count() == 0)
        chk("Vraie base : la session d'essais n'y ouvre rien", await g.locator("#sl-go").count() == 1)
        await g.fill("#sl-id", OWNER); await g.fill("#sl-pass", "proprio123"); await g.click("#sl-go"); await g.wait_for_timeout(1500)
        chk("Vraie base : le compte d'essais n'existe pas", await g.locator("#sl-go").count() == 1 and await g.locator(".alertbox").count() == 1)
        await installer(g, "Admin réel")
        chk("Vraie base : vide au départ (ni produit, ni client, ni commande, ni saisie en attente)", await g.evaluate("()=>[S.products,S.clients,S.orders,S.stockMoves||[]].every(x=>!x.length) && S.users.length===1 && _netState==='ok'"))
        await client(g, "Client réel")
        await e.evaluate("()=>__reseau(true)"); await e.wait_for_timeout(500)
        ok = await until(lambda: e.evaluate("()=>(localStorage.getItem('__fakefs__:distrivia-group')||'').includes('Essai en attente')"))
        brut = await g.evaluate(BRUT); reel, ess = brut.get("__fakefs__", ""), brut.get("__fakefs__:distrivia-group", "")
        chk("La saisie d'essai en attente part dans la base d'essais seulement", ok and "Essai en attente" not in reel)
        chk("Chaque client n'est que dans sa base", "Client réel" in reel and "Client réel" not in ess and "Client des essais" in ess and "Client des essais" not in reel)
        chk("Mémoire de l'appareil : deux bases locales distinctes", {"distrivia-gestion", "reelle:distrivia-gestion"} <= set(await g.evaluate(idb)), await g.evaluate(idb))
        hors = [k for k in brut if "distrivia" in k and not k.startswith(("reelle:", "__"))]
        chk("Sessions rangées à part", "distrivia-session" in brut and "reelle:distrivia-session" in brut and brut["distrivia-session"] != "" , hors)
        # ---------- rester dans la bonne base ----------
        await e.reload(); await e.wait_for_timeout(1300)
        chk("Essais : gardés au rechargement, session comprise", await e.evaluate(PROJET) == "distrivia-group" and await e.evaluate("()=>S.clients.length") == 2 and await e.locator("#base-essais").count() == 1)
        await e.evaluate("()=>{ tab='clients'; render(); goRecord('client', S.clients[0].id); }"); await e.wait_for_timeout(500)
        a1 = e.url; await e.evaluate("()=>exitRecord()"); await e.wait_for_timeout(200)
        chk("Essais : l'adresse le dit toujours, fiche ouverte ou fermée", "base=essais" in a1 and "#fiche" in a1 and "base=essais" in e.url and "#" not in e.url, [a1, e.url])
        n = await ouvrir("gestion", "?" + a1.split("?", 1)[1])
        chk("Essais : adresse copiée dans un nouvel onglet, même base et même fiche", await n.evaluate(PROJET) == "distrivia-group" and await n.evaluate("()=>!!route && route.type==='client'")); await n.close()
        L = "()=>[portalTrackURL({trackToken:'J'}), orderTrackURL({num:'CMD-1'})]"
        le, lr = await e.evaluate(L), await g.evaluate(L)
        chk("Liens envoyés aux clients : ceux des essais mènent aux essais, les vrais sont inchangés", all("base=essais" in x for x in le) and "cmd=J" in le[0] and not any("base=" in x for x in lr), [le, lr])
        await shot(e, "essais-gestion")
        # ---------- catalogue ----------
        await e.evaluate("()=>{ tab='backup'; render(); }"); await e.wait_for_timeout(300); await shot(e, "essais-sauvegarde")
        async with e.expect_download() as dl: await e.click("#cb-sortir")
        d = tempfile.mkdtemp(); cat = os.path.join(d, "cat.json"); await (await dl.value).save_as(cat); C = json.load(open(cat, encoding="utf-8"))
        async with e.expect_download() as dl: await e.click("#bk-export")
        sauv = os.path.join(d, "sauv.json"); await (await dl.value).save_as(sauv)
        chk("Catalogue : produits en vente et réglages, rien d'autre", [p["name"] for p in C["produits"]] == ["Gobelet essai"] and set(C) == {"format", "version", "base", "le", "produits", "reglages"} and not ({"stock", "history", "id", "secretEssai"} & set(C["produits"][0])) and "Client" not in json.dumps(C), C)
        await g.evaluate("()=>{ S.clients=[]; return save(); }"); await g.evaluate("()=>{ tab='backup'; render(); }"); await g.wait_for_timeout(500); await shot(g, "reelle-reprise")
        await g.set_input_files("#cb-fichier", sauv); await g.wait_for_timeout(300)
        chk("Vraie base : une sauvegarde d'essais n'est pas acceptée comme catalogue", await g.evaluate("()=>S.products.length") == 0 and await g.locator("#cf-yes").count() == 0)
        await g.set_input_files("#bk-file", sauv); await g.wait_for_timeout(700)
        chk("Vraie base : restaurer une sauvegarde d'essais est refusé", await g.evaluate("()=>S.orders.length===0 && S.users[0].name==='Admin réel'"))
        await g.set_input_files("#cb-fichier", cat); await g.wait_for_timeout(300); await shot(g, "reelle-confirmation"); await g.click("#cf-yes"); await g.wait_for_timeout(1200)
        P = await g.evaluate("()=>S.products"); seq = await g.evaluate("()=>S.seq")
        chk("Reprise : produit complet, stock à zéro, aucun mouvement", len(P) == 1 and P[0]["price"] == 1000 and P[0]["cost"] == 600 and P[0]["packs"][0]["size"] == 10 and P[0]["stock"] == 0 and await g.evaluate("()=>(S.stockMoves||[]).length") == 0 and P[0]["id"] < seq, P)
        chk("Reprise : réglages de l'entreprise", await g.evaluate("()=>S.settings.company.phone1==='+221 33 000 00 00' && S.settings.loyaltyPer===2500"))
        chk("Reprise : une seule fois", await g.locator("#cb-entrer").count() == 0 and bool(await g.evaluate("(f)=>CATB.refus(S,f)", C)))
        chk("Reprise : les compteurs repartent de 1", await g.evaluate("()=>S.orderSeq===1 && S.invoiceSeq===1"))
        await g.evaluate("()=>openProfile()"); await g.wait_for_timeout(400)
        H = await g.evaluate("()=>[...document.querySelectorAll('a[href*=\"base=essais\"]')].map(a=>a.href)")
        chk("Mon profil : bascule vers les essais, base réelle marquée ouverte", len(H) == 1 and "Base réelle" in await g.inner_text(".dv-bases [aria-current]"), H); await shot(g, "reelle-profil")
        # l'administrateur choisit qui voit la base d'essais
        chk("Accès : sans employé, l'écran le dit", "Vos employés paraîtront ici" in await g.inner_text(".mp") and await g.evaluate("()=>PERMS.some(p=>p[0]==='base_essais')") and await e.evaluate("()=>!PERMS.some(p=>p[0]==='base_essais')"))
        await g.evaluate("""async()=>{ for(const [n,l] of [['Awa Sarr','awa'],['Moussa Ndiaye','moussa']]){ const u={id:nid(),name:n,login:l,role:'employee',perms:{orders_create:true},active:true}; await provisionStaff(u,l+'2026'); S.users.push(u); } await save(); render(); }"""); await g.wait_for_timeout(500)
        chk("Accès : personne n'est autorisé au départ, sauf l'administrateur", await g.locator("[data-cb-acces]").count() == 2 and await g.locator("[data-cb-acces]:checked").count() == 0)
        await g.get_by_label("Moussa Ndiaye").check(); await g.wait_for_timeout(1300); await shot(g, "acces-admin")
        fiche = await g.evaluate("()=>{ const f=JSON.parse(localStorage.getItem('__fakefs__')||'{}').staff||{}; return S.users.filter(u=>u.role!=='admin').map(u=>[u.login,!!(f[u.authUid]&&f[u.authUid].perms||{}).base_essais,!!u.perms.orders_create]); }")
        chk("Accès : le droit coché est enregistré sur la fiche de la personne, les autres droits restent", fiche == [["awa", False, True], ["moussa", True, True]], fiche)
        await g.evaluate("()=>{ tab='users'; render(); }"); await g.wait_for_timeout(300); await shot(g, "employes"); await g.evaluate("()=>openProfile()"); await g.wait_for_timeout(300)
        # l'onglet passe aux essais et en revient, sans changer d'adresse à la main
        await g.click(".dv-bases a"); await g.wait_for_timeout(1500)
        chk("Mon profil : la bascule ouvre les essais", await g.evaluate(PROJET) == "distrivia-group" and "base=essais" in g.url and await g.evaluate("()=>S.clients.length>0"), g.url)
        await g.evaluate("()=>openProfile()"); await g.wait_for_timeout(400); await shot(g, "essais-profil"); await g.click(".dv-bases a"); await g.wait_for_timeout(1500)
        chk("Mon profil des essais : la bascule ramène au réel", await g.evaluate(PROJET) == SIMULE and "base=" not in g.url and await g.evaluate("()=>S.products.length===1"), g.url)
        async with g.expect_download() as dl:
            await g.evaluate("()=>{ tab='backup'; render(); }"); await g.wait_for_timeout(300); await g.click("#bk-export")
        s2 = os.path.join(d, "reelle.json"); await (await dl.value).save_as(s2); await g.evaluate("()=>{ S.products[0].price=1; return save(); }")
        await g.set_input_files("#bk-file", s2); await g.wait_for_timeout(900)
        chk("Vraie base : sa propre sauvegarde se restaure toujours", await g.evaluate("()=>S.products[0].price===1000 && !('base' in S)"))
        # ---------- Portail ----------
        await e.evaluate("()=>publishPublicCatalog(true)"); await g.evaluate("()=>publishPublicCatalog(true)"); await g.wait_for_timeout(500)
        pe, pr = await ouvrir("portail", "?base=essais"), await ouvrir("portail")
        S_ = "()=>[fbApp.options.projectId, catalogProducts.map(p=>p.stock).join()]"
        ve, vr = await pe.evaluate(S_), await pr.evaluate(S_)
        chk("Portail : chaque adresse montre le catalogue de sa base", ve[0] == "distrivia-group" and vr[0] == SIMULE and ve[1] != vr[1], [ve, vr])
        chk("Portail d'essais : le visiteur est prévenu ; le vrai site n'affiche rien", "aucune commande" in await pe.inner_text("#base-essais") and await pr.locator("#base-essais").count() == 0)
        await pe.evaluate("()=>localStorage.setItem(cartKey(null),'PANIER-ESSAI')")
        chk("Portail : le panier d'essai n'arrive pas sur le vrai site", await pr.evaluate("()=>localStorage.getItem(cartKey(null))") != "PANIER-ESSAI")
        await pe.evaluate("()=>pdOpen(catalogProducts[0].id)" if await pe.evaluate("()=>typeof pdOpen==='function'") else "()=>history.pushState(null,'','?produit=1')"); await pe.wait_for_timeout(300)
        chk("Portail d'essais : la fiche d'un produit garde la base", "produit=" in pe.url and "base=essais" in pe.url, pe.url)
        await shot(pe, "essais-portail")
        for p, nom in ((pr, "reel"), (pe, "essais")): await p.evaluate(PROFIL); await p.wait_for_timeout(500); await shot(p, f"profil-portail-{nom}")
        chk("Portail, appareil d'une personne autorisée : bascule dans Mon profil, des deux côtés", await pr.locator(".dv-bases a").count() == 1 and await pe.locator(".dv-bases a").count() == 1)
        b2, c2 = await new_ctx(pw); pc = await c2.new_page(); log.attach(pc, "portail"); await pc.goto(url("portail")); await pc.wait_for_timeout(1200)
        await pc.evaluate(PROFIL); await pc.wait_for_timeout(500); vu = await pc.locator(".acctnav").count(); dans = await pc.locator(".dv-bases").count()
        await pc.evaluate("()=>{ session=null; go('client-auth'); }"); await pc.wait_for_timeout(300)
        chk("Portail, appareil d'un vrai client : aucune bascule, ni au profil ni à la connexion", vu > 0 and dans == 0 and await pc.locator(".dv-bases").count() == 0); await b2.close()
        # ---------- Workspace ----------
        we, wr = await ouvrir("workspace", "?base=essais"), await ouvrir("workspace")
        chk("Workspace : chaque adresse ouvre sa base", await we.evaluate(PROJET) == "distrivia-group" and await wr.evaluate(PROJET) == SIMULE and await we.locator("#base-essais").count() == 1 and await wr.locator("#base-essais").count() == 0)
        await we.evaluate("()=>fdb.collection('ws_tasks').doc('T1').set({title:'Tâche d essai'})"); await we.wait_for_timeout(300); brut = await wr.evaluate(BRUT)
        chk("Workspace : une tâche d'essai reste aux essais", "Tâche d essai" in brut["__fakefs__:distrivia-group"] and "Tâche d essai" not in brut["__fakefs__"])
        await shot(we, "essais-workspace")
        chk("Workspace, connexion : bascule proposée à une personne autorisée", await wr.locator(".dv-bases a").count() == 1); await shot(wr, "connexion-workspace")
        # ---------- revenir ----------
        await e.click("#base-essais a"); await e.wait_for_timeout(1500)
        chk("« Ouvrir la vraie base » : base réelle, adresse nettoyée", await e.evaluate(PROJET) == SIMULE and "base=" not in e.url and await e.evaluate("()=>S.products.length===1"), e.url)
        await e.reload(); await e.wait_for_timeout(1000); chk("… et elle y reste", await e.evaluate(PROJET) == SIMULE)
        await b.close()
        # ---------- employés, chacun sur son appareil : seul celui que l'administrateur a coché voit la bascule ----------
        ETAT = await APRES_ACCES(pw, log)
        chk("Employé non autorisé : aucune bascule dans Gestion, le Workspace ni le Portail", ETAT["awa"] == [0, 0, 0], ETAT)
        chk("Employé autorisé : bascule dans Gestion, le Workspace et le Portail", ETAT["moussa"] == [1, 1, 1], ETAT)
        chk("Employé : ne peut pas choisir qui voit les essais ; après déconnexion, la bascule disparaît", ETAT["cases"] == 0 and ETAT["apres"] == [0, 0], ETAT)
        # ---------- téléphone ----------
        b, ctx = await new_ctx(pw, mobile=True)
        for app in ("gestion", "portail", "workspace"):
            p = await ouvrir(app, "?base=essais")
            if app == "gestion": await installer(p, "Admin")
            large = await p.evaluate("()=>document.documentElement.scrollWidth-innerWidth")
            chk(f"Téléphone, {app} : bandeau visible, aucun débordement, version d'essais à installer", await p.locator("#base-essais").is_visible() and large <= 0 and await p.evaluate("()=>document.querySelector('link[rel=manifest]').getAttribute('href')==='manifest-essais.json'"), large); await shot(p, "tel-" + app)
            if app == "gestion":
                await p.evaluate("()=>openProfile()"); await p.wait_for_timeout(400); await p.locator(".dv-bases").scroll_into_view_if_needed()
                chk("Téléphone, Mon profil : bascule facile à toucher, sans débordement", await p.evaluate("()=>document.documentElement.scrollWidth<=innerWidth && [...document.querySelectorAll('.dv-bases>*')].every(x=>x.getBoundingClientRect().height>=44)")); await shot(p, "tel-profil")
        await b.close()
        # ---------- avant l'ouverture : rien ne change ----------
        harness.REELLE = False
        if "reelle: null" in src:
            b, ctx = await new_ctx(pw); g = await ouvrir("gestion"); await installer(g, "Admin"); await client(g, "Avant"); brut = await g.evaluate(BRUT)
            chk("Base réelle pas encore configurée : même projet, mêmes noms, aucun bandeau", await g.evaluate(PROJET) == "distrivia-group" and "Avant" in brut["__fakefs__"] and not any(k.startswith("reelle:") and "assistant" not in k for k in brut) and await g.locator("#base-essais").count() == 0 and "distrivia-gestion" in await g.evaluate(idb)); await b.close()
        else:
            b, ctx = await new_ctx(pw)
            for app in ("gestion", "portail", "workspace"):
                g = await ouvrir(app); chk(f"Configuration livrée, {app} : l'adresse habituelle ouvre distrivia-reel", await g.evaluate(PROJET) == "distrivia-reel" and await g.evaluate("()=>/^AIza/.test(DISTRIVIA_FIREBASE.apiKey) && DISTRIVIA_FIREBASE.authDomain==='distrivia-reel.firebaseapp.com'"))
            await b.close()
    errs = [x for x in log.items if x[1] == "pageerror"]
    chk("Aucune erreur JavaScript", not errs, errs[:3])
    ko = [n for n, o in R if not o]; print(f"\n{len(R)-len(ko)}/{len(R)} réussis — échecs: {len(ko)}"); sys.exit(1 if ko else 0)

asyncio.run(main())
