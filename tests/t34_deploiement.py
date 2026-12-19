"""Mise en service progressive : Gestion déployée AVANT la fonction serveur.
Fonction injoignable (non déployée : 404 sans CORS → erreur réseau) → l'enregistrement direct reste utilisé, sans perte.
Fonction disponible → elle devient le seul chemin ; une panne ultérieure ne fait JAMAIS revenir au chemin direct
(les saisies sont gardées et renvoyées au retour) ; un refus motivé du serveur n'est jamais contourné."""
import asyncio, sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from harness import *
R = []
def chk(n, ok, d=""): R.append((n, bool(ok))); print("OK  " if ok else "FAIL", n, d)
FS = "()=>JSON.parse(localStorage.getItem('__fakefs__')||'{}')"
async def server_notes(g):
    f = await g.evaluate(FS)
    return sorted(o.get("note") for k, v in (f.get("erp_shards") or {}).items() if k.startswith("orders.") for o in json.loads(v["items"]) if o.get("note"))
NEW = """async(tag)=>{ S.orders.push({id:nid(),num:'CMD-'+String(S.orderSeq++).padStart(4,'0'),date:today(),clientId:S.clients[0].id,payMode:'comptant',lines:[{productId:S.products[0].id,qty:1,price:1000}],status:'pending',delivered:false,payments:[],note:tag}); return await save(); }"""

async def main():
    serve(); log = Log()
    async with async_playwright() as pw:
        b, ctx = await new_ctx(pw)
        await ctx.add_init_script("window.__fnUnreachable = (localStorage.getItem('__fnDown')==='1');")
        g = await ctx.new_page(); log.attach(g, "g")
        await g.goto(url("gestion")); await g.evaluate("()=>localStorage.setItem('__fnDown','1')"); await g.reload()
        await owner_login(g)
        await g.fill("#su-name","Admin"); await g.fill("#su-login","admin"); await g.fill("#su-pass","test1234"); await g.fill("#su-pass2","test1234"); await g.click("#su-go"); await g.wait_for_timeout(1500)
        await g.evaluate("async()=>{ const p={id:nid(),name:'P',price:1000,cost:500,stock:0,alert:1}; S.products.push(p); stockMove(p,50,'réception','INIT'); S.clients.push({id:nid(),matricule:nextMatricule(),name:'C',tier:'detail',remise:0,customPrices:{}}); await save(); }")
        # 1. fonction non déployée
        ok1 = await g.evaluate(NEW, "sans-fonction-1"); ok2 = await g.evaluate(NEW, "sans-fonction-2")
        notes = await server_notes(g)
        calls = await g.evaluate("()=>window.__fnCalls")
        chk("Fonction non déployée : les enregistrements aboutissent par le chemin direct", ok1 and ok2 and notes == ["sans-fonction-1", "sans-fonction-2"], str(notes))
        chk("Fonction non déployée : une seule tentative d'appel par session (pas de lenteur à chaque enregistrement)", len([c for c in calls if c.get("unreachable")]) == 1, str(calls))
        chk("Fonction non déployée : aucun message d'erreur ni « NON enregistré »", await g.evaluate("()=>!window.__saveFail && !window.__serverRefusal"))
        # 2. fonction déployée : nouvelle session → elle devient le seul chemin
        await g.evaluate("()=>localStorage.setItem('__fnDown','0')"); await g.reload(); await g.wait_for_timeout(2500)
        if await g.locator("#sl-go").count(): await owner_login(g)
        ok3 = await g.evaluate(NEW, "avec-fonction")
        calls = await g.evaluate("()=>window.__fnCalls")
        chk("Fonction déployée : l'enregistrement passe par la fonction serveur", ok3 and any(c.get("ok") for c in calls), str(calls[-2:]))
        # 3. panne de la fonction APRÈS confirmation : pas de retour au chemin direct, saisie gardée puis envoyée au retour
        await g.evaluate("()=>{ window.__fnUnreachable=true; }")
        ok4 = await g.evaluate(NEW, "pendant-panne")
        mid = await server_notes(g)
        chk("Panne après confirmation : rien n'est écrit en direct (la fonction reste le seul chemin)", ok4 is False and "pendant-panne" not in mid, str(mid))
        chk("Panne après confirmation : la saisie est gardée sur l'appareil", await g.evaluate("()=>S.orders.some(o=>o.note==='pendant-panne')"))
        await g.evaluate("()=>{ window.__fnUnreachable=false; }")
        await until(lambda: _has(server_notes(g), "pendant-panne"), timeout=20000)
        chk("Retour de la fonction : la saisie gardée est enregistrée automatiquement, une seule fois", (await server_notes(g)).count("pendant-panne") == 1, str(await server_notes(g)))
        # 4. un refus motivé n'est jamais contourné, même avant confirmation
        await g.evaluate("()=>localStorage.setItem('__fnDown','0')")
        p2 = await ctx.new_page(); log.attach(p2, "p2"); await p2.goto(url("gestion")); await p2.wait_for_timeout(2500)
        r = await p2.evaluate("async()=>{ S.products[0].stock += 500; return await save(); }")
        st = await p2.evaluate("()=>JSON.parse(JSON.parse(localStorage.getItem('__fakefs__')).erp_shards[Object.keys(JSON.parse(localStorage.getItem('__fakefs__')).erp_shards).find(k=>k.startsWith('products.'))].items)[0].stock")
        chk("Refus motivé (stock sans mouvement) : jamais contourné par le chemin direct", r is False and st == 50, f"stock serveur {st}")
        errs = [x for x in log.items if x[1] == "pageerror"]
        chk("Aucune erreur JavaScript", not errs, str(errs[:2]))
        await b.close()
    bad = [n for n, ok in R if not ok]
    print(f"\n{len(R)-len(bad)}/{len(R)} réussis")
    print("échecs:", len(bad))
async def _has(c, v): return v in (await c)
asyncio.run(main())
