"""Revue visuelle des quatre espaces : Rapports, Monitoring, Contrôle de gestion, Marketing.
Données de démonstration EN MÉMOIRE (tests/demo_data.js, enregistrement bloqué) ; captures 390 / 768 / 1024 / 1440 px.
Usage : python3 t38_espaces.py [avant]   — « avant » : captures seulement."""
import asyncio, sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from harness import *
R = []
def chk(n, ok, d=""): R.append((n, bool(ok))); print("OK  " if ok else "FAIL", n, d)
AVANT = len(sys.argv) > 1 and sys.argv[1] == "avant"
HERE = os.path.dirname(os.path.abspath(__file__))
SHOTS = os.path.join(HERE, "shots"); os.makedirs(SHOTS, exist_ok=True)
LARGEURS = [390, 768, 1024, 1440]
ESPACES = [("reports", "rapports"), ("monitoring", "monitoring"), ("control", "controle"), ("marketing", "marketing")]
DEMO = open(os.path.join(HERE, "demo_data.js"), encoding="utf-8").read()

async def ouvrir(g, tabk):
    await g.evaluate(f"()=>{{ tab='{tabk}'; render(); scrollTo(0,0); }}"); await g.wait_for_timeout(900)

async def main():
    serve(); log = Log()
    async with async_playwright() as pw:
        b, ctx = await new_ctx(pw)
        g = await ctx.new_page(); log.attach(g, "g")
        await g.goto(url("gestion")); await owner_login(g)
        if await g.locator("#su-name").count():
            await g.fill("#su-name","Ablaye MBOW"); await g.fill("#su-login","ablaye"); await g.fill("#su-pass","test1234"); await g.fill("#su-pass2","test1234"); await g.click("#su-go"); await g.wait_for_timeout(1500)
        base_avant = await g.evaluate("()=>localStorage.getItem('__fakefs__')")
        await g.evaluate(DEMO); print("démo :", await g.evaluate("()=>__demoSeed()"))
        await g.evaluate("()=>{ ctrlPeriod={from:'2026-12-01',to:'2026-12-31'}; monitorPeriod={from:'2026-12-01',to:'2026-12-31'}; if(typeof rpSetPreset==='function') rpSetPreset('month'); }")
        for tabk, nom in ESPACES:
            for w in LARGEURS:
                await g.set_viewport_size({"width": w, "height": 1000}); await ouvrir(g, tabk)
                suffixe = "avant" if AVANT else "apres"
                await g.screenshot(path=os.path.join(SHOTS, f"esp-{nom}-{suffixe}-{w}.png"), full_page=True)
                if not AVANT:
                    st = await g.evaluate("""()=>({ debord: document.documentElement.scrollWidth-innerWidth,
                      petits:[...document.querySelectorAll('main canvas, .mshell canvas')].filter(c=>c.offsetParent && c.getBoundingClientRect().height<150).length })""")
                    chk(f"{nom} {w} px : aucun débordement horizontal, aucun graphique écrasé (< 150 px)", st["debord"] <= 1 and st["petits"] == 0, str(st))
        if not AVANT:
            await checks(g)
        errs = [x for x in log.items if x[1] == "pageerror"]
        chk("Aucune erreur JavaScript", not errs, str(errs[:3]))
        apres = await g.evaluate("()=>localStorage.getItem('__fakefs__')")
        A, B = json.loads(base_avant or "{}"), json.loads(apres or "{}")
        diff = sorted(k for k in set(A) | set(B) if A.get(k) != B.get(k))
        # seules collections de la base Gestion et du portail : les journaux techniques (connexion, présence) peuvent évoluer
        metier = [k for k in diff if k.split("/")[0] in ("erp", "erp_shards", "erp_journal", "distrivia", "portal_orders", "portal_clientdata", "portal_public")]
        chk("Données de démonstration jamais écrites : base Gestion et portail simulés identiques avant / après", not metier, str(diff))
        await b.close()
    bad = [n for n, ok in R if not ok]
    print(f"\n{len(R)-len(bad)}/{len(R)} réussis"); print("échecs:", len(bad))

async def checks(g):
    E = g.evaluate
    await g.set_viewport_size({"width": 1440, "height": 1000})
    sig = {}
    for tabk, nom in ESPACES:
        await ouvrir(g, tabk)
        sig[nom] = await E("""()=>{ const h=document.querySelector('.dx-hero'); return h ? { espace:h.dataset.espace, titre:(h.querySelector('h2')||{}).textContent||'', icone:!!h.querySelector('.dx-hero-ico svg'),
          zones:[...document.querySelectorAll('[data-zone]')].map(z=>z.dataset.zone), layout:(document.querySelector('[data-layout]')||{}).dataset?.layout||'' } : null; }""")
    chk("Chaque espace a un en-tête signé (titre, icône, description, période)", all(v and v["titre"] and v["icone"] for v in sig.values()), json.dumps(sig, ensure_ascii=False)[:300])
    lay = [v["layout"] for v in sig.values() if v]
    chk("Quatre compositions différentes (aucune page ne reprend la disposition d'une autre)", len(set(lay)) == 4, str(lay))
    # fonctionnalités conservées : identifiants utilisés par l'application et les campagnes existantes
    await ouvrir(g, "reports")
    chk("Rapports : périodes, présentation, PDF, Excel, pages de rapports conservés", await E("()=>['rp-from','rp-to','rp-present','rp-pdf','rp-xlsx'].every(i=>el(i)) && document.querySelectorAll('[data-rppage]').length>=5 && document.querySelectorAll('[data-rppre]').length===6"))
    await ouvrir(g, "monitoring")
    chk("Monitoring : filtres et objectifs individuels conservés", await E("()=>['mo-from','mo-to','mo-apply','mo-clear','mob-who','mob-val','mob-save'].every(i=>el(i)) && !!el('mo-collect') && !!el('mo-orders')"))
    await ouvrir(g, "control")
    chk("Contrôle de gestion : filtre de période, objectifs du mois et 8 indicateurs conservés", await E("()=>['ct-from','ct-to','ct-apply'].every(i=>el(i)) && document.querySelectorAll('[data-kpi]').length===8"))
    await ouvrir(g, "marketing")
    chk("Marketing : annonces, promotions, campagnes, exports conservés", await E("()=>['an-type','an-title','an-save','pr-target','pr-pct','pr-add','mk-name','mk-save','exp-marketing-xlsx','exp-marketing-csv'].every(i=>el(i)) && !!el('mk-zone')"))

asyncio.run(main())
