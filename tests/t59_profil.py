"""Mon profil : déconnexion, coordonnées, photo, activité, suivi, écran d'ouverture, mot de passe, droits, ordinateur et téléphone."""
import asyncio, base64, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from harness import *
ICI = os.path.dirname(os.path.abspath(__file__))
R = []
def chk(n, ok, d=""): R.append((n, bool(ok))); print("OK  " if ok else "FAIL", n, ("" if ok else d), flush=True)
DEMO = open(os.path.join(ICI, "demo_data.js"), encoding="utf-8").read()
PHOTO = "()=>{ const c=document.createElement('canvas'); c.width=900; c.height=600; const x=c.getContext('2d'); x.fillStyle='#2E6B3E'; x.fillRect(0,0,900,600); return c.toDataURL('image/png').split(',')[1]; }"

async def admin(pw, mobile, log):
    b, ctx = await new_ctx(pw, mobile); p = await ctx.new_page(); log.attach(p, "tel" if mobile else "pc")
    await p.goto(url("gestion")); await owner_login(p); await p.wait_for_selector("#su-name")
    for k, v in (("name", "Ablaye MBOW"), ("login", "ablaye"), ("pass", "test1234"), ("pass2", "test1234")): await p.fill("#su-" + k, v)
    await p.click("#su-go"); await until(lambda: p.evaluate("()=>!!(session&&me()&&navCur)"))
    return b, ctx, p

async def entrer(p, i, m):
    await p.fill("#sl-id", i); await p.fill("#sl-pass", m); await appuyer(p, "#sl-go")

async def appuyer(p, s):
    """La garde anti double-clic ignore un second appui sur le même bouton pendant 1,2 s."""
    await p.wait_for_timeout(1250); await p.click(s)

async def debordement(p, nom):
    d = await p.evaluate("()=>({ l:document.documentElement.scrollWidth-innerWidth, dehors:[...document.querySelectorAll('.mp *')].filter(x=>{ const r=x.getBoundingClientRect(); return r.width && r.right>innerWidth+1; }).length })")
    chk(f"{nom} : rien ne dépasse", d["l"] <= 1 and not d["dehors"], str(d))

async def compte(pw, log):
    """Vraie connexion (Firebase simulé), vrais enregistrements."""
    b, ctx, p = await admin(pw, False, log)
    chk("En-tête : plus de bouton Déconnexion à part", await p.locator("header #logout").count() == 0)
    await p.click('[data-tab="clients"]'); await p.click("#myprofile"); await p.wait_for_selector(".mp")
    chk("Mon profil : une vraie page, retour vers l'écran précédent", await p.inner_text(".ds-crumbs b") == "Mon profil" and await p.inner_text(".nav-back") == "Clients")
    chk("Bouton Déconnexion dans Mon profil", await p.locator(".mp-id #logout").is_visible())
    await p.click("#mp-edit"); await p.fill("#mc-tel", "12"); await appuyer(p, "#mc-ok")
    chk("Téléphone incomplet refusé", await p.locator("#mc-tel").count() == 1 and "incomplet" in await p.inner_text("#toast"))
    await p.fill("#mc-tel", "77 123 45 67"); await p.fill("#mc-mail", "faux"); await appuyer(p, "#mc-ok")
    chk("E-mail incorrect refusé", await p.locator("#mc-mail").count() == 1)
    await p.fill("#mc-mail", "ablaye@exemple.sn"); await appuyer(p, "#mc-ok")
    await until(lambda: p.evaluate("()=>_lastSaveOk && !document.querySelector('#mc-tel') && _base.blob.includes('77 123 45 67')"))
    chk("Coordonnées enregistrées et affichées", "77 123 45 67" in await p.inner_text(".mp-coord") and "ablaye@exemple.sn" in await p.inner_text(".mp-coord"))
    await p.set_input_files("#mp-file", {"name": "moi.png", "mimeType": "image/png", "buffer": base64.b64decode(await p.evaluate(PHOTO))})
    await until(lambda: p.evaluate("()=>!!me().photo && !!document.querySelector('#myprofile img')"))
    d = await p.evaluate("async()=>{ const i=new Image(); i.src=me().photo; await i.decode(); return [i.width,i.height,me().photo.length]; }")
    chk("Photo : carrée, légère, visible dans l'en-tête", d[0] == d[1] == 160 and d[2] < 30000 and await p.locator("#myprofile img").count() == 1, str(d))
    await p.set_input_files("#mp-file", {"name": "x.png", "mimeType": "image/png", "buffer": b"pas une image"}); await p.wait_for_timeout(300)
    chk("Image illisible : message, photo gardée", "pas pu être lue" in await p.inner_text("#toast") and await p.evaluate("()=>!!photoDe(me())"))
    chk("Photo : une valeur piégée n'est jamais affichée", await p.evaluate("""()=>avatarHTML({name:'A B',photo:'data:image/jpeg;base64,x" onerror="alert(1)'}).includes('<img')""") is False)
    await p.click("#mp-photo"); await p.click("#mp-ph-del"); await until(lambda: p.evaluate("()=>!document.querySelector('#myprofile img')"))
    chk("Photo retirée : les initiales reviennent", (await p.inner_text("#myprofile .ds-avatar")) == "AM")
    # mot de passe
    async def mdp(a, n, n2):
        for k, v in (("old", a), ("new", n), ("new2", n2)): await p.fill("#pf-" + k, v)
        await appuyer(p, "#pf-save"); await p.wait_for_timeout(250); return await p.inner_text("#toast")
    await p.click("#mp-mdp")
    chk("Mot de passe actuel faux : refusé", "actuel incorrect" in await mdp("mauvais00", "nouveau123", "nouveau123"))
    chk("Mot de passe trop court : refusé", "8 caractères" in await mdp("proprio123", "court", "court"))
    chk("Confirmation différente : refusée", "correspondent pas" in await mdp("proprio123", "nouveau123", "nouveau124"))
    chk("Mot de passe identique : refusé", "identique" in await mdp("proprio123", "proprio123", "proprio123"))
    await p.check("#pf-voir"); chk("Afficher les mots de passe", await p.get_attribute("#pf-new", "type") == "text")
    await mdp("proprio123", "nouveau123", "nouveau123"); chk("Mot de passe changé", await p.locator("#pf-old").count() == 0)
    await p.click("#mp-mdp"); await p.click("#pf-oubli"); await p.wait_for_timeout(200)
    chk("Mot de passe oublié : lien envoyé à l'adresse du compte", await p.evaluate("()=>window.__resetMails.length") == 1)
    # écran d'ouverture
    await p.select_option("#mp-accueil", "orders"); chk("Écran d'ouverture enregistré", await until(lambda: p.evaluate("()=>JSON.parse(_base.blob).users[0].prefs?.accueil==='orders'")), str(await p.evaluate("()=>[me().prefs, _netState, el('toast').textContent]")))
    # employé sans droit particulier
    await p.evaluate("""async()=>{ const u={ id:nid(), name:"Moussa Ndiaye", login:"moussa", role:"employee", perms:{ orders_create:true }, active:true }; await provisionStaff(u,"moussa2026"); S.users.push(u); await save(); }""")
    await p.click("#logout"); await p.wait_for_selector("#sl-go"); chk("Déconnexion depuis Mon profil", await p.evaluate("()=>!session && !firebase.auth().currentUser"))
    await entrer(p, OWNER, "proprio123"); await p.wait_for_selector("#sl-fb .alertbox"); chk("L'ancien mot de passe ne marche plus", True)
    await entrer(p, OWNER, "nouveau123"); await until(lambda: p.evaluate("()=>!!(session&&navCur)"))
    chk("Reconnexion : écran d'ouverture choisi, pas Mon profil", await p.evaluate("()=>tab") == "orders", str(await p.evaluate("()=>[tab, me().name, me().prefs, history.state, S.users.length]")))
    await p.click('[data-tab="products"]'); await p.reload(); await until(lambda: p.evaluate("()=>typeof session!=='undefined'&&!!(session&&navCur)"))
    chk("Page actualisée : on reste sur l'écran en cours", await p.evaluate("()=>tab") == "products")
    await deconnecter(p); await p.wait_for_selector("#sl-go"); await entrer(p, "moussa", "moussa2026"); await until(lambda: p.evaluate("()=>!!(session&&navCur)"))
    chk("Autre personne : son propre écran d'ouverture (Accueil)", await p.evaluate("()=>tab") == "dash")
    await p.click("#myprofile"); t = await p.inner_text(".mp")
    chk("Employé : ses droits en clair, administrateur nommé", "Créer des commandes" in t and "Encaisser les paiements" not in t and "Demandez-le à Ablaye MBOW" in t)
    o = await p.evaluate("()=>[...document.querySelectorAll('#mp-accueil option')].map(x=>x.value)")
    chk("Employé : seulement les écrans autorisés à l'ouverture", "orders" in o and not {"cash", "users", "settings", "hr"} & set(o), str(o))
    await p.click("#mp-mdp"); chk("Compte sans e-mail réel : pas de lien par e-mail proposé", await p.locator("#pf-oubli").count() == 0); await p.keyboard.press("Escape")
    chk("Écran d'ouverture dont le droit a été retiré : ignoré", await p.evaluate("()=>{ me().prefs={accueil:'cash'}; tab='dash'; mpOuverture(); const t=tab; tab='profile'; delete me().prefs; return t; }") == "dash")
    # saisie en attente
    await p.evaluate("()=>setNetState('offline')"); chk("Hors connexion : signalé sur la page", "attendent" in await p.inner_text("#mp-net"))
    await p.click("#logout"); chk("Saisies en attente : confirmation avant de se déconnecter", await p.locator("#cf-yes").count() == 1 and await p.evaluate("()=>!!session"))
    await p.click("#cf-no"); await b.close()

async def activite(pw, log, mobile):
    """Jeu de démonstration : chiffres, suivi, thème, mise en page."""
    b, ctx, p = await admin(pw, mobile, log); nom = "Téléphone" if mobile else "Ordinateur"
    await p.evaluate(DEMO + ";0"); await p.evaluate("""()=>{ __demoSeed(); const o=S.orders.filter(o=>!o.delivered&&o.status!=='cancelled')[0]; o.dlv={...(o.dlv||{}),driver:me().name}; log("Commande créée : test <b>"); render(); }""")
    if mobile:
        await p.click('[data-mgtab="__more"]'); chk("Menu « Plus » : Déconnexion est passée dans Mon profil", await p.locator("#mg-logout").count() == 0); await p.click("#mg-profile")
    else: await p.click("#myprofile")
    await p.wait_for_selector(".mp")
    for per, du in (("jour", "today()"), ("semaine", "mpDebut('semaine')"), ("mois", "today().slice(0,8)+'01'")):
        await p.click(f'[data-mpper="{per}"]')
        d = await p.evaluate(f"""()=>{{ const s=monitorStats({du},today())[me().name]||{{created:0,delivered:0,collected:0}}; return [el('mp-cmd').textContent===String(s.created), el('mp-liv').textContent===String(s.delivered), el('mp-enc').textContent===fmt(s.collected), s.created]; }}""")
        chk(f"{nom}, activité « {per} » : mêmes chiffres que le Monitoring", all(d[:3]), str(d))
    chk(f"{nom} : objectif du mois affiché", await p.locator(".mp-bar").count() == 1)
    n = await p.evaluate("()=>[mpSuivi().find(x=>x.t.startsWith('Livraisons'))?.n, S.orders.filter(o=>o.dlv&&o.dlv.driver===me().name&&!o.delivered&&o.status!=='cancelled').length]")
    chk(f"{nom} : livraisons confiées dans « À suivre »", n[0] == n[1] and n[0] >= 1, str(n))
    chk(f"{nom} : dernières actions, texte neutralisé", "test <b>" in await p.inner_text(".mp-log"))
    if mobile: await debordement(p, "Téléphone 390 px")
    else:
        for w in (768, 1024, 1440):
            await p.set_viewport_size({"width": w, "height": 900}); await p.wait_for_timeout(350); await debordement(p, f"{w} px")
    dossier = os.environ.get("CAPTURES")
    if dossier: await p.wait_for_timeout(500); await p.screenshot(path=f"{dossier}/{'telephone' if mobile else 'ordinateur'}.png", full_page=True)
    await p.click('[data-mptheme="dark"]'); chk(f"{nom} : thème sombre choisi", await p.evaluate("()=>document.documentElement.dataset.theme") == "dark" and await p.get_attribute('[data-mptheme="dark"]', "aria-pressed") == "true")
    if dossier: await p.wait_for_timeout(500); await p.screenshot(path=f"{dossier}/{'telephone' if mobile else 'ordinateur'}-sombre.png", full_page=True)
    await p.locator(".mp-suivi a").first.click(); await p.wait_for_timeout(300)
    chk(f"{nom} : un dossier à suivre ouvre sa fiche", await p.evaluate("()=>!!route"))
    await p.go_back(); await p.wait_for_timeout(300); chk(f"{nom} : Retour revient à Mon profil", await p.locator(".mp").count() == 1)
    await b.close()

async def main():
    serve(); log = Log()
    async with async_playwright() as pw: await asyncio.gather(compte(pw, log), activite(pw, log, False), activite(pw, log, True))
    err = [x for x in log.items if x[1] == "pageerror"]; chk("Aucune erreur JavaScript", not err, str(err[:3]))
    ko = [n for n, ok in R if not ok]; print(f"\n{len(R)} vérifications, échecs: {len(ko)}"); sys.exit(1 if ko else 0)
asyncio.run(main())
