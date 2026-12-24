"""Gestion — projets partagés avec le Workspace : mêmes documents, liens avec commandes et clients, droits, historique,
saisie conservée, écriture refusée ou hors connexion, téléphone. Base isolée (faux Firebase), les deux applications ouvertes ensemble.
DISTRIVIA_SHOTS=dossier pour enregistrer des captures."""
import asyncio, sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from harness import *
R = []; SHOTS = os.environ.get("DISTRIVIA_SHOTS")
def chk(n, ok, d=""): R.append((n, bool(ok))); print("OK  " if ok else "FAIL", n, ("" if ok else d))
BASE = """()=>{ if(localStorage.getItem('__fakefs__')) return;
  const us=[[1,'Ablaye Mbow','ablaye','admin',{}],[2,'Awa <b>Sarr</b>','awa','staff',{}],[3,'Moussa Ndiaye','moussa','staff',{orders_create:true}]].map(([id,name,login,role,perms])=>({id,name,login,role,perms,active:true,authUid:'u'+id}));
  const J=n=>new Date(Date.now()+n*86400000).toISOString(), j=n=>J(n).slice(0,10), t=(id,title,o)=>[id,Object.assign({id,title,desc:'',assignee:1,creator:1,priority:'low',due:'',linkOrder:'',projet:'p1',status:'todo',subtasks:[],comments:[],created:J(-6)},o)];
  const cde=(id,num,clientId,qty,d)=>({id,num,clientId,date:j(d),status:'pending',delivered:false,payMode:'comptant',payments:[],lines:[{productId:50,qty,price:5000}]});
  localStorage.setItem('__fakefs__',JSON.stringify({ erp:{meta:{schema:2,rev:1,core:JSON.stringify({seq:500,users:us,objectives:{},logs:[]}),shards:{'orders.4':1,'clients.2':1,'products.5':1}}},
    erp_shards:{'orders.4':{rev:1,items:JSON.stringify([cde(201,'CMD-0201',101,10,-3),cde(202,'CMD-0202',102,4,-1),cde(203,'CMD-0203',101,2,0)])},'clients.2':{rev:1,items:JSON.stringify([{id:101,name:'Hôtel <i>Azur</i>',type:'Hôtel',zone:'Ngor'},{id:102,name:'Teranga Food',type:'Restaurant / fast-food',zone:'Plateau'}])},'products.5':{rev:1,items:JSON.stringify([{id:50,name:'Gobelet carton',family:'Restauration & take-away',price:5000,cost:3000,stock:90,alert:5}])}},
    staff:Object.fromEntries(us.map(u=>['u'+u.id,{userId:u.id,role:u.role,active:true,name:u.name,perms:u.perms}])), staff_directory:Object.fromEntries(us.map(u=>[u.login,{email:u.login+'@staff.distrivia.app'}])),
    ws_announcements:{ a1:{id:'a1',title:'Fermeture jeudi',body:'',author:1,created:J(-9)}, p1:{id:'p1',type:'projet',title:'Ouverture Hôtel <i>Azur</i>',desc:'Équiper le restaurant avant la réouverture.',lead:1,author:1,due:j(12),status:'actif',created:J(-6)}, p2:{id:'p2',type:'projet',title:'Inventaire de décembre',desc:'',lead:3,author:3,due:j(-1),status:'actif',created:J(-8)} },
    ws_tasks:Object.fromEntries([t('t1','Envoyer le devis',{status:'done',doneAt:J(-2),doneBy:1}),t('t2','Préparer les échantillons',{assignee:3,due:j(-1),priority:'high'}),t('t3','Livrer la première commande',{assignee:2,due:j(5),linkOrder:'CMD-0201'}),t('t4','Relancer un impayé',{auto:{regle:'paiement',cles:['pay:101'],clos:[],manuel:true}}),t('t5','Tâche ignorée',{auto:{regle:'stock',cles:['stk:50'],clos:[],ignore:true}}),t('t6','Compter les cartons',{projet:'p2',assignee:3}),t('t7','Hors projet',{projet:''})]) }));
  localStorage.setItem('__fakeauth__',JSON.stringify(Object.fromEntries(us.map(u=>[u.login+'@staff.distrivia.app',{uid:'u'+u.id,pass:'essai1234',verified:true,name:u.name}])))); }"""
async def gestion(ctx, log, login, tag=""):
    g = await ctx.new_page(); g.set_default_timeout(8000); log.attach(g, "gestion-" + login + tag); await g.goto(url("gestion")); await g.wait_for_selector("#sl-go", timeout=20000)
    await g.fill("#sl-id", login); await g.fill("#sl-pass", "essai1234"); await g.click("#sl-go"); await g.wait_for_function("()=>session && me() && S.orders.length===3", timeout=20000); await g.wait_for_timeout(500); return g
async def workspace(ctx, log, login):
    w = await ctx.new_page(); log.attach(w, "workspace-" + login); await w.goto(url("workspace")); await w.wait_for_timeout(500)
    if await w.locator("#lg-login").count(): await w.fill("#lg-login", login); await w.fill("#lg-pass", "essai1234"); await w.click("#lg-go")
    await w.wait_for_function("()=>session && gestionState && gestionState.orders && wsTasks.length", timeout=20000); return w
async def poste(pw, mobile=False):
    b, ctx = await new_ctx(pw, mobile); await ctx.add_init_script(f"({BASE})()"); return b, ctx
base = lambda w, c: w.evaluate("c=>(JSON.parse(localStorage.getItem('__fakefs__'))||{})[c]||{}", c)
texte = lambda w: w.evaluate("()=>document.getElementById('pj-zone').innerText")
modale = lambda w: w.evaluate("()=>document.getElementById('modal').innerText")
async def onglet(g): await g.evaluate("()=>{ exitRecord(); tab='projects'; render(); }"); await until(lambda: g.evaluate("()=>!!PJ.parId('p1') && !!document.querySelector('.pj-c')"), 5000)
async def fiche(g, i): await g.evaluate("i=>goRecord('project',i)", i); await until(lambda: g.evaluate("()=>!!document.querySelector('#pj-at,.pj-hi')"), 5000)
async def photo(g, nom, plein=True):
    if SHOTS: await g.bring_to_front(); await g.evaluate("()=>window.scrollTo(0,0)"); await g.wait_for_timeout(500); await g.screenshot(path=os.path.join(SHOTS, nom + ".png"), full_page=plein)

async def partage(pw, log):
    b, ctx = await poste(pw); g = await gestion(ctx, log, "ablaye"); w = await workspace(ctx, log, "ablaye")
    await g.click("nav [data-tab=projects]"); await until(lambda: g.evaluate("()=>!!document.querySelector('.pj-c')"), 5000); t = await texte(g)
    chk("Liste : les projets du Workspace, jamais une annonce", "Ouverture Hôtel <i>Azur</i>" in t and "Inventaire de décembre" in t and "Fermeture" not in t, t)
    a = await g.evaluate("()=>PJ.tous().map(p=>[p._id,PJ.bilan(p).n,PJ.bilan(p).fait,PJ.bilan(p).tard,PJ.bilan(p).pct])"); c = await w.evaluate("()=>PJ.tous().map(p=>[p._id,PJ.bilan(p).n,PJ.bilan(p).fait,PJ.bilan(p).tard,PJ.bilan(p).pct])"); chk("Avancement identique dans les deux applications", sorted(a) == sorted(c) and len(a) == 2, f"{a} {c}")
    src = open(os.path.join(ROOT, "distrivia-workspace", "suivi", "projets.js"), encoding="utf-8").read(); M = await g.evaluate("()=>Object.values(PJ.MODELES).flatMap(m=>[JSON.stringify(m.nom),...m.T.map(x=>JSON.stringify(x))])"); chk("Modèles identiques à ceux du Workspace", len(M) == 27 and all(x in src for x in M), str([x for x in M if x not in src]))
    await photo(g, "liste"); await g.click(".pj-c[data-id=p1]"); await g.wait_for_selector("#pj-at"); t = await texte(g)
    chk("Fiche : tâches, retard, étape liée à une commande, tâche ignorée absente", all(k in t for k in ["25 %", "Préparer les échantillons", "En retard", "CMD-0201", "Relancer un impayé"]) and "Tâche ignorée" not in t, t)
    # une tâche ajoutée ici arrive dans le Workspace, et inversement, sans perdre la saisie
    await g.fill("#pj-at", "Réserver le camion"); await g.select_option("#pj-aq", "3"); await g.press("#pj-at", "Enter"); ok = await until(lambda: w.evaluate("()=>PJ.taches('p1').some(t=>t.title==='Réserver le camion' && t.assignee===3 && t.creator===1)"), 5000); chk("Tâche ajoutée dans Gestion : visible dans le Workspace", ok)
    await g.wait_for_timeout(300); await g.fill("#pj-at", "Texte en cours"); await w.evaluate("()=>wsUpdate('ws_tasks','t2',{status:'done',doneAt:nowISO(),doneBy:3})"); ok = await until(lambda: g.evaluate("()=>PJ.bilan(PJ.parId('p1')).fait===2"), 5000); await g.wait_for_timeout(200)
    chk("Changement fait dans le Workspace : affiché en direct, saisie et curseur conservés", ok and await g.input_value("#pj-at") == "Texte en cours" and await g.evaluate("()=>document.activeElement.id") == "pj-at"); await g.evaluate("()=>render()"); chk("… et la saisie survit à un rafraîchissement complet de Gestion", await g.input_value("#pj-at") == "Texte en cours"); await g.fill("#pj-at", "")
    await g.check("[data-pj-fait=t3]"); ok = await until(lambda: w.evaluate("()=>{ const t=wsTasks.find(t=>t._id==='t3'); return t.status==='done' && t.doneBy===1 && !!t.doneAt; }"), 5000); h = (await base(g, "ws_tasks"))["t3"].get("hist"); chk("Cocher une tâche : terminée partout, avec son auteur", ok and h and h[-1]["txt"] == "Terminée" and h[-1]["by"] == 1, str(h))
    await w.evaluate("()=>wsUpdate('ws_tasks','t2',{desc:'Ajouté dans le Workspace'})"); await g.wait_for_timeout(300); await g.click("[data-pj=tache][data-id=t4]"); await g.fill("#pt-d", "2027-02-01"); await w.evaluate("()=>wsUpdate('ws_tasks','t4',{title:'Titre changé ailleurs'})"); await g.click("#pt-ok"); await g.wait_for_timeout(400); x = (await base(g, "ws_tasks"))["t4"]; chk("Modifier une tâche n'envoie que ce qui change", x["due"] == "2027-02-01" and x["title"] == "Titre changé ailleurs", str(x))
    # commandes et clients
    await g.click("[data-pj=choisir][data-c=commandes]"); await g.fill("#pj-q", "azur"); n = await g.locator("[data-lier]").count(); await g.click("[data-lier='201']"); await until(lambda: g.evaluate("()=>(PJ.parId('p1').commandes||[]).length===1"), 4000); await g.wait_for_timeout(200); t = await texte(g)
    chk("Rattacher une commande : recherche, montant et client affichés, nom neutralisé", n == 2 and "Hôtel <i>Azur</i>" in t and "par sa commande" in t and "50 000" in t.replace("\u202f", " ").replace("\u00a0", " "), t)
    await g.click("[data-pj=choisir][data-c=clients]"); await g.click("[data-lier='102']"); await until(lambda: g.evaluate("()=>(PJ.parId('p1').clients||[]).length===1"), 4000); await g.wait_for_timeout(200); await photo(g, "fiche")
    await g.click("#pj-zone .tablewrap [data-pj=commande]"); await g.wait_for_function("()=>route && route.type==='order'"); t = await g.inner_text("main"); chk("Fiche commande : son projet y figure", "Ouverture Hôtel <i>Azur</i>" in t); await photo(g, "commande")
    await g.evaluate("()=>goRecord('client',101)"); await g.wait_for_timeout(200); t1 = await g.inner_text("main"); await g.evaluate("()=>goRecord('client',102)"); await g.wait_for_timeout(200); t2 = await g.inner_text("main"); chk("Fiche client : projet direct ou par sa commande", "Ouverture Hôtel" in t1 and "Ouverture Hôtel" in t2)
    await g.evaluate("()=>goRecord('order',203)"); await g.click("[data-pj=rattacher]"); await g.check("[data-proj=p2]"); await until(lambda: g.evaluate("()=>(PJ.parId('p2').commandes||[]).includes(203)"), 4000); await g.uncheck("[data-proj=p2]"); ok = await until(lambda: g.evaluate("()=>!(PJ.parId('p2').commandes||[]).length"), 4000); chk("Depuis la commande : rattacher puis détacher", ok)
    await g.click("#pj-nv"); await g.fill("#pj-n", "Noël"); await g.select_option("#pj-m", "fete"); await g.fill("#pj-e", await g.evaluate("()=>new Date(Date.now()+9*864e5).toISOString().slice(0,10)")); await g.dispatch_event("#pj-e", "change"); await photo(g, "nouveau", False); await g.click("#pj-ok"); await g.wait_for_function("()=>route && route.type==='project'"); i = await g.evaluate("()=>route.id")
    await until(lambda: w.evaluate("i=>PJ.taches(i).length===6", i), 5000); x = await w.evaluate("i=>[PJ.parId(i).commandes, PJ.taches(i).map(t=>t.due).sort()[0]>=today(), PJ.fin(PJ.parId(i))]", i); chk("Projet créé depuis une commande : modèle, dates, lien, lu par le Workspace", x[0] == [203] and x[1] and "Fin prévue" in x[2], str(x))
    # terminer
    await fiche(g, "p1"); await g.click("[data-pj=etat][data-c=termine]"); m = await g.inner_text("#confirm"); await g.click("#cf-yes"); ok = await until(lambda: w.evaluate("()=>PJ.parId('p1').status==='termine' && !!PJ.parId('p1').closedAt"), 5000); await g.wait_for_timeout(200); t = await texte(g); chk("Terminer : prévient des tâches ouvertes, puis « Rouvrir »", ok and "2 tâches à finir" in m and "Rouvrir" in t, m)
    await w.evaluate("()=>PJ.ouvrir('p1')"); await w.wait_for_timeout(300); t = await w.inner_text("#content"); chk("Historique de Gestion lisible dans le Workspace", "Commande CMD-0201 rattachée" in t and "Client Teranga Food rattaché" in t, t[-600:])
    await w.evaluate("()=>wsUpdate('ws_announcements','p1',{status:'actif',closedAt:null})"); await g.wait_for_timeout(400); chk("Rouvert dans le Workspace : les liens de Gestion restent", await g.evaluate("()=>{ const p=PJ.parId('p1'); return p.status==='actif' && p.commandes[0]===201 && p.clients[0]===102; }"))
    await g.evaluate("()=>goRecord('order',201)"); await g.wait_for_timeout(300); r1 = await g.inner_text(".nav-back"); att = await g.evaluate("()=>PJ.nom('p1')"); await g.click(".nav-back"); await g.wait_for_selector("#pj-at"); chk("Bouton Retour d'une commande : porte le nom du projet et y ramène", bool(att) and r1.strip() == att and await g.evaluate("()=>route.id") == "p1", r1)
    J = " | ".join(x["action"] for x in (await base(g, "audit_log")).values() if x.get("app") == "gestion"); chk("Journal des administrateurs : actions de Gestion", "Projet « Noël » : créé, 6 tâches" in J and "commande CMD-0201 rattachée" in J, J)
    erp = json.dumps(await base(g, "erp_shards")); chk("Rien n'est écrit dans la base commune de Gestion", "Noël" not in erp and "projet" not in erp)
    # refus et coupure
    await g.evaluate("()=>{ window.__fsRefus=()=>true; }"); await g.click("[data-pj=etat][data-c=pause]"); await g.wait_for_timeout(300); chk("Écriture refusée : dit clairement, projet inchangé", "non enregistrée" in await g.evaluate("()=>document.body.innerText") and await g.evaluate("()=>PJ.parId('p1').status") == "actif"); await g.evaluate("()=>{ window.__fsRefus=null; _netState='offline'; }")
    await g.fill("#pj-at", "Sans réseau"); await g.press("#pj-at", "Enter"); await g.wait_for_timeout(200); chk("Hors connexion : refus expliqué, saisie gardée", await g.input_value("#pj-at") == "Sans réseau" and "Sans réseau" not in json.dumps(await base(g, "ws_tasks"), ensure_ascii=False)); await b.close()

async def droits(pw, log):
    b, ctx = await poste(pw); g = await gestion(ctx, log, "awa"); await onglet(g); await fiche(g, "p1"); t = await texte(g)
    chk("Employée non responsable : lit et coche, ne gère pas le projet", "Préparer les échantillons" in t and await g.locator("[data-pj=etat],[data-pj=modifier],[data-pj=choisir],[data-pj=detacher]").count() == 0 and await g.locator("[data-pj-fait]").count() > 0)
    chk("Tâche de paiement cachée sans droit sur les créances, et non comptée", "Relancer un impayé" not in t and await g.evaluate("()=>PJ.taches('p1').length") == 3)
    chk("Noms neutralisés", await g.locator("#pj-zone i i, #pj-zone .pj-ti b").count() == 0 and "Awa <b>Sarr</b>" in t)
    await g.evaluate("()=>goRecord('project','inconnu')"); await g.wait_for_timeout(200); chk("Projet inconnu : fiche introuvable", "introuvable" in await g.inner_text("main")); await b.close()
    b, ctx = await poste(pw); g = await gestion(ctx, log, "moussa"); await fiche(g, "p2"); n = await g.locator("[data-pj=etat]").count(); await g.evaluate("()=>goRecord('order',201)"); await g.click("[data-pj=rattacher]"); m = await modale(g); chk("Responsable : gère le sien seulement", n == 2 and "Inventaire de décembre" in m and "Ouverture" not in m, m); await b.close()
    b, ctx = await poste(pw); await ctx.route("**/projets/projets.js", lambda r: r.abort()); g = await gestion(ctx, log, "ablaye", "-panne"); await g.evaluate("()=>goRecord('order',201)"); await g.wait_for_timeout(200); chk("Fichier des projets non reçu : Gestion s'ouvre et travaille", "CMD-0201" in await g.inner_text("main")); await b.close()

async def telephone(pw, log):
    b, ctx = await poste(pw, True); g = await gestion(ctx, log, "ablaye", "-tel"); await g.locator("[data-mggo=projects]").tap(); await until(lambda: g.locator(".pj-c").count(), 5000); large = lambda: g.evaluate("()=>document.documentElement.scrollWidth"); l1 = await large(); await photo(g, "telephone-liste")
    await g.locator(".pj-c[data-id=p1]").tap(); await g.wait_for_selector("#pj-at"); await photo(g, "telephone-fiche"); l2 = await large(); chk("Téléphone : liste et fiche sans débordement", l1 <= 390 and l2 <= 390, f"{l1} {l2}")
    await g.locator("[data-pj=choisir][data-c=commandes]").tap(); await g.locator("[data-lier='202']").tap(); ok = await until(lambda: g.evaluate("()=>(PJ.parId('p1').commandes||[]).includes(202)"), 4000); await g.wait_for_timeout(200); await g.locator("#pj-zone [data-pj=commande][data-id='202']").tap(); await g.wait_for_timeout(300); m = await modale(g); chk("Téléphone : rattacher, puis ouvrir la commande qui montre son projet", ok and "CMD-0202" in m and "Ouverture Hôtel" in m, m)
    await g.locator("#modal [data-pj=ouvrir]").tap(); await g.wait_for_timeout(300); chk("Téléphone : du lien vers le projet, fenêtre fermée", await g.evaluate("()=>!document.querySelector('#modal .modal') && !!document.getElementById('pj-at')")); chk("Téléphone : une commande rattachée ne déborde pas", await large() <= 390, str(await large())); await photo(g, "telephone-relie"); await g.locator("#mg-back").tap(); await g.wait_for_timeout(300); chk("Téléphone : le retour ramène à la liste", await g.evaluate("()=>tab==='projects' && !route && !!document.querySelector('.pj-c')"))
    await g.locator(".pj-c[data-id=p2]").tap(); await g.wait_for_timeout(200); await g.locator("[data-mgtab=orders]").tap(); await g.wait_for_timeout(300); chk("Téléphone : la barre du bas quitte la fiche", await g.evaluate("()=>tab==='orders' && !route && !location.hash && !document.getElementById('pj-zone')")); await b.close()

async def main():
    serve(); log = Log()
    async with async_playwright() as pw: await asyncio.gather(*(f(pw, log) for f in (partage, droits, telephone)))
    err = [x for x in log.items if x[1] == "pageerror"]; chk("Aucune erreur JavaScript", not err, str(err[:3]))
    print(f"\n{sum(1 for _, o in R if o)}/{len(R)} réussis"); sys.exit(0 if all(o for _, o in R) else 1)

asyncio.run(main())
