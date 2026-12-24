"""Workspace — projets, rappels et historique des actions : modèles, avancement, phrases, répétition, rappel d'un collègue,
vie privée, journal des administrateurs, droits, saisie conservée, téléphone. Base isolée (faux Firebase)."""
import asyncio, sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from harness import *
R = []
def chk(n, ok, d=""): R.append((n, bool(ok))); print("OK  " if ok else "FAIL", n, ("" if ok else d))
BASE = """()=>{ if(localStorage.getItem('__fakefs__')) return;
  const us=[[1,'Ablaye','ablaye','admin'],[2,'Awa <b>Sarr</b>','awa','staff'],[3,'Moussa Ndiaye','moussa','staff']].map(([id,name,login,role])=>({id,name,login,role,perms:{},active:true,authUid:'u'+id})), H=new Date(Date.now()-86400000).toISOString();
  localStorage.setItem('__fakefs__',JSON.stringify({ erp:{meta:{rev:1,core:JSON.stringify({users:us,objectives:{}})}}, erp_shards:{'orders.0':{items:'[]'},'clients.0':{items:JSON.stringify([{id:1,name:'Hôtel Azur'}])},'products.0':{items:'[]'}},
    staff:Object.fromEntries(us.map(u=>['u'+u.id,{userId:u.id,role:u.role,active:true,name:u.name,perms:{}}])), staff_directory:Object.fromEntries(us.map(u=>[u.login,{email:u.login+'@staff.distrivia.app'}])),
    ws_tasks:{v1:{id:'v1',title:'Ancienne tâche',assignee:3,creator:1,priority:'low',due:'',status:'done',doneAt:H,doneBy:3,subtasks:[],comments:[],created:H}, v2:{id:'v2',title:'Compter les cartons',assignee:3,creator:1,priority:'low',due:'',status:'todo',subtasks:[{text:'Allée A',done:false}],comments:[],created:H}},
    ws_announcements:{a1:{id:'a1',title:'Fermeture jeudi',body:'',author:1,created:H}}, ws_expenses:{e1:{id:'e1',userId:3,name:'Moussa Ndiaye',amount:12500,status:'pending',created:H}},
    audit_log:{g1:{uid:'u2',user:'Nom falsifié',action:'Commande CMD-0001 créée',app:'gestion',at:{__ts:Date.now()-7200000}}} }));
  localStorage.setItem('__fakeauth__',JSON.stringify(Object.fromEntries(us.map(u=>[u.login+'@staff.distrivia.app',{uid:'u'+u.id,pass:'essai1234',verified:true,name:u.name}])))); }"""
async def entrer(w, login):
    await w.goto(url("workspace")); await w.wait_for_timeout(300)
    if await w.locator("#lg-login").count() == 0: await w.evaluate("()=>logout()"); await w.wait_for_selector("#lg-login")
    await w.fill("#lg-login", login); await w.fill("#lg-pass", "essai1234"); await w.click("#lg-go"); await w.wait_for_function("()=>session && gestionState && gestionState.orders && wsTasks.length", timeout=15000); await w.wait_for_timeout(300)
async def poste(pw, log, login, mobile=False, heure=None):
    b, ctx = await new_ctx(pw, mobile); await ctx.add_init_script(f"({BASE})()"); w = await ctx.new_page(); log.attach(w, login + ("-tel" if mobile else ""))
    if heure: await w.clock.install(time=heure)
    await entrer(w, login); return b, ctx, w
base = lambda w, c: w.evaluate("c=>Object.values((JSON.parse(localStorage.getItem('__fakefs__'))||{})[c]||{})", c)
texte = lambda w: w.evaluate("()=>document.getElementById('content').innerText")
async def journal(w): return [x["action"] for x in await base(w, "audit_log")]

async def projets(pw, log):
    b, ctx, w = await poste(pw, log, "ablaye")
    await w.click("[data-nav=projects]"); await w.click("[data-pj-mo=conteneur]"); await w.click("#pj-ok"); chk("Projet sans nom refusé", await w.evaluate("()=>PJ.tous().length") == 0)
    await w.fill("#pj-n", "Conteneur <i>A</i>"); fin = await w.evaluate("()=>new Date(Date.now()+8*86400000).toISOString().slice(0,10)"); await w.fill("#pj-e", fin); await w.wait_for_timeout(1300); await w.click("#pj-ok")
    await until(lambda: w.evaluate("()=>PJ.tous().length && PJ.taches(PJ.tous()[0]._id).length===6"), 5000); T = [t for t in await base(w, "ws_tasks") if t.get("projet")]; auj = await w.evaluate("()=>today()")
    chk("Modèle : six tâches datées à rebours, jamais dans le passé", len(T) == 6 and max(t["due"] for t in T) == fin and min(t["due"] for t in T) == auj and all(t["assignee"] == 1 for t in T), str([t["due"] for t in T]))
    await w.wait_for_timeout(300); t = await texte(w); chk("Projet ouvert après sa création, nom neutralisé", "Conteneur <i>A</i>" in t and "0 %" in t and "0 sur 6 tâches" in t, t[:300])
    await w.fill("#pj-at", "Payer la douane"); await w.select_option("#pj-aq", "3"); await w.fill("#pj-ad", "2026-01-05"); await w.click("#pj-ao"); await until(lambda: w.evaluate("()=>PJ.taches(PJ.tous()[0]._id).length===7"), 4000); await w.wait_for_timeout(200)
    x = [t for t in await base(w, "ws_tasks") if t["title"] == "Payer la douane"][0]; t = await texte(w); chk("Tâche ajoutée au projet pour un collègue, retard compté", x["assignee"] == 3 and x["creator"] == 1 and "1 en retard" in t)
    # un collègue change une tâche pendant que l'on écrit
    await w.fill("#pj-at", "Texte en cours"); w2 = await ctx.new_page(); log.attach(w2, "deuxieme"); await w2.goto(url("workspace")); await w2.wait_for_function("()=>session && wsTasks.length>5", timeout=15000)
    await w2.evaluate("i=>wsUpdate('ws_tasks',i,{status:'done',doneAt:nowISO(),doneBy:3})", x["id"]); ok = await until(lambda: w.evaluate("()=>document.getElementById('content').innerText.includes('1 sur 7')"), 5000)
    chk("Avancement en direct, texte en cours d'écriture conservé", ok and await w.input_value("#pj-at") == "Texte en cours" and await w.evaluate("()=>document.activeElement.id") == "pj-at"); await w2.close()
    await w.click(f"[data-task='{x['id']}']"); m = await w.evaluate("()=>document.querySelector('.modal').textContent"); chk("Fiche de tâche : projet et historique", await w.input_value("#tk-pj") == x["projet"] and "Historique" in m and "Terminée" in m)
    await w.select_option("#tk-pj", ""); await w.click("#tk-save"); await w.wait_for_timeout(400); x = [t for t in await base(w, "ws_tasks") if t["id"] == x["id"]][0]; chk("Tâche sortie du projet, et c'est écrit", x["projet"] == "" and "Sortie du projet" in x["hist"][-1]["txt"], str(x["hist"]))
    await w.evaluate("()=>document.activeElement.blur()"); await w.click("#pj-conv"); await w.wait_for_timeout(400); chk("Conversation du projet dans la messagerie, avec sa fiche", (await w.evaluate("()=>view+' '+currentChannel")).startswith("messages obj:prj:") and await w.evaluate("()=>document.querySelector('.mg-tete-t').textContent.includes('Conteneur <i>A</i>')"))
    await w.evaluate("()=>PJ.ouvrir(PJ.tous()[0]._id)"); await w.click("[data-pj-st=termine]"); m = await w.inner_text(".modal"); await w.click("#cf-ok"); await w.wait_for_timeout(400); t = await texte(w)
    chk("Terminer : prévient des tâches ouvertes, garde le projet", "6 tâches à finir" in m and (await base(w, "ws_announcements"))[1]["status"] == "termine" and "Rouvrir" in t, m + t[:200])
    hors = await w.evaluate("()=>['announcements','home'].map(v=>{ goView(v); const P=[...document.querySelectorAll('.annonce,.panel h3')].map(x=>x.innerText).join(' '); return P.includes('Conteneur'); })"); chk("Un projet n'est jamais pris pour une annonce", hors == [False, False], str(hors))
    f = await w.evaluate("()=>{ goView('feed'); return document.getElementById('content').innerText; }"); chk("Fil d'activité : ouverture et fin du projet", "a ouvert le projet" in f and "terminé ✓" in f)
    # droits
    await entrer(w, "awa"); await w.evaluate("()=>PJ.ouvrir(PJ.tous()[0]._id)"); await w.wait_for_timeout(200); chk("Employée non responsable : lit le projet, ne le gère pas", "Conteneur" in await texte(w) and await w.locator("#pj-mod,[data-pj-st]").count() == 0)
    await b.close()

async def historique(pw, log):
    b, ctx, w = await poste(pw, log, "moussa")
    await w.evaluate("()=>goView('tasks')"); await w.click("[data-task=v2]"); await w.check("[data-sub='0']"); await w.wait_for_timeout(300); await w.fill("#tk-cnew", "Secret de fabrication"); await w.click("#tk-cadd"); await w.wait_for_timeout(300); await w.click("[data-tkst=done]"); await w.wait_for_timeout(300)
    v2 = [t for t in await base(w, "ws_tasks") if t["id"] == "v2"][0]; H = [h["txt"] for h in v2["hist"]]; chk("Tâche : étape, commentaire et fin notés, avec l'auteur", H == ["Étape faite : Allée A", "Commentaire ajouté", "Terminée"] and all(h["by"] == 3 for h in v2["hist"]), str(H))
    n = len(await journal(w)); await w.evaluate("()=>wsUpdate('ws_tasks','v2',{status:'done',title:'Compter les cartons'})"); await w.wait_for_timeout(200); chk("Enregistrer sans rien changer n'ajoute rien", len(await journal(w)) == n)
    await w.evaluate("()=>wsAdd('ws_messages',{id:'m9',type:'dm',from:3,to:2,text:'Message prive',created:nowISO()})"); await w.evaluate("()=>RP.creer({text:'Rappel prive',to:3,at:new Date(Date.now()+9e6).toISOString()})"); await w.wait_for_timeout(200)
    J = " ".join(await journal(w)); chk("Journal : rien des messages, rappels ni du texte des commentaires", "prive" not in J and "Secret" not in J and "commentaire ajouté" in J, J)
    a = await w.evaluate("()=>{ taskDialog(wsTasks.find(t=>t._id==='v1')); const x=document.querySelector('.su-h').innerText||document.querySelector('.su-h').textContent; closeModal(); return x; }"); chk("Tâche d'avant l'historique : création et fin retrouvées", "Terminée" in a and "Créée" in a, a)
    lu = await w.evaluate("()=>{ window.__lu=[]; window.__fsLecture=c=>__lu.push(c); goView('historique'); return [!!document.getElementById('ws-reserve'), !!document.querySelector('[data-nav=historique]')]; }"); await w.wait_for_timeout(200)
    chk("Employé : pas d'entrée dans le menu, écran réservé, journal jamais lu", lu == [True, False] and "audit_log" not in await w.evaluate("()=>__lu"), str(lu))
    chk("Employé : absent de la recherche rapide", await w.evaluate("()=>{ openCmdK(); const t=document.getElementById('cmdk-res').innerText; closeModal(); return !t.includes('Historique') && t.includes('Rappels'); }"))
    # si le journal refuse, le travail passe quand même
    await w.evaluate("()=>{ const c=fdb.collection.bind(fdb); fdb.collection=n=>n==='audit_log'?{add:()=>Promise.reject({code:'permission-denied'})}:c(n); return wsUpdate('ws_tasks','v2',{status:'todo'}); }"); chk("Journal refusé : la tâche est quand même enregistrée", [t["status"] for t in await base(w, "ws_tasks") if t["id"] == "v2"] == ["todo"])
    await entrer(w, "ablaye"); await w.evaluate("async()=>{ await decideExpense('e1','approved'); await wsDelete('ws_tasks','v1'); await wsUpdate('ws_announcements','a1',{pinned:true}); }"); await w.wait_for_timeout(300); await w.click("[data-nav=historique]"); await w.wait_for_timeout(500); t = await texte(w)
    chk("Administrateur : décisions, suppressions, annonces et actions de Gestion", all(k in t for k in ["Note de frais de Moussa Ndiaye (12 500 F) : approuvée", "Tâche « Ancienne tâche » : supprimée", "Annonce « Fermeture jeudi » : épinglée", "Commande CMD-0001 créée"]), t)
    chk("Nom tiré du compte connecté, pas du texte écrit, et neutralisé", "Nom falsifié" not in t and "Awa <b>Sarr</b>" in t)
    await w.click("[data-ha-qui='Moussa Ndiaye']"); t = await w.inner_text("#ha-l"); chk("Filtrer sur une personne", "Étape faite" not in t and "étape faite : Allée A" in t and "supprimée" not in t, t); await w.wait_for_timeout(1300); await w.click("[data-ha-qui='Moussa Ndiaye']")
    await w.fill("#ha-q", "fermeture"); chk("Chercher un mot", await w.locator(".su-l").count() == 1); await w.fill("#ha-q", ""); await w.select_option("#ha-g", "gestion"); chk("Ne garder que Gestion", await w.locator(".su-l").count() == 1); await w.select_option("#ha-g", "")
    await w.evaluate("()=>{ const f=JSON.parse(localStorage.getItem('__fakefs__')); for(let i=0;i<230;i++) f.audit_log['z'+i]={uid:'u1',action:'Vieille action '+i,app:'gestion',at:{__ts:Date.now()-864e5*3-i*1000}}; localStorage.setItem('__fakefs__',JSON.stringify(f)); }"); await w.wait_for_timeout(1300); await w.click("#ha-maj"); await w.wait_for_timeout(300); n1 = await w.locator(".su-l").count()
    await w.click("#ha-plus"); await w.wait_for_timeout(300); n2 = await w.locator(".su-l").count(); u = await w.evaluate("()=>new Set([...document.querySelectorAll('.su-l p')].map(x=>x.innerText).filter(x=>x.startsWith('Vieille'))).size"); chk("Lecture par 200, puis les plus anciennes, sans doublon ni manque", n1 == 200 and n2 > 230 and u == 230 and "Tout l'historique" in await texte(w), f"{n1} {n2} {u}")
    await b.close()

async def rappels(pw, log):
    b, ctx, w = await poste(pw, log, "ablaye", heure="2026-12-24T10:00:00Z")               # un jeudi, 10 h à Dakar
    L = [("Rappeler Hôtel Azur demain à 9 h", "2026-12-25T09:00", "", 1, "Rappeler Hôtel Azur"), ("Rappeler à Moussa de charger le camion demain à 7h30", "2026-12-25T07:30", "", 3, "Charger le camion"), ("appeler la banque dans 2 heures", "2026-12-24T12:00", "", 1, "Appeler la banque"),
         ("Compter la caisse chaque jour à 18h", "2026-12-24T18:00", "jour", 1, "Compter la caisse"), ("Réunion d'équipe tous les lundis à 8 h", "2026-12-28T08:00", "semaine", 1, "Réunion d'équipe"), ("Ranger le dépôt tous les jeudis à 17h", "2026-12-24T17:00", "semaine", 1, "Ranger le dépôt"), ("me rappeler de payer le loyer le 5 janvier", "2027-01-05T08:00", "", 1, "Payer le loyer"), ("fermer le dépôt ce soir", "2026-12-24T18:00", "", 1, "Fermer le dépôt"), ("sortir les poubelles à 9h", "2026-12-25T09:00", "", 1, "Sortir les poubelles")]
    for p, at, rep, to, txt in L:
        x = await w.evaluate("p=>RP.lire(p)", p); chk(f"Phrase : « {p} »", x["at"][:16] == at and x["rep"] == rep and x["to"] == to and x["text"] == txt, json.dumps(x, ensure_ascii=False))
    x = await w.evaluate("()=>RP.lire('Penser aux étiquettes')"); chk("Phrase sans date : on demande quand", x["at"] == "" and x["text"] == "Penser aux étiquettes")
    p = await w.evaluate("()=>RP.prochain({at:'2026-01-31T08:00:00.000Z',rep:'mois',reactions:{}})"); chk("Chaque mois, le 31 : prochain rappel le 31 décembre", p[:16] == "2026-12-31T08:00", p); p = await w.evaluate("()=>RP.prochain({at:'2026-01-31T08:00:00.000Z',rep:'mois',reactions:{suivi:{at:'2027-01-31T08:00:00.000Z'}}})"); chk("Puis le 28 février, sans glisser", p[:10] == "2027-02-28", p)
    await w.click("[data-nav=rappels]"); await w.fill("#rp-q", "Appeler le transitaire dans 10 minutes"); a = await w.inner_text("#rp-a"); await w.press("#rp-q", "Enter"); await w.wait_for_timeout(300); chk("Aperçu avant d'ajouter, puis rappel enregistré", "Aujourd'hui à 10 h 10" in a and "Appeler le transitaire" in await texte(w), a)
    await w.evaluate("()=>goView('home')"); avant = await w.locator("#rp-c").count(); await w.clock.fast_forward(11 * 60000); await w.wait_for_timeout(200); chk("Rien avant l'heure, puis la carte apparaît seule", avant == 0 and "Appeler le transitaire" in await w.inner_text("#rp-c"))
    chk("Cloche et compteur", "Rappel : Appeler le transitaire" in await w.evaluate("()=>{ goView('notifications'); return document.getElementById('content').innerText; }") and await w.inner_text("#badge-rappels") == "1")
    await w.click("#rp-c [data-rp-tard]"); await w.click("#rp-c [data-m='60']"); await w.wait_for_timeout(300); await w.clock.run_for(200); chk("« Dans 1 heure » : la carte s'en va", await w.locator("#rp-c").count() == 0)
    await w.clock.fast_forward(61 * 60000); await w.wait_for_timeout(200); chk("Une heure après, elle revient", await w.locator("#rp-c").count() == 1); await w.click("#rp-c [data-rp-fait]"); await w.wait_for_timeout(200); await w.clock.fast_forward(120000); await w.wait_for_timeout(200)
    chk("« C'est fait » : terminé, il ne sonne plus", await w.locator("#rp-c").count() == 0 and [r["reactions"]["suivi"].get("fait") is not None for r in await base(w, "ws_messages") if r["type"] == "rappel"] == [True])
    await w.evaluate("()=>RP.creer({text:'Caisse',to:1,rep:'jour',at:new Date(Date.now()+60000).toISOString()})"); await w.clock.fast_forward(120000); await w.wait_for_timeout(200); await w.click("#rp-c [data-rp-fait]"); await w.wait_for_timeout(200); s = [r for r in await base(w, "ws_messages") if r["text"] == "Caisse"][0]; chk("Répété chaque jour : fait aujourd'hui, prévu demain", s["reactions"]["suivi"]["at"][:10] == "2026-12-25" and not s["reactions"]["suivi"].get("fait"), str(s))
    # sur une tâche
    await w.evaluate("()=>taskDialog(wsTasks.find(t=>t._id==='v2'))"); await w.click("#tk-rap"); t = await w.input_value("#rp-t"); await w.click("[data-rp-ch] >> nth=0"); await w.click("#rp-go"); await w.wait_for_timeout(300); await w.evaluate("()=>wsUpdate('ws_tasks','v2',{status:'done',doneAt:nowISO(),doneBy:3})"); await w.clock.fast_forward(62 * 60000); await w.wait_for_timeout(200)
    chk("Rappel d'une tâche : inutile de sonner si elle est finie", t == "Compter les cartons" and await w.locator("#rp-c").count() == 0)
    # pour un collègue, vie privée
    await w.evaluate("()=>goView('rappels')"); await w.fill("#rp-q", "Rappeler à Moussa de charger le camion dans 5 min"); await w.click("#rp-ok"); await w.wait_for_timeout(300); chk("Envoyé à un collègue : suivi chez l'auteur, ne sonne pas chez lui", "pour Moussa Ndiaye" in await texte(w))
    await w.clock.fast_forward(6 * 60000); await w.wait_for_timeout(200); chk("… et il ne sonne pas chez l'auteur", await w.locator("#rp-c").count() == 0)
    await w.evaluate("()=>{ window.__fsRefus=null; }"); await entrer(w, "awa"); await w.wait_for_timeout(300); chk("Une autre employée n'en voit rien", await w.evaluate("()=>wsMessages.filter(m=>m.type==='rappel').length") == 0 and await w.locator("#rp-c").count() == 0)
    await entrer(w, "moussa"); await until(lambda: w.locator("#rp-c").count(), 4000); c = await w.inner_text("#rp-c"); chk("Application fermée à l'heure dite : le rappel attend à l'ouverture", "Charger le camion" in c and "de la part de Ablaye" in c, c)
    await w.evaluate("()=>{ window.__fsRefus=(c,i,p,d)=>c==='ws_messages' && d.from!==session.userId && Object.keys(p).some(k=>!/^(reactions|poll|readBy|flaggedBy)(\\.|$)/.test(k)); }"); await w.click("#rp-c [data-rp-fait]"); await w.wait_for_timeout(300); chk("Le destinataire répond dans la limite des règles de la base", await w.locator("#rp-c").count() == 0)
    await entrer(w, "ablaye"); await w.evaluate("()=>goView('rappels')"); await w.wait_for_timeout(300); t = await texte(w); chk("L'auteur voit que c'est fait", "Charger le camion" in t and "Fait" in t.split("Envoyés à l'équipe")[1], t)
    await w.evaluate("()=>goView('calendar')"); await w.wait_for_timeout(200); chk("Calendrier : mes rappels y sont", await w.locator(".cal-ev.rappel").count() >= 1); await b.close()

async def telephone(pw, log):
    b, ctx, w = await poste(pw, log, "ablaye", True)
    await w.evaluate("()=>RP.creer({text:'Appeler le transitaire de Dakar pour le conteneur',to:1,at:new Date(Date.now()-1000).toISOString()})"); await w.wait_for_timeout(400); r = await w.evaluate("()=>{ const q=document.getElementById('rp-c').getBoundingClientRect(); return [q.left>=0 && q.right<=390, Math.min(...[...document.querySelectorAll('#rp-c .rp-b button')].map(x=>x.offsetHeight))]; }"); chk("Téléphone : la carte tient dans l'écran, boutons faciles à toucher", r[0] and r[1] >= 40, str(r))
    await w.locator("[data-rp-reduire]").tap(); chk("Téléphone : la carte se réduit", await w.evaluate("()=>document.getElementById('rp-c').offsetWidth") < 200)
    await w.evaluate("()=>goView('projects')"); await w.locator("#pj-new").tap(); await w.fill("#pj-n", "Inventaire"); await w.select_option("#pj-m", "inventaire"); ok = await w.evaluate("()=>{ const q=document.querySelector('.modal'); return q.scrollWidth<=q.clientWidth; }"); await w.locator("#pj-ok").tap(); await w.wait_for_timeout(700)
    chk("Téléphone : projet créé et ouvert, aucun débordement", ok and "Inventaire" in await texte(w) and await w.evaluate("()=>document.documentElement.scrollWidth") <= 390); await w.locator("#m-back").tap(); l = await w.locator(".pj-c").count(); await w.locator("#m-back").tap(); await w.wait_for_timeout(200); chk("Téléphone : la flèche ramène à la liste, puis à l'accueil", l == 1 and await w.evaluate("()=>view") == "home")
    await b.close()

async def main():
    serve(); log = Log()
    async with async_playwright() as pw: await asyncio.gather(*(f(pw, log) for f in (projets, historique, rappels, telephone)))
    err = [x for x in log.items if x[1] == "pageerror"]; chk("Aucune erreur JavaScript", not err, str(err[:3]))
    print(f"\n{sum(1 for _, o in R if o)}/{len(R)} réussis"); sys.exit(0 if all(o for _, o in R) else 1)

asyncio.run(main())
