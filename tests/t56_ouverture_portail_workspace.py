"""Ouverture du Portail et du Workspace quand un maillon ne répond jamais : aucune attente muette ni sans fin,
personne n'est déconnecté pour une panne de réseau. Pannes simulées, chacune dans son navigateur ; aucune donnée réelle."""
import asyncio, os, sys
os.environ.setdefault("PW_EXPERIMENTAL_SERVICE_WORKER_NETWORK_EVENTS", "1")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from harness import *
R = []
def chk(n, ok, d=""): R.append((n, bool(ok))); print("OK  " if ok else "FAIL", n, ("" if ok else d))
CARTE = "()=>{ const c=document.querySelector('[data-attente]'); return c ? c.innerText : ''; }"
WS = "()=>!!document.querySelector('[data-nav]')"
# lectures muettes d'une collection (vise), ou connexion Firebase muette (vise = 'session'), sur l'application par défaut ou nommée
MUET = """(()=>{ const vise=%s; Object.defineProperty(window,'firebase',{configurable:true,set(v){
  const muetAuth=a=>{ const o=a.onAuthStateChanged.bind(a); a.onAuthStateChanged=f=>{ let u=()=>{}; const g=()=>{ u=o(f); }; if(window.__repare) g(); else (window.__reprendre=window.__reprendre||[]).push(g); return ()=>u(); }; };
  const jamais=()=>new Promise(ok=>{ (window.__reprendre=window.__reprendre||[]).push(ok); });
  const fs=v.firestore(), c=fs.collection, m=r=>{ const g=r.get; r.get=async()=>{ if(!window.__repare) await jamais(); return g(); }; return r; };
  fs.collection=n=>{ const q=c(n); if(n===vise){ const o=q.doc; q.doc=i=>m(o(i)); m(q); } return q; };
  if(vise==='session'){ muetAuth(v.auth()); const i=v.initializeApp; v.initializeApp=(...x)=>{ const a=i(...x); if(x[1]){ const au=a.auth(), nu=au.currentUser; muetAuth(au); Object.defineProperty(au,'currentUser',{configurable:true,get:()=>window.__repare?nu:null}); } return a; }; }
  Object.defineProperty(window,'firebase',{value:v,writable:true}); }}); })()"""
REPRENDRE = "()=>{ window.__repare=true; (window.__reprendre||[]).forEach(f=>f()); }"

async def base(ctx):
    """Gestion : propriétaire, un employé (Moussa), un produit publié sur le Portail."""
    g = await ctx.new_page(); await g.goto(url("gestion")); await owner_login(g)
    await g.fill("#su-name", "Ablaye"); await g.fill("#su-login", "ablaye"); await g.fill("#su-pass", "test1234"); await g.fill("#su-pass2", "test1234"); await g.click("#su-go")
    await g.wait_for_selector('[data-tab="orders"]')
    await g.evaluate("async()=>{ S.products.push({id:nid(),name:'Gobelet témoin',family:'Restauration & take-away',price:100,cost:60,stock:0,__seed:20,alert:1}); __seedStock(); await save(); await publishPublicCatalog(true); }")
    await g.evaluate("()=>{ tab='users'; render(); }"); await g.fill("#u-name", "Moussa"); await g.fill("#u-login", "moussa"); await g.fill("#u-pass", "moussa2026x")
    await g.click("#u-save"); await g.wait_for_timeout(1300); await g.close()

async def ws_ouvrir(ctx, login="moussa", mdp="moussa2026x"):
    w = await ctx.new_page(); await w.goto(url("workspace")); await w.evaluate("()=>firebase.auth().signOut()"); await w.reload(); await w.wait_for_selector("#lg-go")
    await w.fill("#lg-login", login); await w.fill("#lg-pass", mdp); await w.click("#lg-go"); await until(lambda: w.evaluate(WS)); return w

async def client(ctx):
    p = await ctx.new_page(); await p.goto(url("portail")); await p.wait_for_function("()=>!!document.querySelector('header')")
    await p.evaluate("""async()=>{ const c=await fbApp.auth().createUserWithEmailAndPassword('client@test.sn','client2026'); __fakeVerify('client@test.sn');
      session={kind:'client',id:c.user.uid,name:'Client Test',email:'client@test.sn'}; saveSession(); }""")
    await p.close()

async def firebase_muet(pw, log):
    async def un(app, titre, lang=None):
        b, ctx = await new_ctx(pw)
        if lang: await ctx.add_init_script(f"localStorage.setItem('distrivia-lang','{lang}')")
        async def jamais(r): await asyncio.sleep(120)
        await ctx.route(lambda u: "firebase-app-compat" in u, jamais)
        p = await ctx.new_page(); await p.goto(url(app), wait_until="commit"); await p.wait_for_timeout(1500)
        chk(f"{titre}, Firebase muet : la carte est affichée", len(await p.evaluate(CARTE)) > 10, await p.evaluate(CARTE)); await p.screenshot(timeout=5000)
        chk(f"{titre} : bouton Réessayer après 20 s", await until(lambda: p.locator("#ouv-go").count(), 24000))
        t = await p.evaluate(CARTE); chk(f"{titre} : message dans la bonne langue", ("Try again" in t) if lang == "en" else ("Réessayer" in t), t)
        if os.environ.get("CAPTURES"): await p.screenshot(path=f"{os.environ['CAPTURES']}/ouverture-{app}.png")
        await b.close()
    await asyncio.gather(un("portail", "Portail en anglais", "en"), un("workspace", "Workspace"))

async def portail_annexes(pw, log):
    b, ctx = await new_ctx(pw); await base(ctx)
    async def jamais(r): await asyncio.sleep(120)
    await ctx.route(lambda u: "cdnjs" in u or "fonts." in u, jamais)
    p = await ctx.new_page(); log.attach(p, "portail"); await p.goto(url("portail"), wait_until="commit")
    chk("Portail, PDF et polices muets : il s'ouvre quand même", await until(lambda: p.locator("header").count(), 6000))
    chk("Portail : catalogue reçu", await until(lambda: p.evaluate("()=>catalogProducts.some(x=>x.name==='Gobelet témoin')"), 6000))
    await p.evaluate("()=>{ _invoiceCache['F1']={}; downloadInvoicePDF('F1'); }")
    chk("Portail, PDF absent : message clair", "PDF" in await p.inner_text("#toast"))
    await b.close()

async def portail_base(pw, log):
    b, ctx = await new_ctx(pw); await base(ctx); await ctx.add_init_script(MUET % "'portal_public'")
    p = await ctx.new_page(); await p.goto(url("portail"))
    chk("Portail, catalogue muet : l'accueil s'affiche", await until(lambda: p.locator("header").count(), 4000))
    chk("Portail : catalogue vide signalé comme une erreur, pas comme un chargement", await until(lambda: p.evaluate("()=>catalogError===true"), 16000))
    await b.close()

async def portail_suivi(pw, log):
    b, ctx = await new_ctx(pw); await ctx.add_init_script(MUET % "'portal_track'")
    p = await ctx.new_page(); await p.goto(url("portail") + "?cmd=CMD-0001")
    chk("Portail, suivi muet : Réessayer, pas « introuvable »", await until(lambda: p.locator("#trk-go").count(), 17000))
    await b.close()

async def portail_session(pw, log):
    b, ctx = await new_ctx(pw); await client(ctx); await ctx.add_init_script(MUET % "'session'")
    p = await ctx.new_page(); await p.goto(url("portail")); await p.wait_for_timeout(5000)
    chk("Portail, connexion lente : le client n'est pas déconnecté", await p.evaluate("()=>!!session && !!localStorage.getItem('distrivia-portail-session') && view==='client'"))
    await p.evaluate(REPRENDRE); await p.wait_for_timeout(1200)
    chk("Portail : session confirmée dès la réponse", await p.evaluate("()=>!!session && _authSure && view==='client'"))
    await p.evaluate("()=>{ session.id='autre'; saveSession(); }"); await p.reload(); await p.wait_for_timeout(3500); await p.evaluate(REPRENDRE)
    chk("Portail : une session qui n'est pas la sienne est toujours fermée", await until(lambda: p.evaluate("()=>!session && view==='home' && !localStorage.getItem('distrivia-portail-session')"), 5000))
    await b.close()

async def ws_fiche(pw, log):
    b, ctx = await new_ctx(pw); await base(ctx); await (await ws_ouvrir(ctx)).close(); await ctx.add_init_script(MUET % "'staff'")
    w = await ctx.new_page(); await w.goto(url("workspace"))
    chk("Workspace, fiche muette : Réessayer, droits non vérifiés", await until(lambda: w.locator("#ouv-go").count(), 18000) and "droits" in await w.evaluate(CARTE), await w.evaluate(CARTE))
    chk("Workspace : employé toujours connecté, aucune donnée affichée", await w.evaluate("()=>!!fauth.currentUser && !session && !gestionState"))
    await b.close()

async def ws_base(pw, log):
    b, ctx = await new_ctx(pw); await base(ctx); await (await ws_ouvrir(ctx)).close(); await ctx.add_init_script(MUET % "'erp'")        # l'en-tête est toujours lu ; les blocs, seulement s'il y a du nouveau
    w = await ctx.new_page(); log.attach(w, "workspace"); await w.goto(url("workspace"))
    chk("Workspace, base muette : Réessayer après 20 s", await until(lambda: w.locator("#ouv-go").count(), 24000))
    await w.evaluate(REPRENDRE)
    chk("Workspace : la base répond enfin, il s'ouvre seul", await until(lambda: w.evaluate(WS), 6000))
    await b.close()

async def ws_coupure(pw, log):
    b, ctx = await new_ctx(pw); await base(ctx); await (await ws_ouvrir(ctx)).close()
    # copie de l'appareil retirée : la base entière doit être relue
    await ctx.add_init_script("['','reelle:'].forEach(p=>indexedDB.deleteDatabase(p+'distrivia-workspace-base'))")
    await ctx.add_init_script("Object.defineProperty(window,'firebase',{configurable:true,set(v){ const fs=v.firestore(), c=fs.collection; fs.collection=n=>{ const q=c(n); if(n==='erp_shards') q.get=async()=>{ throw {code:'unavailable'}; }; return q; }; Object.defineProperty(window,'firebase',{value:v,writable:true}); }});")
    w = await ctx.new_page(); await w.goto(url("workspace"))
    chk("Workspace, base coupée : Réessayer, sans déconnexion", await until(lambda: w.locator("#ouv-go").count(), 8000) and await w.evaluate("()=>!!fauth.currentUser"))
    await b.close()

async def service_worker(pw, log):
    async def un(app, titre, attendu, pret):
        b, ctx = await new_ctx(pw, sw="allow"); etat = {"page": True, "ext": True}
        async def r(rt):
            u = rt.request.url; h = {"access-control-allow-origin": "*"}
            if u.endswith("sw.js"): return await rt.continue_()
            if u.startswith("http://127.0.0.1") and not etat["page"]: return await asyncio.sleep(120)
            if ("gstatic" in u or "cdnjs" in u) and not etat["ext"]: return await rt.abort()
            if "firebase-app-compat" in u: return await rt.fulfill(path=str(AUD / "fakefb.js"), content_type="application/javascript", headers=h)
            if "firebase-" in u and "gstatic" in u: return await rt.fulfill(body="", content_type="application/javascript", headers=h)
            for k, v in LIBS.items():
                if u.endswith(k): return await rt.fulfill(path=str(AUD / v), content_type="application/javascript", headers=h)
            return await route(rt)
        await ctx.route("**/*", r); p = await ctx.new_page(); await p.goto(url(app))
        await until(lambda: p.evaluate("()=>!!navigator.serviceWorker.controller")); await p.reload(); await p.wait_for_selector(pret)
        n = await until(lambda: p.evaluate("async n=>{ const k=(await caches.keys()).find(x=>/bibliotheques/.test(x)); const l=k?(await (await caches.open(k)).keys()).length:0; return l>=n?l:0; }", attendu), 8000)
        chk(f"{titre}, service worker : {attendu} bibliothèques gardées", n == attendu, n)
        etat["ext"] = False; await p.reload(); chk(f"{titre} : s'ouvre sans les serveurs de bibliothèques", await until(lambda: p.locator(pret).count(), 8000))
        etat["page"] = False; await p.goto(url(app), wait_until="commit", timeout=25000)
        chk(f"{titre}, serveur muet : dernière version connue affichée", await until(lambda: p.locator(pret).count(), 14000))
        await b.close()
    await asyncio.gather(un("portail", "Portail", 4, "header"), un("workspace", "Workspace", 3, "#lg-go"))

async def main():
    serve(); log = Log()
    async with async_playwright() as pw:
        for lot in ([firebase_muet, portail_annexes], [portail_base, portail_suivi, portail_session], [ws_fiche, ws_base, ws_coupure], [service_worker]):
            await asyncio.gather(*(f(pw, log) for f in lot))
    err = [x for x in log.items if x[1] == "pageerror"]
    chk("Aucune erreur dans les pages", not err, err[:3])
    ko = [n for n, ok in R if not ok]; print(f"\n{len(R)-len(ko)}/{len(R)}"); sys.exit(1 if ko else 0)
asyncio.run(main())
