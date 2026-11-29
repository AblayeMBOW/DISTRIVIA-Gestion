"""Pré-production (A-15) : ?env=preprod n'utilise jamais la base réelle, garde ses propres copies locales."""
import asyncio, sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from harness import *
R = []
def chk(n, ok, d=""): R.append((n, bool(ok))); print("OK  " if ok else "FAIL", n, d)

async def main():
    serve(); log = Log()
    async with async_playwright() as pw:
        b, ctx = await new_ctx(pw)
        reqs = []
        ctx.on("request", lambda r: reqs.append(r.url))
        g = await ctx.new_page(); log.attach(g, "g")
        await g.goto(url("gestion") + "?env=preprod"); await g.wait_for_timeout(1500)
        chk("Bandeau PRÉ-PRODUCTION visible", await g.locator("#preprod-banner").count() == 1)
        chk("Aucun appel au SDK Firebase réel (base réelle jamais contactée)", not any("gstatic.com/firebasejs" in u for u in reqs), str([u for u in reqs if "gstatic" in u][:2]))
        chk("Faux Firebase local chargé", any(u.endswith("/tests/fakefb.js") for u in reqs))
        # premier accès : le compte de test est créé à la connexion
        await g.fill("#sl-id", OWNER); await g.fill("#sl-pass", "essai2026"); await g.click("#sl-go"); await g.wait_for_timeout(2000)
        if await g.locator("#su-name").count():
            await g.fill("#su-name","Admin"); await g.fill("#su-login","admin"); await g.fill("#su-pass","test1234"); await g.fill("#su-pass2","test1234"); await g.click("#su-go"); await g.wait_for_timeout(1200)
        chk("Connexion de test créée automatiquement", await g.evaluate("()=>!!(window.staffAuth && staffAuth.user) || !!document.getElementById('logout')"))
        await g.evaluate("async()=>{ S.clients.push({id:nid(),matricule:nextMatricule(),name:'Client de test',tier:'detail',remise:0,customPrices:{}}); await save(); }"); await g.wait_for_timeout(800)
        chk("Saisie enregistrée dans la base de test", await g.evaluate("()=>JSON.stringify(JSON.parse(localStorage.getItem('__fakefs__')||'{}')).includes('Client de test')"))
        chk("Copie locale séparée de la production (clé preprod)", await g.evaluate("()=>KEY==='distrivia-erp-preprod'"))
        # navigation interne : le mode reste actif
        await g.reload(); await g.wait_for_timeout(1500)
        chk("Mode pré-production conservé au rechargement", await g.locator("#preprod-banner").count() == 1)
        # sortie
        await g.goto(url("gestion") + "?env=prod"); await g.wait_for_timeout(1500)
        chk("Quitter : retour au mode normal (pas de bandeau)", await g.locator("#preprod-banner").count() == 0 and await g.evaluate("()=>!window.DISTRIVIA_PREPROD && KEY==='distrivia-erp-v1'"))
        errs = [x for x in log.items if x[1] == "pageerror"]
        chk("Aucune erreur JavaScript", not errs, str(errs[:3]))
        await b.close()
    print(f"{sum(1 for _, o in R if o)}/{len(R)} réussis")
    sys.exit(0 if all(o for _, o in R) else 1)

asyncio.run(main())
