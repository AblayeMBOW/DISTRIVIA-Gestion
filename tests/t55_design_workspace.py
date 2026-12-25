"""Workspace — nouveau design : police, accueil, menu rangé, téléphone (onglets, listes, retour), contraste clair et sombre,
aucun débordement de 390 à 1440 px. Données fictives, Firebase simulé."""
import asyncio, sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from harness import *
R = []
def chk(n, ok, d=""): R.append((n, bool(ok))); print("OK  " if ok else "FAIL", n, ("" if ok else d))
C = open(AUD / "contrast.js", encoding="utf-8").read()
VUES = "home feed dashboard messages email clients crm meeting tasks projects rappels historique deliveries calendar wiki decisions approvals announcements objectives performance leave attendance expenses team notifications".split()
BASE = """()=>{ if(localStorage.getItem('__fakefs__')) return;
  const J=n=>new Date(Date.now()-n*86400000).toISOString().slice(0,10), T=n=>new Date(Date.now()-n*86400000).toISOString(), D=(...a)=>Object.fromEntries(a.map((x,i)=>['d'+i,{id:'d'+i,...x}]));
  const us=[[1,'Ablaye','ablaye','admin'],[2,'Awa <b>Sarr</b>','awa','staff'],[3,'Moussa Ndiaye','moussa','staff']].map(([id,name,login,role])=>({id,name,login,role,perms:{},active:true,authUid:'u'+id}));
  const P=[{id:1,name:'Gobelet carton',price:1000,cost:600,stock:0,alert:5}], O=[['Hôtel Azur',40,1],['Hôtel Azur',12,0],['Hôtel Azur',1,-1]].map(([c,n,liv],i)=>({id:i+1,num:'CMD-000'+(i+1),date:J(n),clientId:1,status:liv<0?'pending':'delivered',delivered:liv>=0,deliveredDate:liv<0?'':J(n),lines:[{productId:1,name:'Gobelet carton',price:1000,qty:10}],payments:liv===1?[{id:1,amount:10000,method:'Wave',date:J(n),ts:J(n)+' 10:00'}]:[],shipments:liv<0?[]:[{id:1,date:J(n),ts:J(n)+' 10:00',driver:'Moussa',lines:[{productId:1,qty:10}]}]}));
  localStorage.setItem('__fakefs__',JSON.stringify({ erp:{meta:{rev:1,core:JSON.stringify({users:us,objectives:{}})}}, erp_shards:{'orders.0':{items:JSON.stringify(O)},'clients.0':{items:JSON.stringify([{id:1,name:'Hôtel Azur',zone:'Mbour',address:'Rue 10'}])},'products.0':{items:JSON.stringify(P)}},
    staff:Object.fromEntries(us.map(u=>['u'+u.id,{userId:u.id,role:u.role,active:true,name:u.name,perms:{}}])), staff_directory:Object.fromEntries(us.map(u=>[u.login,{email:u.login+'@staff.distrivia.app'}])),
    ws_messages:{e1:{id:'e1',type:'email',from:2,to:[1],subject:'Planning',body:'Bonjour',readBy:[],created:T(0)},m1:{id:'m1',type:'chan',channel:'general',from:3,text:'Bonjour',mentions:[],created:T(0)}},
    ws_tasks:D({title:'Compter les cartons',assignee:1,priority:'high',due:J(2),status:'todo',creator:1,created:T(3)},{title:'Relire les fiches',assignee:3,priority:'low',due:J(-3),status:'doing',creator:1,created:T(3)}),
    ws_approvals:D({title:'Remise de 5 %',kind:'discount',amount:24000,requester:2,status:'pending',created:T(0)},{title:'Achat',kind:'purchase',amount:9000,requester:3,status:'pending',created:T(1)}),
    ws_announcements:D({type:'announcement',title:'Fermeture',body:'Jeudi',pinned:true,author:1,created:T(1)},{type:'wiki',title:'Préparer',cat:'Procédures',body:'Compter',author:2,created:T(9)},{type:'meeting',title:'Point',meetingUrl:'https://meet.google.com/x',author:3,created:T(0)},{type:'decision',title:'Remise',domain:'Finance',status:'en vigueur',decidedOn:J(3),author:1,created:T(3)},{type:'crm',client:'Hôtel Azur',clientId:1,status:'todo',nextDate:J(1),author:2,created:T(2)}),
    ws_leave:D({user:3,from:J(-2),to:J(-4),type:'Maladie',status:'approved',created:T(3)},{user:2,from:J(-5),to:J(-6),type:'Autre',status:'pending',created:T(1)}), ws_objectives:D({title:'Clients',target:10,current:3,unit:'clients',source:'manual',created:T(9)}),
    ws_attendance:D({userId:3,name:'Moussa Ndiaye',date:J(0),in:T(0),out:null}), ws_expenses:D({userId:3,name:'Moussa Ndiaye',date:J(1),category:'Carburant',amount:12500,desc:'Gasoil',status:'pending',created:T(1)}),
    portal_threads:{t1:{party_name:'Hôtel Azur',messages:[{from:'client',text:'Bonjour',date:T(0)}],updated:T(0),unreadForAdmin:true}}, portal_orders:D({ref:'WEB-1',client_name:'Hôtel Azur',items:[{}],status:'new',created:T(0)}) }));
  localStorage.setItem('__fakeauth__',JSON.stringify(Object.fromEntries(us.map(u=>[u.login+'@staff.distrivia.app',{uid:'u'+u.id,pass:'essai1234',verified:true,name:u.name}])))); }"""

async def poste(pw, log, mobile=False):
    b, ctx = await new_ctx(pw, mobile); await ctx.add_init_script(f"({BASE})()"); w = await ctx.new_page(); log.attach(w, "mobile" if mobile else "ordinateur")
    await w.goto(url("workspace")); await w.wait_for_selector("#lg-login")
    await w.fill("#lg-login", "ablaye"); await w.fill("#lg-pass", "essai1234"); await w.click("#lg-go"); await w.wait_for_function("()=>session && gestionState && gestionState.orders && wsExpenses.length", timeout=15000); await w.wait_for_timeout(600)
    return b, w

async def mesures(w, nom):
    """Contraste AA et débordement de chaque écran, dans les deux thèmes."""
    for th in ("light", "dark"):
        await w.evaluate(f"()=>{{ theme='{th}'; applyTheme(); }}"); bas, larges, n = [], [], 0
        for v in VUES:
            await w.evaluate("v=>goView(v)", v); await w.wait_for_timeout(200)
            r = await w.evaluate(C); n += r["checked"]; bas += [(v, f["txt"], f["fg"], f["bg"], f["ratio"]) for f in r["fails"]]
            if await w.evaluate("()=>{ const c=document.getElementById('content'); return document.documentElement.scrollWidth>innerWidth+1 || c.scrollWidth>c.clientWidth+1; }"): larges.append(v)
        chk(f"{nom}, thème {th} : contraste AA sur {n} textes", not bas, json.dumps(bas[:8], ensure_ascii=False)); chk(f"{nom}, thème {th} : aucun écran ne déborde", not larges, str(larges))
    await w.evaluate("()=>{ theme='light'; applyTheme(); }")

async def capture(w, nom):
    if os.environ.get("DISTRIVIA_SHOTS"): await w.screenshot(path=os.path.join(os.environ["DISTRIVIA_SHOTS"], nom + ".png"))

async def ordinateur(pw, log):
    b, w = await poste(pw, log)
    chk("Police Figtree partout, Montserrat pour le logotype", await w.evaluate("()=>[document.body,document.querySelector('.btn'),document.querySelector('.sb-nav button')].every(e=>getComputedStyle(e).fontFamily.includes('Figtree')) && getComputedStyle(document.querySelector('.sb-logo .wm')).fontFamily.includes('Montserrat')"))
    m = await w.evaluate("()=>{ const g=NAV_GROUPES.flatMap(x=>x[1]); return { manque:NAV.map(n=>n[0]).filter(v=>v!=='notifications' && !g.includes(v)), menu:document.querySelectorAll('[data-nav]').length, g:g.length }; }")
    chk("Menu : chaque écran est rangé dans un groupe, les notifications sont à la cloche", not m["manque"] and m["menu"] == m["g"] and await w.locator("#top-bell").count() == 1, json.dumps(m))
    t = await w.evaluate("()=>document.getElementById('content').innerText")
    chk("Accueil : tâche en retard, demandes, alerte de stock avec son dessin, nom neutralisé", "Compter les cartons" in t and "Remise de 5 %" in t and "Commandes non livrables : Gobelet" in t and "<b>Sarr</b>" in t and await w.locator(".ln-art svg").count() > 0, t[:600])
    await w.click("#hm-pointer"); await w.wait_for_timeout(500)
    chk("Accueil : pointer son arrivée", await w.evaluate("()=>!!myOpenAtt()") and "Pointer mon départ" in await w.inner_text("#hm-pointer"))
    await w.locator("[data-quickok]").first.click(); await w.wait_for_timeout(500)
    chk("Accueil : approuver une demande", await w.evaluate("()=>wsApprovals.filter(a=>a.status==='approved').length") == 1)
    await w.click("[data-htask]"); chk("Accueil : une tâche s'ouvre", "Compter les cartons" == await w.input_value("#tk-title")); await w.evaluate("()=>closeModal()")
    await w.click(".tuile[data-mgo=deliveries]"); chk("Accueil : une tuile ouvre son écran", await w.evaluate("()=>view") == "deliveries")
    await w.click("#status-btn"); await w.click("[data-status=busy]"); await w.wait_for_timeout(200)
    chk("Statut : changé depuis le menu du bas", await w.evaluate("()=>myStatus") == "busy" and "Occupé" in await w.inner_text("#status-btn"))
    await w.click("#status-btn"); lus = []
    for th in ("light", "dark"):
        await w.evaluate(f"()=>{{ theme='{th}'; applyTheme(); }}"); await w.wait_for_timeout(500); lus += (await w.evaluate(C))["fails"]; await capture(w, "menu-ordinateur-" + th)
    await w.evaluate("()=>{ theme='light'; applyTheme(); }")
    chk("Menu du nom : bascule entre base réelle et base d'essais, lisible dans les deux thèmes", await w.locator("#status-menu .dv-bases a[href$='base=essais']").is_visible() and not lus, json.dumps(lus[:4], ensure_ascii=False)); await w.keyboard.press("Escape"); await w.click("#view-title")
    await w.evaluate("()=>goView('attendance')"); await w.wait_for_timeout(200); t = await w.inner_text("#content")
    chk("Pointage : l'équipe apparaît avec ses noms et « Présent »", "Moussa Ndiaye" in t.split("Récapitulatif")[1] and "Présent" in t.split("Récapitulatif")[1], t[-300:])
    await mesures(w, "Ordinateur 1440 px"); larges = []
    for l in (1366, 1100, 900, 800):
        await w.set_viewport_size({"width": l, "height": 800}); await w.wait_for_timeout(350)
        for v in VUES:
            await w.evaluate("v=>goView(v)", v)
            if await w.evaluate("()=>document.documentElement.scrollWidth>innerWidth+1"): larges.append((l, v))
    chk("Portable et tablette (1366 à 800 px) : aucun écran ne déborde", not larges, str(larges)); await b.close()

async def telephone(pw, log):
    b, w = await poste(pw, log, True); await mesures(w, "Téléphone 390 px")
    for v, ouvrir, lecture in (("email", "[data-email]", ".mail-read"), ("clients", "[data-cthread]", ".chat-main"), ("wiki", "[data-wiki]", ".mail-read")):
        await w.evaluate("v=>goView(v)", v); avant = await w.is_visible(lecture); await w.click(ouvrir); await w.wait_for_timeout(300); pendant = await w.is_visible(lecture) and not await w.is_visible(ouvrir)
        await w.click("#m-back"); await w.wait_for_timeout(200); liste = await w.is_visible(ouvrir); await w.click("#m-back"); await w.wait_for_timeout(200)
        chk(f"Téléphone, {v} : liste, lecture, retour à la liste puis à l'accueil", not avant and pendant and liste and await w.evaluate("()=>view") == "home", f"{avant} {pendant} {liste}")
    await w.evaluate("()=>goView('tasks')"); await w.click(".k-onglets button >> nth=1"); a = await w.is_visible("text=Relire les fiches"); c = await w.is_visible(".kcard:has-text('Compter les cartons')")
    await w.evaluate("()=>renderMain()"); chk("Téléphone, tâches : une colonne à la fois, gardée après une mise à jour", a and not c and await w.is_visible("text=Relire les fiches"))
    await w.click("[data-mtab=__more]"); n = await w.evaluate("()=>[document.querySelectorAll('[data-mgo2]').length, NAV_GROUPES.flatMap(x=>x[1]).length-1]"); chk("Téléphone : le menu donne accès à tous les écrans", n[0] == n[1], str(n))
    await w.locator(".m-sheet .dv-bases").scroll_into_view_if_needed(); await capture(w, "menu-telephone")
    await w.click(".m-sheet .dv-bases a"); await w.wait_for_selector("#base-essais"); chk("Téléphone : la bascule du menu ouvre la base d'essais", await w.evaluate("()=>DISTRIVIA_BASE.nom") == "essais"); await b.close()

async def main():
    serve(); log = Log()
    async with async_playwright() as pw: await asyncio.gather(ordinateur(pw, log), telephone(pw, log))
    err = [x for x in log.items if x[1] == "pageerror"]; chk("Aucune erreur JavaScript", not err, str(err[:3]))
    print(f"{sum(1 for _, o in R if o)}/{len(R)} réussis"); sys.exit(0 if all(o for _, o in R) else 1)

asyncio.run(main())
