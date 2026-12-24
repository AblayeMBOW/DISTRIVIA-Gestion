"""Assistant Claude : administrateur seulement (Gestion et Workspace, ordinateur et mobile), lecture seule, chiffres
identiques à l'application, aucune coordonnée transmise, réponse affichée sans risque, erreurs, déconnexion.
Le relais est simulé ici (aucun appel réel à Claude) ; ses propres contrôles sont testés dans assistant/test/."""
import asyncio, sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from harness import *
# même jeu de données que t45 (lu sans lancer sa campagne)
SEED = re.search(r'SEED = r"""(.*?)"""', open(os.path.join(AUD, 't45_droits_workspace.py'), encoding='utf-8').read(), re.S).group(1)
R = []
def chk(n, ok, d=""): R.append((n, bool(ok))); print("OK  " if ok else "FAIL", n, ("" if ok else d))
RELAIS = "https://relais.test/"
RECUS, FILE = [], []      # demandes reçues par le relais ; réponses à servir

def sse(blocs, stop="end_turn", fin=True):
    ev = [{"type": "message_start", "message": {"id": "m", "content": []}}]
    for i, b in enumerate(blocs):
        if b["type"] == "text": ev += [{"type": "content_block_start", "index": i, "content_block": {"type": "text", "text": ""}}] + [{"type": "content_block_delta", "index": i, "delta": {"type": "text_delta", "text": b["text"][k:k+7]}} for k in range(0, len(b["text"]), 7)]
        elif b["type"] == "thinking": ev += [{"type": "content_block_start", "index": i, "content_block": {"type": "thinking", "thinking": "", "signature": ""}}, {"type": "content_block_delta", "index": i, "delta": {"type": "signature_delta", "signature": b["signature"]}}]
        elif b["type"] == "tool_use":
            j = json.dumps(b["input"]); ev += [{"type": "content_block_start", "index": i, "content_block": {"type": "tool_use", "id": b["id"], "name": b["name"], "input": {}}}] + [{"type": "content_block_delta", "index": i, "delta": {"type": "input_json_delta", "partial_json": j[k:k+5]}} for k in range(0, len(j), 5)]
        else: ev.append({"type": "content_block_start", "index": i, "content_block": b})
        ev.append({"type": "content_block_stop", "index": i})
    if fin: ev += [{"type": "message_delta", "delta": {"stop_reason": stop}}, {"type": "message_stop"}]
    return "".join(f"event: {e['type']}\ndata: {json.dumps(e, ensure_ascii=False)}\n\n" for e in ev)
T = lambda t: {"type": "text", "text": t}
U = lambda n, i, k="t1": {"type": "tool_use", "id": k, "name": n, "input": i}

async def relais(r):
    cors = {"Access-Control-Allow-Origin": "*", "Access-Control-Allow-Headers": "authorization,content-type"}
    if r.request.method == "OPTIONS": return await r.fulfill(status=204, headers=cors)
    RECUS.append((r.request.headers.get("authorization"), json.loads(r.request.post_data)))
    x = FILE.pop(0)
    if x == "coupure": return await r.abort()
    if x == "lent": await asyncio.sleep(3); x = (200, sse([T("trop tard")]))
    st, corps = x if isinstance(x, tuple) else (200, x)
    try: await r.fulfill(status=st, body=corps, headers={**cors, "content-type": "text/event-stream" if st == 200 else "application/json"})
    except Exception: pass
async def page_active(r):      # même page, avec l'adresse du relais renseignée
    app = "gestion" if "gestion" in r.request.url else "workspace"
    src = open(os.path.join(ROOT, f"distrivia-{app}", "index.html"), encoding="utf-8").read()
    assert src.count('const CLAUDE_RELAIS = "') == 1
    await r.fulfill(body=re.sub(r'const CLAUDE_RELAIS = "[^"]*"', f'const CLAUDE_RELAIS = "{RELAIS}"', src), content_type="text/html; charset=utf-8")
async def preparer(ctx):
    # sans service worker : au deuxième chargement il servirait la vraie page (relais vide) au lieu de page_active
    await ctx.add_init_script("if(navigator.serviceWorker) navigator.serviceWorker.register = () => new Promise(()=>{});")
    await ctx.route("**/distrivia-gestion/index.html*", page_active); await ctx.route("**/distrivia-workspace/index.html*", page_active); await ctx.route(RELAIS, relais)

async def question(p, q, *reponses):
    FILE[:] = list(reponses); n = len(RECUS)
    await p.fill("#dc-pan textarea", q); await p.click("#dc-pan .dc-go")
    await p.wait_for_function("()=>{ const g=document.querySelector('#dc-pan .dc-go'); return !g || g.textContent==='Envoyer'; }")
    return RECUS[n:]
def resultat(req): return json.loads(req[1]["messages"][-1]["content"][0]["content"])
async def ws_entrer(w, ident, mdp):
    await w.goto(url("workspace")); await w.wait_for_timeout(1000)
    await w.fill("#lg-login", ident); await w.fill("#lg-pass", mdp); await w.click("#lg-go"); await w.wait_for_timeout(1800)

async def main():
    a, c = [open(os.path.join(ROOT, d, "partage", "distrivia-claude.js"), encoding="utf-8").read() for d in ("distrivia-gestion", "distrivia-workspace")]
    chk("Copies identiques dans Gestion et Workspace", a == c)
    tout = "".join(open(os.path.join(ROOT, d, f), encoding="utf-8").read() for d in ("distrivia-gestion", "distrivia-workspace") for f in ("index.html", "partage/distrivia-claude.js"))
    chk("Aucune clé Claude dans les pages publiques", "sk-ant-" not in tout)
    serve(); log = Log()
    async with async_playwright() as pw:
        b, ctx = await new_ctx(pw); await preparer(ctx); g = await ctx.new_page(); log.attach(g, "gestion")
        await g.goto(url("gestion")); await owner_login(g)
        if await g.locator("#su-name").count():
            await g.fill("#su-name", "Ablaye"); await g.fill("#su-login", "ablaye"); await g.fill("#su-pass", "test1234"); await g.fill("#su-pass2", "test1234"); await g.click("#su-go"); await g.wait_for_timeout(1500)
        await g.evaluate("()=>{ tab='users'; render(); }"); await g.wait_for_timeout(300)
        await g.fill("#u-name", "Test comptable"); await g.fill("#u-login", "comptable"); await g.fill("#u-pass", "comptable2026x")
        for k in ["accounting", "control", "cash_view", "monitoring"]: await g.check("#perm-" + k)
        await g.click("#u-save"); await g.wait_for_timeout(1300)
        await g.evaluate(SEED); await g.evaluate("()=>{ S.clients[S.clients.length-1].email='secret@client.sn'; tab='dash'; render(); }")
        chk("Module non chargé avant le premier clic", await g.evaluate("()=>!window.DistriviaClaude"))
        avant = await g.evaluate("()=>JSON.stringify(S)")
        await g.click("[data-claude]"); await g.wait_for_selector("#dc-pan:not([hidden])")
        chk("Administrateur : panneau ouvert, saisie prête", await g.evaluate("()=>document.activeElement===document.querySelector('#dc-pan textarea') && document.querySelectorAll('.dc-idees button').length===4"))

        # question avec outils : les chiffres transmis sont ceux de l'application
        m = await g.evaluate("()=>{ const m=today().slice(0,7), y=joursPeriode(); return y; function joursPeriode(){ return {du:'2000-01-01', au:today(), ca:DistriviaCalcul.revenue(S.orders,'2000-01-01',today(),costOfProduct), k:kpis().credit}; } }")
        th = {"type": "thinking", "signature": "sig-abc"}
        q = await question(g, "Quel est le CA ?", sse([th, T("Je regarde."), U("resume_activite", {"du": m["du"], "au": m["au"]})], "tool_use"), sse([T("Le CA est de **36 000 F**.\n\n| Client | CA |\n|---|---|\n| Keur Massar | 36 000 |\n\n1. Relancer\n2. Livrer")]))
        res = resultat(q[1])
        chk("Jeton de la personne envoyé au relais, jamais de clé", q[0][0] == "Bearer tok")
        chk("CA, marge et créances identiques à l'application", res["chiffre_affaires_livre"] == m["ca"]["ca"] > 0 and res["marge_brute"] == m["ca"]["marge"] and res["creances_a_ce_jour"]["montant"] == m["k"], str(res))
        chk("Réflexion renvoyée telle quelle, historique seulement complété", q[1][1]["messages"][1]["content"][0] == {"type": "thinking", "thinking": "", "signature": "sig-abc"} and q[1][1]["messages"][:1] == q[0][1]["messages"], json.dumps(q[1][1]["messages"][1])[:300])
        h = await g.evaluate("()=>document.querySelector('#dc-pan .dc-r').innerHTML")
        chk("Réponse mise en forme (gras, tableau, liste)", "<b>36 000 F</b>" in h and "<table" in h and "<ol" in h and "Je regarde." in h, h)
        await g.screenshot(path=os.environ.get("CAPTURES", "/tmp") + "/assistant-gestion.png")

        # chaque outil, et rien de confidentiel
        env = ""
        for nom, e, ok in [("chercher_commandes", {"impayees": True, "client": "keur"}, lambda r: r["total"] == 2 and r["lignes"][1]["en_retard_de_paiement"]), ("chercher_clients", {"tri": "dette"}, lambda r: r["lignes"][0]["reste_du_sur_livre"] == m["k"]),
                           ("chercher_produits", {"texte": "barquette"}, lambda r: r["lignes"][0]["stock"] == 38 and r["lignes"][0]["reserve"] == 3), ("depenses_et_achats", {"du": m["du"], "au": m["au"]}, lambda r: "par_categorie" in r["depenses"]), ("alertes", {}, lambda r: any("Impayé" in x["titre"] for x in r["lignes"]))]:
            q = await question(g, nom, sse([U(nom, e)], "tool_use"), sse([T("ok")])); r = resultat(q[1]); env += json.dumps(q, ensure_ascii=False)
            chk(f"Outil {nom}", ok(r), json.dumps(r, ensure_ascii=False)[:500])
        chk("Ni téléphone, ni adresse, ni e-mail, ni compte transmis", not any(x in env for x in ["771234567", "Rue 11", "secret@client.sn", "authUid", "comptable2026x"]))
        q = await question(g, "x", sse([U("__proto__", {}, "a"), U("resume_activite", {"du": "hier"}, "b")], "tool_use"), sse([T("ok")]))
        rs = q[1][1]["messages"][-1]["content"]; chk("Outil inconnu ou dates fausses : erreur rendue à Claude, pas de plantage", len(rs) == 2 and all(x.get("is_error") for x in rs), str(rs))
        chk("Lecture seule : la base n'a pas changé", await g.evaluate("()=>JSON.stringify(S)") == avant)

        # contenu hostile
        await question(g, "x", sse([T("<img src=x onerror=\"window.__pirate=1\"> [clic](https://pirate.example) ![i](https://pirate.example/?d=1) `<script>window.__pirate=1</script>`")])); await g.wait_for_timeout(300)
        chk("Réponse hostile neutralisée (ni balise, ni lien, ni image)", await g.evaluate("()=>!window.__pirate && !document.querySelector('#dc-pan .dc-r img, #dc-pan .dc-r a, #dc-pan .dc-r script')"))

        # erreurs : message clair, question rendue, historique intact
        for nom, rep, attendu in [("refus du relais", (403, '{"erreur":"Réservé aux administrateurs."}'), "Réservé aux administrateurs."), ("réseau coupé", "coupure", "injoignable"), ("réponse interrompue", sse([T("Le chiff")], fin=False), "coupée"), ("refus de Claude", sse([T("")], "refusal"), "Reformulez"), ("panne sans détail", (500, "<html>"), "Réessayez")]:
            n = await g.evaluate("()=>DistriviaClaude._test.historique().length"); await question(g, "question " + nom, rep)
            e = await g.evaluate("()=>[[...document.querySelectorAll('.dc-err')].pop().textContent, document.querySelector('#dc-pan textarea').value, DistriviaClaude._test.historique().length]")
            chk(f"Erreur « {nom} »", attendu in e[0] and e[1] == "question " + nom and e[2] == n, str(e))
        n = await g.evaluate("()=>DistriviaClaude._test.historique().length"); FILE[:] = ["lent"]
        await g.fill("#dc-pan textarea", "longue"); await g.click(".dc-go"); await g.wait_for_timeout(400); await g.click(".dc-go"); await g.wait_for_timeout(400)
        chk("Bouton Arrêter", await g.evaluate("()=>document.querySelector('#dc-pan .dc-fil').textContent.includes('Réponse arrêtée') && document.querySelector('.dc-go').textContent==='Envoyer' && DistriviaClaude._test.historique().length") == n)
        q = await question(g, "suite", sse([{"type": "thinking", "signature": "s1"}, U("alertes", {}, "z"), {"type": "fallback", "from": {"model": "a"}, "to": {"model": "b"}}, T("Repris")])); q = await question(g, "encore", sse([T("ok")]))
        chk("Reprise par un autre modèle : blocs d'avant la reprise retirés", [x["type"] for x in q[0][1]["messages"][-2]["content"]] == ["fallback", "text"], str(q[0][1]["messages"][-2]))
        await g.evaluate("()=>{ tab='clients'; render(); }"); chk("Conversation gardée en changeant d'écran", await g.locator("#dc-pan .dc-q").count() > 5)
        await g.keyboard.press("Escape") if await g.evaluate("()=>{ document.querySelector('#dc-pan textarea').focus(); return true; }") else None
        chk("Échap ferme le panneau", await g.evaluate("()=>document.getElementById('dc-pan').hidden"))
        await g.click("[data-claude]"); await g.click("text=Nouvelle conversation"); chk("Nouvelle conversation", await g.evaluate("()=>DistriviaClaude._test.historique().length===0 && !!document.querySelector('.dc-idees')"))
        await question(g, "secret de direction", sse([T("ok")]))

        # déconnexion puis employé (même avec tous les droits financiers)
        await g.evaluate("()=>{ openProfile(); document.getElementById('logout').click(); }"); await g.wait_for_timeout(900)
        chk("Déconnexion : panneau et conversation effacés", await g.evaluate("()=>!document.getElementById('dc-pan') && DistriviaClaude._test.historique().length===0"))
        await g.fill("#sl-id", "comptable"); await g.fill("#sl-pass", "comptable2026x"); await g.click("#sl-go"); await g.wait_for_timeout(1800); k = len(RECUS)
        chk("Employé : pas de bouton, ouverture forcée sans effet", await g.evaluate("async()=>{ const c=me()&&me().login; await openClaude(); DistriviaClaude.ouvrir(); return c==='comptable' && !document.querySelector('[data-claude]') && !document.getElementById('dc-pan'); }") and len(RECUS) == k)
        await g.evaluate("()=>{ openProfile(); document.getElementById('logout').click(); }"); await g.wait_for_timeout(700)

        # Workspace
        w = await ctx.new_page(); log.attach(w, "workspace"); await ws_entrer(w, "comptable", "comptable2026x")
        chk("Workspace, employé : pas de bouton", await w.evaluate("()=>session.login==='comptable' && !document.querySelector('[data-claude]')"))
        await w.evaluate("()=>logout()"); await w.wait_for_timeout(500); await ws_entrer(w, OWNER, "proprio123")
        await w.evaluate("""async()=>{ await wsAdd('ws_tasks',{id:'t1',title:'Préparer CMD-0002',assignee:session.userId,status:'todo',priority:'high',due:'2020-01-01',created:nowISO()});
          await wsAdd('ws_leave',{id:'l1',user:session.userId,from:'2026-12-24',to:'2026-12-26',type:'Maladie',reason:'motif médical',status:'pending',created:nowISO()});
          await wsAdd('ws_messages',{id:'m1',type:'dm',from:session.userId,to:session.userId,text:'message privé',at:nowISO()}); }"""); await w.wait_for_timeout(400)
        await w.click("[data-claude]")
        q = await question(w, "Tâches ?", sse([U("equipe", {"sujet": "taches", "en_cours": True}, "a"), U("equipe", {"sujet": "conges"}, "b"), U("resume_activite", {"du": m["du"], "au": m["au"]}, "c")], "tool_use"), sse([T("Une tâche en retard.")]))
        rr = [json.loads(x["content"]) for x in q[1][1]["messages"][-1]["content"]]
        tk = [x for x in rr[0]["lignes"] if x["titre"] == "Préparer CMD-0002"]      # les tâches automatiques peuvent s'y ajouter
        chk("Workspace : tâche en retard et urgente, congé sans motif ni type", len(tk) == 1 and tk[0]["en_retard"] and tk[0]["priorite"] == "urgente" and rr[1]["total"] == 1 and not any(x in json.dumps(q, ensure_ascii=False) for x in ["Maladie", "médical", "message privé"]), str(rr[:2]))
        chk("Workspace : même CA que Gestion", rr[2]["chiffre_affaires_livre"] == m["ca"]["ca"], str(rr[2]))
        await w.screenshot(path=os.environ.get("CAPTURES", "/tmp") + "/assistant-workspace.png")
        # droits retirés pendant une conversation
        await w.evaluate("()=>{ session.role='staff'; render(); }"); chk("Workspace : rôle retiré, panneau effacé", await w.evaluate("()=>!document.getElementById('dc-pan') && !document.querySelector('[data-claude]')"))
        await b.close()

        # mobile, clair et sombre ; et relais non renseigné
        b, ctx = await new_ctx(pw, mobile=True); await preparer(ctx); g = await ctx.new_page(); log.attach(g, "mobile")
        await g.goto(url("gestion")); await owner_login(g)
        if await g.locator("#su-name").count():
            await g.fill("#su-name", "Ablaye"); await g.fill("#su-login", "ablaye"); await g.fill("#su-pass", "test1234"); await g.fill("#su-pass2", "test1234"); await g.click("#su-go"); await g.wait_for_timeout(1500)
        await g.click("[data-claude]"); await question(g, "Bonjour", sse([T("**3 priorités**\n- Relancer Keur Massar : 36 000 F échus\n- Livrer CMD-0002\n- Commander des barquettes")]))
        geo = await g.evaluate("()=>{ const r=document.getElementById('dc-pan').getBoundingClientRect(); return [r.width, innerWidth, document.documentElement.scrollWidth, Math.min(...[...document.querySelectorAll('#dc-pan .dc-head button, .dc-go')].map(b=>b.getBoundingClientRect().height))]; }")
        chk("Mobile : plein écran, sans débordement", geo[0] == geo[1] and geo[2] <= geo[1] and geo[3] >= 38, str(geo))
        await g.screenshot(path=os.environ.get("CAPTURES", "/tmp") + "/assistant-mobile.png")
        await g.evaluate("()=>{ localStorage.setItem('distrivia-theme','dark'); applyTheme(); }"); await g.wait_for_timeout(500)
        clair = await g.evaluate("()=>['.dc-head button','.dc-copie','.dc-go','.dc-pan textarea'].map(q=>{ const s=getComputedStyle(document.querySelector(q)), l=c=>{ const v=c.match(/[\\d.]+/g).slice(0,3).map(x=>{ x/=255; return x<=.03928?x/12.92:((x+.055)/1.055)**2.4; }); return .2126*v[0]+.7152*v[1]+.0722*v[2]; }, a=l(s.color), b=l(s.backgroundColor); return [q, Math.round((Math.max(a,b)+.05)/(Math.min(a,b)+.05)*10)/10, b<.2]; })")
        chk("Thème sombre : boutons et saisie sombres, contraste AA", all(x[1] >= 4.5 and x[2] for x in clair), str(clair))
        await g.screenshot(path=os.environ.get("CAPTURES", "/tmp") + "/assistant-mobile-sombre.png")
        await ctx.unroute("**/distrivia-gestion/index.html*"); src = open(os.path.join(ROOT, "distrivia-gestion", "index.html"), encoding="utf-8").read()
        async def vide(r): await r.fulfill(body=re.sub(r'const CLAUDE_RELAIS = "[^"]*"', 'const CLAUDE_RELAIS = ""', src), content_type="text/html; charset=utf-8")
        await ctx.route("**/distrivia-gestion/index.html*", vide); await g.reload(); await g.wait_for_timeout(1500)
        chk("Relais non renseigné : aucun bouton", await g.evaluate("()=>!!me() && isAdmin() && !document.querySelector('[data-claude]')"))
        await b.close()
    bad = [x for x in log.items if x[1] == "pageerror"]
    chk("Aucune erreur JavaScript", not bad, str(bad[:3]))
    print(f"\n{sum(1 for _,o in R if o)}/{len(R)} réussis")
if __name__ == "__main__": asyncio.run(main())
