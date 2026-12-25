"""Ouverture de Gestion quand un maillon ne répond jamais : aucune attente muette ni sans fin.
Les pannes sont simulées en parallèle, chacune dans son navigateur ; aucune donnée réelle."""
import asyncio, os, sys
os.environ.setdefault("PW_EXPERIMENTAL_SERVICE_WORKER_NETWORK_EVENTS", "1")   # requêtes du service worker visibles des routes
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from harness import *
R = []
def chk(n, ok, d=""): R.append((n, bool(ok))); print("OK  " if ok else "FAIL", n, ("" if ok else d))
OUVERTE = "()=>!!document.querySelector('[data-tab=\"orders\"]')"
CARTE = "()=>{ const c=document.querySelector('[data-attente]'); return c ? c.innerText : ''; }"
# lectures muettes (jamais de réponse) : fiche du personnel ou base ; session : Firebase ne rend jamais l'utilisateur
MUET = """(()=>{ const vise=%s; Object.defineProperty(window,'firebase',{configurable:true,set(v){
  if(vise==='session') v.auth().onAuthStateChanged=()=>()=>{};
  const fs=v.firestore(), c=fs.collection, d=fs.doc, jamais=()=>new Promise(ok=>{ (window.__reprendre=window.__reprendre||[]).push(ok); });
  const m=r=>{ const g=r.get; r.get=async()=>{ if(!window.__repare) await jamais(); return g(); }; return r; };
  fs.collection=n=>{ const q=c(n); if(n===vise){ const o=q.doc; q.doc=i=>m(o(i)); } return q; };
  fs.doc=x=>String(x).split('/')[0]===vise ? m(d(x)) : d(x);
  Object.defineProperty(window,'firebase',{value:v,writable:true}); }}); })()"""

async def preparer(ctx, employe=False):
    p = await ctx.new_page(); await p.goto(url("gestion")); await owner_login(p)
    if await p.locator("#su-name").count():
        await p.fill("#su-name", "Ablaye"); await p.fill("#su-login", "ablaye"); await p.fill("#su-pass", "test1234"); await p.fill("#su-pass2", "test1234"); await p.click("#su-go")
    await until(lambda: p.evaluate(OUVERTE))
    await p.evaluate("async()=>{ S.clients.push({id:nid(),matricule:nextMatricule(),name:'Client témoin',customPrices:{},created:today()}); await save(); }")
    if employe:
        await p.evaluate("()=>{ tab='users'; render(); }"); await p.fill("#u-name", "Moussa"); await p.fill("#u-login", "moussa"); await p.fill("#u-pass", "moussa2026x")
        await p.click("#u-save"); await p.wait_for_timeout(1300)
        await p.evaluate("()=>firebase.auth().signOut()"); await p.wait_for_selector("#sl-go")
        await p.fill("#sl-id", "moussa"); await p.fill("#sl-pass", "moussa2026x"); await p.click("#sl-go"); await until(lambda: p.evaluate(OUVERTE))
    return p

async def biblio(pw, log):
    b, ctx = await new_ctx(pw); await (await preparer(ctx)).close()
    libre = asyncio.Event()
    async def attendre(r):
        await libre.wait(); await route(r)
    await ctx.route(lambda u: "cdnjs" in u, attendre)
    p = await ctx.new_page(); log.attach(p, "cdnjs"); await p.goto(url("gestion"), wait_until="commit")
    chk("cdnjs muet : Gestion s'ouvre quand même", await until(lambda: p.evaluate(OUVERTE), 8000))
    await p.evaluate("()=>{ try{ pdfLib(); }catch(e){} }")
    chk("PDF pas encore chargé : message clair", "PDF se charge" in await p.inner_text("#toast"))
    await p.evaluate("()=>{ document.querySelector('[data-tab=\"dash\"]').click(); }")
    libre.set()
    chk("Graphiques dessinés dès que la bibliothèque arrive", await until(lambda: p.evaluate("()=>!!(window.Chart && Chart.getChart && [...document.querySelectorAll('#root canvas')].some(c=>Chart.getChart(c)))"), 8000))
    await b.close()

async def firebase_muet(pw, log):
    b, ctx = await new_ctx(pw)
    async def jamais(r): await asyncio.sleep(120)
    await ctx.route(lambda u: "firebase-app-compat" in u, jamais)
    p = await ctx.new_page(); await p.goto(url("gestion"), wait_until="commit"); await p.wait_for_timeout(1500)
    chk("Firebase muet : la carte est affichée, pas une page blanche", "Chargement" in await p.evaluate(CARTE) and len(await p.screenshot(timeout=5000)) > 20000)
    await p.wait_for_timeout(8000)
    chk("Après 8 s : connexion lente", "lente" in await p.evaluate(CARTE), await p.evaluate(CARTE))
    await p.wait_for_timeout(12500)
    chk("Après 20 s : bouton Réessayer", await p.locator("#ouv-go").count() == 1)
    await b.close()

async def session(pw, log):
    b, ctx = await new_ctx(pw); await (await preparer(ctx)).close(); await ctx.add_init_script(MUET % "'session'")
    p = await ctx.new_page(); await p.goto(url("gestion"))
    chk("Session muette : bouton Réessayer", await until(lambda: p.locator("#ouv-go").count(), 24000))
    await b.close()

async def base(pw, log):
    b, ctx = await new_ctx(pw); await (await preparer(ctx)).close(); await ctx.add_init_script(MUET % "'erp'")
    p = await ctx.new_page(); log.attach(p, "base"); await p.goto(url("gestion"))
    chk("Base muette, copie locale : ouverture sur la copie", await until(lambda: p.evaluate(OUVERTE), 18000))
    chk("La copie contient les données", await p.evaluate("()=>S.clients.some(c=>c.name==='Client témoin')"))
    chk("Bandeau hors connexion affiché", await p.evaluate("()=>_netState") == "offline")
    await p.evaluate("()=>{ window.__repare=true; (window.__reprendre||[]).forEach(f=>f()); }")
    chk("Base revenue : le bandeau disparaît seul", await until(lambda: p.evaluate("()=>_netState==='ok'"), 6000))
    ok = await p.evaluate("""async()=>{ S.clients.push({id:nid(),matricule:nextMatricule(),name:'Après reprise',customPrices:{},created:today()}); const r=await save();
      const f=await FB.getFull(); const n=JSON.parse(f.blob).clients.map(c=>c.name); return r && n.includes('Client témoin') && n.includes('Après reprise'); }""")
    chk("Saisie après reprise enregistrée sans rien écraser", ok)
    await b.close()

async def base_sans_copie(pw, log):
    b, ctx = await new_ctx(pw); p = await preparer(ctx)
    await p.evaluate("async()=>{ await localStore.del(KEY_CACHE); await localStore.del(KEY_PENDING); }"); await p.close()
    await ctx.add_init_script("Object.defineProperty(window,'firebase',{configurable:true,set(v){ const fs=v.firestore(), c=fs.collection; fs.collection=n=>{ const q=c(n); if(n==='erp'){ const o=q.doc; q.doc=i=>{ const r=o(i); r.get=async()=>{ throw {code:'unavailable'}; }; return r; }; } return q; }; Object.defineProperty(window,'firebase',{value:v,writable:true}); }});")
    p = await ctx.new_page(); await p.goto(url("gestion"))
    chk("Base injoignable sans copie : Réessayer", await until(lambda: p.locator("#ouv-go").count(), 8000))
    chk("Jamais l'écran de première utilisation", await p.locator("#su-name").count() == 0)
    await b.close()

async def employe(pw, log):
    # sans droits gardés sur l'appareil (ou gardés depuis plus de 7 jours) ; avec des droits récents : voir t61
    b, ctx = await new_ctx(pw); p = await preparer(ctx, True)
    await p.evaluate("()=>{ Object.keys(localStorage).map(k=>k.replace('reelle:','')).filter(k=>k.startsWith('distrivia-gestion-acces-')).forEach(k=>localStorage.removeItem(k)); }"); await p.close(); await ctx.add_init_script(MUET % "'staff'")
    p = await ctx.new_page(); await p.goto(url("gestion"))
    chk("Employé, fiche muette : Réessayer, droits non vérifiés", await until(lambda: p.locator("#ouv-go").count(), 18000) and "droits" in await p.evaluate(CARTE), await p.evaluate(CARTE))
    chk("Employé non déconnecté et sans accès aux données", await p.evaluate("()=>!!firebase.auth().currentUser && !(S.clients||[]).length && !document.querySelector('[data-tab]')"))
    await b.close()

async def erreur(pw, log):
    b, ctx = await new_ctx(pw); await (await preparer(ctx)).close()
    await ctx.add_init_script("Object.defineProperty(window,'firebase',{configurable:true,set(v){ const a=v.auth(), o=a.onAuthStateChanged; a.onAuthStateChanged=f=>{ window.migrate=()=>{ throw new Error('panne simulée'); }; return o(f); }; Object.defineProperty(window,'firebase',{value:v,writable:true}); }});")
    p = await ctx.new_page(); await p.goto(url("gestion"))
    chk("Erreur au démarrage : cause affichée et Réessayer", await until(lambda: p.locator("#ouv-go").count(), 8000) and "panne simulée" in await p.evaluate(CARTE), await p.evaluate(CARTE))
    await b.close()

async def service_worker(pw, log):
    b, ctx = await new_ctx(pw, sw="allow"); etat = {"page": True, "ext": True}
    async def r(rt):
        u = rt.request.url
        if u.endswith("sw.js"): return await rt.continue_()
        if u.endswith("/index.html") and not etat["page"]: return await asyncio.sleep(120)
        if ("gstatic" in u or "cdnjs" in u) and not etat["ext"]: return await rt.abort()
        if "firebase-app-compat" in u: return await rt.fulfill(path=str(AUD / "fakefb.js"), content_type="application/javascript", headers={"access-control-allow-origin": "*"})
        if "firebase-" in u and "gstatic" in u: return await rt.fulfill(body="", content_type="application/javascript", headers={"access-control-allow-origin": "*"})
        for k, v in LIBS.items():
            if u.endswith(k): return await rt.fulfill(path=str(AUD / v), content_type="application/javascript", headers={"access-control-allow-origin": "*"})
        return await route(rt)
    await ctx.route("**/*", r)
    p = await ctx.new_page(); await p.goto(url("gestion"))
    await until(lambda: p.evaluate("()=>!!navigator.serviceWorker.controller")); await p.reload(); await p.wait_for_selector("#sl-go")
    n = await until(lambda: p.evaluate("async()=>{ const k=(await caches.keys()).find(x=>/bibliotheques/.test(x)); const l=k?(await (await caches.open(k)).keys()).length:0; return l>=8?l:0; }"), 8000)
    chk("Service worker : les 8 bibliothèques sont gardées", n == 8, n)
    etat["ext"] = False; await p.reload()
    chk("Bibliothèques injoignables : Gestion s'ouvre", await until(lambda: p.locator("#sl-go").count(), 8000))
    etat["page"] = False; await p.goto(url("gestion"), wait_until="commit", timeout=20000)
    chk("Page muette : dernière version connue affichée en 8 s environ", await until(lambda: p.locator("#sl-go").count(), 8000))
    await b.close()

async def main():
    serve(); log = Log()
    async with async_playwright() as pw:
        for lot in ([firebase_muet, session, base], [employe, base_sans_copie, biblio], [erreur, service_worker]):
            await asyncio.gather(*(f(pw, log) for f in lot))
    err = [x for x in log.items if x[1] == "pageerror"]
    chk("Aucune erreur dans la page", not err, err[:3])
    ko = [n for n, ok in R if not ok]; print(f"\n{len(R)-len(ko)}/{len(R)}"); sys.exit(1 if ko else 0)
asyncio.run(main())
