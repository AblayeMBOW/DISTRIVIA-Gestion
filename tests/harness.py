import asyncio, json, os, re, sys, threading, http.server, functools, pathlib
from playwright.async_api import async_playwright

import os, re as _re
ROOT = os.environ.get("DISTRIVIA_ROOT", os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))
AUD = pathlib.Path(os.path.dirname(os.path.abspath(__file__)))
PORT = int(os.environ.get("DISTRIVIA_TEST_PORT", "8800"))

def serve():
    h = functools.partial(http.server.SimpleHTTPRequestHandler, directory=ROOT)
    http.server.ThreadingHTTPServer.allow_reuse_address = True
    s = http.server.ThreadingHTTPServer(("127.0.0.1", PORT), h)
    h.log_message = lambda *a: None
    threading.Thread(target=s.serve_forever, daemon=True).start()

LIBS = {
    "jspdf.umd.min.js": "node_modules/jspdf/dist/jspdf.umd.min.js",
    "qrcode.min.js": "node_modules/qrcode-generator/qrcode.js",
    "xlsx.full.min.js": "node_modules/xlsx/dist/xlsx.full.min.js",
    "chart.umd.min.js": "node_modules/chart.js/dist/chart.umd.js",
}

async def route(r):
    url = r.request.url
    if url.startswith(f"http://127.0.0.1:{PORT}/"):
        if url.endswith("sw.js"):
            return await r.fulfill(status=404, body="")
        return await r.continue_()
    if "fonts.googleapis.com/css" in url:   # polices réelles (Inter variable + Montserrat) servies en local
        fc = "".join(f"@font-face{{font-family:'{f}';font-style:normal;font-weight:{w};font-display:swap;src:url(https://fonts.gstatic.com/local/{n}) format('woff2');}}"
                     for f, w, n in (("Inter","100 900","inter-latin-wght-normal.woff2"),("Montserrat","600","montserrat-latin-600-normal.woff2"),("Montserrat","700","montserrat-latin-700-normal.woff2"),("Montserrat","800","montserrat-latin-800-normal.woff2")))
        return await r.fulfill(body=fc, content_type="text/css")
    if "fonts.gstatic.com/local/" in url:
        n = url.rsplit("/", 1)[1]; d = "node_modules/@fontsource-variable/inter/files" if n.startswith("inter") else "node_modules/@fontsource/montserrat/files"
        return await r.fulfill(path=str(AUD / d / n), content_type="font/woff2")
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

async def new_ctx(pw, mobile=False):
    exe = os.environ.get("CHROME_PATH") or ("/usr/bin/google-chrome" if os.path.exists("/usr/bin/google-chrome") else None)
    b = await pw.chromium.launch(**({"executable_path": exe} if exe else {}), args=["--no-sandbox"])
    if mobile:
        ctx = await b.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True,
                                  user_agent="Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 Mobile/15E148")
    else:
        ctx = await b.new_context(viewport={"width": 1440, "height": 900})
    await ctx.route("**/*", route)
    await ctx.add_init_script("window.__OWNER=" + json.dumps(OWNER) + ";")
    return b, ctx

async def owner_login(page, email=None, pw="proprio123"):
    email = email or OWNER
    """Phase 1 : Gestion exige un compte Firebase. Crée (si besoin) le compte du propriétaire et se connecte."""
    if await page.locator("#sl-go").count() == 0:
        return
    await page.evaluate("""async([e,p])=>{ try{ await firebase.auth().createUserWithEmailAndPassword(e,p); }catch(x){} await firebase.auth().signOut(); }""", [email, pw])
    await page.fill("#sl-id", email); await page.fill("#sl-pass", pw); await page.click("#sl-go")
    await page.wait_for_timeout(1800)

# Adresse du propriétaire lue dans le code de Gestion (OWNER_EMAILS) : jamais écrite dans les tests.
def _owner():
    src = open(os.path.join(ROOT, "distrivia-gestion", "index.html"), encoding="utf-8").read()
    m = re.search(r'const OWNER_EMAILS = \[\s*"([^"]+)"', src)
    return m.group(1) if m else "proprietaire@exemple.sn"
OWNER = _owner()
