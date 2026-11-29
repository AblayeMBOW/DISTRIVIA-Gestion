import asyncio, sys, json
sys.path.insert(0, __import__("os").path.dirname(__import__("os").path.abspath(__file__)))
from harness import *
R=[]
def chk(n, ok, d=""): R.append((n,bool(ok))); print("OK  " if ok else "FAIL", n, d)
FS = "()=>JSON.parse(localStorage.getItem('__fakefs__')||'{}')"
async def main():
    serve(); log=Log()
    async with async_playwright() as pw:
        b, ctx = await new_ctx(pw)
        # --- état « production » : base existante avec un admin à l'ancien format + compte Firebase du propriétaire
        boot = await ctx.new_page(); await boot.goto(url("gestion")); await boot.wait_for_timeout(500)
        await boot.evaluate("""async()=>{
          const salt='abcd1234', hash=await sha256(salt+'ancien1');
          const st={version:9, users:[{id:1,name:'Ablaye Mbow',login:'ablaye',salt,hash,role:'admin',perms:{},active:true}],
            products:[{id:2,name:'Gobelet carton 8oz',family:'Restauration & take-away',price:5000,cost:3000,stock:40,alert:5}],
            clients:[{id:3,matricule:'CLI-0001',name:'Restaurant Teranga',email:'teranga@test.sn',tier:'detail',remise:10,customPrices:{},created:'2026-11-01'}],
            orders:[],expenses:[],suppliers:[],purchases:[],campaigns:[],employees:[],announcements:[],promos:[],objectives:{},
            settings:{tvaRate:18,tvaEnabled:true,pricesTTC:true,ninea:'',rccm:'',loyaltyEnabled:true,loyaltyRate:1,loyaltyPer:1000},logs:[],seq:10,orderSeq:1,poSeq:1,invoiceSeq:1,clientSeq:2};
          const f=JSON.parse(localStorage.getItem('__fakefs__')||'{}'); f.distrivia={etat:{blob:JSON.stringify(st),rev:23}}; localStorage.setItem('__fakefs__',JSON.stringify(f));
          await firebase.auth().createUserWithEmailAndPassword(window.__OWNER,'proprio123'); await firebase.auth().signOut();
          localStorage.setItem('distrivia-session', JSON.stringify({userId:1}));   // session forgée
        }""")
        await boot.close()
        g = await ctx.new_page(); log.attach(g,"gestion")
        await g.goto(url("gestion")); await g.wait_for_timeout(1500)
        chk("Gestion : écran de connexion sécurisé, sans session forgée", await g.locator("#sl-go").count()==1 and await g.evaluate("()=>!me()"))
        chk("Gestion : aucune donnée chargée avant connexion", await g.evaluate("()=>S.users.length")==0)
        await g.fill("#sl-id",OWNER); await g.fill("#sl-pass","mauvais"); await g.click("#sl-go"); await g.wait_for_timeout(800)
        chk("Gestion : mauvais mot de passe refusé", "incorrect" in (await g.inner_text("#sl-fb")))
        await g.wait_for_timeout(1300); await g.fill("#sl-pass","proprio123"); await g.click("#sl-go"); await g.wait_for_timeout(3000)
        who = await g.evaluate("()=>me()&&me().login")
        if not who: print("DEBUG", log.items[-5:], await g.evaluate("()=>document.getElementById('root').innerText.slice(0,300)"))
        chk("Gestion : propriétaire connecté et rattaché à son utilisateur", who=="ablaye", str(who))
        fs = await g.evaluate(FS)
        chk("Gestion : fiche staff + annuaire créés pour le propriétaire", any(v.get("login")=="ablaye" and v.get("role")=="admin" for v in fs.get("staff",{}).values()) and "ablaye" in fs.get("staff_directory",{}))
        # création d'un employé
        await g.evaluate("()=>{ tab='users'; render(); }"); await g.wait_for_timeout(400)
        await g.fill("#u-name","Moussa Ndiaye"); await g.fill("#u-login","moussa"); await g.fill("#u-pass","court")
        await g.click("#u-save"); await g.wait_for_timeout(1400)
        chk("Utilisateurs : mot de passe < 8 caractères refusé", await g.evaluate("()=>!S.users.find(u=>u.login==='moussa')"))
        await g.fill("#u-pass","moussa2026"); await g.check("#perm-orders_create"); await g.click("#u-save"); await g.wait_for_timeout(1500)
        fs = await g.evaluate(FS); m = await g.evaluate("()=>S.users.find(u=>u.login==='moussa')")
        chk("Utilisateurs : accès Firebase créé pour l'employé", m and m.get("authUid") and fs["staff"][m["authUid"]]["role"]=="staff", m and m.get("authEmail"))
        chk("Utilisateurs : l'administrateur reste connecté", await g.evaluate("()=>me()&&me().login")=="ablaye")
        chk("Utilisateurs : plus d'empreinte de mot de passe stockée pour le nouvel employé", m and "hash" not in m)
        # déconnexion / connexion employé
        await g.click("#logout"); await g.wait_for_timeout(800)
        chk("Gestion : déconnexion → écran de connexion", await g.locator("#sl-go").count()==1)
        await g.fill("#sl-id","moussa"); await g.fill("#sl-pass","moussa2026"); await g.click("#sl-go"); await g.wait_for_timeout(2000)
        chk("Gestion : employé connecté par identifiant", await g.evaluate("()=>me()&&me().login")=="moussa")
        await g.evaluate("()=>{ tab='reports'; render(); }"); await g.wait_for_timeout(300)
        chk("Gestion : employé sans droit → Rapports refusé", await g.evaluate("()=>tab")=="dash")
        await g.evaluate("()=>localStorage.setItem('distrivia-session', JSON.stringify({userId:1}))"); await g.reload(); await g.wait_for_timeout(2000)
        chk("Gestion : session forgée ignorée (reste l'employé)", await g.evaluate("()=>me()&&me().login")=="moussa")
        # Workspace
        w = await ctx.new_page(); log.attach(w,"workspace")
        await w.goto(url("workspace")); await w.wait_for_timeout(2000)
        chk("Workspace : session Firebase reprise (même navigateur)", await w.evaluate("()=>!!session && session.login==='moussa' && session.role!=='admin'"))
        await w.evaluate("()=>logout()"); await w.wait_for_timeout(500)
        chk("Workspace : rien chargé après déconnexion", await w.evaluate("()=>!session"))
        await w.evaluate("()=>localStorage.setItem('distrivia-ws-session', JSON.stringify({userId:1,name:'X',role:'admin',login:'ablaye'}))"); await w.reload(); await w.wait_for_timeout(1500)
        chk("Workspace : session forgée ignorée", await w.evaluate("()=>!session"))
        await w.fill("#lg-login","moussa"); await w.fill("#lg-pass","moussa2026"); await w.click("#lg-go"); await w.wait_for_timeout(1800)
        ok_ws = await w.evaluate("()=>!!session && session.login==='moussa'")
        chk("Workspace : connexion par identifiant", ok_ws, "" if ok_ws else (await w.evaluate("()=>document.body.innerText.slice(0,300)")) + str(log.items[-3:]))
        await w.evaluate("()=>logout()"); await w.wait_for_timeout(300)
        # désactivation par l'admin
        # la déconnexion du Workspace (même navigateur) verrouille aussi la Gestion : on se reconnecte
        if not await g.evaluate("()=>!!document.getElementById('sl-id')"):
            await g.click("#logout"); await g.wait_for_timeout(600)
        await g.fill("#sl-id",OWNER); await g.fill("#sl-pass","proprio123"); await g.click("#sl-go"); await g.wait_for_timeout(2000)
        await g.evaluate("()=>{ tab='users'; render(); }"); await g.wait_for_timeout(300)
        mid = await g.evaluate("()=>S.users.find(u=>u.login==='moussa').id")
        await g.click(f"[data-utoggle='{mid}']"); await g.wait_for_timeout(1200)
        fs = await g.evaluate(FS); m = await g.evaluate("()=>S.users.find(u=>u.login==='moussa')")
        chk("Désactivation : fiche staff coupée", fs["staff"][m["authUid"]]["active"] is False)
        await w.fill("#lg-login","moussa"); await w.fill("#lg-pass","moussa2026"); await w.click("#lg-go"); await w.wait_for_timeout(1500)
        chk("Workspace : employé désactivé refusé", await w.evaluate("()=>!session"), await w.inner_text("#lg-fb"))
        # Portail (autre navigateur)
        b2, ctx2 = await new_ctx(pw)
        await ctx2.add_init_script("localStorage.getItem('__seeded')||0")
        p = await ctx2.new_page(); log.attach(p,"portail")
        await p.goto(url("portail")); await p.wait_for_timeout(300)
        await p.evaluate(f"(d)=>{{ localStorage.setItem('__fakefs__', d); }}", json.dumps(fs)); await p.reload(); await p.wait_for_timeout(1500)
        await p.evaluate("()=>{ go('client-auth'); switchAuth('signup'); }"); await p.wait_for_timeout(300)
        await p.fill("#a-name","Restaurant Teranga (imposteur)"); await p.fill("#a-phone","+221700000000"); await p.fill("#a-email","teranga@test.sn"); await p.fill("#a-pass","pirate123")
        await p.evaluate("()=>doSignup('client')"); await p.wait_for_timeout(1500)
        await p.evaluate("()=>loadMyPricing()"); await p.wait_for_timeout(400)
        chk("Portail : e-mail non confirmé → aucun accès au dossier du client", await p.evaluate("()=>myPricing")is None)
        chk("Portail : e-mail de confirmation envoyé", await p.evaluate("()=>(window.__verifyMails||[]).includes('teranga@test.sn')"))
        acc = await p.evaluate("async()=>{ const s=await fdb.collection('portal_clients').doc(fbApp.auth().currentUser.uid).get(); return s.data(); }")
        chk("Portail : compte stocké sans mot de passe ni empreinte", acc and "hash" not in acc and "password" not in json.dumps(acc))
        await p.evaluate("()=>{ cart=[{name:'Gobelet carton 8oz',family:'Restauration & take-away',qty:2}]; setTab('new'); }"); await p.wait_for_timeout(400)
        await p.evaluate("()=>submitOrder()"); await p.wait_for_timeout(500)
        chk("Portail : commande bloquée tant que l'e-mail n'est pas confirmé", "Confirmez votre email" in await p.evaluate("()=>document.body.innerText") )
        await p.evaluate("()=>window.__fakeVerify('teranga@test.sn')"); await p.evaluate("()=>recheckVerified()"); await p.wait_for_timeout(1200)
        mp = await p.evaluate("()=>myPricing")
        chk("Portail : après confirmation, tarifs du client visibles", mp and mp.get("remise")==10)
        await p.evaluate("async()=>{ await _doSubmitOrder(); }"); await p.wait_for_timeout(800)
        fs2 = json.loads(await p.evaluate("()=>localStorage.getItem('__fakefs__')"))
        wo = list(fs2.get("portal_orders",{}).values())
        uidc = await p.evaluate("()=>fbApp.auth().currentUser.uid")
        chk("Portail : commande rattachée au compte Firebase (client_id = uid)", wo and wo[0]["client_id"]==uidc)
        cd = [v for v in fs2.get("portal_clientdata",{}).values() if (v.get("client") or {}).get("name")=="Restaurant Teranga"]
        chk("Gestion : dossier client publié avec ownerEmail", cd and cd[0].get("ownerEmail")=="teranga@test.sn")
        await p.evaluate("()=>{ logout(); go('client-auth'); switchAuth('forgot'); }"); await p.wait_for_timeout(300)
        await p.fill("#a-email","teranga@test.sn"); await p.evaluate("()=>doReset('client')"); await p.wait_for_timeout(500)
        chk("Portail : réinitialisation par lien e-mail (plus par téléphone)", await p.evaluate("()=>window.__resetMails.includes('teranga@test.sn')") and await p.locator("#a-phone").count()==0)
        await p.evaluate("()=>{ go('client-auth'); switchAuth('login'); }"); await p.wait_for_timeout(200)
        await p.fill("#a-email","teranga@test.sn"); await p.fill("#a-pass","pirate123"); await p.evaluate("()=>doLogin('client')"); await p.wait_for_timeout(1200)
        chk("Portail : reconnexion", await p.evaluate("()=>!!session && session.id===fbApp.auth().currentUser.uid"))
        await p.evaluate("()=>{ localStorage.setItem('distrivia-portail-session', JSON.stringify({kind:'client',id:'autre-uid',name:'X',email:'x@x.sn'})); }"); await p.reload(); await p.wait_for_timeout(1800)
        chk("Portail : session forgée ignorée", await p.evaluate("()=>!session || session.id===fbApp.auth().currentUser.uid"))
        await b2.close(); await b.close()
    print("\n--- erreurs ---")
    for x in log.items:
        if "404" not in x[2]: print(x)
    print(f"\n{sum(ok for _,ok in R)}/{len(R)} réussis")
asyncio.run(main())
