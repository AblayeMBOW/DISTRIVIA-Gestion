"""Design System : présent et cohérent dans les 3 applications ; menu réductible ; en-tête ; Workspace AA (clair/sombre) ;
thème partagé entre applications ; noms réels dans le tableau de bord du Workspace."""
import asyncio, sys, os, json, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from harness import *
R = []
def chk(n, ok, d=""): R.append((n, bool(ok))); print("OK  " if ok else "FAIL", n, d)
C = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "contrast.js")).read()
WS = "home dashboard tasks calendar clients crm deliveries messages team objectives performance wiki expenses leave attendance announcements approvals notifications feed meeting email decisions".split()
TOK = "()=>['--ds-primary','--ds-accent','--ds-bg','--ds-surface','--ds-text','--ds-r-lg'].map(v=>getComputedStyle(document.documentElement).getPropertyValue(v).trim())"

async def setup(ctx):
    g = await ctx.new_page(); await g.goto(url("gestion")); await owner_login(g)
    if await g.locator("#su-name").count():
        await g.fill("#su-name","Ablaye Mbow"); await g.fill("#su-login","admin"); await g.fill("#su-pass","test1234"); await g.fill("#su-pass2","test1234"); await g.click("#su-go"); await g.wait_for_timeout(1200)
    return g

async def main():
    serve(); log = Log()
    async with async_playwright() as pw:
        b, ctx = await new_ctx(pw)
        g = await setup(ctx); log.attach(g, "g")
        tg = await g.evaluate(TOK)
        chk("Gestion : jetons du Design System chargés", all(tg) and tg[0].upper() == "#0F2A4A", str(tg))
        chk("Gestion : en-tête avec fil d'Ariane (section › page)", await g.evaluate("()=>{const c=document.querySelector('.ds-crumbs'); return !!c && /Pilotage/.test(c.innerText) && /Tableau de bord/.test(c.innerText)}"))
        chk("Gestion : avatar et profil dans l'en-tête", await g.evaluate("()=>{const u=document.querySelector('#myprofile.ds-user'); return !!u && u.querySelector('.ds-avatar').innerText==='AM'}"))
        await g.click("#gside-collapse"); await g.wait_for_timeout(300)
        w1 = await g.evaluate("()=>document.querySelector('.gside').getBoundingClientRect().width")
        chk("Gestion : menu latéral réduit à la largeur des icônes", w1 < 90, f"{w1:.0f}px")
        await g.reload(); await g.wait_for_timeout(1800)
        chk("Gestion : menu réduit mémorisé après rechargement", await g.evaluate("()=>document.body.classList.contains('gside-mini') && document.querySelector('.gside').getBoundingClientRect().width<90"))
        await g.click("#gside-collapse"); await g.wait_for_timeout(300)
        chk("Gestion : menu ré-agrandi", await g.evaluate("()=>document.querySelector('.gside').getBoundingClientRect().width>200"))
        await g.evaluate("()=>{ tab='dash'; render(); }"); await g.wait_for_timeout(300)
        chk("Gestion : le tableau de bord commence par les indicateurs, puis les alertes", await g.evaluate("()=>{const m=document.querySelector('main'); const c=m.querySelector('.cards'), a=[...m.querySelectorAll('.panel h3')].find(h=>/alertes/i.test(h.textContent)); return c && a && (c.compareDocumentPosition(a) & Node.DOCUMENT_POSITION_FOLLOWING)}"))
        chk("Gestion : alertes en liste, niveau annoncé en texte (pas seulement en couleur)", await g.evaluate("()=>{const it=document.querySelector('.al-item'); return !it || (!!it.querySelector('.sr-only') && it.getAttribute('aria-label').length>5)}"))
        await g.evaluate("""async()=>{ const p={id:nid(),name:'Gobelet carton 8oz',family:'Restauration & take-away',price:5000,cost:3000,stock:0,__seed:9,alert:1}; S.products.push(p);
          const c={id:nid(),matricule:nextMatricule(),name:'Restaurant Teranga',tier:'detail',remise:0,customPrices:{}}; S.clients.push(c);
          S.orders.push({id:nid(),num:'CMD-'+String(S.orderSeq++).padStart(4,'0'),date:today(),clientId:c.id,payMode:'comptant',lines:[{productId:p.id,qty:2,price:5000}],status:'done',delivered:true,deliveredDate:today(),payments:[{id:nid(),amount:10000}]}); __seedStock(); await save(); }""")
        # Portail
        p = await ctx.new_page(); log.attach(p, "p"); await p.goto(url("portail")); await p.wait_for_timeout(1200)
        tp = await p.evaluate(TOK)
        chk("Portail : mêmes jetons que la Gestion", tp == tg, str(tp))
        await p.evaluate("()=>go('catalog')"); await p.wait_for_timeout(400)
        chk("Portail : recherche et tri sur une même ligne", await p.evaluate("()=>{const a=document.querySelector('.cat-search'), b=document.querySelector('.cat-sort'); if(!a||!b) return false; return Math.abs(a.getBoundingClientRect().top-b.getBoundingClientRect().top)<6}"))
        chk("Portail : titre du bandeau lisible (blanc sur bleu nuit)", await p.evaluate("()=>{ go('home'); const h=document.querySelector('.hero h1'); return !h || getComputedStyle(h).color==='rgb(255, 255, 255)'}"))
        # Workspace
        w = await ctx.new_page(); log.attach(w, "w"); await w.goto(url("workspace")); await w.wait_for_timeout(2500)
        if not await w.evaluate("()=>!!session"):
            await w.fill("#lg-login", OWNER); await w.fill("#lg-pass", "proprio123"); await w.click("#lg-go"); await w.wait_for_timeout(1800)
        tw = await w.evaluate(TOK)
        chk("Workspace : mêmes jetons que la Gestion", tw == tg, str(tw))
        await w.evaluate("()=>{ view='dashboard'; render(); }"); await w.wait_for_timeout(500)
        txt = await w.evaluate("()=>document.getElementById('content').innerText")
        chk("Workspace : top produits et clients avec leurs vrais noms", "Gobelet carton 8oz" in txt and "Restaurant Teranga" in txt and "Client comptoir" not in txt, txt[txt.find("Top 5"):txt.find("Top 5")+200].replace("\n"," | "))
        for th in ("light", "dark"):
            await w.evaluate(f"()=>{{ theme='{th}'; applyTheme(); }}")
            fails = collections.Counter(); n = 0
            for v in WS:
                await w.evaluate(f"()=>{{ view='{v}'; render(); }}"); await w.wait_for_timeout(200)
                r = await w.evaluate(C); n += r["checked"]
                for f in r["fails"]: fails[(v, f["txt"][:20], f["fg"], f["bg"])] += 1
            chk(f"Contraste AA workspace / {th} : {n} textes mesurés, {sum(fails.values())} sous le seuil", not fails, json.dumps(list(fails)[:5], ensure_ascii=False))
        # thème partagé : choisi dans le Workspace, repris par la Gestion
        await w.evaluate("()=>{ theme='light'; toggleTheme(); }")
        await g.reload(); await g.wait_for_timeout(1500)
        chk("Thème choisi dans le Workspace repris par la Gestion", await g.evaluate("()=>document.documentElement.dataset.theme") == "dark")
        errs = [x for x in log.items if x[1] == "pageerror"]
        chk("Aucune erreur JavaScript", not errs, str(errs[:3]))
        await b.close()
    print(f"{sum(1 for _, o in R if o)}/{len(R)} réussis")
    sys.exit(0 if all(o for _, o in R) else 1)

asyncio.run(main())
