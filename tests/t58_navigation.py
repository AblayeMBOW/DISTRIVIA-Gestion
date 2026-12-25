"""Navigation de Gestion : bouton Retour de l'application, du navigateur et du téléphone.
Écran précédent retrouvé (position, tri, lignes affichées), fenêtre ouverte fermée d'abord, saisie jamais perdue sans question."""
import asyncio, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from harness import *
R = []
def chk(n, ok, d=""): R.append((n, bool(ok))); print("OK  " if ok else "FAIL", n, ("" if ok else d))
DEMO = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "demo_data.js"), encoding="utf-8").read()
OU = "()=>({ tab:String(tab), flow:flowTab, fiche:route?route.type+'/'+route.id:'', hash:location.hash, y:Math.round(scrollY), i:navCur&&navCur.i, prev:navCur&&navCur.prev, modal:!!el('modal').innerHTML, confirm:!!el('confirm').innerHTML })"

async def ouvrir(pw, mobile, log):
    b, ctx = await new_ctx(pw, mobile); p = await ctx.new_page(); log.attach(p, "tel" if mobile else "pc")
    await p.goto(url("gestion")); await owner_login(p); await p.wait_for_selector("#su-name")
    for k, v in (("name", "Ablaye MBOW"), ("login", "ablaye"), ("pass", "test1234"), ("pass2", "test1234")): await p.fill("#su-" + k, v)
    await p.click("#su-go"); await until(lambda: p.evaluate("()=>!!(session&&me()&&navCur)"))
    await p.evaluate(DEMO + ";0"); await p.evaluate("()=>{ __demoSeed(); render(); }"); await p.wait_for_timeout(300)
    async def ou(): await p.wait_for_timeout(250); return await p.evaluate(OU)
    return b, p, ou

async def ordinateur(pw, log):
    b, p, ou = await ouvrir(pw, False, log)
    chk("Accueil : pas de bouton Retour", await p.locator(".nav-back").count() == 0)
    await p.click('[data-tab="clients"]'); await ou()
    chk("Clients : bouton « Accueil »", await p.inner_text(".nav-back") == "Accueil")
    await p.locator("#tbl-clients th", has_text="CA total").click(); await p.evaluate("()=>scrollTo(0,420)")
    ordre = await p.evaluate("()=>[...document.querySelectorAll('#tbl-clients tr')].slice(1).map(r=>r.innerText).join()"); y = (await ou())["y"]
    await p.locator("#tbl-clients a[data-cdetail]").nth(9).click(); e = await ou()
    chk("Fiche client ouverte en haut de page, retour nommé", e["fiche"].startswith("client/") and e["y"] == 0 and await p.inner_text(".nav-back") == "Clients", str(e))
    nom = await p.inner_text(".rectitle-main")
    await p.click('[data-rectab="Commandes"]'); await p.locator("[data-rec-order]:visible").first.click(); e = await ou()
    chk("Commande ouverte depuis la fiche : le retour porte le nom du client", e["fiche"].startswith("order/") and await p.inner_text(".nav-back") == nom, str(e))
    chk("Menu : la rubrique de la fiche est marquée", await p.locator('.gside button.active').get_attribute("data-tab") == "orders")
    await p.click(".nav-back"); e = await ou()
    chk("Retour : la fiche client, pas la liste des commandes", e["fiche"].startswith("client/") and await p.inner_text(".rectitle-main") == nom, str(e))
    await p.go_back(); e = await ou()
    chk("Retour du navigateur : liste des clients, même endroit", e["tab"] == "clients" and not e["fiche"] and abs(e["y"] - y) < 3 and y > 100, f"{y} {e}")
    chk("Tri de la liste retrouvé", ordre == await p.evaluate("()=>[...document.querySelectorAll('#tbl-clients tr')].slice(1).map(r=>r.innerText).join()"))
    await p.go_forward(); chk("« Suivant » du navigateur : la fiche", (await ou())["fiche"].startswith("client/"))
    await p.click(".nav-liste"); e = await ou(); chk("Fil d'Ariane : lien vers la liste", e["tab"] == "clients" and not e["fiche"], str(e))
    # lignes déjà affichées et rafraîchissement par un autre poste
    await p.click('[data-tab="logistics"]'); await ou()
    await p.locator("#deliv-history .pg-more button").first.click(); await p.evaluate("()=>scrollTo(0,1500)"); await ou()
    vis = "()=>document.querySelectorAll('#deliv-history tr:not(.pg-hidden)').length"; n = await p.evaluate(vis)
    await p.evaluate("()=>render()"); e = await ou()
    chk("Écran redessiné : position et lignes affichées gardées", n == 101 and await p.evaluate(vis) == n and abs(e["y"] - 1500) < 3, f"{n} {e}")
    await p.locator("#deliv-history [data-odetail]").nth(60).click(); await ou(); await p.click(".nav-back"); e = await ou()
    chk("Retour dans l'historique des livraisons : 100 lignes, même endroit", await p.evaluate(vis) == n and e["y"] > 1000, str(e))
    # préparer et livrer
    await p.evaluate("()=>flowGo('prep')"); await ou(); await p.evaluate("()=>flowGo('road')"); await ou(); await p.click(".nav-back"); e = await ou()
    chk("Étapes de préparation : retour à l'étape précédente", e["flow"] == "prep", str(e))
    await p.click('[data-tab="orders"]'); e = await ou(); chk("Menu Commandes depuis une étape : la liste des commandes", e["tab"] == "orders" and e["flow"] == "", str(e)); await p.go_back(); await ou()
    # saisie d'une vente : les deux boutons Retour ferment la saisie avant de quitter l'écran
    await p.click('[data-tab="orders"]'); await ou()
    for nom, retour in (("application", lambda: p.click(".nav-back")), ("navigateur", lambda: p.go_back())):
        await p.evaluate("()=>{ orderFormOpen=true; render(); }"); i = (await ou())["i"]; ouvert = await p.evaluate("()=>editeurOuvert()"); await retour(); e = await ou()
        chk(f"Nouvelle commande ouverte : Retour ({nom}) revient à la liste", ouvert and not await p.evaluate("()=>editeurOuvert()") and e["tab"] == "orders" and e["i"] == i, str(e))
    await p.go_back(); await ou()
    # page actualisée
    await p.click('[data-tab="products"]'); await ou(); await p.reload(); await until(lambda: p.evaluate("()=>!!(typeof session!=='undefined'&&session&&navCur)")); e = await ou()
    chk("Page actualisée : on reste sur Produits, retour conservé", e["tab"] == "products" and e["prev"] == "Préparer et livrer", str(e))
    # fenêtres : Échap, Retour, saisie en cours
    await p.evaluate("()=>openMotDePasse()"); await p.keyboard.press("Escape"); chk("Échap ferme la fenêtre", not (await ou())["modal"])
    await p.evaluate("()=>openMotDePasse()"); i = (await ou())["i"]; await p.go_back(); e = await ou()
    chk("Retour ferme la fenêtre et reste sur l'écran", not e["modal"] and e["tab"] == "products" and e["i"] == i, str(e))
    await p.evaluate("()=>openMotDePasse()"); await p.locator("#modal input:visible").first.fill("Saisie en cours"); await p.go_back(); e = await ou()
    chk("Saisie en cours : on demande avant de fermer", e["modal"] and e["confirm"], str(e))
    await p.click("#cf-no"); chk("Annuler : la saisie est toujours là", await p.locator("#modal input:visible").first.input_value() == "Saisie en cours")
    await p.keyboard.press("Escape"); await p.click("#cf-yes"); e = await ou(); chk("Fermer : la fenêtre se ferme", not e["modal"] and not e["confirm"], str(e))
    # lien direct dans un nouvel onglet
    q = await p.context.new_page(); log.attach(q, "lien"); await q.goto(url("gestion") + "#fiche/client/1"); await until(lambda: q.evaluate("()=>!!(typeof session!=='undefined'&&session&&navCur)"))
    chk("Lien direct : le retour mène à la liste", await q.inner_text(".nav-back") == "Clients")
    await q.click(".nav-back"); await q.wait_for_timeout(300); e = await q.evaluate(OU)
    chk("Lien direct : liste des clients affichée", e["tab"] == "clients" and not e["fiche"] and not e["hash"], str(e))
    for w in (768, 1024, 1440):
        await q.set_viewport_size({"width": w, "height": 900}); await q.evaluate("()=>{ tab='clients'; render(); }"); await q.wait_for_timeout(350)
        d = await q.evaluate("()=>{ const h=document.querySelector('.gmain header').getBoundingClientRect(), k=[...document.querySelectorAll('.gmain header>*')].map(x=>x.getBoundingClientRect()).filter(r=>r.width); return { page:document.documentElement.scrollWidth-innerWidth, dehors:k.some(r=>r.right>h.right+1), chevauche:k.some((r,i)=>i&&r.left<k[i-1].right-1) }; }")
        chk(f"En-tête à {w} px : rien ne dépasse ni ne se chevauche", d["page"] <= 1 and not d["dehors"] and not d["chevauche"], str(d))
    # une autre personne se connecte sur le même poste : les écrans précédents ne sont pas repris
    await deconnecter(p); await p.wait_for_selector("#sl-go"); chk("Après déconnexion, plus d'écran retenu", await p.evaluate("()=>navCur===null"))
    await b.close()

async def telephone(pw, log):
    b, p, ou = await ouvrir(pw, True, log)
    await p.click('[data-mgtab="orders"]'); await ou()
    await p.evaluate("()=>goRecord('client',103)"); e = await ou()
    d = await p.evaluate("()=>({ tete:!!document.querySelector('.mg-top'), bas:document.querySelector('.mg-tabs button.active')?.dataset.mgtab, coque:!!document.querySelector('.gshell'), l:document.documentElement.scrollWidth-innerWidth })")
    chk("Fiche sur téléphone : en-tête et barre du bas de l'application", d["tete"] and not d["coque"] and d["bas"] == "clients" and d["l"] <= 1, str(d))
    await p.click("#mg-back"); e = await ou(); chk("Flèche : retour aux commandes, pas à l'accueil", e["tab"] == "orders" and not e["fiche"], str(e))
    await p.evaluate("()=>openOrderDetail(S.orders[5].id)"); await p.go_back(); e = await ou()
    chk("Bouton Retour du téléphone : ferme le détail, reste sur Commandes", not e["modal"] and e["tab"] == "orders", str(e))
    await p.go_back(); chk("Bouton Retour : accueil", (await ou())["tab"] == "dash")
    await p.click('[data-mgtab="__more"]'); await p.go_back(); e = await ou()
    chk("Accueil, menu « Plus » ouvert : Retour le ferme", e["tab"] == "dash" and await p.locator("#mg-sheet-bg").count() == 0, str(e))
    await p.go_back(); e = await ou(); chk("Accueil : premier Retour prévient avant de quitter", "encore" in await p.inner_text("#toast") and e["tab"] == "dash", str(e))
    await p.click('[data-mgtab="cash"]'); await ou(); await p.click("#mg-back"); chk("Après l'avertissement, la navigation continue", (await ou())["tab"] == "dash")
    await p.click('[data-mgtab="clients"]'); await ou(); await p.click("#mg-search"); await p.fill("#mg-q", "savana"); await p.locator("#modal [data-goclient]").click(); e = await ou()
    chk("Recherche globale sur téléphone : client trouvé et ouvert", "Hôtel Savana" in await p.inner_text("#modal"), str(e))
    await p.go_back(); await ou()
    await p.click("#mg-search"); await p.fill("#mg-q", "savana"); await p.go_back(); e = await ou(); chk("Recherche : Retour la ferme sans question", not e["modal"] and not e["confirm"], str(e))
    await p.click('[data-mgtab="__more"]'); await p.click("#mg-alertes"); chk("Alertes accessibles depuis « Plus »", "lerte" in await p.inner_text("#modal")); await p.go_back(); await ou()
    for t in ("logistics", "hr", "control", "products", "suppliers"):
        await p.evaluate(f"()=>{{ tab='{t}'; render(); }}"); await p.wait_for_timeout(200)
        d = await p.evaluate("()=>{ const t=document.querySelector('.mg-ttl b'); return { coupe:t.scrollHeight>t.clientHeight+2||t.scrollWidth>t.clientWidth+1, h:document.querySelector('.mg-top').offsetHeight, l:document.documentElement.scrollWidth-innerWidth }; }")
        chk(f"Titre entier dans l'en-tête : {t}", not d["coupe"] and d["l"] <= 1, str(d))
    await p.evaluate("()=>{ tab='logistics'; render(); }")
    lignes = "()=>document.querySelectorAll('#deliv-history tr:not(.pg-hidden)').length"   # posé par une minuterie après l'affichage
    try: await until(lambda: p.evaluate(f"()=>({lignes})()===51"))
    except Exception: pass
    n = await p.evaluate(lignes); chk("Longs tableaux limités à 50 lignes sur téléphone", n == 51, str(n))
    await p.set_viewport_size({"width": 844, "height": 390}); await p.evaluate("()=>render()"); await p.wait_for_timeout(300)
    chk("Téléphone couché : l'écran n'est pas vide", await p.evaluate("()=>{ const a=document.querySelector('.mg-app'); return !!a && a.offsetHeight>300; }"))
    await b.close()

async def main():
    serve(); log = Log()
    async with async_playwright() as pw: await asyncio.gather(ordinateur(pw, log), telephone(pw, log))
    err = [x for x in log.items if x[1] == "pageerror"]; chk("Aucune erreur JavaScript", not err, str(err[:3]))
    ko = [n for n, ok in R if not ok]; print(f"\n{len(R)} vérifications, échecs: {len(ko)}"); sys.exit(1 if ko else 0)
asyncio.run(main())
