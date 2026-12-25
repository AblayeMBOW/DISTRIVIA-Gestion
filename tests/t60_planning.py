"""Workspace — planning d'équipe : une ligne par personne, une colonne par jour (tâches, livraisons de Gestion, absences, projets,
réunions, rappels), déplacement et annulation, alerte d'absence, droits et vie privée, mois, téléphone. Faux Firebase, horloge fixée."""
import asyncio, sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from harness import *
R = []
def chk(n, ok, d=""): R.append((n, bool(ok))); print("OK  " if ok else "FAIL", n, ("" if ok else d))
C = open(AUD / "contrast.js", encoding="utf-8").read()
BASE = r"""()=>{ if(localStorage.getItem('__fakefs__')) return;
 const J=n=>new Date(Date.parse("2026-12-22T10:00:00Z")+n*86400000).toISOString().slice(0,10), H=J(-3)+'T09:00:00.000Z';
 const us=[[1,'Ablaye','ablaye','admin'],[2,'Awa Sarr','awa','staff'],[3,'Moussa Ndiaye','moussa','staff'],[4,'Fatou Diop','fatou','staff'],[5,'Ibrahima Fall','ibrahima','staff']].map(([id,name,login,role])=>({id,name,login,role,perms:{},active:true,authUid:'u'+id}));
 const D=(...a)=>Object.fromEntries(a.map((x,i)=>['d'+i,{id:'d'+i,created:H,...x}]));
 const C=['Hôtel Savana','Teranga Food','Clinique du Cap','Traiteur Ndella'].map((name,i)=>({id:i+1,name,zone:['Plateau','Almadies','Mbour','Thiès'][i],address:'Rue '+(10+i),phone:'77000000'+i}));
 const o=(id,c,planned,driver,state,x)=>({id,num:'CMD-00'+(40+id),date:J(-4),clientId:c,status:'pending',delivered:false,lines:[{productId:1,name:'Gobelet',price:777000,qty:10}],payments:[],dlv:{state,planned,driver},...x});
 const O=[o(1,1,J(0),'Moussa Ndiaye','expediee'),o(2,2,J(1),'Moussa Ndiaye','preparee'),o(3,3,J(2),'','a_preparer'),o(4,4,J(1),'Cheikh Transport','preparee'),o(5,1,'','','a_preparer'),o(6,2,J(-1),'Moussa Ndiaye','livree',{delivered:true,deliveredDate:J(-1),status:'delivered'}),o(7,3,J(-12),'Ibrahima Fall','echouee')];
 const T=(title,assignee,due,x)=>({title,assignee,due,priority:'low',status:'todo',creator:1,subtasks:[],comments:[],desc:'',linkOrder:'',...x});
 localStorage.setItem('__fakefs__',JSON.stringify({erp:{meta:{rev:1,core:JSON.stringify({users:us,objectives:{}})}},erp_shards:{'orders.0':{items:JSON.stringify(O)},'clients.0':{items:JSON.stringify(C)},'products.0':{items:JSON.stringify([{id:1,name:'Gobelet',price:777000,cost:1,stock:90,alert:5}])}},
 staff:Object.fromEntries(us.map(u=>['u'+u.id,{userId:u.id,role:u.role,active:true,name:u.name,perms:{}}])),staff_directory:Object.fromEntries(us.map(u=>[u.login,{email:u.login+'@staff.distrivia.app'}])),
 ws_tasks:{'auto-reglages':{id:'auto-reglages',type:'reglages',auto:{}, actif:false},...D(T('Appeler le transitaire',1,J(0),{priority:'high'}),T('Compter les cartons de l\'allée A',4,J(1)),T('Préparer les échantillons Teranga',2,J(1),{projet:'d0'}),T('Relire les fiches produits',2,J(-1),{status:'done',doneAt:H,doneBy:2}),T('Ranger le dépôt',5,J(-1)),T('Payer la douane',1,J(-10)),T('Étiqueter les palettes',4,J(2)),T('Vérifier le camion',3,J(2)),T('Envoyer le devis à la clinique',2,J(0)),T('Commander les sacs kraft',4,J(0)),T('Tâche d\'un compte fermé',9,J(2)))},
 ws_leave:D({user:4,from:J(1),to:J(4),type:'Maladie',reason:'motif secret',status:'approved'},{user:5,from:J(2),to:J(3),type:'Congé annuel',status:'pending'}),
 ws_announcements:D({type:'projet',title:'Conteneur de janvier',lead:2,author:1,status:'actif',due:J(3)},{type:'meeting',title:'Point du jour',meetingUrl:'https://meet.google.com/x',author:1,created:J(0)+'T08:00:00.000Z'}),
 ws_messages:{r1:{id:'r1',type:'rappel',from:1,to:1,text:'Compter la caisse',at:J(0)+'T23:30:00.000Z',rep:'jour',reactions:{},created:H},r2:{id:'r2',type:'rappel',from:2,to:2,text:'Rappel secret Awa',at:J(1)+'T09:00:00.000Z',rep:'',reactions:{},created:H}}}));
 localStorage.setItem('__fakeauth__',JSON.stringify(Object.fromEntries(us.map(u=>[u.login+'@staff.distrivia.app',{uid:'u'+u.id,pass:'essai1234',verified:true,name:u.name}])))); }"""
async def poste(pw, log, login, mobile=False):
    b, ctx = await new_ctx(pw, mobile); await ctx.add_init_script(f"({BASE})()"); w = await ctx.new_page(); log.attach(w, login); await w.clock.install(time="2026-12-22T10:00:00Z")      # un mardi
    await w.goto(url("workspace")); await w.wait_for_selector("#lg-login"); await entrer(w, login); return b, w
async def entrer(w, login):
    if await w.locator("#lg-login").count() == 0: await w.evaluate("()=>logout()")
    await w.wait_for_selector("#lg-login"); await w.fill("#lg-login", login); await w.fill("#lg-pass", "essai1234"); await w.click("#lg-go"); await w.wait_for_function("()=>session && gestionState && gestionState.orders && wsTasks.length && wsLeave.length", timeout=15000); await w.wait_for_timeout(400)
    await w.evaluate("()=>goView('calendar')"); await w.wait_for_timeout(250)
case = lambda w, c: w.evaluate("c=>{ const x=document.querySelector(`[data-pl-c='${c}']`); return x?x.innerText:null; }", c)
texte = lambda w: w.evaluate("()=>document.getElementById('content').textContent")
tache = lambda w, i: w.evaluate("i=>{ const t=JSON.parse(localStorage.getItem('__fakefs__')).ws_tasks[i]; return [t.due,t.assignee,(t.hist||[]).length]; }", i)
modale = lambda w: w.evaluate("()=>document.getElementById('modal').textContent")
fermer = lambda w: w.evaluate("()=>closeModal()")
puce = lambda i, d: f".pl-e[data-pl='task:{i}:{d}']"

async def semaine(pw, log):
    b, w = await poste(pw, log, "ablaye"); t = await texte(w)
    chk("Semaine en cours, cinq personnes, moi en premier après « Sans responsable »", "Semaine du 21 au 27 décembre" in t and await w.evaluate("()=>[...document.querySelectorAll('.pl-q b')].map(x=>x.textContent)") == ["Sans responsable", "Ablaye", "Awa Sarr", "Fatou Diop", "Ibrahima Fall", "Moussa Ndiaye", "Cheikh Transport"])
    chk("Tâches, livraisons et projets sur la bonne ligne et le bon jour", "Appeler le transitaire" in await case(w, "u1|2026-12-22") and "Hôtel Savana" in await case(w, "u3|2026-12-22") and "Conteneur de janvier" in await case(w, "u2|2026-12-25"))
    s = await case(w, "|2026-12-24"); chk("Livraison sans livreur et tâche d'un compte fermé : « Sans responsable »", all(x in s for x in ("Clinique du Cap", "Tâche d'un compte fermé")))
    chk("Livreur sans compte : sa propre ligne", "Traiteur Ndella" in await case(w, "xCheikh Transport|2026-12-23"))
    chk("Livraison faite : montrée terminée au jour de la remise", await w.locator("[data-pl='livr:6:2026-12-21'].fait").count() == 1)
    chk("Aucun montant", "777" not in t); chk("Livraison sans date signalée", "1 livraison sans date prévue" in t)
    chk("Rappel quotidien répété sur les jours à venir, pas sur les jours passés", [("Compter la caisse" in await case(w, f"u1|2026-12-{d}")) for d in range(21, 28)] == [False] + [True] * 6)
    a = await w.inner_text(".pl-al"); chk("Travail confié à une personne absente : signalé", a.count("Fatou Diop") == 2 and "Compter les cartons" in a and "Étiqueter les palettes" in a, a)
    await w.click(".pl-al [data-pl] >> nth=0"); chk("… et la tâche s'ouvre depuis l'alerte", (await w.input_value("#tk-title")).startswith("Compter")); await fermer(w)
    await w.click("[data-pl-r=u5]"); m = await modale(w); chk("Retards d'avant cette semaine", "Clinique du Cap" in m and "Ranger" not in m, m); await w.click(".pl-fr [data-pl]"); m = await modale(w); chk("Fiche d'une livraison : client, adresse, livreur, lecture seule", all(x in m for x in ("Clinique du Cap", "Rue 12", "Ibrahima Fall", "Échec", "Gestion")) and await w.locator(".modal input, .modal select").count() == 0, m); await fermer(w)
    # déplacer (écran assez haut pour que les deux cases soient visibles)
    await w.set_viewport_size({"width": 1440, "height": 1300}); await w.wait_for_timeout(300)
    await w.drag_and_drop(puce("d6", "2026-12-24"), "[data-pl-c='u2|2026-12-25']"); await w.wait_for_timeout(400); x = await tache(w, "d6")
    chk("Glisser : nouvelle date, nouvelle personne, noté dans l'historique", x[:2] == ["2026-12-25", 2] and x[2] >= 1 and "Étiqueter" in await case(w, "u2|2026-12-25"), str(x)); chk("Message clair, avec Annuler", "Tâche confiée à Awa Sarr, vendredi 25" in await w.inner_text("#toast"), await w.inner_text("#toast"))
    await w.click(".pl-ann"); await w.wait_for_timeout(400); chk("Annuler remet la tâche en place", (await tache(w, "d6"))[:2] == ["2026-12-24", 4])
    await w.drag_and_drop(puce("d7", "2026-12-24"), "[data-pl-c='u4|2026-12-24']"); await w.wait_for_timeout(400); chk("Vers une personne absente : on prévient", "absence ce jour-là" in await w.inner_text("#toast")); await w.click(".pl-ann"); await w.wait_for_timeout(300)
    n = await tache(w, "d7"); await w.drag_and_drop(puce("d7", "2026-12-24"), "[data-pl-c='xCheikh Transport|2026-12-24']"); await w.wait_for_timeout(300); chk("Vers un livreur sans compte : refusé et expliqué", await tache(w, "d7") == n and "pas de compte" in await w.inner_text("#toast"), str(await tache(w, "d7")) + str(n) + await w.inner_text("#toast"))
    await w.evaluate("()=>{ window.__fsRefus=()=>true; }"); await w.drag_and_drop(puce("d7", "2026-12-24"), "[data-pl-c='u3|2026-12-25']"); await w.wait_for_timeout(300); chk("Écriture refusée : dit clairement, la tâche reste à sa place", "non enregistré" in await w.inner_text("#toast") and "Vérifier le camion" in await case(w, "u3|2026-12-24")); await w.evaluate("()=>{ window.__fsRefus=null; }")
    chk("Une livraison ne se glisse pas", await w.locator(".pl-e.livr[draggable]").count() == 0)
    r = await w.evaluate("""async()=>{ const b=document.querySelector(".pl-e[data-pl='task:d7:2026-12-24']"), dt=new DataTransfer(); b.dispatchEvent(new DragEvent('dragstart',{bubbles:true,dataTransfer:dt})); await wsUpdate('ws_tasks','d0',{title:'Titre changé'}); await new Promise(f=>setTimeout(f,300)); const reste=b.isConnected; b.dispatchEvent(new DragEvent('dragend',{bubbles:true})); return [reste, document.getElementById('content').textContent.includes('Titre changé')]; }"""); chk("Mise à jour d'un collègue pendant un glisser : elle attend la fin du geste", r == [True, True], str(r))
    await w.focus(puce("d7", "2026-12-24")); await w.keyboard.press("Enter"); chk("Au clavier : Entrée ouvre la tâche", await w.input_value("#tk-title") == "Vérifier le camion"); await fermer(w)
    # créer
    await w.click("[data-pl-c='u3|2026-12-26']"); chk("Case vide : nouvelle tâche déjà datée et confiée", await w.input_value("#tk-due") == "2026-12-26" and await w.input_value("#tk-assignee") == "3")
    await w.fill("#tk-title", "Laver <b>le</b> camion"); await w.click("#tk-save"); await w.wait_for_timeout(300); chk("… créée au bon endroit, texte neutralisé", "Laver <b>le</b> camion" in await case(w, "u3|2026-12-26"))
    # filtres, mois
    await w.click("[data-pl-f=livr]"); chk("Filtre : livraisons masquées", await w.locator(".pl-e.livr").count() == 0 and "sans date prévue" not in await texte(w)); await w.click("[data-pl-f=livr]")
    await w.click("#pl-moi"); chk("« Moi » : ma ligne seule", await w.locator(".pl-t tbody tr").count() == 1); await w.click("#pl-tous")
    await w.click("#pl-suiv"); t = await texte(w); chk("Semaine suivante, à cheval sur deux années", "28 décembre 2026 au 3 janvier 2027" in t, t[:200]); await w.click("#pl-auj"); chk("Aujourd'hui ramène à la semaine en cours", "Semaine du 21" in await texte(w))
    await w.click("#pl-mois"); chk("Mois : même contenu", "Décembre 2026" in await texte(w) and await w.locator(".cal-cell .cal-ev.livr").count() >= 1); await w.click("#pl-suiv"); await w.click("#pl-suiv"); chk("Mois suivant, deux fois", "Février 2027" in await texte(w))
    await w.click("[data-pl-m='2027-02-10']"); chk("Un jour du mois ouvre sa semaine", "Semaine du 8 au 14 février 2027" in await texte(w)); await w.click("#pl-auj")
    # Gestion change une livraison
    await w.evaluate("()=>{ const f=JSON.parse(localStorage.getItem('__fakefs__')), O=JSON.parse(f.erp_shards['orders.0'].items); O[0].dlv.planned='2026-12-25'; f.erp_shards['orders.0'].items=JSON.stringify(O); localStorage.setItem('__fakefs__',JSON.stringify(f)); return loadGestion().then(()=>renderMain()); }"); chk("Date changée dans Gestion : la livraison suit", "Hôtel Savana" in await case(w, "u3|2026-12-25"))
    await w.set_viewport_size({"width": 900, "height": 900}); await w.wait_for_timeout(500); chk("Petite tablette : un jour à la fois, sans débordement", await w.locator(".pl-j button").count() == 7 and await w.locator(".pl-t").count() == 0 and await w.locator("#pl-new").count() == 1 and await w.evaluate("()=>document.documentElement.scrollWidth<=innerWidth")); await w.set_viewport_size({"width": 1100, "height": 900}); await w.wait_for_timeout(500); chk("Écran plus large : le tableau revient", await w.locator(".pl-t").count() == 1)
    for th in ("light", "dark"):
        for v in ("semaine", "mois"):
            await w.evaluate(f"()=>{{ theme='{th}'; applyTheme(); document.getElementById('pl-{v}').click(); }}"); await w.wait_for_timeout(200); f = (await w.evaluate(C))["fails"]; chk(f"Contraste, {v}, thème {th}", not f, str(f[:4]))
    await b.close()

async def droits(pw, log):
    b, w = await poste(pw, log, "awa"); t = await texte(w)
    chk("Employée : absence visible, motif et demande en attente cachés", "Absent" in await case(w, "u4|2026-12-23") and "Maladie" not in t and "motif secret" not in t and "Congé demandé" not in t)
    chk("Employée : ses rappels, jamais ceux d'un autre", "Rappel secret Awa" in t and "Compter la caisse" not in t); chk("Employée : aucun montant en mémoire ni à l'écran", "777" not in t and not await w.evaluate("()=>JSON.stringify(gestionState.orders).includes('777000')"))
    titres = await w.evaluate("()=>[...document.querySelectorAll('#content [title]')].map(x=>x.title).join(' ')"); chk("… ni dans les infobulles", "Maladie" not in titres and "777" not in titres)
    await entrer(w, "ibrahima"); t = await texte(w); chk("Intéressé : voit sa propre demande en attente", "Congé demandé" in await case(w, "u5|2026-12-24") and "Rappel secret" not in t and "Compter la caisse" not in t)
    await entrer(w, "ablaye"); t = await texte(w); chk("Administrateur : motif et demandes visibles, pas les rappels des autres", "Maladie" in t and "Congé demandé" in t and "Rappel secret" not in t); await b.close()

async def telephone(pw, log):
    b, w = await poste(pw, log, "ablaye", True); t = await texte(w)
    chk("Téléphone : aujourd'hui ouvert, rangé par personne", "Mardi 22 décembre" in t and "Appeler le transitaire" in t and "Hôtel Savana" in t and "Vérifier le camion" not in t); chk("Téléphone : retards du jour", await w.locator(".pl-ret .ln").count() == 3, t[-400:])
    await w.locator("[data-pl-j='2026-12-24']").tap(); await w.wait_for_timeout(200); t = await texte(w); chk("Téléphone : un autre jour d'un toucher, absence signalée", "Jeudi 24 décembre" in t and "Vérifier le camion" in t and "Fatou Diop, absence" in t)
    await w.locator("#pl-new").tap(); chk("Téléphone : nouvelle tâche au jour choisi", await w.input_value("#tk-due") == "2026-12-24"); await fermer(w)
    await w.locator("[data-pl='task:d7:2026-12-24']").tap(); await w.fill("#tk-due", "2026-12-26"); await w.locator("#tk-save").tap(); await w.wait_for_timeout(300); chk("Téléphone : changer la date dans la fiche déplace la tâche", "Vérifier le camion" not in await texte(w) and (await tache(w, "d7"))[0] == "2026-12-26")
    await w.locator("#pl-moi").tap(); await w.wait_for_timeout(150); chk("Téléphone : « Moi »", await w.locator(".pl-g h4").count() == 1); await w.locator("#pl-tous").tap()
    for l in (360, 390):
        await w.set_viewport_size({"width": l, "height": 800})
        for v in ("semaine", "mois"):
            await w.evaluate(f"()=>document.getElementById('pl-{v}').click()"); await w.wait_for_timeout(200); f = (await w.evaluate(C))["fails"]
            r = await w.evaluate("()=>[document.documentElement.scrollWidth<=innerWidth, Math.min(...[...document.querySelectorAll('.pl-h button,.pl-j button,.pl-f button,.pl-jt button')].map(x=>x.offsetHeight))]"); chk(f"Téléphone {l} px, {v} : pas de débordement, boutons faciles à toucher, contraste", r[0] and r[1] >= 38 and not f, f"{r} {f[:3]}")
    await b.close()

async def main():
    serve(); log = Log()
    async with async_playwright() as pw: await asyncio.gather(*(f(pw, log) for f in (semaine, droits, telephone)))
    err = [x for x in log.items if x[1] == "pageerror"]; chk("Aucune erreur JavaScript", not err, str(err[:3]))
    print(f"\n{sum(1 for _, o in R if o)}/{len(R)} réussis"); sys.exit(0 if all(o for _, o in R) else 1)

asyncio.run(main())
