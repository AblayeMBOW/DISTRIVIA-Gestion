import asyncio, sys, json
sys.path.insert(0, __import__("os").path.dirname(__import__("os").path.abspath(__file__)))
from harness import *
WS = "announcements approvals attendance calendar clients crm dashboard deliveries email expenses feed home leave meeting messages notifications objectives performance tasks team wiki".split()
PV = ["home","catalog","services","contact","track","client-auth","supplier-auth"]
PTABS = ["orders","invoices","new","devis","prices","appointments","claims","profile"]
async def run(pw, mobile, out):
    b, ctx = await new_ctx(pw, mobile); m = "mobile" if mobile else "desktop"
    g = await ctx.new_page()
    await g.goto(url("gestion")); await g.wait_for_timeout(1200)
    await owner_login(g); await g.fill("#su-name", "Admin Test"); await g.fill("#su-login", "admin"); await g.fill("#su-pass", "test1234"); await g.fill("#su-pass2", "test1234")
    await g.click("#su-go"); await g.wait_for_timeout(1000)
    await g.evaluate("""async()=>{ S.products.push({id:nid(),name:"Gobelet carton 8oz",family:"Restauration & take-away",price:5000,cost:3000,stock:0,__seed:40,alert:5});
      S.clients.push({id:nid(),matricule:nextMatricule(),name:"Restaurant Teranga",email:"t@test.sn",tier:"detail",remise:10,customPrices:{},created:today()});
      __seedStock(); await save(); await publishPublicCatalog(true); _invPubMap={}; await _publishPortalInvoicesNow(); }""")
    w = await ctx.new_page(); errs=[]; w.on("pageerror", lambda e: errs.append(str(e)[:200]))
    await w.goto(url("workspace")); await w.wait_for_timeout(1200)
    await w.wait_for_timeout(1500)
    if not await w.evaluate("()=>!!session"):
        await w.fill("#lg-login",OWNER); await w.fill("#lg-pass","proprio123"); await w.click("#lg-go"); await w.wait_for_timeout(1800)
    for v in WS:
        n=len(errs)
        try:
            await w.evaluate(f"()=>{{ view='{v}'; render(); }}"); await w.wait_for_timeout(350)
            L = await w.evaluate("()=>{const c=document.getElementById('content'); return c?c.innerText.length:-1}")
            out.append((f"workspace-{m}", v, L>30 and len(errs)==n, errs[n:n+1] or L))
        except Exception as e: out.append((f"workspace-{m}", v, False, str(e)[:150]))
    await w.evaluate("()=>{ view='home'; render(); }"); await w.wait_for_timeout(600)
    await w.screenshot(path=__import__("os").path.join(__import__("os").path.dirname(__import__("os").path.abspath(__file__)),"shots",f"workspace-{m}.png"))
    p = await ctx.new_page(); perr=[]; p.on("pageerror", lambda e: perr.append(str(e)[:200]))
    await p.goto(url("portail")); await p.wait_for_timeout(1500)
    await p.screenshot(path=__import__("os").path.join(__import__("os").path.dirname(__import__("os").path.abspath(__file__)),"shots",f"portail-{m}-home.png"))
    for v in PV:
        n=len(perr)
        await p.evaluate(f"()=>go('{v}')"); await p.wait_for_timeout(400)
        L = await p.evaluate("()=>document.body.innerText.length")
        out.append((f"portail-{m}", v, L>100 and len(perr)==n, perr[n:n+1] or L))
    await p.evaluate("()=>{ go('catalog'); }"); await p.wait_for_timeout(500)
    await p.screenshot(path=__import__("os").path.join(__import__("os").path.dirname(__import__("os").path.abspath(__file__)),"shots",f"portail-{m}-catalog.png"))
    await p.evaluate("()=>{ go('client-auth'); switchAuth('signup'); }"); await p.wait_for_timeout(300)
    await p.fill("#a-name","Restaurant Teranga"); await p.fill("#a-phone","+221770000000"); await p.fill("#a-email","t@test.sn"); await p.fill("#a-pass","secret12")
    await p.evaluate("()=>doSignup('client')"); await p.wait_for_timeout(1500)
    await p.evaluate("()=>{ window.__fakeVerify('t@test.sn'); return recheckVerified(); }"); await p.wait_for_timeout(600)
    for t in PTABS:
        n=len(perr)
        await p.evaluate(f"()=>setTab('{t}')"); await p.wait_for_timeout(500)
        L = await p.evaluate("()=>{const c=document.getElementById('acct-body')||document.body; return c.innerText.length}")
        out.append((f"portail-{m}", "espace client/"+t, L>20 and len(perr)==n, perr[n:n+1] or L))
    await p.evaluate("()=>setTab('new')"); await p.wait_for_timeout(500)
    await p.screenshot(path=__import__("os").path.join(__import__("os").path.dirname(__import__("os").path.abspath(__file__)),"shots",f"portail-{m}-new.png"))
    await b.close()
async def main():
    serve(); out=[]
    async with async_playwright() as pw:
        await run(pw, False, out); await run(pw, True, out)
    for r in out: print("OK  " if r[2] else "FAIL", r[0], r[1], "" if r[2] else r[3])
asyncio.run(main())
