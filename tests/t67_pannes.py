"""Alerte en cas de panne : de vraies erreurs provoquées dans les trois applications, le rapport envoyé, ce que voit la personne,
ce que voit la direction dans Gestion et le Workspace. Le serveur Firestore est simulé ; aucune donnée réelle."""
import asyncio, json, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from harness import *
R = []
def chk(n, ok, d=""): R.append((n, bool(ok))); print("OK  " if ok else "FAIL", n, ("" if ok else "— " + str(d)[:500]))
OUVERTE = "()=>!!document.querySelector('[data-tab=\"orders\"]')"
AVIS = "()=>{ const a=document.getElementById('panne-avis'); return a ? a.innerText : ''; }"
def lire(d):
    p = pathlib.Path(ROOT) / d; return p.read_text(encoding="utf-8")

class Serveur:
    """Reçoit les rapports comme Firestore (documents:commit) et les range dans la base simulée, vue en direct par la direction."""
    def __init__(self): self.recus, self.page, self.etat = [], None, 200
    async def route(self, r):
        if r.request.method == "OPTIONS" or self.etat == 0: return await r.abort()
        if self.etat != 200: return await r.fulfill(status=self.etat, body="{}")
        w = json.loads(r.request.post_data)["writes"][0]; ident = w["update"]["name"].split("/")[-1]
        d = {k: (int(v["integerValue"]) if "integerValue" in v else v.get("stringValue")) for k, v in w["update"]["fields"].items()}
        self.recus.append({**d, "id": ident, "jeton": r.request.headers.get("authorization"), "exclusif": w["currentDocument"] == {"exists": False}, "brut": r.request.post_data})
        if self.page: await self.page.evaluate("([i,d])=>firebase.firestore().collection('pannes').doc(i).set({...d, at:firebase.firestore.FieldValue.serverTimestamp()})", [ident, d])
        await r.fulfill(status=200, body="{}", headers={"access-control-allow-origin": "*"})
    async def attendre(self, n, ms=6000):
        await until(self._assez(n), ms); return len(self.recus) >= n
    def _assez(self, n):
        async def f(): return len(self.recus) >= n
        return f

def copies():
    a = [lire(f"distrivia-{x}/partage/distrivia-pannes.js") for x in ("gestion", "portail", "workspace")]
    chk("distrivia-pannes.js identique dans les trois applications", a[0] == a[1] == a[2])
    chk("distrivia-pannes-suivi.js identique dans Gestion et le Workspace", lire("distrivia-gestion/partage/distrivia-pannes-suivi.js") == lire("distrivia-workspace/partage/distrivia-pannes-suivi.js"))
    b = [re.sub(r'app:"\w+", racine:"\w+"', "", re.search(r"<script>/\* Alerte en cas de panne.*?</script>\n<script async[^\n]+", lire(f"distrivia-{x}/index.html"), re.S).group(0)) for x in ("gestion", "portail", "workspace")]
    chk("Bloc d'ouverture identique dans les trois pages", b[0] == b[1] == b[2])
    chk("Fichiers gardés par les trois service workers", all('"partage/distrivia-pannes.js"' in lire(f"distrivia-{x}/sw.js") for x in ("gestion", "portail", "workspace")))
    for x in ("firestore.rules", "regles/firestore-v2.5.rules", "regles/firestore-v2.6.rules", "regles/firestore-v2.7.rules"):
        chk("Règles présentes : " + x, "match /pannes/{id}" in lire("distrivia-gestion/" + x))

async def direction(ctx, srv):
    p = await ctx.new_page(); await p.goto(url("gestion")); await owner_login(p)
    if await p.locator("#su-name").count():
        await p.fill("#su-name", "Ablaye"); await p.fill("#su-login", "ablaye"); await p.fill("#su-pass", "test1234"); await p.fill("#su-pass2", "test1234"); await p.click("#su-go")
    await until(lambda: p.evaluate(OUVERTE)); srv.page = p
    return p

async def parcours(pw):
    srv = Serveur(); b, ctx = await new_ctx(pw); await ctx.route("**/documents:commit*", srv.route)
    g = await direction(ctx, srv)
    chk("Aucun rapport pendant une ouverture normale", not srv.recus, srv.recus)
    await g.evaluate("()=>{ tab='pannes'; render(); }")
    chk("Écran Pannes : rien à traiter", "Aucune panne à traiter" in await g.inner_text("#pn-zone"))

    # --- un visiteur du Portail ouvre un écran qui plante ; le message d'erreur contient des données personnelles
    p = await ctx.new_page(); await p.goto(url("portail")); await p.wait_for_timeout(1500)
    n0 = len(srv.recus)
    await p.evaluate("()=>{ vCatalog=()=>{ throw new Error('Client awa.diop@gmail.com 77 123 45 67 introuvable https://x.sn/a?tel=771234567'); }; setTimeout(()=>go('catalog'),0); }")
    chk("Portail : rapport reçu", await srv.attendre(n0 + 1)); r = srv.recus[-1]
    chk("Portail : écran, genre et profil justes", (r["app"], r["genre"], r["lieu"], r["profil"], r["uid"]) == ("portail", "ecran", "Catalogue", "visiteur", None), r)
    chk("Aucune donnée personnelle dans le rapport", not re.search(r"awa|diop|gmail|77.?123|771234567", r["brut"], re.I), r["msg"])
    chk("Endroit du code transmis", "vCatalog" in r["pile"] or "go" in r["pile"], r["pile"])
    chk("Rapport anonyme : case publique, création seule, sans jeton", re.match(r"^p\d{5}-\d{1,3}$", r["id"]) and r["exclusif"] and not r["jeton"], r)
    chk("Portail : la personne est prévenue, avec un bouton", "Recharger" in await p.evaluate(AVIS) and "DISTRIVIA est prévenu" in await p.evaluate(AVIS), await p.evaluate(AVIS))
    await p.evaluate("()=>{ for(let i=0;i<5;i++) setTimeout(()=>go('catalog'),0); }"); await p.wait_for_timeout(1500)
    chk("Même panne répétée : un seul rapport par jour", len(srv.recus) == n0 + 1, len(srv.recus))

    # --- la direction, Gestion ouverte
    chk("Gestion : prévenue en direct", await until(lambda: g.evaluate("()=>document.getElementById('toast').textContent.includes('Panne signalée : Portail')"), 4000), await g.inner_text("#toast"))
    t = await g.inner_text("#pn-zone")
    chk("Gestion : panne décrite en mots simples", "1 panne à traiter" in t and "Portail : L'écran « Catalogue » ne s'est pas affiché" in t and "un visiteur" in t, t)
    chk("Gestion : cloche et menu comptent la panne", await g.evaluate("()=>currentAlerts()[0].cat==='Panne' && currentAlerts()[0].lvl==='crit' && !!document.querySelector('[data-tab=\"pannes\"] .navbadge')"))

    # --- un client connecté : son nom n'est pas envoyé, Gestion le retrouve
    await p.evaluate("""async()=>{ const a=firebase.app().auth ? null : null; const c=await fbApp.auth().createUserWithEmailAndPassword('resto@exemple.sn','secret12'); session={kind:'client',id:c.user.uid,name:'Resto Teranga',email:'resto@exemple.sn'};
      await fdb.collection('portal_clients').doc(c.user.uid).set({id:c.user.uid,name:'Resto Teranga',email:'resto@exemple.sn'}); view='client'; acctTab='orders'; }""")
    n = len(srv.recus)
    await p.evaluate("()=>{ PANNES.noter(Object.assign(new Error('Missing or insufficient permissions.'),{code:'permission-denied'}),'envoi',\"Envoi d'une commande\"); }")
    await srv.attendre(n + 1); r = srv.recus[-1]
    chk("Client connecté : compte transmis, jamais le nom", r["profil"] == "client" and r["uid"] and r["jeton"] and "Teranga" not in r["brut"], r)
    chk("Gestion retrouve le nom du client", await until(lambda: g.evaluate("()=>document.getElementById('pn-zone').innerText.includes('Resto Teranga (client)')"), 4000), await g.inner_text("#pn-zone"))
    chk("Envoi refusé nommé clairement", "Envoi d'une commande : refusé par le serveur" in await g.inner_text("#pn-zone"))

    # --- bruit : rien ne doit partir
    n = len(srv.recus)
    await p.evaluate("""()=>{ const rej=x=>{ Promise.reject(x); };
      rej({code:'unavailable',message:'offline'}); rej({code:'timeout'}); rej(new TypeError('Failed to fetch')); rej(new DOMException('x','AbortError'));
      window.dispatchEvent(new ErrorEvent('error',{message:'ResizeObserver loop limit exceeded'})); window.dispatchEvent(new ErrorEvent('error',{message:'Script error.'}));
      const e=new Error('boum'); e.stack='Error: boum\\n at f (chrome-extension://abc/x.js:1:2)'; rej(e); const i=new Image(); i.src='absente.png'; document.body.appendChild(i); }""")
    await p.wait_for_timeout(1800)
    chk("Coupures de réseau, extensions et bruit du navigateur ignorés", len(srv.recus) == n, srv.recus[n:])

    # --- le Workspace d'un administrateur
    w = await ctx.new_page(); await w.goto(url("workspace")); await w.wait_for_timeout(1200)
    if await w.locator("#lg-go, #wl-go").count():
        await w.evaluate("async e=>{ const c=await firebase.auth().signInWithEmailAndPassword(e,'proprio123'); await wsEnter(c.user); afterLogin(); }", OWNER)
    await until(lambda: w.evaluate("()=>!!session"), 6000)
    chk("Workspace : les mêmes pannes", await until(lambda: w.evaluate("()=>computeNotifications().filter(x=>x.go==='pannes').length===2"), 6000), await w.evaluate("()=>JSON.stringify([session, computeNotifications().map(x=>x.txt)])"))
    await w.evaluate("()=>goView('pannes')"); chk("Workspace : écran Pannes", "2 pannes à traiter" in await w.inner_text("#pn-zone"), await w.inner_text("#root"))
    n = len(srv.recus)
    await w.evaluate("()=>{ vTeam=()=>{ null.x; }; const x=document.createElement('button'); x.id='tst'; x.onclick=()=>goView('team'); document.body.appendChild(x); }"); await w.evaluate("()=>document.getElementById('tst').click()")
    await srv.attendre(n + 1); r = srv.recus[-1]
    chk("Workspace : employé, écran nommé, case du personnel", (r["app"], r["genre"], r["lieu"], r["profil"]) == ("workspace", "ecran", "Annuaire", "employe") and re.match(r"^e\d{5}-[a-z0-9]{8,16}$", r["id"]) and len(srv.recus) == n + 1, srv.recus[n:])

    # --- Gestion : un bouton qui plante, puis traitement
    n = len(srv.recus)
    await g.evaluate("()=>{ const x=document.createElement('button'); x.id='tst'; x.onclick=()=>{ undefined_fonction(); }; document.body.appendChild(x); }"); await g.evaluate("()=>document.getElementById('tst').click()")
    await srv.attendre(n + 1); r = srv.recus[-1]
    chk("Bouton sans effet : signalé comme action", r["genre"] == "action" and r["lieu"] == "Pannes" and "n'a peut-être pas abouti" in await g.evaluate(AVIS), r)
    await g.evaluate("()=>document.querySelectorAll('#panne-avis button')[0].click()"); chk("Avis refermable", await g.evaluate(AVIS) == "")
    L = g.locator(".pn-t", has_text="Catalogue"); await L.click()
    await ctx.grant_permissions(["clipboard-read", "clipboard-write"]); await g.click("[data-pn-copie]"); await g.wait_for_timeout(200)
    c = await g.evaluate("()=>navigator.clipboard.readText()"); chk("Texte de réparation copié", "Portail" in c and "Endroit dans le code" in c and "introuvable" in c, c)
    await g.click("[data-pn-corrige]"); chk("Corrigée : sortie de la liste et des alertes", await until(lambda: g.evaluate("()=>!document.getElementById('pn-zone').innerText.includes('Catalogue') && !currentAlerts().some(a=>a.title.includes('Catalogue'))"), 3000))
    await w.evaluate("()=>goView('pannes')"); chk("Corrigée aussi dans le Workspace", await until(lambda: w.evaluate("()=>!document.getElementById('pn-zone').innerText.includes('Catalogue')"), 3000))
    old = next(x for x in srv.recus if x["lieu"] == "Catalogue"); d = {k: v for k, v in old.items() if k not in ("id", "jeton", "exclusif", "brut")}
    await g.wait_for_timeout(30); await g.evaluate("d=>firebase.firestore().collection('pannes').doc('p99999-1').set({...d, poste:'autre', at:firebase.firestore.FieldValue.serverTimestamp()})", d)
    chk("Même panne après correction : elle revient", await until(lambda: g.evaluate("()=>document.getElementById('pn-zone').innerText.includes('Revenue après correction')"), 3000), await g.inner_text("#pn-zone"))

    # --- une fiche ouverte : l'écran est nommé par son type, jamais par le nom du client
    n = len(srv.recus); await g.evaluate("()=>{ const c={id:nid(),matricule:nextMatricule(),name:'Boutique Sokhna',customPrices:{},created:today()}; S.clients.push(c); renderRecordPage=()=>{ throw new Error('fiche en panne'); }; setTimeout(()=>goRecord('client',c.id),0); }")
    await srv.attendre(n + 1); r = srv.recus[-1]
    chk("Fiche en panne : « Fiche client », sans le nom du client", r["lieu"] == "Fiche client" and "Sokhna" not in r["brut"], r)
    await g.evaluate("()=>{ exitRecord(); tab='pannes'; render(); }"); await g.wait_for_timeout(300)

    # --- réseau de la personne : alerte seulement à partir de 3 appareils ; contenu hostile échappé
    base = {**d, "genre": "lenteur", "sig": "a" * 16, "msg": "Le serveur n'a pas répondu en 20 secondes", "lieu": ""}
    pose = "async L=>{ for(const [i,d] of L) await firebase.firestore().collection('pannes').doc(i).set({...d, at:firebase.firestore.FieldValue.serverTimestamp()}); }"
    await g.evaluate(pose, [["p1-1", {**base, "poste": "a"}], ["p1-2", {**base, "poste": "b"}]]); await g.wait_for_timeout(400)
    deux = await g.evaluate("()=>currentAlerts.call(null, _alertsCache.at=0).some(a=>a.title.includes('trop longue'))")
    await g.evaluate(pose, [["p1-3", {**base, "poste": "c"}]]); await g.wait_for_timeout(400)
    trois = await g.evaluate("()=>{ _alertsCache.at=0; return currentAlerts().some(a=>a.title.includes('trop longue')); }")
    chk("Ouverture lente : pas d'alerte à 2 appareils, alerte à 3", not deux and trois, (deux, trois))
    x = "<img src=x onerror=window.__xss=1>"; await g.evaluate(pose, [["p1-4", {**d, "genre": "ecran", "sig": "b" * 16, "msg": x, "lieu": x, "pile": x, "appareil": x, "poste": x, "version": x}]]); await g.wait_for_timeout(300)
    await g.locator(".pn-t", has_text="onerror").click(); await g.evaluate("()=>openAlerts()"); await w.evaluate("()=>goView('notifications')"); await g.wait_for_timeout(400)
    chk("Rapport hostile affiché comme du texte", not await g.evaluate("()=>window.__xss") and not await w.evaluate("()=>window.__xss"))
    await g.evaluate("()=>closeModal()")
    n = len(srv.recus); await g.click("#pn-essai"); chk("Bouton « Tester l'alerte »", await srv.attendre(n + 1) and srv.recus[-1]["genre"] == "essai" and await until(lambda: g.evaluate("()=>document.getElementById('pn-zone').innerText.includes(\"Essai de l'alerte\")"), 3000))
    await b.close()

async def employe(pw):
    """Un employé n'a ni l'écran, ni les alertes, ni la lecture des rapports."""
    srv = Serveur(); b, ctx = await new_ctx(pw, mobile=True); await ctx.route("**/documents:commit*", srv.route)
    g = await direction_mobile(ctx, srv)
    await g.evaluate("()=>{ tab='pannes'; render(); }"); await g.wait_for_timeout(300)
    chk("Téléphone : écran Pannes, sans débordement", await g.locator("#pn-zone").count() == 1 and await g.evaluate("()=>document.documentElement.scrollWidth<=innerWidth"))
    n = len(srv.recus); await g.evaluate("()=>{ vClients=()=>{ throw new Error('essai mobile'); }; }"); await g.locator('[data-mgtab="clients"]').click(); await srv.attendre(n + 1)
    a = await g.evaluate("()=>{ const a=document.getElementById('panne-avis').getBoundingClientRect(), b=document.querySelector('.mg-tabs').getBoundingClientRect(); return [a.left>=0, a.right<=innerWidth, a.bottom<=b.top]; }")
    chk("Téléphone : l'avis ne cache pas la barre du bas", all(a), a)
    await g.evaluate("()=>{ window.__lus=[]; window.__fsLecture=c=>__lus.push(c); const u=me(); u.role='employee'; u.perms={}; tab='pannes'; render(); }"); await g.wait_for_timeout(300)
    chk("Employé : écran refusé, aucune alerte de panne, écoute coupée", await g.evaluate("()=>tab==='dash' && !currentAlerts().some(a=>a.cat==='Panne') && !mgAllowed().includes('pannes') && DistriviaPannesSuivi.nombre()===0"))
    await b.close()

async def direction_mobile(ctx, srv):
    p = await ctx.new_page(); await p.goto(url("gestion")); await owner_login(p)
    if await p.locator("#su-name").count():
        await p.fill("#su-name", "Ablaye"); await p.fill("#su-login", "ablaye"); await p.fill("#su-pass", "test1234"); await p.fill("#su-pass2", "test1234"); await p.click("#su-go")
    await until(lambda: p.evaluate("()=>!!document.querySelector('[data-mgtab]')")); srv.page = p
    return p

async def attente(pw):
    """Sans réseau ou règles pas encore publiées : le rapport attend sur l'appareil, puis part."""
    srv = Serveur(); srv.etat = 0; b, ctx = await new_ctx(pw); await ctx.route("**/documents:commit*", srv.route)
    p = await ctx.new_page(); await p.goto(url("portail")); await p.wait_for_timeout(1200)
    await p.evaluate("()=>{ vContact=()=>{ throw new Error('sans réseau'); }; setTimeout(()=>go('contact'),0); }"); await p.wait_for_timeout(1500)
    file = "()=>JSON.parse(localStorage.getItem('distrivia-pannes-file-portail')||'[]').length"
    a = await p.evaluate(AVIS); chk("Sans réseau : avis affiché, sans prétendre que DISTRIVIA est prévenu", "problème" in a and "prévenu" not in a, a)
    chk("Sans réseau : rapport gardé", await p.evaluate(file) == 1)
    srv.etat = 403; await p.evaluate("()=>window.dispatchEvent(new Event('online'))"); await p.wait_for_timeout(600)
    chk("Règles pas encore publiées : rapport toujours gardé", await p.evaluate(file) == 1 and not srv.recus)
    srv.etat = 200; await p.reload(); chk("Au retour : envoyé à l'ouverture suivante, file vidée", await srv.attendre(1, 9000) and await until(lambda: p.evaluate(file + "===0" if False else "()=>JSON.parse(localStorage.getItem('distrivia-pannes-file-portail')||'[]').length===0"), 2000) and srv.recus[0]["lieu"] == "Contact", srv.recus)
    await p.evaluate("()=>{ localStorage.setItem('distrivia-lang','en'); vTrack=()=>{ throw new Error('langue'); }; setTimeout(()=>go('track'),0); }"); await p.wait_for_timeout(1500)
    chk("Avis dans la langue du client", "Reload" in await p.evaluate(AVIS), await p.evaluate(AVIS))
    await b.close()

async def tot(pw):
    """L'application elle-même ne se lit pas (fichier abîmé, navigateur trop ancien) ou un de ses fichiers manque."""
    srv = Serveur(); b, ctx = await new_ctx(pw); await ctx.route("**/documents:commit*", srv.route)
    async def abime(r):
        s = lire("distrivia-portail/index.html"); await r.fulfill(body=s.replace("const CONFIGURED =", "const const CONFIGURED ="), content_type="text/html")
    await ctx.route("**/distrivia-portail/index.html", abime)
    p = await ctx.new_page(); await p.goto(url("portail"))
    chk("Application illisible : signalée comme ouverture ratée", await srv.attendre(1) and srv.recus[0]["genre"] == "ouverture" and "SyntaxError" in srv.recus[0]["msg"], srv.recus)
    chk("La personne n'attend pas devant « Chargement »", "n'a pas pu s'ouvrir" in await p.evaluate(AVIS), await p.evaluate(AVIS))
    async def manque(r): await r.fulfill(status=404, body="")
    await ctx.route("**/recherche/recherche.js", manque); n = len(srv.recus)
    w = await ctx.new_page(); await w.goto(url("workspace")); await srv.attendre(n + 1)
    chk("Fichier manquant du Workspace signalé", any(r["genre"] == "fichier" and "recherche/recherche.js" in r["msg"] for r in srv.recus[n:]), srv.recus[n:])
    async def muet(r): await asyncio.sleep(60)
    await ctx.route("**/partage/distrivia-pannes.js", muet); g = await ctx.new_page(); await g.goto(url("gestion"), wait_until="commit")
    chk("Fichier d'alerte qui n'arrive pas : Gestion s'ouvre quand même", await until(lambda: g.evaluate("()=>!!document.getElementById('sl-go')"), 8000))
    n = len(srv.recus); q = await ctx.new_page(); await ctx.unroute("**/partage/distrivia-pannes.js"); await q.goto(url("gestion") + "?env=preprod"); await q.wait_for_timeout(800)
    await q.evaluate("()=>{ setTimeout(()=>{ throw new Error('préprod'); },0); }"); await q.wait_for_timeout(1500)
    chk("Pré-production : rien n'est envoyé", not any("prod" in r["msg"] for r in srv.recus[n:]))
    await b.close()

async def main():
    serve(); copies()
    async with async_playwright() as pw:
        res = await asyncio.gather(parcours(pw), employe(pw), attente(pw), tot(pw), return_exceptions=True)
        for n, x in zip(("parcours", "employé", "attente", "ouverture"), res):
            if isinstance(x, BaseException): chk("Campagne menée à son terme : " + n, False, repr(x))
    print("\nTOTAL", len(R), "échecs:", len([1 for _, o in R if not o])); sys.exit(any(not o for _, o in R))
asyncio.run(main())
