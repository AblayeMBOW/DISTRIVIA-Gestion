"""Lot 0 — sécurisation immédiate : le rôle et les droits viennent de la fiche serveur staff/{uid}.
Prouve qu'un employé qui modifie la base Gestion (S.users) pour se donner le rôle administrateur ou un droit
d'encaissement ne l'obtient PAS ; qu'un administrateur synchronise les droits sur le serveur à sa connexion ;
et que le fonctionnement normal (droits accordés par l'administrateur) reste inchangé."""
import asyncio, sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from harness import *
R = []
def chk(n, ok, d=""): R.append((n, bool(ok))); print("OK  " if ok else "FAIL", n, d)
FS = "()=>JSON.parse(localStorage.getItem('__fakefs__')||'{}')"

async def login(g, ident, pw):
    await g.fill("#sl-id", ident); await g.fill("#sl-pass", pw); await g.click("#sl-go"); await g.wait_for_timeout(2500)

async def main():
    serve(); log = Log()
    async with async_playwright() as pw:
        b, ctx = await new_ctx(pw)
        g = await ctx.new_page(); log.attach(g, "g")
        await g.goto(url("gestion")); await owner_login(g)
        if await g.locator("#su-name").count():
            await g.fill("#su-name","Ablaye"); await g.fill("#su-login","ablaye"); await g.fill("#su-pass","test1234"); await g.fill("#su-pass2","test1234"); await g.click("#su-go"); await g.wait_for_timeout(1500)
        chk("Propriétaire : administrateur", await g.evaluate("()=>isAdmin()"))
        # l'administrateur crée un employé avec le seul droit « créer des commandes »
        await g.evaluate("()=>{ tab='users'; render(); }"); await g.wait_for_timeout(400)
        await g.fill("#u-name","Moussa"); await g.fill("#u-login","moussa"); await g.fill("#u-pass","moussa2026")
        await g.check("#perm-orders_create"); await g.click("#u-save"); await g.wait_for_timeout(1800)
        fs = await g.evaluate(FS); m = await g.evaluate("()=>S.users.find(u=>u.login==='moussa')")
        sd = fs["staff"][m["authUid"]]
        chk("Fiche serveur de l'employé : rôle « staff » et droits écrits par l'administrateur", sd.get("role")=="staff" and sd.get("perms")=={"orders_create": True}, str(sd.get("perms")))
        await g.click("#logout"); await g.wait_for_timeout(800)
        await login(g, "moussa", "moussa2026")
        chk("Employé connecté", await g.evaluate("()=>me()&&me().login")=="moussa")
        chk("Fonctionnement normal : l'employé peut créer une commande (droit accordé)", await g.evaluate("()=>can('orders_create')"))
        chk("Fonctionnement normal : l'employé ne peut pas encaisser (droit non accordé)", not await g.evaluate("()=>can('orders_pay')"))
        # ATTAQUE 1 : l'employé modifie sa fiche dans la base Gestion et l'enregistre → la fonction serveur refuse
        ok = await g.evaluate("async()=>{ const u=me(); u.role='admin'; u.perms=Object.assign({},u.perms,{orders_pay:true, users:true}); return await save(); }")
        ref = await g.evaluate("()=>window.__serverRefusal && window.__serverRefusal.message || ''")
        chk("Attaque à l'enregistrement : refusée par le serveur (rôle et droits modifiés hors administrateur)", ok is False and "propres habilitations" in ref, ref[:160])
        srv = await g.evaluate("""()=>{ const f=JSON.parse(localStorage.getItem('__fakefs__')); const core=JSON.parse(f.erp.meta.core); const u=core.users.find(u=>u.login==='moussa'); return {role:u.role, pay:!!(u.perms||{}).orders_pay}; }""")
        chk("Attaque à l'enregistrement : la base serveur est intacte (toujours employé, sans droit d'encaisser)", srv["role"] == "employee" and not srv["pay"], str(srv))
        chk("Attaque à l'enregistrement : l'application est revenue à l'état serveur", await g.evaluate("()=>me().role")=="employee")
        # ATTAQUE 2 (données anciennes) : copie modifiée AVANT la protection serveur, simulée directement dans la base
        await g.evaluate("""()=>{ const f=JSON.parse(localStorage.getItem('__fakefs__')); const core=JSON.parse(f.erp.meta.core); const u=core.users.find(u=>u.login==='moussa');
          u.role='admin'; u.perms=Object.assign({},u.perms,{orders_pay:true, users:true}); f.erp.meta.core=JSON.stringify(core); f.erp.meta.rev+=1; localStorage.setItem('__fakefs__',JSON.stringify(f)); }""")
        await g.reload(); await g.wait_for_timeout(1500)
        if await g.locator("#sl-go").count(): await login(g, "moussa", "moussa2026")
        blob_role = await g.evaluate("()=>me()&&me().role")
        print("   rôle dans la base Gestion après modification par l'employé :", blob_role)
        chk("Attaque : l'employé qui s'écrit « admin » dans la base Gestion n'est PAS administrateur", not await g.evaluate("()=>isAdmin()"))
        chk("Attaque : le droit d'encaisser qu'il s'est ajouté n'est PAS accordé", not await g.evaluate("()=>can('orders_pay')"))
        chk("Attaque : l'onglet Utilisateurs reste refusé", await g.evaluate("()=>{ tab='users'; render(); return tab!=='users' || !document.getElementById('u-save'); }"))
        # l'administrateur se reconnecte : la fiche serveur reste la référence ; ses propres droits sont confirmés
        await g.click("#logout"); await g.wait_for_timeout(800)
        await login(g, "ablaye", "test1234")
        if not await g.evaluate("()=>!!me()"): await owner_login(g)
        chk("Administrateur reconnecté : toujours administrateur", await g.evaluate("()=>isAdmin()"))
        fs = await g.evaluate(FS); sd = fs["staff"][m["authUid"]]
        print("   fiche serveur de l'employé après la connexion de l'administrateur :", {k: sd.get(k) for k in ("role","perms")})
        chk("Après la connexion de l'administrateur, la fiche serveur de l'employé n'est PAS promue (toujours « staff », mêmes droits)",
            sd.get("role")=="staff" and sd.get("perms")=={"orders_create": True}, str({k: sd.get(k) for k in ("role","perms")}))
        mm = await g.evaluate("()=>{ const u=S.users.find(u=>u.login==='moussa'); return {role:u.role, perms:u.perms}; }")
        chk("La copie modifiée dans la base Gestion est rétablie depuis le serveur", mm["role"]=="employee" and not (mm["perms"] or {}).get("orders_pay"), str(mm))
        chk("L'écart est tracé dans le journal", await g.evaluate("()=>S.logs.some(l=>/ÉCART DE DROITS/.test(l.a) && /Moussa/.test(l.a))"))
        fc = await g.evaluate("()=>window.__fnCalls||[]")
        chk("Les enregistrements passent par la fonction serveur erpCommit (pas d'écriture directe)", len(fc) >= 3 and any(c.get("ok") for c in fc), f"{len(fc)} appels, {sum(1 for c in fc if not c.get('ok'))} refus")
        errs = [x for x in log.items if x[1]=="pageerror"]
        chk("Aucune erreur JavaScript", not errs, str(errs[:2]))
        await b.close()
    bad = [n for n, ok in R if not ok]
    print(f"\n{len(R)-len(bad)}/{len(R)} réussis")
    print("échecs:", len(bad))
asyncio.run(main())
