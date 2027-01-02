"""Workspace — point d'équipe : mot du matin, réunion suivie en direct sur plusieurs écrans, blocage confié, décision, compte rendu,
résumé du mois, reprise d'un document vieux de deux semaines, droits, téléphone. Faux Firebase, horloge fixée."""
import asyncio, sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from harness import *
R = []
def chk(n, ok, d=""): R.append((n, bool(ok))); print("OK  " if ok else "FAIL", n, ("" if ok else d))
C = open(AUD / "contrast.js", encoding="utf-8").read()
JEU = r"""()=>{ if(localStorage.getItem('__fakefs__')) return;
 const J=n=>new Date(Date.parse("2027-01-04T08:00:00Z")+n*86400000).toISOString().slice(0,10), H=(n,h)=>J(n)+'T'+h+':00.000Z';
 const us=[[1,'Ablaye','ablaye','admin'],[2,'Awa Sarr','awa','staff'],[3,'Moussa Ndiaye','moussa','staff'],[4,'Fatou Diop','fatou','staff'],[5,'Ibrahima Fall','ibrahima','staff']].map(([id,name,login,role])=>({id,name,login,role,perms:{},active:true,authUid:'u'+id}));
 const D=(...a)=>Object.fromEntries(a.map((x,i)=>['d'+i,{id:'d'+i,created:H(-5,'09:00'),...x}]));
 const C=['Hôtel Savana','Teranga Food','Clinique du Cap','Traiteur Ndella'].map((name,i)=>({id:i+1,name,zone:'Plateau',address:'Rue '+i,phone:'77000000'+i}));
 const o=(id,c,planned,driver,state,x)=>({id,num:'CMD-00'+(40+id),date:J(-4),clientId:c,status:'pending',delivered:false,lines:[{productId:1,name:'Gobelet',price:777000,qty:10}],payments:[],dlv:{state,planned,driver},...x});
 const O=[o(1,1,J(0),'Moussa Ndiaye','expediee',{dueDate:J(-2)}),o(2,2,J(-1),'Moussa Ndiaye','preparee'),o(3,3,J(0),'','a_preparer'),o(6,4,J(-1),'Moussa Ndiaye','livree',{delivered:true,deliveredDate:J(-1),status:'delivered'})];
 const T=(title,assignee,due,x)=>({title,assignee,due,priority:'low',status:'todo',creator:1,subtasks:[],comments:[],desc:'',linkOrder:'',...x});
 const m=(promis,bloque,aide)=>({promis,bloque:bloque||'',aide:aide||0,at:H(-3,'08:00')});
 const slot=k=>'point-'+(Math.round(Date.parse(k+'T12:00:00Z')/86400000)%14), arch={}; [[3,4],[5,6],[4,6],[6,6],[5,7],[7,8],[6,7]].forEach(([tenus,total],i)=>{ const k='2026-12-'+String([21,22,23,24,28,29,30][i]); arch[k]={mots:[1,2,3,4],blocages:i===6?[{u:4,t:'Étagère cassée au dépôt'}]:[],suites:i===6?[{t:'Réparer l\'étagère',qui:5,due:'2026-12-31',de:4}]:[],decisions:i===6?['Livrer Almadies le matin seulement']:[],presents:[1,2,3],bravos:i,debut:k+'T08:30:00.000Z',fin:k+'T08:3'+(5+i%4)+':00.000Z',par:1,tenus,total}; });
 const P={id:slot(J(-3)),type:'point',jour:J(-3),statut:'fini',debut:H(-3,'08:30'),fin:H(-3,'08:37'),created:H(-3,'00:00'),author:1,direct:{par:1,etape:'suites',ordre:[1,2,3,4,5]},presents:{},suites:{},decisions:{},bravos:{},mots:{1:m([{k:'task',id:'d3'}]),2:m([{k:'task',id:'d1'},{k:'task',id:'d8'},{k:'libre',t:'Appeler la clinique'}]),3:m([{k:'livr',id:'6',t:'Livrer Traiteur Ndella (CMD-0046)'},{k:'livr',id:'2',t:'Livrer Teranga Food (CMD-0042)'}]),4:m([{k:'task',id:'d4'}])}};
 localStorage.setItem('__fakefs__',JSON.stringify({erp:{meta:{rev:1,core:JSON.stringify({users:us,objectives:{}})}},erp_shards:{'orders.0':{items:JSON.stringify(O)},'clients.0':{items:JSON.stringify(C)},'products.0':{items:JSON.stringify([{id:1,name:'Gobelet carton 25cl',price:777000,cost:1,stock:0,alert:5}])}},
 staff:Object.fromEntries(us.map(u=>['u'+u.id,{userId:u.id,role:u.role,active:true,name:u.name,perms:{}}])),staff_directory:Object.fromEntries(us.map(u=>[u.login,{email:u.login+'@staff.distrivia.app'}])),
 ws_tasks:{'auto-reglages':{id:'auto-reglages',auto:{reglages:{livraison:{on:false},paiement:{on:false},stock:{on:false},message:{on:false},litige:{on:false}}}},...D(T('Appeler le transitaire',1,J(0),{priority:'high'}),T('Relire les fiches produits',2,J(-3),{status:'done',doneAt:H(-2,'15:00'),doneBy:2}),T('Envoyer le devis à la clinique',2,J(0)),T('Payer la douane',1,J(-3),{status:'done',doneAt:H(-1,'11:00'),doneBy:1}),T('Compter les cartons de l\'allée A',4,J(-1)),T('Préparer les échantillons Teranga',2,J(2)),T('Ranger le dépôt',4,J(0)),T('Vérifier le camion',3,J(0)),T('Relancer Hôtel Savana pour son paiement',1,J(-2),{auto:{regle:'paiement',cles:['pay:1'],clos:[]}}))},
 ws_leave:D({user:5,from:J(-1),to:J(2),type:'Congé annuel',status:'approved'}),
 ws_announcements:{[P.id]:P,'point-archive-2026-12':{id:'point-archive-2026-12',type:'point-archive',mois:'2026-12',created:'2026-12-01T00:00:00.000Z',jours:arch}},ws_messages:{}}));
 localStorage.setItem('__fakeauth__',JSON.stringify(Object.fromEntries(us.map(u=>[u.login+'@staff.distrivia.app',{uid:'u'+u.id,pass:'essai1234',verified:true,name:u.name}])))); }"""
LOGIN = {1: "ablaye", 2: "awa", 3: "moussa", 4: "fatou", 5: "ibrahima"}
async def page(ctx, log, nom="poste"):
    w = await ctx.new_page(); log.attach(w, nom); await w.clock.install(time="2027-01-04T08:00:00Z"); await w.goto(url("workspace")); return w
PRET = "()=>session && gestionState && gestionState.orders && wsTasks.length && wsAnnouncements.length && wsLeave.length"
async def entrer(w, id):
    if await w.locator("#lg-login").count() == 0 and await w.evaluate("()=>!!session"): await w.evaluate("()=>logout()")
    await w.wait_for_selector("#lg-login"); await w.fill("#lg-login", LOGIN[id]); await w.fill("#lg-pass", "essai1234"); await w.click("#lg-go"); await w.wait_for_function(PRET, timeout=15000); await w.wait_for_timeout(300)
async def jouer(w, id):      # un autre employé sur un second écran : la connexion simulée est commune aux onglets
    await w.wait_for_function(PRET, timeout=15000); await w.evaluate("i=>{ const u=userById(i); Object.assign(session,{userId:i,name:u.name,role:u.role,fiche:{role:u.role,perms:{}},droits:{perms:{}}}); gestionState=filtrerGestion(gestionState); TA.refiltrer(); PE.oublier(); render(); }", id); await w.wait_for_timeout(200)
base = lambda w, c: w.evaluate("c=>JSON.parse(localStorage.getItem('__fakefs__'))[c]", c)
async def point(w): return next((x for x in (await base(w, "ws_announcements")).values() if x.get("type") == "point" and x["jour"] == "2027-01-04"), None)
texte = lambda w, s="#content": w.evaluate("s=>{ const x=document.querySelector(s); return x?x.textContent:''; }", s)
PHOTOS = os.environ.get("DISTRIVIA_PHOTOS")
async def photo(w, n):
    if PHOTOS: await w.wait_for_timeout(450); await w.screenshot(path=f"{PHOTOS}/{n}.png")
async def until(w, f, t=6000):
    try: await w.wait_for_function(f, timeout=t); return True
    except Exception: return False
ETAPE = "k=>{ const p=PE.duJour(); return p && p.direct && p.direct.etape===k; }"

async def reunion(pw, log):
    b, ctx = await new_ctx(pw, un_processus=True); await ctx.add_init_script(f"({JEU})()"); w = await page(ctx, log, "ablaye"); await entrer(w, 1)
    chk("Accueil : invitation à écrire son mot", "Écrire mon mot" in await texte(w, ".pe-pa")); chk("Menu : toutes les entrées tiennent à 900 px de haut", await w.evaluate("()=>{ const n=document.querySelector('.sb-nav'); return n.scrollHeight<=n.clientHeight; }"), str(await w.evaluate("()=>{ const n=document.querySelector('.sb-nav'); return [n.scrollHeight,n.clientHeight]; }")))
    await w.click("#pe-pa"); t = await texte(w); chk("Mon mot : tâches du jour et en retard déjà choisies, tâche finie rappelée", await w.locator(".pe-choix [aria-pressed=true]").count() == 2 and "Payer la douane" in await texte(w, ".pe-faits"), t[:500])
    chk("Personne en congé : pas attendue", "Personne n'a encore" in t and await w.locator(".pe-eq .abs").count() == 1)
    await w.fill("#pe-libre", "Voir <b>le</b> bailleur"); await w.press("#pe-libre", "Enter"); await w.fill("#pe-bloque", "Le transitaire ne répond plus")
    await w.evaluate("()=>wsUpdate('ws_tasks','d5',{title:'Préparer les échantillons'})"); await w.wait_for_timeout(300); chk("Un collègue change une tâche pendant la saisie : rien n'est perdu", await w.input_value("#pe-bloque") == "Le transitaire ne répond plus" and await w.locator(".pe-choix [aria-pressed=true]").count() == 3)
    a = await page(ctx, log, "awa"); await jouer(a, 2); await a.evaluate("()=>goView('point')"); chk("Employée : ses tâches et pas celles des autres", "Envoyer le devis" in await texte(a, ".pe-mot") and "transitaire" not in await texte(a, ".pe-mot"))
    await photo(w, "mot")
    await asyncio.gather(w.click("#pe-pret"), a.click("#pe-pret")); await until(w, "()=>Object.keys((PE.duJour()||{}).mots||{}).length===2"); p = await point(w); chk("Deux mots envoyés en même temps : gardés tous les deux", p and sorted(p["mots"]) == ["1", "2"], str(p))
    chk("Une tâche n'enregistre que son identifiant", {"k": "task", "id": "d8"} in p["mots"]["1"]["promis"] and "paiement" not in json.dumps(p)); t = await texte(a); chk("Tâche de paiement : titre caché à qui n'a pas le droit", "Tâche réservée" in t and "pour son paiement" not in t); chk("Texte libre neutralisé", "Voir <b>le</b> bailleur" in t)
    await until(a, "()=>!!document.querySelector('#pe-mod')"); await a.evaluate("()=>goView('tasks')")
    # en direct
    await w.click("#pe-lancer"); await w.wait_for_selector("#pe-scene .pe-n"); t = await texte(w, "#pe-scene"); chk("Ouverture : engagements tenus, livraisons, alertes, congés", all(x in t for x in ("3/7", "1livraison terminée", "2tâches terminées", "2 livraisons prévues", "1 livraison en retard", "Gobelet carton", "Ibrahima Fall", "1er janvier")), t)
    chk("Aucun montant", "777" not in t); chk("Les autres sont prévenus sur tous les écrans", await until(a, "()=>!!document.querySelector('#pe-past')")); await a.click("#pe-past"); await a.wait_for_selector("#pe-scene .pe-n"); chk("Elle suit, sans commander", await a.locator("#pe-suiv").count() == 0 and "Ablaye mène" in await texte(a, ".pe-pied")); chk("Présents des deux côtés", await until(w, "()=>document.querySelectorAll('.pe-top .avatar').length===2"))
    await w.keyboard.press("ArrowRight"); o = (await point(w))["direct"]["ordre"]; chk("Ordre : ceux qui ont écrit d'abord, sans la personne en congé", set(o[:2]) == {1, 2} and 5 not in o and len(o) == 4, str(o)); k1 = f"p{o[0]}"
    chk("Flèche du clavier : tous les écrans avancent", await until(a, f"()=>({ETAPE})('{k1}') && !!document.querySelector('#pe-temps')"))
    await w.click("[data-pe-e=p1]"); await until(a, f"()=>({ETAPE})('p1')"); await a.wait_for_selector("#pe-bravo"); t = await texte(a, "#pe-scene"); chk("Scène d'une personne : promis, aujourd'hui, blocage", all(x in t for x in ("Promis la dernière fois", "Payer la douane", "Voir <b>le</b> bailleur", "ne répond plus", "Tâche réservée")), t); chk("« À vous » chez la personne qui parle", "À vous, Ablaye" in await texte(w, ".pe-p"))
    await a.click("#pe-bravo"); chk("Bravo reçu en direct", await until(w, "()=>document.querySelector('.pe-pl') && /1/.test(document.querySelector('.pe-br').textContent)"))
    await w.clock.run_for(75000); chk("Temps dépassé : annoncé sans couper", "de plus" in await texte(w, "#pe-temps"), await texte(w, "#pe-temps"))
    await w.click("[data-pe-cf='1']"); await w.fill("#pe-ft", "Joindre le transitaire"); await w.select_option("#pe-fq", "3"); await a.wait_for_timeout(1300); await a.click("#pe-bravo"); await w.wait_for_timeout(400); chk("Saisie gardée quand un autre écran bouge", await w.input_value("#pe-ft") == "Joindre le transitaire" and await w.input_value("#pe-fq") == "3")
    await w.evaluate("()=>{ document.getElementById('pe-fo').click(); document.getElementById('pe-fo').__cooldown=false; document.getElementById('pe-fo').click(); }"); chk("Blocage confié : visible partout", await until(a, "()=>/Confié à Moussa Ndiaye/.test(document.querySelector('#pe-scene').textContent)")); T = [x for x in (await base(w, "ws_tasks")).values() if x.get("title") == "Joindre le transitaire"]; chk("… une seule tâche créée, pour la bonne personne", len(T) == 1 and T[0]["assignee"] == 3 and T[0]["due"] == "2027-01-04", str(T))
    await photo(w, "confie"); await a.click("#pe-main"); chk("Prendre la main", await until(w, "()=>!!document.querySelector('#pe-main')") and await until(a, "()=>!!document.querySelector('#pe-suiv')")); await a.click("[data-pe-e=suites]"); await until(a, "()=>!!document.querySelector('#pe-dt')"); await a.fill("#pe-dt", "Livrer Mbour le mardi"); await a.press("#pe-dt", "Enter"); chk("Décision notée et vue par tous", await until(w, "()=>/Livrer Mbour le mardi/.test(document.querySelector('#pe-scene').textContent)")); chk("… et rangée au registre", any(x.get("type") == "decision" and x["title"] == "Livrer Mbour le mardi" for x in (await base(w, "ws_announcements")).values()))
    await photo(a, "suites"); f = (await a.evaluate(C))["fails"]; chk("Contraste de la scène", not f, str(f[:4]))
    await a.click("#pe-fin"); chk("Fin : la scène se ferme partout, le compte rendu s'ouvre", await until(w, "()=>!document.querySelector('#pe-scene') && !!document.querySelector('.pe-cr')") and await until(a, "()=>!!document.querySelector('.pe-cr')")); t = await texte(w, ".pe-cr"); chk("Compte rendu : décidé, confié, engagements", all(x in t for x in ("Livrer Mbour le mardi", "Joindre le transitaire", "Moussa Ndiaye", "3 engagements tenus sur 7")), t); chk("Blocage réglé : pas répété", "ne répond plus" not in t, t)
    await photo(w, "compte-rendu"); A = (await base(w, "ws_announcements"))["point-archive-2027-01"]["jours"]["2027-01-04"]; chk("Résumé du mois écrit, sans titre de tâche", A["tenus"] == 3 and A["total"] == 7 and "Relancer" not in json.dumps(A), str(A))
    await w.click("#pe-envoi"); await until(w, "()=>/Envoyé/.test((document.querySelector('#pe-envoi')||{}).textContent)"); M = [m for m in (await base(w, "ws_messages")).values() if m.get("channel") == "general"]; chk("Envoyé une fois dans #général", len(M) == 1 and "Décidé :" in M[0]["text"], str(M)); chk("… et impossible à renvoyer", await w.locator("#pe-envoi[disabled]").count() == 1)
    await w.bring_to_front()          # un onglet caché n'achève pas ses transitions de couleur
    for th in ("light", "dark"):
        await w.evaluate(f"()=>{{ theme='{th}'; applyTheme(); }}"); await w.wait_for_timeout(500); f = (await w.evaluate(C))["fails"]; chk(f"Contraste de l'écran, thème {th}", not f, str(f[:4]))
    await w.click("#pe-rouvrir"); await w.click("#cf-ok"); chk("Rouvrir un point terminé par erreur", await until(w, "()=>!!document.querySelector('#pe-scene') && PE.duJour().statut==='direct'")); await w.keyboard.press("Escape"); chk("Échap quitte l'écran, le point continue", await w.locator("#pe-scene").count() == 0 and (await point(w))["statut"] == "direct"); await b.close()

async def reprise(pw, log):
    b, ctx = await new_ctx(pw); await ctx.add_init_script(f"({JEU})()"); w = await page(ctx, log, "reprise"); await entrer(w, 2)
    await w.evaluate("()=>goView('point')"); chk("Engagement libre d'hier : à cocher à la main", await w.locator("[data-pe-h]").count() == 1); await w.click("[data-pe-h]"); chk("… coché et gardé", await until(w, "()=>!!document.querySelector('[data-pe-h][aria-pressed=true]')"))
    await w.evaluate("""()=>{ const f=JSON.parse(localStorage.getItem('__fakefs__')), id='point-'+(Math.round(Date.parse('2027-01-04T12:00:00Z')/86400000)%14); f.ws_announcements[id]={id,type:'point',jour:'2026-12-21',statut:'ouvert',mots:{4:{promis:[],bloque:'Vieux blocage',aide:0}}}; f.ws_announcements['point-archive-2026-12'].jours={}; localStorage.setItem('__fakefs__',JSON.stringify(f)); }"""); await w.click("#pe-pret"); await until(w, "()=>!!document.querySelector('#pe-mod')"); p = await point(w); X = await base(w, "ws_announcements")
    chk("Document repris après deux semaines : l'ancien jour est résumé, rien ne se mélange", list(p["mots"]) == ["2"] and X["point-archive-2026-12"]["jours"]["2026-12-21"]["blocages"] == [{"u": 4, "t": "Vieux blocage"}], str(p))
    await w.click("#pe-mod"); await w.fill("#pe-bloque", "Texte à ne pas perdre"); await w.evaluate("()=>{ window.__tx=fdb.runTransaction; fdb.runTransaction=()=>Promise.reject({code:'unavailable'}); }"); await w.click("#pe-pret"); await w.wait_for_timeout(300); chk("Réseau coupé : dit clairement, la saisie reste", "pas encore enregistré" in await w.inner_text("#toast") and await w.input_value("#pe-bloque") == "Texte à ne pas perdre"); await b.close()

async def telephone(pw, log):
    b, ctx = await new_ctx(pw, True); await ctx.add_init_script(f"({JEU})()"); w = await page(ctx, log, "téléphone"); await entrer(w, 3); await w.locator("#pe-pa").tap(); await w.wait_for_timeout(200)
    chk("Téléphone : livraisons du livreur proposées et choisies", await w.locator(".pe-choix [aria-pressed=true]").count() == 3 and "Hôtel Savana" in await texte(w, ".pe-choix")); await w.fill("#pe-bloque", "Il manque quatre cartons de gobelets"); await w.select_option("#pe-aide", "4"); await photo(w, "tel-mot"); await w.locator("#pe-pret").tap(); await until(w, "()=>!!document.querySelector('#pe-mod')")
    large = "()=>document.documentElement.scrollWidth<=innerWidth"; chk("Téléphone : sans débordement", await w.evaluate(large)); await w.locator("#pe-lancer").tap(); await w.wait_for_selector("#pe-scene .pe-n")
    await w.locator("#pe-suiv").tap(); await w.wait_for_selector("#pe-temps"); await photo(w, "tel-scene"); await w.locator("[data-pe-cf]").tap(); z = await w.evaluate("()=>{ const s=document.querySelector('.pe-m'), B=[...document.querySelectorAll('#pe-scene button:not([hidden]),#pe-scene input,#pe-scene select')].filter(x=>x.offsetParent && !x.closest('.pe-fil')); return [s.scrollWidth<=s.clientWidth, B.filter(x=>x.getBoundingClientRect().height<40).map(x=>x.id)]; }"); chk("Téléphone : scène sans débordement, boutons d'au moins 40 px", z[0] and not z[1], str(z)); chk("Téléphone : la personne qui peut aider est proposée", await w.input_value("#pe-fq") == "4"); await b.close()

async def main():
    serve(); log = Log()
    async with async_playwright() as pw: await reunion(pw, log); await reprise(pw, log); await telephone(pw, log)
    E = [i for i in log.items if i[1] == "pageerror"]; chk("Aucune erreur de page", not E, str(E[:3]))
    k = sum(1 for _, o in R if not o); print(f"\n{len(R)-k}/{len(R)} contrôles réussis"); sys.exit(1 if k else 0)
asyncio.run(main())
