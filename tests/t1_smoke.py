import asyncio, json, sys
sys.path.insert(0, __import__("os").path.dirname(__import__("os").path.abspath(__file__)))
from harness import *

TABS = ["dash","projects","weborders","messages","quotes","orders","clients","products","suppliers","logistics","cash","accounting","control","reports","marketing","hr","monitoring","users","settings","backup","profile"]

async def gestion(pw, mobile, log, results):
    b, ctx = await new_ctx(pw, mobile)
    p = await ctx.new_page(); tag = "gestion-" + ("mobile" if mobile else "desktop"); log.attach(p, tag)
    await p.goto(url("gestion")); await p.wait_for_timeout(1500)
    await owner_login(p); setup = await p.locator("#su-go").count()
    results.append((tag, "écran première utilisation affiché", bool(setup)))
    await owner_login(p); await p.fill("#su-name", "Admin Test"); await p.fill("#su-login", "admin"); await p.fill("#su-pass", "test1234"); await p.fill("#su-pass2", "test1234")
    await p.click("#su-go"); await p.wait_for_timeout(1500)
    # seed: produits, client
    await p.evaluate("""async()=>{
      S.products.push({id:nid(),name:"Gobelet carton 8oz",family:"Restauration & take-away",price:5000,cost:3200,stock:0,__seed:40,min:10,unit:"carton"});
      S.products.push({id:nid(),name:"Gants nitrile M",family:"Consommables médicaux",price:12000,cost:8000,stock:0,__seed:3,min:5,unit:"carton"});
      S.clients.push({id:nid(),matricule:nextMatricule(),name:"Restaurant Teranga",type:"Restaurant",zone:"Plateau",dial:"+221",local:"771234567",phone:"+221771234567",email:"teranga@test.sn",points:0,tier:"detail",remise:10,customPrices:{},created:today()});
      __seedStock(); await save(); render(); }""")
    await p.wait_for_timeout(800)
    for t in TABS:
        before = len(log.items)
        try:
            await p.evaluate(f"()=>{{ tab='{t}'; render(); }}"); await p.wait_for_timeout(500)
            html = await p.evaluate("()=>document.getElementById('root').innerText.length")
            errs = [x for x in log.items[before:]]
            results.append((tag, f"onglet {t}", html > 50 and not errs, errs[:2]))
        except Exception as e:
            results.append((tag, f"onglet {t}", False, str(e)[:200]))
    await p.screenshot(path=__import__("os").path.join(__import__("os").path.dirname(__import__("os").path.abspath(__file__)),"shots",f"{tag}-settings.png"))
    if mobile:   # vrais appuis sur la barre du bas, depuis un écran autre que l'accueil
        await p.evaluate("()=>{ tab='clients'; render(); }")
        for k in ("cash", "orders", "dash", "clients"):
            await p.click(f'[data-mgtab="{k}"]'); await p.wait_for_timeout(200)
            results.append((tag, f"barre du bas : {k}", await p.evaluate("()=>tab") == k, await p.evaluate("()=>String(tab)")))
        await p.click('[data-mgtab="__more"]'); await p.wait_for_timeout(200)
        results.append((tag, "menu « Plus » ouvert depuis Clients", await p.locator("#mg-profile").count() == 1, ""))
        await p.click("#mg-sheet-x")
    await p.evaluate("()=>{ tab='dash'; render(); }"); await p.wait_for_timeout(800)
    await p.screenshot(path=__import__("os").path.join(__import__("os").path.dirname(__import__("os").path.abspath(__file__)),"shots",f"{tag}-dash.png"), full_page=False)
    if mobile:
        await p.click('[data-mgtab="__more"]'); await p.click("#mg-profile"); await p.click("#logout")
        try: await p.wait_for_selector("#sl-go", timeout=5000); sorti = True
        except Exception: sorti = False
        results.append((tag, "déconnexion depuis Mon profil (menu « Plus »)", sorti, ""))
    await b.close()

async def main():
    import os; os.makedirs(os.path.join(os.path.dirname(os.path.abspath(__file__)),"shots"), exist_ok=True)
    serve(); log = Log(); results = []
    async with async_playwright() as pw:
        await gestion(pw, False, log, results)
        await gestion(pw, True, log, results)
    for r in results: print(("OK  " if r[2] else "FAIL"), r[0], r[1], *(r[3:] if len(r)>3 and not r[2] else []))
    print("\n--- erreurs console/page ---")
    for x in log.items: print(x)
asyncio.run(main())
