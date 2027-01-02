import asyncio, json, os, re, sys, threading, http.server, functools, pathlib
from playwright.async_api import async_playwright

import os, re as _re
ROOT = os.environ.get("DISTRIVIA_ROOT", os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))
AUD = pathlib.Path(os.path.dirname(os.path.abspath(__file__)))
PORT = int(os.environ.get("DISTRIVIA_TEST_PORT", "8800"))

def serve():
    h = functools.partial(http.server.SimpleHTTPRequestHandler, directory=ROOT)
    class Serveur(http.server.ThreadingHTTPServer):
        allow_reuse_address = True
        def handle_error(self, request, client_address):
            """Page fermée pendant un téléchargement : ce n'est pas une panne. Toute autre erreur reste affichée, et compte comme un échec."""
            if not isinstance(sys.exc_info()[1], ConnectionError): super().handle_error(request, client_address)
    s = Serveur(("127.0.0.1", PORT), h)
    h.log_message = lambda *a: None
    threading.Thread(target=s.serve_forever, daemon=True).start()

LIBS = {
    "jspdf.umd.min.js": "node_modules/jspdf/dist/jspdf.umd.min.js",
    "qrcode.min.js": "node_modules/qrcode-generator/qrcode.js",
    "xlsx.full.min.js": "node_modules/xlsx/dist/xlsx.full.min.js",
    "chart.umd.min.js": "node_modules/chart.js/dist/chart.umd.js",
}

# Base réelle : DISTRIVIA_REELLE=1 joue n'importe quelle campagne comme si elle était ouverte (projet simulé
# « distrivia-reel »), avant même que sa configuration soit écrite dans l'application.
REELLE = os.environ.get("DISTRIVIA_REELLE") == "1"
SIMULE = "distrivia-reel"
def avec_reelle(url):
    app = re.search(r"/distrivia-(gestion|portail|workspace)/", url).group(1)
    html = open(os.path.join(ROOT, "distrivia-" + app, "index.html"), encoding="utf-8").read()
    out, n = re.subn(r"reelle: (null|\{[^}]*\})", 'reelle: { apiKey: "simulee", projectId: "%s" }' % SIMULE, html, count=1)
    assert n == 1, "configuration des bases introuvable dans " + app
    return out

async def route(r):
    url = r.request.url
    if url.startswith(f"http://127.0.0.1:{PORT}/"):
        if url.endswith("sw.js"):
            return await r.fulfill(status=404, body="")
        if REELLE and re.search(r"/distrivia-(gestion|portail|workspace)/(index\.html)?(\?|#|$)", url):
            return await r.fulfill(body=avec_reelle(url), content_type="text/html; charset=utf-8")
        return await r.continue_()
    if "firebase-app-compat" in url:
        return await r.fulfill(path=str(AUD / "fakefb.js"), content_type="application/javascript")
    if "firebase-" in url and "gstatic" in url:
        return await r.fulfill(body="", content_type="application/javascript")
    for k, v in LIBS.items():
        if url.endswith(k):
            return await r.fulfill(path=str(AUD / v), content_type="application/javascript")
    return await r.abort()

def url(app):
    return f"http://127.0.0.1:{PORT}/distrivia-{app}/index.html"

class Log:
    def __init__(self): self.items = []
    def attach(self, page, tag):
        page.on("pageerror", lambda e: self.items.append((tag, "pageerror", (getattr(e,"stack",None) or str(e))[:600])))
        page.on("console", lambda m: m.type in ("error","warning") and self.items.append((tag, "console."+m.type, m.text[:400])))

# Garde-fou : aucun nom de domaine n'est résolu pendant les tests. Si une requête échappe à la simulation (service worker,
# nouvelle bibliothèque…), elle échoue au lieu d'atteindre le vrai Firebase.
SANS_INTERNET = "--host-resolver-rules=MAP * ~NOTFOUND , EXCLUDE 127.0.0.1"

async def new_ctx(pw, mobile=False, sw="block", un_processus=False):
    """sw : les service workers sont bloqués, sauf dans la campagne qui les teste (ils contourneraient la simulation).
    un_processus : toutes les pages dans le même processus. Sinon Chrome peut montrer à une page une version en retard du
    stockage commun : elle réécrit alors le faux serveur entier et efface un enregistrement déjà accepté (jamais Firestore)."""
    exe = os.environ.get("CHROME_PATH") or ("/usr/bin/google-chrome" if os.path.exists("/usr/bin/google-chrome") else None)
    b = await pw.chromium.launch(**({"executable_path": exe} if exe else {}), args=["--no-sandbox", SANS_INTERNET] + (["--process-per-site"] if un_processus else []))
    if mobile:
        ctx = await b.new_context(viewport={"width": 390, "height": 844}, service_workers=sw, is_mobile=True, has_touch=True,
                                  user_agent="Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 Mobile/15E148")
    else:
        ctx = await b.new_context(viewport={"width": 1440, "height": 900}, service_workers=sw)
    await ctx.route("**/*", route)
    # le point du jour de l'assistant s'ouvre seul à la première visite : coupé ici, vérifié dans t51
    # (les deux noms : un script de démarrage s'exécute avant le cloisonnement par base)
    await ctx.add_init_script("try{ ['','reelle:'].forEach(p=>{ if(!localStorage.getItem(p+'distrivia-assistant-auto')) localStorage.setItem(p+'distrivia-assistant-auto','non'); }); }catch(e){}")
    await ctx.add_init_script("window.__OWNER=" + json.dumps(OWNER) + ";")
    # Jeux de test : le stock initial d'un produit est posé par un mouvement de stock, comme dans l'application
    # (la fonction serveur refuse tout stock sans mouvement correspondant, même pour un administrateur).
    await ctx.add_init_script("""window.__seedStock=function(){ (S.products||[]).forEach(function(p){ var q=+p.__seed||0; if(!q) return; delete p.__seed; stockMove(p, q, 'réception', 'JEU-TEST', 'stock initial du jeu de test'); }); };""")
    return b, ctx

async def owner_login(page, email=None, pw="proprio123"):
    email = email or OWNER
    """Phase 1 : Gestion exige un compte Firebase. Crée (si besoin) le compte du propriétaire et se connecte."""
    if await page.locator("#sl-go").count() == 0:
        return
    await page.evaluate("""async([e,p])=>{ try{ await firebase.auth().createUserWithEmailAndPassword(e,p); }catch(x){} await firebase.auth().signOut(); }""", [email, pw])
    await page.fill("#sl-id", email); await page.fill("#sl-pass", pw); await page.click("#sl-go")
    await page.wait_for_timeout(1800)

async def deconnecter(page):
    """La déconnexion se fait dans l'espace « Mon profil »."""
    await page.evaluate("()=>openProfile()"); await page.click("#logout")

async def remettre(page):
    """« Remettre au client » sans signature ni photo : l'application demande alors un motif (chantier 10)."""
    await page.click("#dl-ok"); await page.wait_for_timeout(150)
    if await page.locator("#mt-motif").count():
        await page.fill("#mt-motif", "Jeu de test, sans preuve"); await page.click("#mt-ok")

# Adresse du propriétaire lue dans le code de Gestion (OWNER_EMAILS) : jamais écrite dans les tests.
def _owner():
    src = open(os.path.join(ROOT, "distrivia-gestion", "index.html"), encoding="utf-8").read()
    m = re.search(r'const OWNER_EMAILS = \[\s*"([^"]+)"', src)
    return m.group(1) if m else "proprietaire@exemple.sn"
OWNER = _owner()


async def until(fn, timeout=15000, step=250):
    """Attend qu'une condition soit vraie (au plus `timeout` ms) au lieu d'un délai fixe.
    Renvoie la dernière valeur obtenue : le test vérifie ensuite cette valeur, il n'est jamais assoupli."""
    import time as _t
    t0 = _t.time(); v = await fn()
    while not v and (_t.time() - t0) * 1000 < timeout:
        await asyncio.sleep(step / 1000); v = await fn()
    return v
