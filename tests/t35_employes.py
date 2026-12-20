"""Référentiel des employés et habilitations — écran de Gestion de bout en bout (entreprise cliente, mode SaaS).
Les fonctions serveur RÉELLES (functions/employes.js, habilitations.js, politique.js, commit.js) s'exécutent dans le
simulateur Firebase : création de l'entreprise par le profil plateforme, invitation du 1er administrateur, invitation
d'un caissier par l'écran, acceptation par l'employé (son propre mot de passe), permissions sensibles avec motif,
rôle personnalisé, désactivation avec révocation, historique ; ordinateur, tablette et mobile (captures)."""
import asyncio, sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from harness import *
R = []
def chk(n, ok, d=""): R.append((n, bool(ok))); print("OK  " if ok else "FAIL", n, d)
SHOTS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "shots")
os.makedirs(SHOTS, exist_ok=True)
FS = "()=>JSON.parse(localStorage.getItem('__fakefs__')||'{}')"
MDP = "Motdepasse-2026"

async def call(g, nom, data):
    return await g.evaluate("""async([n,d])=>{ try{ return { ok:true, r:(await firebase.app().functions('europe-west1').httpsCallable(n)(d)).data }; }catch(e){ return { ok:false, code:e.code, message:e.message }; } }""", [nom, data])

async def connexion(g, email):
    await g.goto(url("gestion")); await g.wait_for_timeout(1200)
    if await g.locator("#logout").count():
        await g.click("#logout"); await g.wait_for_timeout(900)
    await g.fill("#sl-id", email); await g.fill("#sl-pass", MDP); await g.click("#sl-go"); await g.wait_for_timeout(2200)

async def rejoindre(g, lien, email):
    await g.evaluate("async()=>{ try{ await firebase.auth().signOut(); }catch(e){} }")
    await g.goto(lien); await g.reload(); await g.wait_for_timeout(1500)
    await g.fill("#ia-email", email); await g.fill("#ia-pass", MDP); await g.fill("#ia-pass2", MDP)
    await g.click("#ia-go"); await g.wait_for_timeout(2600)

async def ecran_employes(g):
    await g.evaluate("()=>{ tab='users'; empTab='employes'; render(); }")
    await until(lambda: g.evaluate("()=>EQ.charge && !EQ.chargement"), 8000); await g.wait_for_timeout(300)

async def main():
    serve(); log = Log()
    async with async_playwright() as pw:
        b, ctx = await new_ctx(pw)
        await ctx.add_init_script("window.__fnEmployes = true;")
        g = await ctx.new_page(); log.attach(g, "g")
        await g.goto(url("gestion")); await g.wait_for_timeout(1000)
        # 0. profil technique de la plateforme (créé hors navigateur en production : SDK administrateur)
        plat = await g.evaluate("""async()=>{ const c=await firebase.auth().createUserWithEmailAndPassword('ops@distrivia.test','%s'); const uid=c.user.uid;
            await firebase.firestore().doc('plateforme_admins/'+uid).set({ active:true }); return uid; }""" % MDP)
        r = await call(g, "creerEntreprise", {"id": "acme", "nom": "ACME Distribution", "adminEmail": "admin@acme.test"})
        chk("Création de l'entreprise par le profil plateforme : 15 rôles modèles, invitation du 1er administrateur", r["ok"] and r["r"]["roles"] == 15, str(r)[:200])
        f = await g.evaluate(FS)
        chk("Les 15 rôles sont des modèles figés ; aucun compte créé ; la plateforme n'est membre de rien",
            len(f.get("tenants/acme/roles", {})) == 15 and all(x.get("modele") for x in f["tenants/acme/roles"].values()) and not f.get("tenants/acme/members"))
        refus = await call(g, "inviterEmploye", {"tenant": "acme", "email": "x@acme.test", "roleId": "caissier"})
        chk("Le profil plateforme n'a aucun droit dans l'entreprise", not refus["ok"] and "permission-denied" in str(refus.get("code")), str(refus)[:160])
        # 1. le premier administrateur rejoint avec SON mot de passe
        lien_admin = url("gestion") + "#invitation=acme:" + r["r"]["invitation"]["jeton"]
        await rejoindre(g, lien_admin, "admin@acme.test")
        chk("1er administrateur : entré dans Gestion de SON entreprise", await g.evaluate("()=>!!me() && window.DISTRIVIA_TENANT==='acme' && isAdmin()"))
        # 2. écran Employés
        await ecran_employes(g)
        chk("Écran « Employés et habilitations » : liste, filtres, invitation", await g.locator(".emp-table tr[data-empopen]").count() == 1 and await g.locator("#emp-invite").count() == 1 and await g.locator("#emp-frole").count() == 1)
        await g.screenshot(path=os.path.join(SHOTS, "emp-liste-ordinateur.png"), full_page=True)
        # 3. invitation d'une caissière par l'écran, avec une permission sensible motivée
        await g.click("#emp-invite"); await g.wait_for_timeout(300)
        await g.fill("#inv-email", "awa@acme.test"); await g.select_option("#inv-role", "caissier"); await g.dispatch_event("#inv-role", "change")
        await g.fill("#ef-prenom", "Awa"); await g.fill("#ef-nom", "Diop"); await g.fill("#ef-matricule", "C-001"); await g.fill("#ef-telephone", "77 000 00 01")
        await g.fill("#ef-departement", "Administratif / finance"); await g.fill("#ef-fonction", "Caissière")
        await g.check("[data-invs='ENCASH']")
        await g.click("#inv-ok"); await g.wait_for_timeout(700)
        chk("Permission sensible sans motif : invitation refusée par l'écran", await g.locator("#inv-link").count() == 0)
        await g.wait_for_timeout(1300); await g.fill("#inv-motif", "Caisse principale")
        await g.click("#inv-ok"); await until(lambda: g.locator("#inv-link").count(), 5000)
        lien = await g.input_value("#inv-link") if await g.locator("#inv-link").count() else ""
        await g.screenshot(path=os.path.join(SHOTS, "emp-invitation.png"))
        chk("Invitation créée : lien personnel, jeton jamais stocké en clair", lien and lien.split(":")[-1] not in json.dumps(await g.evaluate(FS)), lien[:80])
        # 4. la caissière rejoint
        await rejoindre(g, lien, "awa@acme.test")
        caisse = await g.evaluate("()=>({ me:me()&&me().name, tenant:window.DISTRIVIA_TENANT, admin:isAdmin(), pay:can('orders_pay'), encash:peut('ENCASH'), reverse:peut('REVERSE_PAYMENT'), prix:peut('MANAGE_PRICES') })")
        chk("Caissière : connectée, encaisse (ENCASH attribuée), pas de contrepassation, pas de prix", caisse["me"] == "Awa Diop" and caisse["tenant"] == "acme" and not caisse["admin"] and caisse["pay"] and caisse["encash"] and not caisse["reverse"] and not caisse["prix"], str(caisse))
        await g.evaluate("()=>{ tab='users'; render(); }"); await g.wait_for_timeout(300)
        chk("Caissière : l'écran Employés lui est refusé", await g.evaluate("()=>tab!=='users'"))
        uid_c = await g.evaluate("()=>firebase.auth().currentUser.uid")
        r_self = await call(g, "modifierEmploye", {"tenant": "acme", "uid": uid_c, "roleId": "administrateur"})
        chk("Caissière : auto-attribution du rôle Administrateur refusée par le serveur", not r_self["ok"], str(r_self)[:160])
        # 5. retour administrateur : fiche, permission sensible, rôle personnalisé
        await connexion(g, "admin@acme.test")
        await ecran_employes(g)
        await g.locator(f"[data-empopen='{uid_c}']").first.click(); await g.wait_for_timeout(500)
        fiche = await g.inner_text("#modal")
        chk("Fiche employé : nom, matricule, e-mail, téléphone, département, fonction, rôle, statut, création, dernière connexion ; aucune donnée d'authentification",
            all(x in fiche for x in ["Awa Diop", "C-001", "awa@acme.test", "77 000 00 01", "Administratif / finance", "Caissière", "Caissier", "Actif", "Dernière connexion"]) and "salt" not in fiche and "hash" not in fiche.lower())
        await g.screenshot(path=os.path.join(SHOTS, "emp-fiche-ordinateur.png"), full_page=True)
        await g.click("[data-empgrant='CLOSE_CASH_SESSION']"); await g.wait_for_timeout(300)
        await g.fill("#mt-motif", "Clôture du soir"); await g.click("#mt-ok"); await g.wait_for_timeout(1500)
        f = await g.evaluate(FS); fc = f["tenants/acme/members"][uid_c]
        chk("Permission sensible attribuée depuis la fiche, avec motif et auteur", "CLOSE_CASH_SESSION" in fc["permissions"] and fc["accordees"]["CLOSE_CASH_SESSION"]["motif"] == "Clôture du soir")
        await g.click("#emp-deactivate"); await g.wait_for_timeout(300)
        await g.fill("#mt-motif", "Fin de contrat"); await g.click("#mt-ok"); await g.wait_for_timeout(1500)
        f = await g.evaluate(FS); fc = f["tenants/acme/members"][uid_c]
        rev = await g.evaluate("()=>({ r:window.__revoques, b:window.__bloques })")
        chk("Désactivation : fiche conservée, statut désactivé, sessions révoquées et compte bloqué", fc["active"] is False and fc["matricule"] == "C-001" and uid_c in rev["r"] and rev["b"].get(uid_c) is True, str(rev))
        hist = [x for x in f.get("tenants/acme/habilitations_journal", {}).values()]
        chk("Historique immuable : invitation, acceptation, attribution motivée, désactivation motivée",
            {"invitation", "invitation_acceptee", "habilitations", "desactivation"} <= {x["action"] for x in hist} and any(x.get("motif") == "Fin de contrat" for x in hist))
        await g.evaluate("()=>closeModal()"); await g.evaluate("()=>{ empTab='historique'; render(); }"); await g.wait_for_timeout(300)
        chk("Onglet Historique : changements affichés", await g.locator(".panel table tr").count() >= 5)
        await g.screenshot(path=os.path.join(SHOTS, "emp-historique.png"), full_page=True)
        # 6. rôles : matrice, duplication, modèle intact
        await g.evaluate("()=>{ empTab='roles'; empRoleSel='caissier'; render(); }"); await g.wait_for_timeout(300)
        chk("Onglet Rôles : 15 modèles et matrice détaillée (23 modules × 8 actions)", await g.locator(".emp-role").count() == 15 and await g.locator(".emp-matrix tr").count() == 24)
        await g.screenshot(path=os.path.join(SHOTS, "emp-roles-ordinateur.png"), full_page=True)
        await g.click("[data-empdup='caissier']"); await g.wait_for_timeout(300)
        await g.fill("#dup-nom", "Caissier comptoir"); await g.check("[data-pm='stocks.consulter']")
        await g.click("#dup-ok"); await g.wait_for_timeout(1500)
        f = await g.evaluate(FS); roles = f["tenants/acme/roles"]
        perso = [r for r in roles.values() if r.get("modele") is False]
        chk("Duplication : rôle personnalisé créé, modèle d'origine intact, aucune permission sensible", len(perso) == 1 and "stocks.consulter" in perso[0]["permissions"] and roles["caissier"]["modele"] is True and "stocks.consulter" not in roles["caissier"]["permissions"] and not any(k.isupper() for k in perso[0]["permissions"]))
        # 7. le compte désactivé ne rentre plus
        await g.click("#logout"); await g.wait_for_timeout(800)
        await g.fill("#sl-id", "awa@acme.test"); await g.fill("#sl-pass", MDP); await g.click("#sl-go"); await g.wait_for_timeout(2000)
        chk("Compte désactivé : accès à Gestion refusé", await g.evaluate("()=>!me()") and "désactivé" in (await g.inner_text("body")).lower())
        # 8. l'administrateur ne modifie pas sa propre fiche
        await connexion(g, "admin@acme.test"); await ecran_employes(g)
        me_uid = await g.evaluate("()=>firebase.auth().currentUser.uid")
        await g.locator(f"[data-empopen='{me_uid}']").first.click(); await g.wait_for_timeout(400)
        chk("Sa propre fiche : aucun bouton de changement d'habilitations ni de statut", await g.locator("#emp-applyrole, #emp-deactivate, [data-empgrant]").count() == 0 and "votre propre compte" in (await g.inner_text("#modal")))
        await g.evaluate("()=>closeModal()")
        # 9. tablette et mobile
        for nom, vp in [("tablette", {"width": 820, "height": 1180}), ("mobile", {"width": 390, "height": 844})]:
            await g.set_viewport_size(vp); await g.evaluate("()=>{ empTab='employes'; render(); }"); await g.wait_for_timeout(500)
            ov = await g.evaluate("()=>document.documentElement.scrollWidth - window.innerWidth")
            chk(f"{nom.capitalize()} : liste lisible sans débordement horizontal de la page", ov <= 2 and await g.locator("[data-empopen]").count() >= 2, f"débordement {ov}px")
            await g.screenshot(path=os.path.join(SHOTS, f"emp-liste-{nom}.png"), full_page=True)
            await g.locator(f"[data-empopen='{uid_c}']").first.click(); await g.wait_for_timeout(400)
            await g.screenshot(path=os.path.join(SHOTS, f"emp-fiche-{nom}.png"), full_page=True)
            await g.evaluate("()=>closeModal()")
        errs = [x for x in log.items if x[1] == "pageerror"]
        chk("Aucune erreur JavaScript", not errs, str(errs[:3]))
        await b.close()
    bad = [n for n, ok in R if not ok]
    print(f"\n{len(R)-len(bad)}/{len(R)} réussis")
    print("échecs:", len(bad))
asyncio.run(main())
