"""Base DISTRIVIA historique, serveur des habilitations NON déployé (situation de la production au 20/12/2026).
L'écran Employés ne propose aucune action qui échouerait : depuis la fiche, « Modifier dans l'accès historique »
ouvre le formulaire de l'employé ; l'administrateur peut ainsi passer une employée en administratrice."""
import asyncio, sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from harness import *
R = []
def chk(n, ok, d=""): R.append((n, bool(ok))); print("OK  " if ok else "FAIL", n, d)
FS = "()=>JSON.parse(localStorage.getItem('__fakefs__')||'{}')"

async def main():
    serve(); log = Log()
    async with async_playwright() as pw:
        b, ctx = await new_ctx(pw)
        g = await ctx.new_page(); log.attach(g, "g")
        await g.goto(url("gestion")); await owner_login(g)
        if await g.locator("#su-name").count():
            await g.fill("#su-name","Ablaye"); await g.fill("#su-login","ablaye"); await g.fill("#su-pass","test1234"); await g.fill("#su-pass2","test1234"); await g.click("#su-go"); await g.wait_for_timeout(1500)
        await g.evaluate("()=>{ tab='users'; render(); }"); await g.wait_for_timeout(600)
        await g.fill("#u-name","Ndeye Fatou DIOUF"); await g.fill("#u-login","nfd"); await g.fill("#u-pass","nfd-2026-ok")
        await g.check("#perm-orders_pay"); await g.click("#u-save"); await g.wait_for_timeout(1800)
        nfd = await g.evaluate("()=>S.users.find(u=>u.login==='nfd')")
        await g.evaluate("()=>{ EQ.charge=false; tab='users'; empTab='employes'; render(); }")
        await until(lambda: g.evaluate("()=>EQ.charge && !EQ.chargement"), 8000); await g.wait_for_timeout(300)
        chk("Serveur non déployé : détecté (la sonde échoue sans rien modifier)", await g.evaluate("()=>serveurAbsent()"))
        await g.locator(f"[data-empopen='{nfd['authUid']}']").first.click(); await g.wait_for_timeout(400)
        chk("Fiche : aucun bouton qui échouerait (rôle, désactivation, permissions sensibles)", await g.locator("#emp-applyrole, #emp-deactivate, [data-empgrant], #emp-migrer").count() == 0)
        chk("Fiche : renvoi vers l'accès historique proposé", await g.locator("#emp-legacyedit").count() == 1)
        await g.click("#emp-legacyedit"); await g.wait_for_timeout(600)
        st = await g.evaluate("()=>({ modal: !!el('modal').innerHTML, edit: editUserId, ouvert: !!(el('emp-legacy')||{}).open, nom: (el('u-name')||{}).value })")
        chk("Accès historique ouvert sur le formulaire de l'employée", not st["modal"] and st["edit"] == nfd["id"] and st["ouvert"] and st["nom"] == "Ndeye Fatou DIOUF", str(st))
        await g.select_option("#u-role", "admin"); await g.dispatch_event("#u-role", "change"); await g.wait_for_timeout(200)
        await g.click("#u-save"); await g.wait_for_timeout(2000)
        fs = await g.evaluate(FS); u = await g.evaluate("()=>S.users.find(u=>u.login==='nfd')")
        chk("Ndeye Fatou passe administratrice (base Gestion et fiche serveur)", u["role"] == "admin" and fs["staff"][u["authUid"]]["role"] == "admin", str((u["role"], fs["staff"][u["authUid"]].get("role"))))
        await g.evaluate("()=>{ EQ.charge=false; render(); }"); await until(lambda: g.evaluate("()=>EQ.charge"), 8000); await g.wait_for_timeout(300)
        chk("Écran Employés : rôle Administrateur entreprise affiché", "Administrateur entreprise" in await g.inner_text(f"tr[data-empopen='{u['authUid']}']"))
        await g.click("#emp-invite"); await g.wait_for_timeout(500)
        chk("« Inviter » sans serveur : ouvre la création dans l'accès historique au lieu d'échouer", await g.evaluate("()=>!el('inv-email') && !!(el('emp-legacy')||{}).open"))
        errs = [x for x in log.items if x[1] == "pageerror"]
        chk("Aucune erreur JavaScript", not errs, str(errs[:3]))
        await b.close()
    bad = [n for n, ok in R if not ok]
    print(f"\n{len(R)-len(bad)}/{len(R)} réussis"); print("échecs:", len(bad))
asyncio.run(main())
