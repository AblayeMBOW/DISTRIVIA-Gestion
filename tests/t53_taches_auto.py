"""Workspace — tâches automatiques : livraison et paiement en retard, stock bas, client sans réponse, réclamation.
Création, fermeture seule, retour si rien n'est réglé, aucun doublon entre deux appareils, base périmée refusée,
droits, réglages, tâche ignorée, téléphone. Base isolée (faux Firebase)."""
import asyncio, sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from harness import *
R = []
def chk(n, ok, d=""): R.append((n, bool(ok))); print("OK  " if ok else "FAIL", n, ("" if ok else d))
USERS = [(1, "Ablaye", "ablaye", "admin", {}), (2, "Awa Sarr", "awa", "staff", {"orders_create": True}), (3, "Moussa Ndiaye", "moussa", "staff", {"orders_deliver": True}), (4, "Fatou Diop", "fatou", "staff", {})]
BASE = """([users])=>{ if(localStorage.getItem('__fakefs__')) return;
  const J=n=>new Date(Date.now()-n*86400000).toISOString().slice(0,10), H=n=>new Date(Date.now()-n*3600000).toISOString(), us=users.map(([id,name,login,role,perms])=>({id,name,login,role,perms,active:true,authUid:'u'+id}));
  const o=(id,n,x)=>Object.assign({id,num:'CMD-000'+id,date:J(n),clientId:1,status:'pending',delivered:false,lines:[{productId:1,name:'Barquette',price:1000,qty:2}],payments:[]},x||{});
  const O=[ o(1,9), o(2,2), o(3,1,{dlv:{state:'expediee',planned:J(1)}}), o(4,6,{dlv:{state:'reportee',planned:J(-2)}}), o(5,1,{dlv:{state:'echouee',driver:'Moussa'}}), o(6,8,{status:'cancelled'}), o(7,5,{deliveryMode:'pickup'}),
    o(8,40,{clientId:2,delivered:true,deliveredDate:J(38),dueDate:J(10),lines:[{productId:2,name:'Gants',price:77777,qty:1}]}), o(9,20,{clientId:1,delivered:true,deliveredDate:J(19),dueDate:J(-5)}) ];
  const P=[{id:1,name:'Barquette',price:1000,cost:600,stock:50,alert:5},{id:2,name:'Gants <M>',price:77777,cost:1,stock:3,alert:10},{id:3,name:'Savon',price:500,cost:1,stock:0,alert:4},{id:4,name:'Sans seuil',price:500,cost:1,stock:0,alert:0}];
  const F={ c_a:{id:'c_a',kind:'client',party_name:'Clinique Azur',messages:[{from:'client',text:'Bonjour, vos horaires ?',date:H(9)}]}, c_b:{id:'c_b',kind:'client',party_name:'Hôtel <Baobab>',messages:[{from:'client',text:'Bonjour',date:H(30)},{from:'DISTRIVIA',text:'Bonjour',date:H(29)},{from:'client',text:'Trois cartons sont arrivés abîmés',date:H(0.1)}]},
    c_c:{id:'c_c',kind:'client',party_name:'Resto C',messages:[{from:'client',text:'Merci bien',date:H(1)}]}, c_d:{id:'c_d',kind:'client',party_name:'Resto D',messages:[{from:'client',text:'Un problème',date:H(50)},{from:'DISTRIVIA',text:'Réglé',date:H(49)}]}, s_e:{id:'s_e',kind:'supplier',party_name:'Fournisseur',messages:[{from:'supplier',text:'erreur de facture',date:H(50)}]} };
  localStorage.setItem('__fakefs__',JSON.stringify({ erp:{meta:{rev:1,core:JSON.stringify({users:us,objectives:{}})}}, erp_shards:{'orders.0':{items:JSON.stringify(O)},'clients.0':{items:JSON.stringify([{id:1,name:'Hôtel Azur'},{id:2,name:'Clinique Yoff'}])},'products.0':{items:JSON.stringify(P)}},
    staff:Object.fromEntries(us.map(u=>['u'+u.id,{userId:u.id,role:u.role,active:true,name:u.name,perms:u.perms}])), staff_directory:Object.fromEntries(us.map(u=>[u.login,{email:u.login+'@staff.distrivia.app'}])), portal_threads:F }));
  localStorage.setItem('__fakeauth__',JSON.stringify(Object.fromEntries(us.map(u=>[u.login+'@staff.distrivia.app',{uid:'u'+u.id,pass:'essai1234',verified:true,name:u.name}])))); }"""
# une modification faite dans Gestion : blocs puis révision ; les autres onglets sont prévenus comme par le serveur
GESTION = """([sec,id,p])=>{ const f=JSON.parse(localStorage.getItem('__fakefs__')), L=JSON.parse(f.erp_shards[sec+'.0'].items); Object.assign(L.find(x=>x.id===id),p); f.erp_shards[sec+'.0'].items=JSON.stringify(L); f.erp.meta.rev+=1; f.__ver=f.__ver||{}; f.__ver['erp/meta']=(f.__ver['erp/meta']||0)+1; localStorage.setItem('__fakefs__',JSON.stringify(f)); window.dispatchEvent(new StorageEvent('storage',{key:'__fakefs__'})); }"""
PATCH = """([c,id,p])=>{ const f=JSON.parse(localStorage.getItem('__fakefs__')); f[c][id]=Object.assign(f[c][id]||{},p); localStorage.setItem('__fakefs__',JSON.stringify(f)); window.dispatchEvent(new StorageEvent('storage',{key:'__fakefs__'})); }"""
JADIS = "n=>new Date(Date.now()-n*86400000).toISOString()"

async def entrer(w, login):
    await w.goto(url("workspace")); await w.wait_for_timeout(400)
    if await w.locator("#lg-login").count() == 0: await w.evaluate("()=>logout()"); await w.wait_for_timeout(300)
    await w.fill("#lg-login", login); await w.fill("#lg-pass", "essai1234"); await w.click("#lg-go"); await w.wait_for_function("()=>session && gestionState && gestionState.orders", timeout=15000)
async def poste(pw, login, mobile=False, depuis=None):
    b, ctx = await new_ctx(pw, mobile); await ctx.add_init_script(f"({BASE})({json.dumps([USERS])})")
    if depuis: await ctx.add_init_script("if(!localStorage.getItem('__charge')){ localStorage.setItem('__fakefs__'," + json.dumps(depuis) + "); localStorage.setItem('__charge','1'); }")
    w = await ctx.new_page(); await entrer(w, login); return b, ctx, w
async def taches(w): return (await w.evaluate("()=>(JSON.parse(localStorage.getItem('__fakefs__'))||{}).ws_tasks||{}"))
async def calme(w):
    """Attend que le passage automatique ait tout traité (plus rien à écrire)."""
    async def f():
        a = json.dumps(await taches(w), sort_keys=True); await w.wait_for_timeout(1200); n = await w.evaluate("()=>TA.passer()"); return n == 0 and a == json.dumps(await taches(w), sort_keys=True)
    return await until(f, 30000)
def par(T, regle): return [t for t in T.values() if t.get("auto", {}).get("regle") == regle]

async def main():
    serve(); log = Log()
    async with async_playwright() as pw:
        b, ctx, a = await poste(pw, "ablaye"); log.attach(a, "ablaye")
        ok = await until(lambda: a.evaluate("()=>wsTasks.length>0"), 12000)
        chk("Rien à cliquer : les tâches apparaissent seules après l'ouverture", ok); await calme(a); T = await taches(a)
        liv = sorted(t["auto"]["cles"][0] for t in par(T, "livraison"))
        chk("Livraison : en retard, date prévue dépassée, échec, retrait ; ni récente, ni reportée, ni annulée", liv == ["liv:1", "liv:3", "liv:5", "liv:7"], str(liv))
        t1 = [t for t in par(T, "livraison") if t["auto"]["cles"] == ["liv:1"]][0]
        chk("Tâche complète : titre, responsable, échéance, commande liée, urgence", t1["title"] == "Livrer CMD-0001 (Hôtel Azur)" and t1["assignee"] == 1 and t1["linkOrder"] == "CMD-0001" and t1["priority"] == "high" and t1["due"], json.dumps(t1, ensure_ascii=False))
        pay = par(T, "paiement"); chk("Paiement : client échu seulement, aucun montant écrit dans la tâche", len(pay) == 1 and pay[0]["title"] == "Relancer Clinique Yoff pour son paiement" and "77" not in pay[0]["title"] + pay[0]["desc"], json.dumps(pay, ensure_ascii=False))
        sto = par(T, "stock"); chk("Stock : une seule liste, produit sans seuil ni vente écarté", len(sto) == 1 and sorted(sto[0]["auto"]["cles"]) == ["sto:2", "sto:3"] and sto[0]["title"] == "Réapprovisionner 2 produits", json.dumps(sto, ensure_ascii=False))
        chk("Client sans réponse depuis 9 h : tâche ; depuis 1 h ou fournisseur : rien", [t["title"] for t in par(T, "message")] == ["Répondre à Clinique Azur"], str(par(T, "message")))
        chk("Réclamation reconnue tout de suite, ancienne déjà répondue ignorée", [t["title"] for t in par(T, "litige")] == ["Traiter la réclamation de Hôtel <Baobab>"], str(par(T, "litige")))
        mots = await a.evaluate("()=>[['Il me manque deux cartons',1],['Je n’ai pas encore reçu ma commande',1],['Produit cassé !',1],['Je veux un remboursement',1],['The box is damaged',1],['Merci, tout est parfait',0],['Quel est le prix du carton ?',0],['Bonjour, livrez-vous à Thiès ?',0]].filter(([t,v])=>TA.estLitige(t)!==!!v).map(x=>x[0])")
        chk("Mots de réclamation : reconnus, messages ordinaires laissés tranquilles", mots == [], str(mots))
        n0 = len(T); await a.evaluate("async()=>{ for(let i=0;i<3;i++) await TA.passer(); }"); chk("Repasser ne crée rien de plus", len(await taches(a)) == n0)

        # ---------- écran ----------
        await a.evaluate("()=>goView('tasks')"); await a.wait_for_timeout(300); await a.click("[data-tf=auto]")
        k = await a.inner_text(".kanban"); chk("Écran : raison en clair sur la carte, HTML neutralisé", "Commandée il y a 9 jours" in k and "Dernière livraison échouée" in k and "Hôtel <Baobab>" in k, k)
        await a.click(".kcard:has-text('CMD-0001')"); m = await a.inner_text(".modal")
        chk("Fiche : pourquoi, comment elle se ferme, dossier, « Ignorer » au lieu de « Supprimer »", "Tâche créée automatiquement" in m and "Se ferme seule quand la commande est livrée" in m and "Ouvrir le dossier" in m and "Ignorer" in m and "Supprimer" not in m, m)
        await a.click("[data-ta-aller]"); await a.wait_for_timeout(300); chk("« Ouvrir le dossier » mène à la conversation de la commande", await a.evaluate("()=>view+' '+currentChannel") == "messages obj:cmd:1")
        await a.evaluate("()=>goView('tasks')"); await a.click(".kcard:has-text('CMD-0003')"); await a.click("[data-tkst=doing]"); await a.wait_for_timeout(300)
        chk("Statut changé depuis la fiche (utile au téléphone)", [t["status"] for t in par(await taches(a), "livraison") if t["auto"]["cles"] == ["liv:3"]] == ["doing"])

        # ---------- fermeture seule ----------
        await a.evaluate(GESTION, ["orders", 1, {"delivered": True, "deliveredDate": "2026-01-01"}]); await a.evaluate(GESTION, ["products", 3, {"stock": 40}])
        ok = await until(lambda: a.evaluate("()=>wsTasks.some(t=>t.auto&&t.auto.cles[0]==='liv:1'&&t.status==='done')"), 15000); await calme(a); T = await taches(a); f = [t for t in par(T, "livraison") if t["auto"]["cles"] == ["liv:1"]][0]; s = par(T, "stock")[0]
        chk("Commande livrée dans Gestion : la tâche se ferme seule", ok and f["doneBy"] is None and f["auto"].get("seule") is True)
        chk("Stock revenu : le produit se coche, la liste reste ouverte pour l'autre", s["status"] == "todo" and [x["done"] for x in s["subtasks"] if x["cle"] == "sto:3"] == [True] and [x["done"] for x in s["subtasks"] if x["cle"] == "sto:2"] == [False], json.dumps(s, ensure_ascii=False))
        perf = await a.evaluate("()=>{ goView('performance'); return document.getElementById('content').innerText; }"); feed = await a.evaluate("()=>{ goView('feed'); return document.getElementById('content').innerText; }")
        chk("Fermée seule : aucun point de performance, fil d'activité honnête", "1 terminées" not in perf and "tâche fermée automatiquement" in feed and "— a créé" not in feed, perf[:300] + feed[:400])
        await a.evaluate(GESTION, ["products", 3, {"stock": 0}]); ok = await until(lambda: a.evaluate("()=>wsTasks.some(t=>t.auto&&t.auto.regle==='stock'&&t.subtasks.some(x=>x.cle==='sto:3'&&!x.done))"), 15000); T = await taches(a)
        chk("Produit retombé : il rouvre dans la liste du jour, sans deuxième liste", ok and len(par(T, "stock")) == 1 and len(par(T, "stock")[0]["subtasks"]) == 2)
        await a.evaluate(PATCH, ["portal_threads", "c_a", {"messages": [{"from": "client", "text": "Bonjour", "date": "2026-01-01T08:00:00.000Z"}, {"from": "DISTRIVIA", "text": "Voici", "date": "2026-01-02T08:00:00.000Z"}]}]); await a.evaluate(PATCH, ["portal_threads", "c_b", {"messages": [{"from": "client", "text": "cartons abîmés", "date": "2026-01-01T08:00:00.000Z"}, {"from": "DISTRIVIA", "text": "On regarde", "date": "2026-01-02T08:00:00.000Z"}]}]); await calme(a); T = await taches(a)
        chk("Réponse envoyée : « Répondre » se ferme, la réclamation reste ouverte", par(T, "message")[0]["status"] == "done" and par(T, "litige")[0]["status"] == "todo")

        # ---------- faite mais pas réglée, ignorée ----------
        i5 = [t["id"] for t in par(T, "livraison") if t["auto"]["cles"] == ["liv:5"]][0]; i7 = [t["id"] for t in par(T, "livraison") if t["auto"]["cles"] == ["liv:7"]][0]
        await a.evaluate("()=>goView('tasks')"); await a.click(f"[data-task='{i7}']"); await a.click("#tk-ign"); await a.click("#cf-ok"); await a.wait_for_timeout(400); await calme(a)
        chk("Ignorée : disparaît et ne revient pas", await a.locator(f"[data-task='{i7}']").count() == 0 and len([t for t in par(await taches(a), "livraison") if "liv:7" in t["auto"]["cles"]]) == 1)
        await a.evaluate(PATCH, ["ws_tasks", i5, {"status": "done", "doneBy": 1, "doneAt": await a.evaluate(JADIS, 1)}]); await calme(a); n1 = len([t for t in par(await taches(a), "livraison") if t["auto"]["cles"] == ["liv:5"]])
        await a.evaluate(PATCH, ["ws_tasks", i5, {"doneAt": await a.evaluate(JADIS, 4)}])
        async def revenue(): await a.evaluate("()=>TA.passer()"); return any(t["status"] == "todo" for t in par(await taches(a), "livraison") if t["auto"]["cles"] == ["liv:5"])
        await until(revenue, 30000); await calme(a)      # passer() rend 0 aussi quand il est occupé ou en pause : on attend la tâche elle-même
        n2 = [t["status"] for t in par(await taches(a), "livraison") if t["auto"]["cles"] == ["liv:5"]]
        chk("Marquée faite sans livraison : tranquille 3 jours, puis elle revient", n1 == 1 and sorted(n2) == ["done", "todo"], f"{n1} {n2}")

        # ---------- réglages ----------
        await a.click("#task-auto"); await a.uncheck("[data-ta-regle=paiement] [data-c=on]"); await a.select_option("[data-ta-regle=livraison] [data-c=qui]", "3"); await a.fill("[data-ta-regle=livraison] [data-c=jours]", "1")
        gens = await a.evaluate("()=>[...document.querySelectorAll('[data-ta-regle=paiement] option')].map(o=>o.textContent)"); await a.click("#ta-ok"); await a.wait_for_timeout(400); await calme(a); T = await taches(a)
        n = [t for t in par(T, "livraison") if t["auto"]["cles"] == ["liv:2"]]
        chk("Réglages : délai et responsable appliqués ; paiement confié seulement à qui voit les créances", len(n) == 1 and n[0]["assignee"] == 3 and not any("Moussa" in g or "Fatou" in g for g in gens) and any("Awa" in g for g in gens), json.dumps([n, gens], ensure_ascii=False))
        chk("Le document des réglages n'apparaît nulle part comme une tâche", not await a.evaluate("()=>wsTasks.some(t=>t._id==='auto-reglages')"))
        await a.evaluate("()=>fdb.collection('ws_leave').doc('l').set({id:'l',user:3,from:today(),to:today(),status:'approved'})"); await a.evaluate(GESTION, ["orders", 4, {"dlv": {"state": "expediee", "planned": "2026-01-01"}}])
        ok = await until(lambda: a.evaluate("()=>wsTasks.some(t=>t.auto&&t.auto.cles[0]==='liv:4')"), 15000); chk("Responsable en congé : la tâche va à l'administrateur", ok and [t["assignee"] for t in par(await taches(a), "livraison") if t["auto"]["cles"] == ["liv:4"]] == [1])
        etat = await a.evaluate("()=>localStorage.getItem('__fakefs__')"); await b.close()

        # ---------- plusieurs appareils en même temps ----------
        b, ctx, x = await poste(pw, "ablaye"); log.attach(x, "x"); y = await ctx.new_page(); log.attach(y, "y"); z = await ctx.new_page(); log.attach(z, "z")
        for p in (y, z): await p.goto(url("workspace")); await p.wait_for_function("()=>session && gestionState && gestionState.orders", timeout=15000)
        await x.wait_for_timeout(300); await x.evaluate("()=>{ const f=JSON.parse(localStorage.getItem('__fakefs__')); f.ws_tasks={}; localStorage.setItem('__fakefs__',JSON.stringify(f)); window.dispatchEvent(new StorageEvent('storage',{key:'__fakefs__'})); }"); await x.wait_for_timeout(400)
        for _ in range(3): await asyncio.gather(*[p.evaluate("()=>TA.passer()") for p in (x, y, z)])
        for p in (x, y, z): await calme(p)
        T = await taches(x); cles = [c for t in T.values() for c in t.get("auto", {}).get("cles", [])]
        chk("Trois appareils au même instant : chaque situation a une seule tâche", len(cles) == len(set(cles)) == 9, str(sorted(cles)))
        # base périmée : la commande vient d'être livrée ailleurs, cet appareil ne le sait pas encore
        await x.evaluate("()=>{ const f=JSON.parse(localStorage.getItem('__fakefs__')); f.ws_tasks={}; const L=JSON.parse(f.erp_shards['orders.0'].items); L.find(o=>o.id===1).delivered=true; f.erp_shards['orders.0'].items=JSON.stringify(L); f.erp.meta.rev+=1; localStorage.setItem('__fakefs__',JSON.stringify(f)); window.dispatchEvent(new StorageEvent('storage',{key:'__fakefs__'})); }")
        await x.evaluate("()=>TA.passer()"); await until(lambda: x.evaluate("()=>wsTasks.length>3"), 15000); await calme(x); T = await taches(x)
        chk("Appareil en retard sur Gestion : il relit avant d'écrire, pas de fausse tâche", len(T) > 3 and not any("liv:1" in t["auto"]["cles"] for t in T.values() if "auto" in t), str(list(T)))
        # une vague de retards : une seule liste
        await x.evaluate("()=>{ const f=JSON.parse(localStorage.getItem('__fakefs__')); f.ws_tasks={}; const L=JSON.parse(f.erp_shards['orders.0'].items); for(let i=20;i<28;i++) L.push({id:i,num:'CMD-'+i,date:'2026-01-0'+(i-19),clientId:1,status:'pending',delivered:false,lines:[{productId:1,qty:1}],payments:[]}); f.erp_shards['orders.0'].items=JSON.stringify(L); f.erp.meta.rev+=1; localStorage.setItem('__fakefs__',JSON.stringify(f)); window.dispatchEvent(new StorageEvent('storage',{key:'__fakefs__'})); }")
        await x.evaluate("()=>loadGestion()"); await calme(x); L = par(await taches(x), "livraison")
        chk("Plus de cinq retards d'un coup : une liste, pas une avalanche", len(L) == 1 and len(L[0]["subtasks"]) == 11 and L[0]["title"] == "Livrer 11 commandes en retard", str([t["title"] for t in L]))
        await b.close()

        # ---------- droits ----------
        b, ctx, w = await poste(pw, "fatou"); log.attach(w, "fatou"); await until(lambda: w.evaluate("()=>wsTasks.length>0"), 12000); await calme(w); T = await taches(w)
        chk("Fatou, sans droit : son appareil crée livraisons et stock, pas les paiements", len(par(T, "livraison")) == 4 and len(par(T, "stock")) == 1 and par(T, "paiement") == [], str(list(T)))
        await w.evaluate("()=>wsAdd('ws_tasks',{id:'p1',title:'Relancer Clinique Yoff pour son paiement',assignee:1,status:'todo',due:today(),created:nowISO(),auto:{regle:'paiement',cles:['pay:2'],clos:[]}})"); await w.wait_for_timeout(400); await calme(w)
        t = await w.evaluate("()=>['tasks','feed','calendar','home','notifications'].map(v=>{ goView(v); return document.getElementById('content').innerText; }).join(' ')")
        chk("Fatou ne voit nulle part la tâche de paiement, et ne la ferme pas", "Clinique Yoff" not in t and (await taches(w))["p1"]["status"] == "todo", t[:300])
        chk("Pas de réglages pour un employé", await w.evaluate("()=>{ goView('tasks'); TA.fenetreReglages(); return !document.getElementById('task-auto') && !document.getElementById('modal').innerHTML; }"))
        await w.evaluate(PATCH, ["staff", "u4", {"perms": {"cash_view": True}}]); await w.evaluate("()=>{ const f=JSON.parse(localStorage.getItem('__fakefs__')); const c=JSON.parse(f.erp.meta.core); c.users.find(u=>u.id===4).perms={cash_view:true}; f.erp.meta.core=JSON.stringify(c); localStorage.setItem('__fakefs__',JSON.stringify(f)); return loadGestion(); }")
        chk("Droit accordé : la tâche de paiement apparaît sans reconnexion", await until(lambda: w.evaluate("()=>wsTasks.some(t=>t._id==='p1')"), 8000)); await b.close()

        # ---------- téléphone ----------
        b, ctx, m = await poste(pw, "ablaye", mobile=True, depuis=etat); log.attach(m, "mobile"); await m.wait_for_timeout(500)
        await m.evaluate("()=>goView('tasks')"); await m.wait_for_timeout(300); l1 = await m.evaluate("()=>document.documentElement.scrollWidth")
        await m.locator(".kcard:has-text('CMD-0004')").tap(); await m.wait_for_timeout(200); d = await m.evaluate("()=>{ const q=document.querySelector('.modal'); return { l:q.scrollWidth<=q.clientWidth, h:Math.min(...[...document.querySelectorAll('.ta-etat button')].map(b=>b.offsetHeight)) }; }")
        await m.locator("[data-tkst=done]").tap(); await m.wait_for_timeout(400); chk("Téléphone : tâche terminée en deux touches, aucun débordement", l1 <= 390 and d["l"] and d["h"] >= 38 and [t["status"] for t in par(await taches(m), "livraison") if t["auto"]["cles"] == ["liv:4"]] == ["done"], f"{l1} {d}")
        await m.locator("#task-auto").tap(); await m.wait_for_timeout(200); chk("Téléphone : réglages lisibles", await m.evaluate("()=>{ const q=document.querySelector('.modal'); return q.scrollWidth<=q.clientWidth; }"))
        await b.close()
    bad = [x for x in log.items if x[1] == "pageerror"]
    chk("Aucune erreur JavaScript", not bad, str(bad[:3]))
    print(f"\n{sum(1 for _,o in R if o)}/{len(R)} réussis")

asyncio.run(main())
