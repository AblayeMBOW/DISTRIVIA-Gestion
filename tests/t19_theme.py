"""Thème sombre (A-16) et contraste WCAG AA (A-18) : Gestion (ordinateur + mobile) et Portail."""
import asyncio, sys, json, os, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from harness import *
R = []
def chk(n, ok, d=""): R.append((n, bool(ok))); print("OK  " if ok else "FAIL", n, d)
CONTRAST = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "contrast.js")).read()
TABS = ["dash","terrain","projects","weborders","quotes","orders","clients","products","suppliers","logistics","cash","accounting","control","reports","marketing","hr","monitoring","users","settings","backup"]
VERBOSE = "-v" in sys.argv

async def audit(page, label, store):
    res = await page.evaluate(CONTRAST)
    store[label] = res
    return res

def summary(store):
    tot = sum(len(v["fails"]) for v in store.values()); n = sum(v["checked"] for v in store.values())
    by = collections.Counter()
    for k, v in store.items():
        for f in v["fails"]: by[(f["fg"], f["bg"], f["need"])] += 1
    return tot, n, by

async def seed(g):
    await g.evaluate("""async()=>{
      const D=n=>new Date(Date.now()-n*864e5).toISOString().slice(0,10);
      const p={id:nid(),name:'Gobelet carton 8oz',family:'Restauration & take-away',price:5000,cost:3000,stock:0,__seed:2,alert:5}; S.products.push(p);
      const c={id:nid(),matricule:nextMatricule(),name:'Restaurant Teranga',tier:'detail',remise:0,customPrices:{},phone:'+221770000000'}; S.clients.push(c);
      for(let i=0;i<4;i++) S.orders.push({id:nid(),num:'CMD-'+String(S.orderSeq++).padStart(4,'0'),date:D(i),clientId:c.id,payMode:i%2?'credit':'comptant',dueDate:D(-3),lines:[{productId:p.id,qty:2,price:5000}],status:i?'pending':'done',delivered:!!i,deliveredDate:D(i),payments:i%2?[]:[{id:nid(),amount:10000}]});
      __seedStock(); await save(); }""")

async def main():
    serve(); log = Log()
    async with async_playwright() as pw:
        res = {}
        for theme in ("light", "dark"):
            b, ctx = await new_ctx(pw)
            await ctx.add_init_script(f"try{{if(!localStorage.getItem('distrivia-theme'))localStorage.setItem('distrivia-theme','{theme}')}}catch(e){{}}")
            g = await ctx.new_page(); log.attach(g, "g")
            await g.goto(url("gestion")); await owner_login(g)
            if await g.locator("#su-name").count():
                await g.fill("#su-name","Admin"); await g.fill("#su-login","admin"); await g.fill("#su-pass","test1234"); await g.fill("#su-pass2","test1234"); await g.click("#su-go"); await g.wait_for_timeout(1200)
            await seed(g)
            chk(f"Gestion : thème « {theme} » appliqué", await g.evaluate("()=>document.documentElement.dataset.theme") == theme)
            store = {}
            for t in TABS:
                await g.evaluate(f"()=>{{ tab='{t}'; render(); }}"); await g.wait_for_timeout(250)
                await audit(g, f"gestion/{t}", store)
                if theme == "dark" and t in ("dash", "orders", "cash", "reports"):
                    await g.screenshot(path=str(AUD / "shots" / f"dark_gestion_{t}.png"))
            res[("gestion", theme)] = store
            if theme == "light":
                await g.evaluate("()=>cycleTheme()"); await g.wait_for_timeout(200)  # light → auto
                await g.evaluate("()=>cycleTheme()"); await g.wait_for_timeout(200)  # auto → dark
                chk("Gestion : bouton de thème bascule en sombre et le mémorise", await g.evaluate("()=>document.documentElement.dataset.theme==='dark' && localStorage.getItem('distrivia-theme')==='dark'"))
                await g.reload(); await g.wait_for_timeout(1500)
                chk("Gestion : thème gardé après rechargement (sans flash)", await g.evaluate("()=>document.documentElement.dataset.theme") == "dark")
            # mobile
            bm, cm = await new_ctx(pw, mobile=True)
            await cm.add_init_script(f"try{{if(!localStorage.getItem('distrivia-theme'))localStorage.setItem('distrivia-theme','{theme}')}}catch(e){{}}")
            m = await cm.new_page(); log.attach(m, "gm")
            await m.goto(url("gestion")); await owner_login(m)
            if await m.locator("#su-name").count():
                await m.fill("#su-name","Admin"); await m.fill("#su-login","admin"); await m.fill("#su-pass","test1234"); await m.fill("#su-pass2","test1234"); await m.click("#su-go"); await m.wait_for_timeout(1200)
            store = {}
            for t in ("dash", "orders", "clients", "cash"):
                await m.evaluate(f"()=>{{ tab='{t}'; render(); }}"); await m.wait_for_timeout(250)
                await audit(m, f"mobile/{t}", store)
                if theme == "dark" and t in ("dash", "orders"): await m.screenshot(path=str(AUD / "shots" / f"dark_mobile_{t}.png"))
            res[("mobile", theme)] = store
            # Portail
            p = await ctx.new_page(); log.attach(p, "p")
            await p.goto(url("portail")); await p.wait_for_timeout(1200)
            store = {}
            for v in ("home", "catalog", "services", "contact", "client-auth"):
                await p.evaluate(f"()=>go('{v}')"); await p.wait_for_timeout(300)
                await audit(p, f"portail/{v}", store)
                if theme == "dark" and v in ("home", "catalog"): await p.screenshot(path=str(AUD / "shots" / f"dark_portail_{v}.png"), full_page=False)
            res[("portail", theme)] = store
            pm = await cm.new_page(); await pm.goto(url("portail")); await pm.wait_for_timeout(1200)
            store = {}
            for v in ("home", "catalog"):
                await pm.evaluate(f"()=>go('{v}')"); await pm.wait_for_timeout(300); await audit(pm, f"portail-mobile/{v}", store)
                if theme == "dark": await pm.screenshot(path=str(AUD / "shots" / f"dark_portail_m_{v}.png"))
            res[("portail-mobile", theme)] = store
            await b.close(); await bm.close()
        for (app, theme), store in res.items():
            tot, n, by = summary(store)
            rate = tot / max(n, 1)
            chk(f"Contraste AA {app} / {theme} : {n} textes mesurés, {tot} sous le seuil", tot == 0, "" if tot == 0 else json.dumps(by.most_common(6)))
            if VERBOSE and tot:
                for k, v in store.items():
                    for f in v["fails"][:6]: print("   ", k, f)
        errs = [x for x in log.items if x[1] == "pageerror"]
        chk("Aucune erreur JavaScript", not errs, str(errs[:3]))
    print(f"{sum(1 for _, o in R if o)}/{len(R)} réussis")
    sys.exit(0 if all(o for _, o in R) else 1)

asyncio.run(main())
