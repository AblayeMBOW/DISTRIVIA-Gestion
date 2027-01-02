"""Design 2027, trois applications : décor commun qui suit l'heure, dessins reliés aux vrais chiffres, accueil sans les fichiers
du décor, écrans vides illustrés, mouvements coupés sur demande, aucun débordement. Données fictives, Firebase simulé."""
import asyncio, sys, os, re, json, pathlib
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from harness import *
R = []
def chk(n, ok, d=""): R.append((n, bool(ok))); print("OK  " if ok else "FAIL", n, "" if ok else d)
ROOTP = pathlib.Path(ROOT)
T55 = (AUD / "t55_design_workspace.py").read_text(encoding="utf-8"); BASE = re.search(r'BASE = """(.*?)"""', T55, re.S).group(1)
DEBORDE = "()=>document.documentElement.scrollWidth>innerWidth+1"
CHIFFRES = "()=>[...document.querySelectorAll('[data-jr]')].map(b=>[b.dataset.jr, (b.querySelector('b')||{}).textContent])"

def fichiers():
    t = [(ROOTP / f"distrivia-{a}/design/scenes.js").read_bytes() for a in ("gestion", "portail", "workspace")]
    chk("Décor : même fichier dans les trois applications", len(set(t)) == 1)
    for a in ("gestion", "portail", "workspace"):
        d = ROOTP / f"distrivia-{a}"; sw = (d / "sw.js").read_text(); html = (d / "index.html").read_text()
        L = re.findall(r'(?:src|href)="(design/[^"]+)"', html); chk(f"{a} : fichiers du design présents et gardés hors ligne", len(L) >= 3 and all((d / f).exists() and f'"{f}"' in sw for f in L), str(L))

async def sans_decor(ctx):
    await ctx.route("**/design/scenes.js", lambda r: r.abort())

async def gestion(pw, log):
    b, ctx = await new_ctx(pw); g = await ctx.new_page(); log.attach(g, "gestion"); await g.goto(url("gestion")); await g.wait_for_timeout(1000)
    m = await g.evaluate("()=>[0,5.5,6,7.9,8,12,17.4,17.5,19.7,19.75,23].map(SCENES.moment).join(' ')")
    chk("Ciel : nuit, aube, jour et soir aux bonnes heures", m == "nuit nuit aube aube jour jour jour soir soir nuit nuit", m)
    chk("Connexion : scène à côté du formulaire", await g.locator(".lg2 .lg-cote svg").count() >= 2 and await g.is_visible("#sl-go"))
    await owner_login(g)
    if await g.locator("#su-name").count():
        for k, v in (("name", "Ablaye"), ("login", "admin"), ("pass", "test1234"), ("pass2", "test1234")): await g.fill("#su-" + k, v)
        await g.click("#su-go"); await g.wait_for_timeout(1000)
    chk("Base vide : le tableau de bord s'ouvre, aucun camion en marche", await g.locator("[data-jr]").count() >= 3 and await g.locator(".jr .sc-roule").count() == 0)
    await g.evaluate((AUD / "demo_data.js").read_text() + ";0"); await g.evaluate("()=>{ __demoSeed(); tab='dash'; render(); }"); await g.wait_for_timeout(600)
    t = dict(await g.evaluate(CHIFFRES)); v = await g.evaluate("()=>{ const O=S.orders.filter(o=>o.status!=='cancelled' && !o.delivered), n=k=>O.filter(o=>flowStage(o)===k).length; return [n('prep'), n('road')]; }")
    chk("La journée : les chiffres sont ceux des commandes", [t.get("prep"), t.get("road")] == [str(x) for x in v], json.dumps([t, v], ensure_ascii=False))
    chk("Camion en marche seulement si une commande est en route", (await g.locator(".jr .sc-roule").count() > 0) == (v[1] > 0), str(v))
    await g.locator("[data-jr]").first.click(); await g.wait_for_timeout(300); chk("Une étape ouvre son écran", await g.evaluate("()=>tab!=='dash' || !!route"))
    bad = []
    for w in (1440, 1024, 768, 390, 360):
        await g.set_viewport_size({"width": w, "height": 850}); await g.evaluate("()=>{ closeModal(); route=null; tab='dash'; render(); }"); await g.wait_for_timeout(300)
        if await g.evaluate(DEBORDE): bad.append(w)
    chk("Tableau de bord : aucun débordement de 360 à 1440 px", not bad, str(bad)); await b.close()
    b, ctx = await new_ctx(pw); await sans_decor(ctx); g = await ctx.new_page(); log.attach(g, "gestion sans décor"); await g.goto(url("gestion")); await g.wait_for_timeout(900); await owner_login(g)
    chk("Décor non téléchargé : Gestion s'ouvre quand même", await g.evaluate("()=>!!document.querySelector('#su-go,[data-tab],#content')")); await b.close()

async def portail(pw, log):
    b, ctx = await new_ctx(pw); p = await ctx.new_page(); log.attach(p, "portail"); await p.goto(url("portail")); await p.wait_for_timeout(900)
    chk("Accueil : ville, camion et huit activités illustrées", await p.locator(".hero .sc-decor").count() == 1 and await p.locator(".hero text:has-text('DISTRIVIA')").count() >= 1 and await p.locator(".cv-ch button svg").count() >= 8)
    X = await p.evaluate("()=>[1,2,3,4].map(i=>{ const d=document.createElement('div'); d.innerHTML=SCENES.route(i,4,i===4); return [+d.querySelectorAll('g[transform*=\"scale(0.21\"]')[0].getAttribute('transform').match(/translate\\(([\\d.]+)/)[1], !!d.querySelector('.sc-roule')]; })")
    chk("Suivi : le camion avance à chaque étape, roule en route, s'arrête une fois livré", [x[0] for x in X] == sorted({x[0] for x in X}) and [x[1] for x in X] == [False, False, True, False], str(X))
    bad = []
    for w in (1440, 1024, 768, 390, 360):
        await p.set_viewport_size({"width": w, "height": 850})
        for v in ("home", "services", "client-auth"):
            await p.evaluate("v=>go(v)", v); await p.wait_for_timeout(200)
            if await p.evaluate(DEBORDE): bad.append((w, v))
    chk("Portail : aucun débordement de 360 à 1440 px", not bad, str(bad)); await b.close()
    b, ctx = await new_ctx(pw); await sans_decor(ctx); p = await ctx.new_page(); log.attach(p, "portail sans décor"); await p.goto(url("portail")); await p.wait_for_timeout(900)
    a = await p.is_visible(".hero h1"); await p.evaluate("()=>go('client-auth')"); await p.wait_for_timeout(200); chk("Décor non téléchargé : accueil et connexion du Portail", a and await p.is_visible("#a-email")); await b.close()

async def entrer(ctx, log, n):
    w = await ctx.new_page(); log.attach(w, n); await w.goto(url("workspace")); await w.wait_for_selector("#lg-login"); await w.fill("#lg-login", "ablaye"); await w.fill("#lg-pass", "essai1234"); await w.click("#lg-go")
    await w.wait_for_function("()=>session && gestionState && gestionState.orders && wsExpenses.length", timeout=15000); await w.wait_for_timeout(500); return w

async def workspace(pw, log):
    b, ctx = await new_ctx(pw); await ctx.add_init_script(f"({BASE})()"); w = await entrer(ctx, log, "workspace")
    chk("Accueil : ciel, dépôt et boutique ; camion arrêté sans livraison en cours", await w.locator(".hm-band.ciel .sc-decor").count() == 1 and await w.locator(".hm-band .sc-roule").count() == 0)
    await w.evaluate("()=>goView('team')"); await w.wait_for_timeout(200); t = await w.inner_text("#content")
    chk("Annuaire : présence du pointage, tâche en cours et retard", "1 au travail" in t and "Relire les fiches" in t and "1 en retard" in t and "Awa <b>Sarr</b>" in t, t)
    await w.evaluate("()=>{ wsLeave.push({user:2,from:today(),to:today(),type:'Maladie',status:'approved'}); renderMain(); }"); t = await w.inner_text("#content"); chk("Annuaire : en congé, sans dire pourquoi", "En congé jusqu'au" in t and "Maladie" not in t, t)
    await w.evaluate("()=>goView('performance')"); a = await w.locator(".podium").count()
    await w.evaluate("()=>{ wsTasks.forEach((t,i)=>{ t.status='done'; t.doneBy=i+1; t.doneAt=today(); }); renderMain(); }"); P = await w.evaluate("()=>[...document.querySelectorAll('.po')].map(x=>[x.className.slice(-1), +x.querySelector('strong').textContent]).sort()"); L = await w.evaluate("()=>[...document.querySelectorAll('.rank-row')].map(x=>+x.lastElementChild.firstElementChild.textContent).filter(Boolean).slice(0,3)")
    chk("Podium : absent avec une seule personne classée, puis mêmes points que le classement", a == 0 and len(P) >= 2 and [x[1] for x in P] == L, str([a, P, L]))
    await w.evaluate("()=>goView('attendance')"); chk("Écran vide : un dessin au-dessus de la phrase", await w.locator(".empty-d .art").count() >= 1)
    await w.wait_for_timeout(900); await w.evaluate("()=>renderMain()"); chk("Mise à jour reçue d'un collègue : pas de nouvelle animation d'entrée", await w.locator(".vie-in").count() == 0)
    await w.emulate_media(reduced_motion="reduce"); await w.evaluate("()=>goView('home')"); chk("Mouvements réduits : rien ne bouge", await w.evaluate("()=>[...document.querySelectorAll('.hm-band *,.vie-in>*')].every(e=>getComputedStyle(e).animationName==='none')")); await b.close()
    b, ctx = await new_ctx(pw); await ctx.add_init_script(f"({BASE})()"); await sans_decor(ctx); w = await entrer(ctx, log, "workspace sans décor"); a = await w.is_visible("#hm-pointer"); await w.evaluate("()=>goView('team')")
    chk("Décor non téléchargé : accueil et annuaire du Workspace", a and await w.locator(".pers").count() == 3); await b.close()

async def main():
    serve(); fichiers(); log = Log()
    async with async_playwright() as pw: await asyncio.gather(gestion(pw, log), portail(pw, log), workspace(pw, log))
    err = [x for x in log.items if x[1] == "pageerror"]; chk("Aucune erreur JavaScript", not err, str(err[:3]))
    print(f"{sum(1 for _, o in R if o)}/{len(R)} réussis"); sys.exit(0 if all(o for _, o in R) else 1)
asyncio.run(main())
