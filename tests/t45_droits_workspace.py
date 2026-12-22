"""P1-7 — Workspace : droits par module, lus sur la fiche serveur (mêmes droits que Gestion).
Matrice profil × module, données retenues en mémoire, accès direct à un écran refusé, retrait et ajout de droit
sans reconnexion, ordinateur et mobile. Base isolée (faux Firebase) ; aucune donnée réelle.
Ce test prouve le filtrage de l'APPLICATION, pas un contrôle du serveur (la base reste lisible par le personnel, P0-1)."""
import asyncio, sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from harness import *
R = []
def chk(n, ok, d=""): R.append((n, bool(ok))); print("OK  " if ok else "FAIL", n, ("" if ok else d))

PROFILS = {  # login : (droits cochés dans Gestion, droits Workspace attendus)
    "livreur":    (["orders_deliver", "logistics"], []),
    "sansdroit":  ([], []),
    "vendeur":    (["orders_create", "clients_edit"], ["creances", "ventes"]),
    "caissier":   (["orders_pay", "cash_view"], ["caisse", "creances"]),
    "comptable":  (["accounting"], ["caisse", "creances", "finance", "prix"]),
    "superviseur": (["monitoring"], ["finance", "ventes"]),
    "agentrh":    (["hr"], ["rh"]),
}
TOUS = ["finance", "caisse", "creances", "prix", "ventes", "rh"]

SEED = r"""async()=>{
  const D=n=>{ const d=new Date(); d.setDate(d.getDate()-n); return d.toISOString().slice(0,10); };
  const p={id:nid(),name:'Barquette alu',family:'Restauration',price:3000,cost:1800,stock:0,alert:1}; S.products.push(p); stockMove(p,50,'creation','','init');
  const c={id:nid(),matricule:nextMatricule(),name:'Boutique Keur Massar',dial:'+221',local:'771234567',tier:'detail',remise:0,customPrices:{},created:today(),zone:'Médina',address:'Rue 11'}; S.clients.push(c);
  const O=(q,x)=>{ const o=Object.assign({id:nid(),num:'CMD-'+String(S.orderSeq++).padStart(4,'0'),date:today(),clientId:c.id,payMode:'credit',dueDate:'',lines:[{productId:p.id,qty:q,price:3000,name:p.name}],status:'pending',delivered:false,payments:[],createdBy:'test',tvaApplicable:false},x||{}); S.orders.push(o); return o; };
  const old=O(10,{date:D(45),dueDate:D(20),invoiceNum:'FAC-T1'}); recordShipment(old,{[p.id]:10},'Ablaye'); old.deliveredDate=D(40); old.shipments[0].date=D(40);
  const part=O(5); recordShipment(part,{[p.id]:2},'Ablaye');
  await save(); return { part:part.num };
}"""

async def ws_login(w, login, pw):
    await w.evaluate("()=>{ try{ logout(); }catch(e){} }"); await w.wait_for_timeout(400)
    await w.goto(url("workspace")); await w.wait_for_timeout(1200)
    if await w.locator("#lg-login").count():
        await w.fill("#lg-login", login); await w.fill("#lg-pass", pw); await w.click("#lg-go"); await w.wait_for_timeout(1800)
    return await w.evaluate("()=>session && session.login")

VUE = "v=>{ view=v; render(); return document.getElementById('content').textContent.replace(/[\\u202f\\u00a0]/g,' '); }"
PERMS_JS = """([login,perms])=>{ const f=JSON.parse(localStorage.getItem('__fakefs__')); const core=JSON.parse(f.erp.meta.core);
  const u=core.users.find(u=>u.login===login); u.perms=perms; f.staff[u.authUid].perms=perms; f.erp.meta.core=JSON.stringify(core); f.erp.meta.rev+=1; localStorage.setItem('__fakefs__',JSON.stringify(f)); }"""

async def main():
    serve(); log = Log()
    async with async_playwright() as pw:
        b, ctx = await new_ctx(pw)
        g = await ctx.new_page(); log.attach(g, "gestion")
        await g.goto(url("gestion")); await owner_login(g)
        if await g.locator("#su-name").count():
            await g.fill("#su-name", "Ablaye"); await g.fill("#su-login", "ablaye"); await g.fill("#su-pass", "test1234"); await g.fill("#su-pass2", "test1234"); await g.click("#su-go"); await g.wait_for_timeout(1500)
        for login, (perms, _) in PROFILS.items():
            await g.evaluate("()=>{ tab='users'; render(); }"); await g.wait_for_timeout(300)
            await g.fill("#u-name", "Test " + login); await g.fill("#u-login", login); await g.fill("#u-pass", login + "2026x")
            for k in perms: await g.check("#perm-" + k)
            await g.click("#u-save"); await g.wait_for_timeout(1300)
        ids = await g.evaluate(SEED)
        await g.click("#logout"); await g.wait_for_timeout(700)
        w = await ctx.new_page(); log.attach(w, "workspace")

        for login, (_, attendus) in PROFILS.items():
            who = await ws_login(w, login, login + "2026x")
            a = await w.evaluate("T=>T.filter(d=>wsPeut(d))", TOUS)
            chk(f"{login} : droits = {attendus or 'aucun'}", who == login and sorted(a) == sorted(attendus), f"{who} {a}")
            nav = await w.evaluate("()=>{ view='home'; render(); return [...document.querySelectorAll('[data-nav]')].map(x=>x.dataset.nav); }")
            chk(f"{login} : menu conforme (tableau de bord, relances)", ("dashboard" in nav) == ("finance" in attendus) and ("crm" in nav) == ("creances" in attendus) and "deliveries" in nav and "tasks" in nav, str(nav))
            dash = await w.evaluate(VUE, "dashboard"); crm = await w.evaluate(VUE, "crm")
            chk(f"{login} : ouverture directe des écrans réservés", ("Accès réservé" in dash) == ("finance" not in attendus) and ("Accès réservé" in crm) == ("creances" not in attendus), dash[:80] + " | " + crm[:80])
            mem = await w.evaluate("()=>({ prix:gestionState.orders.some(o=>o.lines.some(l=>'price' in l)), cout:gestionState.products.some(p=>'cost' in p), fourn:gestionState.suppliers.length+gestionState.purchases.length, logs:gestionState.logs.length })")
            chk(f"{login} : en mémoire, seulement ce que les droits permettent", mem["prix"] == bool({"finance", "creances"} & set(attendus)) and mem["cout"] == ("prix" in attendus) and mem["fourn"] == 0 and (mem["logs"] > 0) == ("caisse" in attendus), json.dumps(mem))
            home = await w.evaluate(VUE, "home"); notif = await w.evaluate(VUE, "notifications")
            chk(f"{login} : impayés de l'accueil et des notifications", ("Impayé échu" in home) == ("creances" in attendus) and ("FAC-T1" in notif) == ("creances" in attendus), home[:300])
            dlv = await w.evaluate(VUE, "deliveries")
            chk(f"{login} : les livraisons restent justes (2/5)", ids["part"] in dlv and "Livrée en partie 2/5" in dlv, dlv[:200])

        # ---------- données de l'équipe : montants et motifs d'un collègue ----------
        await ws_login(w, "vendeur", "vendeur2026x")
        await w.evaluate("""async()=>{ const m=session.userId;
          await wsAdd('ws_expenses',{id:'ex1',userId:m,name:'Test vendeur',date:today(),category:'Carburant',amount:12345,desc:'',status:'pending',created:nowISO()});
          await wsAdd('ws_approvals',{id:'ap1',title:'Remise spéciale',kind:'discount',amount:54321,approver:null,note:'motif confidentiel',requester:m,status:'pending',created:nowISO()});
          await wsAdd('ws_leave',{id:'lv1',user:m,type:'Maladie',from:today(),to:today(),reason:'',status:'approved',created:nowISO()});
          await wsAdd('ws_objectives',{id:'ob1',title:'CA du mois test',source:'ca_month',target:777000,current:0,unit:'FCFA',active:true,created:nowISO()}); }"""); await w.wait_for_timeout(700)
        t = await w.evaluate(VUE, "feed") + await w.evaluate(VUE, "approvals") + await w.evaluate(VUE, "calendar")
        chk("Auteur : voit ses propres montants, note et motif", all(x in t for x in ("12 345", "54 321", "motif confidentiel", "Maladie")), t[:300])
        await ws_login(w, "sansdroit", "sansdroit2026x"); await w.wait_for_timeout(500)
        t = await w.evaluate(VUE, "feed") + await w.evaluate("()=>{ apprFilter='all'; return ''; }") + await w.evaluate(VUE, "approvals") + await w.evaluate(VUE, "calendar")
        chk("Collègue sans droit : ni montant, ni note, ni motif de congé (« Absent »)", not any(x in t for x in ("12 345", "54 321", "motif confidentiel", "Maladie")) and "Absent" in t and "Remise spéciale" in t, t[:400])
        o = await w.evaluate(VUE, "objectives")
        chk("Objectif de CA : titre visible, montants réservés", "CA du mois test" in o and "777 000" not in o and "réservés" in o, o)
        x = await w.evaluate("()=>{ expFilter='all'; view='expenses'; render(); return document.getElementById('content').textContent.replace(/[\\u202f\\u00a0]/g,' '); }")
        chk("Notes de frais : un employé ne peut pas forcer la liste de l'équipe", "12 345" not in x, x[:200])
        q = await w.evaluate("()=>{ openCmdK(); const t=document.getElementById('cmdk-res').textContent; closeModal(); return t; }")
        chk("Recherche rapide : écrans réservés absents", "Tableau de bord" not in q and "Relances" not in q and "Tâches" in q, q)

        # ---------- changement de droits sans reconnexion ----------
        await w.evaluate(VUE, "home"); await g.evaluate(PERMS_JS, ["sansdroit", {"accounting": True}])
        ok = await until(lambda: w.evaluate("()=>wsPeut('finance') && !!document.querySelector('[data-nav=dashboard]') && gestionState.orders.some(o=>o.lines.some(l=>'price' in l))"))
        chk("Droit ajouté : le tableau de bord s'ouvre sans reconnexion, données relues", ok)
        await w.evaluate(VUE, "dashboard"); await g.evaluate(PERMS_JS, ["sansdroit", {}])
        ok = await until(lambda: w.evaluate("()=>!!document.getElementById('ws-reserve') && !document.querySelector('[data-nav=dashboard]') && !gestionState.orders.some(o=>o.lines.some(l=>'price' in l))"))
        chk("Droit retiré : l'écran ouvert se ferme et les montants quittent la mémoire", ok)
        # la copie de la base ne suffit pas à s'accorder un droit
        await w.evaluate("()=>{ const f=JSON.parse(localStorage.getItem('__fakefs__')); const c=JSON.parse(f.erp.meta.core); const u=c.users.find(u=>u.login==='sansdroit'); u.perms={control:true}; u.role='admin'; f.erp.meta.core=JSON.stringify(c); f.erp.meta.rev+=1; localStorage.setItem('__fakefs__',JSON.stringify(f)); }")
        await w.evaluate("()=>loadGestion()"); await w.wait_for_timeout(500)
        chk("Employé qui s'ajoute un droit dans la base : refusé (la fiche serveur fait foi)", not await w.evaluate("()=>isAdmin()||wsPeut('finance')"))

        # ---------- référentiel et administrateur ----------
        ref = await w.evaluate("()=>{ const s=session; const f=p=>{ session={role:'staff',droits:droitsFiche({permissions:p},{perms:{control:true}})}; const r=[wsPeut('finance'),wsPeut('caisse')]; session=s; return r; }; return [f(['caisse.consulter']), f(['comptabilite.consulter']), f([])]; }")
        chk("Fiche du référentiel (liste « permissions ») comprise, base ignorée", ref == [[False, True], [True, True], [False, False]], json.dumps(ref))
        await ws_login(w, OWNER, "proprio123")
        a = await w.evaluate("T=>T.every(d=>wsPeut(d))", TOUS); d = await w.evaluate(VUE, "dashboard")
        chk("Administrateur : tout reste ouvert, base complète", a and "Chiffre d'affaires" in d and await w.evaluate("()=>gestionState.products.some(p=>'cost' in p)"), d[:200])
        await b.close()

        # ---------- mobile ----------
        b, ctx = await new_ctx(pw, mobile=True)
        m = await ctx.new_page(); log.attach(m, "mobile")
        await m.goto(url("workspace")); await m.wait_for_timeout(1000)
        t = await m.evaluate("""()=>{ session={userId:1,name:'Test',role:'staff',droits:{perms:{}}}; gestionState={}; view='home'; render(); const h=[...document.querySelectorAll('[data-mgo]')].map(x=>x.dataset.mgo); openMobileMenu(); const s=[...document.querySelectorAll('[data-mgo2]')].map(x=>x.dataset.mgo2); return h.concat(s); }""")
        chk("Mobile : tuiles et menu sans écran réservé", "tasks" in t and "dashboard" not in t and "crm" not in t, str(t))
        await b.close()
    bad = [x for x in log.items if x[1] == "pageerror"]
    chk("Aucune erreur JavaScript", not bad, str(bad[:3]))
    print(f"\n{sum(1 for _,o in R if o)}/{len(R)} réussis")

asyncio.run(main())
