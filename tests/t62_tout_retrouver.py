"""Workspace — tout retrouver et « depuis votre dernière visite » : fautes, sons, numéros, phrases, droits, actions, clavier,
retour après une absence sur un ou deux appareils, téléphone, contraste. Données fictives, Firebase simulé."""
import asyncio, sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from harness import *
R = []
def chk(n, ok, d=""): R.append((n, bool(ok))); print("OK  " if ok else "FAIL", n, ("" if ok else d))
C = open(AUD / "contrast.js", encoding="utf-8").read()
BASE = r"""()=>{ if(localStorage.getItem('__fakefs__')) return;
  const H=n=>new Date(Date.now()-n*36e5).toISOString(), J=n=>H(n*24).slice(0,10), D=L=>Object.fromEntries(L.map(x=>[x.id,x]));
  const us=[[1,'Ablaye Mbow','ablaye','admin',{}],[2,'Awa <b>Sarr</b>','awa','staff',{}],[3,'Moussa Ndiaye','moussa','staff',{}],[4,'Fatou Diop','fatou','staff',{orders_create:true}]].map(([id,name,login,role,perms])=>({id,name,login,role,perms,active:true,authUid:'u'+id}));
  const ord=(id,num,c,x)=>({id,num,date:J(6),clientId:c,createdBy:'Fatou Diop',status:'pending',delivered:false,lines:[{productId:1,name:'Gobelet carton',price:1000,qty:10}],payments:[],...x});
  const O=[ord(42,'CMD-0042',1),ord(43,'CMD-0043',2,{dlv:{state:'expediee',driver:'Moussa Ndiaye',planned:J(1),history:[{ts:H(30).slice(0,16).replace('T',' '),by:'Awa',state:'expediee',driver:'Moussa Ndiaye'}]}}),ord(44,'CMD-0044',1,{status:'delivered',delivered:true,deliveredDate:J(4),payments:[{id:1,amount:10000,date:J(4),method:'Wave'}]})];
  const t=(id,title,assignee,x)=>({id,title,assignee,creator:1,priority:'low',due:'',status:'todo',subtasks:[],comments:[],created:H(100),...x});
  localStorage.setItem('__fakefs__',JSON.stringify({ erp:{meta:{rev:1,core:JSON.stringify({users:us,objectives:{}})}}, erp_shards:{'orders.0':{items:JSON.stringify(O)},'clients.0':{items:JSON.stringify([{id:1,name:'Hôtel Azur',zone:'Mbour',phone:'+221 77 123 45 67'},{id:2,name:'Pharmacie <i>Guigon</i>',zone:'Plateau',dial:'+221',local:'338210000'}])},'products.0':{items:JSON.stringify([{id:1,name:'Gobelet carton',price:1000,cost:637,stock:3,alert:5}])}},
    staff:Object.fromEntries(us.map(u=>['u'+u.id,{userId:u.id,role:u.role,active:true,name:u.name,perms:u.perms}])), staff_directory:Object.fromEntries(us.map(u=>[u.login,{email:u.login+'@staff.distrivia.app'}])),
    ws_tasks:D([t('t1','Compter les cartons',3,{due:J(2),linkOrder:'CMD-0042'}),t('t2','Relire les fiches',3,{due:J(-3)}),t('t3','Charger le camion',2,{due:J(2)}),t('t4','Vieux travail',3,{status:'done',doneAt:H(90),doneBy:3})]),
    ws_messages:D([{id:'m1',type:'chan',channel:'general',from:3,text:'Le transporteur passera au dépôt vers midi',mentions:[],readBy:[1,2,4],created:H(26)},{id:'m2',type:'dm',from:3,to:4,text:'Confidence zanzibar entre nous',mentions:[],readBy:[4],created:H(50)},{id:'m3',type:'chan',channel:'general',from:3,text:'Annonce zimbabwe programmée',prevu:true,mentions:[],readBy:[],created:H(-5)},
      {id:'m4',type:'chan',channel:'general',from:2,text:'Texte zoulou rappelé',recalled:true,mentions:[],readBy:[1],created:H(60)},{id:'e1',type:'email',from:2,to:[1],subject:'Contrat du garage',body:'Bonjour, le contrat est prêt.',readBy:[1],created:H(70)}]),
    ws_approvals:D([{id:'a1',title:'Remise pour Azur',kind:'discount',amount:24000,note:'Motif zeppelin',requester:3,approver:null,status:'pending',created:H(80)}]),
    ws_leave:D([{id:'l1',user:3,from:J(-5),to:J(-6),type:'Maladie',reason:'Opération zirconium',status:'pending',created:H(80)}]), ws_expenses:D([{id:'x1',userId:3,name:'Moussa Ndiaye',amount:12500,desc:'Gasoil',category:'Carburant',status:'pending',date:J(3),created:H(80)}]),
    ws_announcements:D([{id:'p1',type:'projet',title:'Conteneur de janvier',lead:1,author:1,status:'actif',created:H(200)},{id:'w1',type:'wiki',title:'Recevoir une palette',cat:'Procédures',body:'Vérifier le film étirable avant de signer.',author:1,created:H(300)},{id:'d1',type:'decision',title:'Livraison gratuite à Mbour',status:'en vigueur',decidedOn:J(9),author:1,created:H(210)},{id:'c1',type:'crm',client:'Hôtel Azur',clientId:1,status:'todo',note:'Doit 10 000 F',nextDate:J(1),author:4,created:H(200)}]),
    portal_threads:{h1:{party_name:'Hôtel Azur',messages:[{from:'client',text:'Une caisse est arrivée mouillée',date:H(40)},{from:'DISTRIVIA',by:'Awa',text:'Nous la remplaçons.',date:H(39)}],updated:H(39),unreadForAdmin:false}} }));
  localStorage.setItem('__fakeauth__',JSON.stringify(Object.fromEntries(us.map(u=>[u.login+'@staff.distrivia.app',{uid:'u'+u.id,pass:'essai1234',verified:true,name:u.name}])))); }"""
async def entrer(w, login):
    await w.goto(url("workspace")); await w.wait_for_timeout(300)
    if await w.locator("#lg-login").count() == 0: await w.evaluate("()=>logout()"); await w.wait_for_selector("#lg-login")
    await w.fill("#lg-login", login); await w.fill("#lg-pass", "essai1234"); await w.click("#lg-go"); await w.wait_for_function("()=>session && gestionState && gestionState.orders && wsTasks.length && wsMessages.length && webThreads.length && wsApprovals.length && wsLeave.length && wsExpenses.length && wsAnnouncements.length", timeout=15000); await w.wait_for_timeout(400)
async def poste(pw, log, login, mobile=False, avant=None):
    b, ctx = await new_ctx(pw, mobile); await ctx.add_init_script(f"({BASE})()")
    if avant: await ctx.add_init_script(avant)
    w = await ctx.new_page(); log.attach(w, login + ("-tel" if mobile else "")); await entrer(w, login); return b, ctx, w
base = lambda w, c: w.evaluate("c=>Object.values((JSON.parse(localStorage.getItem('__fakefs__'))||{})[c]||{})", c)
async def L(w, q): return await w.evaluate("q=>RU.chercher(q).L.map(d=>d.k+':'+d.id)", q)
texte = lambda w: w.evaluate("()=>document.getElementById('content').innerText")

async def trouver(pw, log):
    b, ctx, w = await poste(pw, log, "ablaye")
    for q, att in [("hotel azur", "cli:1"), ("hotl azurr", "cli:1"), ("AZUR", "cli:1"), ("mbour", "cli:1"), ("mousa", "pers:3"), ("mussa njaay", "pers:3"), ("jop", "pers:4"), ("farmacie", "cli:2"), ("cmd 42", "cmd:42"), ("0042", "cmd:42"), ("42", "cmd:42"), ("CMD-0043", "cmd:43"), ("77 123 45", "cli:1"), ("transpoteur", "msg:m1"), ("contrat garage", "mail:e1"), ("film etirable", "page:w1"), ("contener", "prj:p1"), ("gobelet", "pro:1"), ("caisse mouillee", "portail:h1"), ("pointage", "ecran:attendance"), ("livraison gratuite", "decision:d1")]:
        r = await L(w, q); chk(f"« {q} » mène à {att}", r and (r[0] == att or att in r[:3]), str(r[:6]))
    r = await L(w, "CMD-0042"); chk("Un numéro ne se devine pas : 42 ne ramène pas 43", "cmd:43" not in r and "cmd:44" not in r, str(r))
    chk("La tâche liée à une commande sort avec le nom de son client", "tache:t1" in await L(w, "azur")); chk("Rien d'inventé", await L(w, "xylophone") == [])
    for q, att in [("tâches de Moussa en retard", ["tache:t1"]), ("taches de mousa en retard", ["tache:t1"]), ("commandes en livraison", ["cmd:43"]), ("commandes impayées", ["cmd:42", "cmd:43"]), ("e-mails de Awa", ["mail:e1"]), ("projets en cours", ["prj:p1"]), ("tâches terminées", ["tache:t4"])]:
        r = await L(w, q); chk(f"Phrase « {q} »", sorted(r[:len(att)]) == sorted(att) and not [x for x in r[len(att):] if x.split(":")[0] == att[0].split(":")[0]], str(r))
    d = await w.evaluate("()=>{ const d=new Date(wsMessages.find(m=>m._id==='m1').created), n=new Date(); n.setHours(12); d.setHours(12); const j=Math.round((n-d)/864e5); return RU.lire(j===1?\"messages d'hier\":'messages avant-hier').per; }"); r = await L(w, "messages d'hier" if d[0] == "hier" else "messages avant-hier"); chk("Phrase « messages d'hier »", "msg:m1" in r and "msg:m2" not in r, str(r))
    chk("Mots ordinaires : pas de filtre inventé", await w.evaluate("()=>RU.lire('Relire les fiches').chips.length===0 && RU.lire('camion livré').chips.length===0"))
    # fenêtre, clavier, souris
    await w.keyboard.press("Control+k"); t = await w.inner_text("#cmdk-res"); chk("Ouverture au clavier : exemples et tous les écrans", "Essayez" in t and "Annuaire" in t and await w.evaluate("()=>document.activeElement.id") == "cmdk-input")
    await w.keyboard.type("azur"); ap = " ".join((await w.inner_text("#ru-ap")).split()); chk("Aperçu du client : téléphone, reste dû, commandes, tâches", all(x in ap for x in ("+221 77 123 45 67", "10 000 F", "CMD-0042", "Appeler", "WhatsApp")), ap)
    chk("Mots trouvés surlignés", await w.locator("#cmdk-res mark").count() > 2); await w.keyboard.press("ArrowDown"); i = await w.evaluate("()=>[document.querySelector('.cmdk-item.sel').id, document.getElementById('cmdk-input').getAttribute('aria-activedescendant')]"); chk("Flèches : la ligne choisie est annoncée", i[0] == i[1] == "ru-o1", str(i))
    await w.keyboard.press("ArrowUp"); await w.keyboard.press("Tab"); chk("Tab : va aux actions", await w.evaluate("()=>!!document.activeElement.closest('.ru-act')")); h = await w.evaluate("()=>[...document.querySelectorAll('.ru-ap [data-ru-lien]')].map(a=>a.getAttribute('href'))"); chk("Appeler et WhatsApp : bons numéros", h == ["tel:+221771234567", "https://wa.me/221771234567"], str(h))
    await w.keyboard.press("Escape"); chk("Échap ferme", await w.locator(".cmdk").count() == 0)
    await w.evaluate("()=>openCmdK()"); await w.fill("#cmdk-input", "cmd 42"); await w.keyboard.press("Enter"); await w.wait_for_timeout(300); chk("Entrée ouvre le dossier de la commande", await w.evaluate("()=>view+currentChannel") == "messagesobj:cmd:42")
    await w.evaluate("()=>openCmdK()"); chk("Ouverts récemment", "CMD-0042" in (await w.inner_text("#cmdk-res")).split("Accès rapide")[0]); await w.fill("#cmdk-input", "guigon"); chk("Nom neutralisé", await w.locator("#cmdk-res i i, .ru-ap h3 i").count() == 0 and "<i>Guigon</i>" in await w.inner_text("#cmdk-res"))
    await w.fill("#cmdk-input", "tâches en retard"); chk("Étiquettes de ce qui est compris", "Tâches" in await w.inner_text("#ru-f") and "en retard" in await w.inner_text("#ru-f")); await w.click("[data-ru-sauf=etat]"); chk("Une étiquette se retire", "en retard" not in " ".join(await w.locator(".ru-chip").all_inner_texts()))
    await w.fill("#cmdk-input", "compter les cartons"); await w.click("#ru-ap .ru-act >> text=Terminer"); await w.wait_for_timeout(600); x = [t for t in await base(w, "ws_tasks") if t["id"] == "t1"][0]; chk("Terminer une tâche sans quitter la recherche", x["status"] == "done" and x["doneBy"] == 1 and "terminée" in await w.inner_text("#cmdk-res"))
    await w.fill("#cmdk-input", "remise azur"); await w.click("#ru-ap .ru-act >> text=Approuver"); await w.wait_for_timeout(500); chk("Approuver depuis la recherche", (await base(w, "ws_approvals"))[0]["status"] == "approved")
    await w.fill("#cmdk-input", "Rappeler le garage demain à 9h"); chk("Une phrase devient un rappel", "Rappel : Rappeler le garage" in await w.inner_text("#cmdk-res")); await w.keyboard.press("Enter"); chk("… vérifié avant d'être enregistré", await w.input_value("#rp-t") == "Rappeler le garage" and await w.input_value("#rp-h") == "09:00" and not [m for m in await base(w, "ws_messages") if m["type"] == "rappel"]); await w.evaluate("()=>closeModal()")
    await w.evaluate("()=>openCmdK()"); await w.fill("#cmdk-input", "nouvelle tâche acheter du ruban demain"); await w.keyboard.press("Enter"); chk("Une phrase devient une tâche préparée", await w.input_value("#tk-title") == "Acheter du ruban" and await w.input_value("#tk-due") != ""); await w.evaluate("()=>closeModal()")
    await w.evaluate("()=>{ openCmdK(); }"); await w.fill("#cmdk-input", "livraison gratuite mbour"); await w.keyboard.press("Enter"); await w.wait_for_timeout(200); chk("La ligne cherchée est mise sous les yeux", "Livraison gratuite" in await w.inner_text(".ru-vise"))
    # base chargée
    ms = await w.evaluate("()=>{ const G='camion depot client facture livraison carton gobelet barquette palette transitaire'.split(' '); wsMessages=wsMessages.concat(Array.from({length:8000},(_,i)=>({_id:'z'+i,id:'z'+i,type:'chan',channel:'general',from:3,readBy:[1],mentions:[],created:new Date(Date.now()-i*6e5).toISOString(),text:'mot'+(i%3000).toString(36)+' '+G[i%10]+' '+G[(i*7)%10]+' numero '+i}))); const a=performance.now(); RU.chercher('azur'); const b=performance.now(); RU.chercher('transitare camoin'); return [b-a, performance.now()-b]; }"); chk("8 000 messages : une frappe reste immédiate", ms[1] < 400, str(ms)); print("     index puis frappe (ms) :", [round(x) for x in ms])
    lu = await w.evaluate("async()=>{ window.__lu=[]; window.__fsLecture=c=>__lu.push(c); __reseau(false); openCmdK(); const n=RU.chercher('azur').L.length; closeModal(); __reseau(true); return [n, __lu]; }"); chk("Sans réseau et sans aucune requête", lu[0] > 3 and lu[1] == [], str(lu)); await b.close()

async def droits(pw, log):
    b, ctx, w = await poste(pw, log, "awa")
    for q, quoi in [("zanzibar", "message privé des autres"), ("zimbabwe", "message programmé d'un collègue"), ("zoulou", "message rappelé"), ("zeppelin", "motif d'une demande"), ("zirconium", "motif d'un congé"), ("congé de Moussa", "congé d'un collègue"), ("gasoil", "note de frais d'un collègue"), ("637", "coût d'un produit"), ("relances", "relances clients"), ("24000", "montant d'une demande")]:
        r = await L(w, q); chk(f"Employée sans droit : {quoi} introuvable", not [x for x in r if x.split(":")[0] not in ("ecran", "faire", "pers", "tache") ], str(r))
    chk("Sans le droit : « impayé » n'est pas un filtre", await w.evaluate("()=>!RU.lire('commandes impayées').etat")); await w.evaluate("()=>openCmdK()"); t = await w.inner_text("#cmdk-res"); chk("Écrans réservés absents", "Historique" not in t and "Tableau de bord" not in t and "Relances clients" not in t)
    await w.fill("#cmdk-input", "azur"); t = await w.inner_text(".cmdk"); await w.fill("#cmdk-input", "cmd 42"); t += await w.inner_text(".cmdk"); chk("Client et commande : aucun montant", "Reste dû" not in t and "Montant" not in t and "10 000" not in t and "Nouvelle relance" not in t and "CMD-0042" in t, t); await w.evaluate("()=>closeModal()")
    chk("Demande d'un collègue : titre visible, ni montant ni bouton", await w.evaluate("()=>{ openCmdK(); const i=document.getElementById('cmdk-input'); i.value='remise azur'; i.oninput(); const t=document.querySelector('.cmdk').innerText; closeModal(); return t.includes('Remise pour Azur') && !/24\\s?000/.test(t) && !t.includes('Approuver'); }"))
    await w.evaluate("()=>{ const f=JSON.parse(localStorage.getItem('__fakefs__')); f.staff.u2.perms={cash_view:true}; const c=JSON.parse(f.erp.meta.core); c.users[1].perms={cash_view:true}; f.erp.meta.core=JSON.stringify(c); localStorage.setItem('__fakefs__',JSON.stringify(f)); window.dispatchEvent(new StorageEvent('storage',{key:'__fakefs__'})); return loadGestion(); }"); ok = await until(lambda: w.evaluate("()=>wsPeut('creances') && RU.chercher('relances').L.some(d=>d.k==='relance')"), 5000); chk("Droit ajouté : la recherche suit aussitôt", ok)
    await entrer(w, "fatou"); r = await L(w, "zanzibar"); chk("La destinataire retrouve son message privé", r == ["msg:m2"], str(r)); r = await L(w, "contrat"); chk("E-mail des autres introuvable", "mail:e1" not in r, str(r)); chk("Compte suivant : pas les « récents » du précédent", "Ouverts récemment" not in await w.evaluate("()=>{ openCmdK(); const t=document.getElementById('cmdk-res').innerText; closeModal(); return t; }")); await b.close()

# pendant l'absence d'Ablaye (parti il y a 20 h)
ABSENCE = r"""()=>{ if(localStorage.getItem('__absence__')) return; localStorage.setItem('__absence__','1'); const f=JSON.parse(localStorage.getItem('__fakefs__')), H=n=>new Date(Date.now()-n*36e5).toISOString(), G=n=>H(n).slice(0,16).replace('T',' ');
  f.ws_presence={'1':{userId:1,at:H(1),actif:Date.now()-20*36e5,cmd:44,absence:null}}; const M=(id,x)=>f.ws_messages[id]={id,mentions:[],readBy:[],type:'chan',...x};
  M('n1',{type:'dm',from:3,to:1,text:'On livre qui en premier ?',created:H(3)}); M('n2',{channel:'ventes',from:4,text:'@Ablaye tu valides ?',mentions:[1],created:H(4)}); M('n3',{channel:'general',from:2,text:'Camion au garage',created:H(5)}); M('n4',{channel:'general',from:2,text:'Vieux message',created:H(25)});
  f.ws_approvals.n={id:'n',title:'Remise Guigon',kind:'discount',amount:5000,requester:4,approver:null,status:'pending',created:H(6)}; f.ws_tasks.n={id:'n',title:'Payer le garage',assignee:1,creator:2,priority:'high',due:'',status:'todo',subtasks:[],comments:[],created:H(4)};
  Object.assign(f.ws_tasks.t2,{status:'done',doneAt:H(2),doneBy:3}); f.ws_announcements.n={id:'n',title:'Inventaire <b>samedi</b>',body:'8 h',author:2,created:H(7)}; f.portal_threads.h2={party_name:'Pharmacie Guigon',messages:[{from:'client',text:'Et ma commande ?',date:H(2)}],unreadForAdmin:true,updated:H(2)};
  const O=JSON.parse(f.erp_shards['orders.0'].items); O.push({...O[0],id:45,num:'CMD-0045',date:H(1).slice(0,10)}); O[1].dlv={...O[1].dlv,state:'echouee',history:[...O[1].dlv.history,{ts:G(3),by:'Moussa',state:'echouee',motif:'client absent'}]}; O[0].payments=[{id:1,amount:4000,method:'Wave',date:H(2).slice(0,10),ts:G(2)}]; f.erp_shards['orders.0'].items=JSON.stringify(O); localStorage.setItem('__fakefs__',JSON.stringify(f)); }"""
async def absence(pw, log):
    b, ctx, w = await poste(pw, log, "ablaye", avant=f"({ABSENCE})()")
    N = await w.evaluate("()=>NV.lignes().map(x=>x.g+'|'+x.t.replace(/<\\/?b>/g,'')+'|'+x.s)"); t = "\n".join(N)
    for quoi, mot in [("message qui me cite", "Fatou Diop vous cite dans #ventes"), ("message privé", "Moussa Ndiaye vous a écrit"), ("demande à valider", "Fatou Diop attend votre accord"), ("tâche confiée", "Payer le garage"), ("tâche terminée par un collègue", "a terminé"), ("client du Portail", "Pharmacie Guigon a écrit"), ("nouvelle commande", "CMD-0045"), ("livraison échouée et sa raison", "client absent"), ("encaissement", "4"), ("annonce", "Annonce"), ("conversation d'équipe", "1 nouveau message dans #général")]: chk(f"Au retour : {quoi}", mot in t, t)
    chk("Rien d'avant le départ", "Vieux message" not in t and "2 nouveaux messages" not in t and "Remise pour Azur" not in t); chk("Ce qui m'attend passe avant le reste", N[0].startswith("vous") and t.index("attend votre accord") < t.index("a échoué" if "a échoué" in t else "Livraison échouée") < t.index("Annonce") < t.index("a terminé"), t)
    p = await w.inner_text("#nv"); chk("Accueil : le panneau, avec l'heure du départ", "Depuis votre dernière visite" in p and " à " in p and "nouveautés" in p, p); n = len(N)
    await w.click("#nv-tout"); f = await w.inner_text(".modal"); chk("Tout voir, rangé en trois groupes, texte neutralisé", all(x in f for x in ("Pour vous", "Clients et commandes", "Dans l'équipe", "Inventaire <b>samedi</b>")), f); await w.click(".modal [title=Approuver]")
    async def approuvee(): return [a for a in await base(w, "ws_approvals") if a["id"] == "n"][0]["status"] == "approved" and await w.evaluate("()=>NV.nombre()") == n - 1
    chk("Approuver sur place : la ligne s'en va", await until(approuvee, 5000))
    await w.evaluate("()=>{ const x=NV.lignes().find(x=>x.t.includes('vous a écrit')); x.ouvrir(); }"); await w.wait_for_timeout(500); chk("Une ligne mène au message, qui n'est plus « manqué »", await w.evaluate("()=>view") == "messages" and "vous a écrit" not in await w.evaluate("()=>NV.lignes().map(x=>x.t).join()"))
    await w.reload(); await w.wait_for_function("()=>session && gestionState && gestionState.orders && wsTasks.length && wsAnnouncements.length", timeout=15000); await w.wait_for_timeout(500); chk("Page rechargée : le résumé est toujours là", await w.locator("#nv").count() == 1)
    w2 = await ctx.new_page(); log.attach(w2, "second"); await w2.goto(url("workspace")); await w2.wait_for_function("()=>session && gestionState && gestionState.orders && wsAnnouncements.length", timeout=15000); await w2.wait_for_timeout(600); a = await w2.locator("#nv").count(); await w2.click("#nv-vu"); await w2.wait_for_timeout(300); c = await w2.locator("#nv").count(); ok = await until(lambda: w.evaluate("()=>!document.getElementById('nv')"), 4000); chk("« C'est vu » vaut sur tous les appareils", a == 1 and c == 0 and ok, f"{a} {c} {ok}"); await b.close()

async def onglet(pw, log):
    """Un onglet resté ouvert : seule une vraie activité compte."""
    b, ctx = await new_ctx(pw); await ctx.add_init_script(f"({BASE})()"); w = await ctx.new_page(); log.attach(w, "onglet"); await w.clock.install(); await entrer(w, "ablaye"); chk("Première visite : pas de résumé", await w.locator("#nv").count() == 0 and await w.evaluate("()=>NV.nombre()") == 0)
    await w.mouse.click(700, 5); await w.clock.fast_forward(10 * 60000); await w.evaluate("()=>wsAdd('ws_announcements',{id:'z1',title:'Courte pause',body:'',author:2,created:nowISO()})"); await w.mouse.click(700, 5); await w.wait_for_timeout(200); chk("Dix minutes sans toucher : ce n'est pas une absence", await w.evaluate("()=>NV.nombre()") == 0)
    await w.clock.fast_forward(60 * 60000); await w.evaluate("()=>wsAdd('ws_announcements',{id:'z2',title:'Pendant la nuit',body:'',author:2,created:nowISO()})"); await w.clock.fast_forward(9 * 3600000); await w.wait_for_timeout(200); await w.mouse.click(700, 5); await w.clock.run_for(100); await w.wait_for_timeout(300); await w.evaluate("()=>renderMain()"); p = await w.evaluate("()=>(document.getElementById('nv')||{innerText:''}).innerText"); chk("Onglet ouvert toute la nuit : résumé au premier geste", "Pendant la nuit" in p and "Courte pause" not in p, p)
    await w.clock.fast_forward(2 * 3600000); await w.evaluate("()=>wsAdd('ws_announcements',{id:'z3',title:'Plus tard',body:'',author:2,created:nowISO()})"); await w.clock.fast_forward(3600000); await w.mouse.click(700, 5); t = await w.evaluate("()=>NV.lignes().map(x=>x.t).join()"); chk("Pas encore vu : la nouvelle absence s'ajoute à la précédente", "Pendant la nuit" in t and "Plus tard" in t, t); await b.close()

async def telephone(pw, log):
    b, ctx, w = await poste(pw, log, "ablaye", True, f"({ABSENCE})()"); await w.wait_for_timeout(300)
    chk("Téléphone : résumé sur l'accueil, sans débordement", await w.locator("#nv .nv-l").count() == 4 and await w.evaluate("()=>document.documentElement.scrollWidth") <= 390); await w.locator("#m-search").tap(); await w.fill("#cmdk-input", "azur"); r = await w.evaluate("()=>{ const c=document.querySelector('.cmdk').getBoundingClientRect(), z=document.getElementById('cmdk-res'); return [c.width, c.height, z.scrollWidth<=z.clientWidth, Math.min(...[...document.querySelectorAll('.cmdk-item,.ru-plus')].map(x=>x.offsetHeight))]; }"); chk("Téléphone : plein écran, cibles assez grandes", r[0] == 390 and r[1] == 844 and r[2] and r[3] >= 44, str(r))
    await w.locator(".ru-plus").first.tap(); chk("Téléphone : actions sous la ligne", "Appeler" in await w.inner_text("#cmdk-res .ru-act")); await w.locator(".cmdk-item").first.tap(); await w.wait_for_timeout(300); chk("Téléphone : un toucher ouvre", await w.evaluate("()=>view") == "messages" and await w.locator(".cmdk").count() == 0); await contrastes(w, "Téléphone"); await b.close()

async def contrastes(w, nom):
    for th in ("light", "dark"):
        await w.evaluate(f"()=>{{ theme='{th}'; applyTheme(); goView('home'); }}"); bas = []
        for s in ("()=>{}", "()=>openCmdK()", "()=>{ const i=document.getElementById('cmdk-input'); i.value='tâches de Moussa'; i.oninput(); }", "()=>{ const i=document.getElementById('cmdk-input'); i.value='azur'; i.oninput(); }", "()=>{ closeModal(); NV.fenetre(); }"):
            await w.evaluate(s); await w.wait_for_timeout(350); bas += [(f["txt"], f["fg"], f["bg"], f["ratio"]) for f in (await w.evaluate(C))["fails"]]
        await w.evaluate("()=>closeModal()"); chk(f"{nom}, thème {th} : contraste AA", not bas, json.dumps(bas[:6], ensure_ascii=False))
async def aspect(pw, log):
    b, ctx, w = await poste(pw, log, "ablaye", avant=f"({ABSENCE})()"); await contrastes(w, "Ordinateur"); larges = []
    for l in (1366, 1024, 860, 768):
        await w.set_viewport_size({"width": l, "height": 768}); await w.wait_for_timeout(350); await w.evaluate("()=>{ goView('home'); openCmdK(); const i=document.getElementById('cmdk-input'); i.value='azur'; i.oninput(); }")
        if await w.evaluate("()=>{ const c=document.querySelector('.cmdk'), z=document.getElementById('cmdk-res'); return document.documentElement.scrollWidth>innerWidth+1 || c.scrollWidth>c.clientWidth || z.scrollWidth>z.clientWidth; }"): larges.append(l)
    chk("1366 à 768 px : aucun débordement", not larges, str(larges)); await b.close()

async def main():
    serve(); log = Log()
    async with async_playwright() as pw: await asyncio.gather(*(f(pw, log) for f in (trouver, droits, absence, onglet, telephone, aspect)))
    err = [x for x in log.items if x[1] == "pageerror"]; chk("Aucune erreur JavaScript", not err, str(err[:3]))
    print(f"\n{sum(1 for _, o in R if o)}/{len(R)} réussis"); sys.exit(0 if all(o for _, o in R) else 1)

asyncio.run(main())
