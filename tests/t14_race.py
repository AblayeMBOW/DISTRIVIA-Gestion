import asyncio, sys, json, random
sys.path.insert(0, __import__("os").path.dirname(__import__("os").path.abspath(__file__)))
from harness import *
FS="()=>JSON.parse(localStorage.getItem('__fakefs__')||'{}')"
NEW = "(tag)=>{ const id=nid(); const num='CMD-'+String(S.orderSeq++).padStart(4,'0'); S.orders.push({id,num,date:'2026-11-29',clientId:S.clients[0].id,payMode:'comptant',lines:[{productId:S.products[0].id,qty:1,price:777}],status:'pending',delivered:false,payments:[{id:nid(),date:'2026-11-29',amount:777,method:'Espèces',by:tag,ts:'2026-11-29 11:00'}],note:tag}); return [id,num]; }"
async def main():
    serve(); log=Log(); fails=0; N=12
    async with async_playwright() as pw:
        b, ctx = await new_ctx(pw)
        g = await ctx.new_page(); log.attach(g,"g1"); await g.goto(url("gestion")); await owner_login(g)
        await g.fill("#su-name","Admin"); await g.fill("#su-login","admin"); await g.fill("#su-pass","test1234"); await g.fill("#su-pass2","test1234"); await g.click("#su-go"); await g.wait_for_timeout(1200)
        await g.evaluate("async()=>{ S.products.push({id:nid(),name:'P',price:1000,cost:500,stock:0,__seed:10,alert:1}); S.clients.push({id:nid(),matricule:nextMatricule(),name:'C',tier:'detail',remise:0,customPrices:{}}); __seedStock(); await save(); }")
        # second poste ouvert par le premier : même processus, donc le stockage partagé du faux Firebase est lu et écrit
        # de façon atomique entre les deux postes, comme les transactions du vrai serveur (sinon : écrasements propres au simulateur)
        async with ctx.expect_page() as pinfo: await g.evaluate("u=>{ window.open(u, '_blank'); }", url("gestion"))
        g2 = await pinfo.value; log.attach(g2,"g2"); await g2.wait_for_load_state(); await g2.wait_for_timeout(2500)
        for i in range(N):
            gap = random.choice([0, 50, 150, 300, 700])
            await g.evaluate(NEW, f"A{i}"); await g2.evaluate(NEW, f"B{i}")
            order = random.choice(["12","21","par"])
            if order=="12": await g.evaluate("()=>save()"); await g.wait_for_timeout(gap); await g2.evaluate("()=>save()")
            elif order=="21": await g2.evaluate("()=>save()"); await g.wait_for_timeout(gap); await g.evaluate("()=>save()")
            else: await asyncio.gather(g.evaluate("()=>save()"), g2.evaluate("()=>save()"))
            want_n = 2*(i+1)
            async def server_orders():
                fs = await g.evaluate(FS)
                return [o for k,v in fs["erp_shards"].items() if k.startswith("orders.") for o in json.loads(v["items"])]
            async def ready():                          # attente bornée (15 s) que les deux postes aient enregistré
                return len([o for o in await server_orders() if o.get("note")]) >= want_n
            await until(ready)
            allo = await server_orders()
            tags = sorted(o.get("note") for o in allo)
            nums = [o["num"] for o in allo]; ids=[o["id"] for o in allo]
            want = sorted([f"A{j}" for j in range(i+1)]+[f"B{j}" for j in range(i+1)])
            ok = tags==want and len(set(nums))==len(nums) and len(set(ids))==len(ids)
            async def converged():                      # les deux postes rattrapent le serveur (temps réel)
                a = sorted(o.get("note") for o in await g.evaluate("()=>S.orders")); c = sorted(o.get("note") for o in await g2.evaluate("()=>S.orders"))
                return a == want and c == want
            await until(converged)
            s1 = sorted(o.get("note") for o in await g.evaluate("()=>S.orders")); s2 = sorted(o.get("note") for o in await g2.evaluate("()=>S.orders"))
            conv = s1==want and s2==want
            if not ok or not conv: fails+=1
            print(f"{i:2d} ordre={order} écart={gap}ms serveur={'OK' if ok else 'FAIL'} postes={'OK' if conv else 'FAIL'} {'' if ok else set(want)-set(tags)}")
        await b.close()
    print("échecs:", fails, "/", N)
    for x in log.items:
        if "404" not in x[2] and "Auth" not in x[2]: print(x[:3])
asyncio.run(main())
