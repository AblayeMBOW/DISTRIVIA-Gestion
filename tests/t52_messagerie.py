"""Workspace — messagerie : dossiers vivants, retour dans le temps, phrase → tâche, « À moi de jouer », lecture partagée,
envoi hors connexion, message programmé, droits, échanges privés, téléphone.
Les refus des règles Firestore v2.4 sur ws_messages sont imités (un collègue ne change que reactions, poll, readBy, flaggedBy)."""
import asyncio, sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from harness import *
R = []
def chk(n, ok, d=""): R.append((n, bool(ok))); print("OK  " if ok else "FAIL", n, ("" if ok else d))
FS = "()=>JSON.parse(localStorage.getItem('__fakefs__'))||{}"
REGLES = """window.__fsRefus=(c,id,p,doc)=>{ if(c!=='ws_messages' || typeof session==='undefined' || !session || doc.from===session.userId) return false;
  const non=Object.keys(p).map(k=>k.split('.')[0]).some(k=>!['reactions','poll','readBy','flaggedBy'].includes(k)); if(non) window.__refus=(window.__refus||0)+1; return non; };"""
USERS = [(1, "Ablaye", "ablaye", "admin", {}), (2, "Awa Sarr", "awa", "staff", {"orders_create": True}), (3, "Moussa Ndiaye", "moussa", "staff", {"orders_deliver": True}), (4, "Fatou Diop", "fatou", "staff", {})]
BASE = """([users])=>{ if(localStorage.getItem('__fakefs__')) return;
  const J=n=>new Date(Date.now()-n*86400000).toISOString().slice(0,10), us=users.map(([id,name,login,role,perms])=>({id,name,login,role,perms,active:true,authUid:'u'+id}));
  const O=[{id:7,num:'CMD-0007',date:J(5),clientId:1,createdBy:'Awa',status:'pending',delivered:false,lines:[{productId:1,name:'Barquette',price:1000,qty:10}],payments:[{id:1,amount:4000,method:'Wave',date:J(3),ts:J(3)+' 11:00'}],
    shipments:[{id:1,date:J(2),ts:J(2)+' 12:00',driver:'Moussa',lines:[{productId:1,qty:4}]}],dlv:{state:'partielle',driver:'Moussa',history:[{ts:J(4)+' 10:00',by:'Awa',state:'preparee'},{ts:J(2)+' 09:00',by:'Awa',state:'expediee',driver:'Moussa'}]}}];
  const M={}; [[4,'08',2,'Première note'],[3,'09',3,'Commande prête CMD-0007'],[1,'09',2,'Il reste six barquettes']].forEach(([n,h,f,t],i)=>{ M['s'+i]={id:'s'+i,type:'chan',channel:'obj:cmd:7',from:f,text:t,mentions:[],created:J(n)+'T'+h+':00:00.000Z'}; });
  localStorage.setItem('__fakefs__',JSON.stringify({ erp:{meta:{rev:1,core:JSON.stringify({users:us,objectives:{}})}}, erp_shards:{'orders.0':{items:JSON.stringify(O)},'clients.0':{items:JSON.stringify([{id:1,name:'Hôtel <Azur>',zone:'Mbour'}])},'products.0':{items:JSON.stringify([{id:1,name:'Barquette',price:1000,cost:600,stock:3,alert:5}])}},
    staff:Object.fromEntries(us.map(u=>['u'+u.id,{userId:u.id,role:u.role,active:true,name:u.name,perms:u.perms}])), staff_directory:Object.fromEntries(us.map(u=>[u.login,{email:u.login+'@staff.distrivia.app'}])), ws_messages:M }));
  localStorage.setItem('__fakeauth__',JSON.stringify(Object.fromEntries(us.map(u=>[u.login+'@staff.distrivia.app',{uid:'u'+u.id,pass:'essai1234',verified:true,name:u.name}])))); }"""

async def entrer(w, login):
    await w.goto(url("workspace")); await w.wait_for_timeout(500)
    if await w.locator("#lg-login").count() == 0: await w.evaluate("()=>logout()"); await w.wait_for_timeout(300)
    await w.fill("#lg-login", login); await w.fill("#lg-pass", "essai1234"); await w.click("#lg-go"); await w.wait_for_function("()=>session && gestionState && gestionState.orders", timeout=15000)
    await w.evaluate("()=>goView('messages')"); await w.wait_for_timeout(350)
async def poste(pw, login, mobile=False, depuis=None):
    b, ctx = await new_ctx(pw, mobile); await ctx.add_init_script(REGLES); await ctx.add_init_script(f"({BASE})({json.dumps([USERS])})")
    if depuis: await ctx.add_init_script("if(!localStorage.getItem('__charge')){ localStorage.setItem('__fakefs__'," + json.dumps(depuis) + "); localStorage.setItem('__charge','1'); }")
    w = await ctx.new_page(); await entrer(w, login); return b, ctx, w
async def aller(w, cle): await w.evaluate("c=>MG.aller(c)", cle); await w.wait_for_timeout(200)
async def ecrire(w, t): await w.fill("#msg-input", t); await w.press("#msg-input", "Enter"); await w.wait_for_timeout(250)
async def msgs(w): return list((await w.evaluate(FS)).get("ws_messages", {}).values())
TXT = "s=>document.querySelector(s).innerText.replace(/[\\u202f\\u00a0]/g,' ')"

async def main():
    serve(); log = Log()
    async with async_playwright() as pw:
        b, ctx, a = await poste(pw, "ablaye"); log.attach(a, "ablaye")
        # ---------- lecture des phrases ----------
        cas = await a.evaluate("""()=>{ const D=n=>{ const d=new Date(); d.setDate(d.getDate()+n); return d.getFullYear()+'-'+String(d.getMonth()+1).padStart(2,'0')+'-'+String(d.getDate()).padStart(2,'0'); };
          const j=['dimanche','lundi','mardi','mercredi','jeudi','vendredi','samedi'], T=[
           ['Awa, prépare CMD-0007 pour demain 10h',null,2,D(1),'10:00','Prépare CMD-0007'], ['@Moussa peux-tu livrer Mbour après-demain ?',null,3,D(2),'','Livrer Mbour'], ["Je m'en occupe",null,1,'','',"Je m'en occupe"],
           ['Merci de vérifier le stock avant '+j[(new Date().getDay()+2)%7],4,4,D(2),'','Vérifier le stock'], ['@Awa appelle le client dans 3 jours stp',null,2,D(3),'','Appelle le client'],
           ['Tu livres demain ?',3,null], ['Bonjour tout le monde',null,null], ['La commande est livrée depuis hier',null,null], ['@Awa bravo pour hier',null,null], ['Il fait chaud à Dakar',2,null] ];
          return T.map(([t,dm,qui,due,h,titre])=>{ const r=MG.lireDemande(t,dm); return { t, ok: qui===null ? r===null : !!r && r.qui===qui && r.due===due && r.heure===h && r.titre===titre, r }; }); }""")
        chk("Phrases : personne, date, heure et titre reconnus ; bavardage ignoré", all(c["ok"] for c in cas), json.dumps([c for c in cas if not c["ok"]], ensure_ascii=False))
        # ---------- dossier et retour dans le temps ----------
        await aller(a, "chan:obj:cmd:7")
        f = await a.evaluate(TXT, "#mg-fiche"); c = await a.evaluate(TXT, "#chat-body")
        chk("Dossier : fiche en direct (4/10, reste 6 000 F, stock insuffisant)", "4 / 10" in f and "6 000 F" in f and "3 en stock pour 6" in f, f)
        chk("Dossier : faits de Gestion tissés entre les messages, dans l'ordre", -1 < c.find("Première note") < c.find("Commande préparée") < c.find("Commande prête") < c.find("4 000 F") < c.find("4/10") < c.find("Il reste six"), c)
        avant = await a.evaluate("()=>JSON.stringify(gestionState.orders)")
        etats = await a.evaluate("""()=>{ const o=gestionState.orders[0], t=(n,h)=>Date.parse(new Date(Date.now()-n*86400000).toISOString().slice(0,10)+'T'+h+':00:00Z'); return [[5,'12'],[3,'12'],[2,'10'],[1,'12']].map(([n,h])=>{ const r=MG.resume(o,t(n,h)); return [r.st,r.livre]; }).concat([[MG.resume(o,null).st, MG.resume(o,t(1,'12')).st===MG.resume(o,null).st]]); }""")
        chk("Passé : la commande reprend son état de l'époque", etats[0] == ["a_preparer", 0] and etats[1] == ["preparee", 0] and etats[2] == ["expediee", 0] and etats[3] == ["partielle", 4] and etats[4] == ["partielle", True], json.dumps(etats))
        await a.focus("#mg-barres"); await a.keyboard.press("Home"); await a.keyboard.press("ArrowRight"); await a.wait_for_timeout(200)
        f = await a.evaluate(TXT, "#mg-fiche"); c = await a.evaluate(TXT, "#chat-body")
        chk("Frise au clavier : suite masquée, fiche à la date, saisie retirée", "0 / 10" in f and "10 000 F" in f and "Il reste six" not in c and not await a.is_visible("#msg-input"), f + c)
        await a.keyboard.press("Escape"); await a.wait_for_timeout(200)
        chk("Échap ramène au présent ; Gestion n'est jamais modifiée", "Il reste six" in await a.evaluate(TXT, "#chat-body") and await a.is_visible("#msg-input") and avant == await a.evaluate("()=>JSON.stringify(gestionState.orders)"))
        await a.click("[data-a=rejouer]"); await a.wait_for_timeout(300); en = await a.is_visible("#mg-passe")
        fin = await until(lambda: a.evaluate("()=>document.getElementById('mg-passe').hidden"), 12000)
        chk("Rejouer : déroule l'histoire puis revient seul au présent", en and fin)
        # ---------- texte sûr, cartes, tâche ----------
        await aller(a, "chan:general"); await ecrire(a, "<img src=x onerror=window.__xss=1> *important* voir CMD-0007 https://ex.sn/a_b_c.")
        h = await a.evaluate("()=>document.querySelector('.mg-m .mg-txt').innerHTML")
        chk("Texte : HTML neutralisé, gras, lien intact, commande cliquable avec sa fiche", "<img" not in h and "<b>important</b>" in h and 'href="https://ex.sn/a_b_c"' in h and await a.locator(".mg-carte").count() == 1 and not await a.evaluate("()=>window.__xss"), h)
        chk("Nom de client neutralisé dans la carte", "Hôtel <Azur>" in await a.evaluate(TXT, ".mg-carte"))
        await a.fill("#msg-input", "Awa, prépare CMD-0007 pour demain 10h"); await a.wait_for_timeout(100); await a.click("[data-a=prop]"); await a.press("#msg-input", "Enter"); await a.wait_for_timeout(400)
        t = [x for x in (await a.evaluate(FS)).get("ws_tasks", {}).values() if "auto" not in x]
        chk("Une phrase crée le message ET la tâche liée", len(t) == 1 and t[0]["assignee"] == 2 and t[0]["title"] == "Prépare CMD-0007" and t[0]["dueTime"] == "10:00" and t[0]["linkOrder"] == "CMD-0007" and await a.locator(".mg-tache").count() == 1, json.dumps(t))
        await ecrire(a, "un"); await ecrire(a, "deux")
        chk("Deux messages envoyés coup sur coup partent tous les deux", {"un", "deux"} <= {m["text"] for m in await msgs(a)})
        # ---------- brouillon et présence ----------
        await a.fill("#msg-input", "phrase en cours"); await a.evaluate("()=>fdb.collection('ws_presence').doc('2').set({userId:2,at:nowISO(),status:'available',saisie:{c:'chan:general',t:nowISO()}})"); await a.wait_for_timeout(300)
        chk("Une présence reçue n'efface plus la saisie ; « Awa écrit… » s'affiche", await a.input_value("#msg-input") == "phrase en cours" and "Awa écrit" in await a.evaluate(TXT, "#chat-head"))
        await aller(a, "chan:ventes"); vide = await a.input_value("#msg-input"); await aller(a, "chan:general")
        chk("Brouillon gardé par conversation", vide == "" and await a.input_value("#msg-input") == "phrase en cours"); await a.fill("#msg-input", "")
        # ---------- @, #, réactions, épingle, modification ----------
        await a.type("#msg-input", "Vu avec #azu"); await a.wait_for_timeout(100); await a.keyboard.press("Enter"); await a.keyboard.type("et @faT"); await a.wait_for_timeout(100); await a.keyboard.press("Tab"); await a.keyboard.press("Enter"); await a.wait_for_timeout(250)
        m = [x for x in await msgs(a) if x["text"].startswith("Vu avec")]
        chk("# et @ : choix au clavier, objet et personne enregistrés", len(m) == 1 and m[0]["refs"] == [{"k": "cli", "id": 1, "n": "Hôtel <Azur>"}] and m[0]["mentions"] == [4], json.dumps(m, ensure_ascii=False))
        await a.press("#msg-input", "ArrowUp"); await a.fill("#msg-input", "Vu avec @Fatou"); await a.press("#msg-input", "Enter"); await a.wait_for_timeout(250)
        chk("Flèche haut : le dernier message se modifie, sans doublon", [(x["text"], bool(x.get("edited"))) for x in await msgs(a) if x["text"].startswith("Vu avec")] == [("Vu avec @Fatou", True)])
        # ---------- privé, programmé ----------
        await a.evaluate("()=>openDM(2)"); await a.wait_for_timeout(200); await ecrire(a, "Secret pour Awa, tu confirmes ?")
        await a.evaluate("()=>pollDialog()"); await a.fill("#pl-q", "Prime ?"); await a.locator(".pl-o").nth(0).fill("Oui"); await a.locator(".pl-o").nth(1).fill("Non"); await a.click("#pl-send"); await a.wait_for_timeout(250)
        chk("Un sondage privé s'affiche dans l'échange privé", "Prime ?" in await a.evaluate(TXT, "#chat-body"))
        await aller(a, "chan:general"); await a.fill("#msg-input", "Message de demain"); await a.click("[data-a=joindre]"); await a.click(".mg-menu [data-v=p]"); await a.click("[data-q] >> nth=0"); await a.wait_for_timeout(300)
        chk("Programmé : visible par son auteur avec Annuler", "Message de demain" in await a.evaluate(TXT, "#chat-body") and await a.locator("[data-a=prevu-non]").count() == 1)
        # ---------- hors connexion ----------
        await a.evaluate("()=>{ window.__fsHorsLigne=new Promise(r=>window.__retour=r); }"); await ecrire(a, "Écrit sans réseau")
        file = await a.evaluate("()=>localStorage.getItem('distrivia-ws-file:1')")
        chk("Sans réseau : affiché en attente et gardé sur l'appareil", "Écrit sans réseau" in await a.evaluate(TXT, "#chat-body") and "Écrit sans réseau" in file and "Écrit sans réseau" not in json.dumps(await msgs(a), ensure_ascii=False))
        await entrer(a, "ablaye"); await aller(a, "chan:general"); parti = await until(lambda: a.evaluate("()=>(localStorage.getItem('__fakefs__')||'').includes('Écrit sans réseau') && localStorage.getItem('distrivia-ws-file:1')==='{}'"), 8000)
        chk("Application fermée puis rouverte : le message part, une seule fois", parti and sum(x["text"] == "Écrit sans réseau" for x in await msgs(a)) == 1)
        etat = await a.evaluate("()=>localStorage.getItem('__fakefs__')"); await b.close()

        # ---------- Awa, autre appareil ----------
        b, ctx, w = await poste(pw, "awa", depuis=etat); log.attach(w, "awa")
        vus = await w.evaluate("()=>wsMessages.map(m=>m.text)")
        chk("Awa : reçoit le privé, pas le message programmé (ni à l'écran, ni en recherche)", any("Secret" in x for x in vus) and "Message de demain" not in vus)
        n0 = await w.evaluate("()=>unreadCount()"); await aller(w, "chan:general"); await w.wait_for_timeout(300); await aller(w, "dm:1-2"); await w.wait_for_timeout(300)
        chk("Non lus : le compteur tombe à zéro après lecture", n0 == 2 and await w.evaluate("()=>unreadCount()") == 0, f"{n0}")
        chk("Lecture écrite sur le message, règles respectées", any(2 in (x.get("readBy") or []) for x in await msgs(w)) and not await w.evaluate("()=>window.__refus"))
        q = await w.evaluate("()=>MG.aFaire().map(x=>x.quoi)"); chk("À moi de jouer : la question privée et le vote privé attendent Awa", "Vous pose une question" in q and "Votre vote est attendu" in q, json.dumps(q, ensure_ascii=False))
        await w.click(".mg-choix >> nth=0"); await ecrire(w, "Oui, confirmé"); chk("Vote et réponse : plus rien en attente", await w.evaluate("()=>MG.aFaire().length") == 0, json.dumps(await w.evaluate("()=>MG.aFaire()")))
        await aller(w, "chan:general"); await w.click(".mg-tache .mg-coche"); await w.wait_for_timeout(300); fs = await w.evaluate(FS)
        chk("Awa coche la tâche dans le message", [x["status"] for x in fs["ws_tasks"].values() if "auto" not in x][0] == "done")
        await w.locator(".mg-m").first.hover(); await w.locator(".mg-m [data-a=menu]").first.click(); chk("Pas de « Modifier » ni « Rappeler » sur le message d'un autre", await w.locator(".mg-menu [data-v=mod], .mg-menu [data-v=rappel], .mg-menu [data-v=dec]").count() == 0)
        await w.click(".mg-menu [data-v=pin]"); await w.wait_for_timeout(250); chk("Épingler le message d'un collègue : permis par les règles", await w.locator("[data-a=epingles]").count() == 1 and not await w.evaluate("()=>window.__refus"))
        # programmé arrivé à l'heure
        await w.evaluate("()=>{ const f=JSON.parse(localStorage.getItem('__fakefs__')); const m=Object.values(f.ws_messages).find(m=>m.prevu); m.created=new Date(Date.now()+2500).toISOString(); localStorage.setItem('__fakefs__',JSON.stringify(f)); return fdb.collection('ws_tasks').doc('z').set({id:'z',status:'done'}); }"); tot = await w.evaluate("()=>wsMessages.some(m=>m.text==='Message de demain')")
        chk("Le message programmé apparaît à l'heure dite, sans serveur", not tot and await until(lambda: w.evaluate("()=>wsMessages.some(m=>m.text==='Message de demain')"), 9000))
        etat = await w.evaluate("()=>localStorage.getItem('__fakefs__')"); await b.close()

        # ---------- Moussa : aucun droit sur les montants ----------
        b, ctx, w = await poste(pw, "moussa", depuis=etat); log.attach(w, "moussa"); await aller(w, "chan:obj:cmd:7")
        t = await w.evaluate("()=>document.querySelector('.mg').innerText.replace(/[\\u202f\\u00a0]/g,' ')")
        chk("Moussa : quantités visibles, aucun montant ni encaissement", "4 / 10" in t and " F\n" not in t and "Encaissé" not in t and "Reste à payer" not in t, t)
        chk("Moussa : l'échange privé Ablaye–Awa est absent", not any("Secret" in x or "confirmé" in x or "Prime" in x for x in await w.evaluate("()=>wsMessages.map(m=>m.text||'')")))
        await b.close()

        # ---------- téléphone ----------
        b, ctx, m = await poste(pw, "fatou", mobile=True, depuis=etat); log.attach(m, "mobile")
        chk("Téléphone : la liste d'abord, rien n'est marqué lu", await m.is_visible("#mg-q") and not await m.is_visible("#msg-input") and await m.evaluate("()=>unreadCount()") > 0)
        await m.locator("[data-cle='chan:general']").tap(); await m.wait_for_timeout(300)
        d = await m.evaluate("()=>({ l:document.documentElement.scrollWidth, i:document.getElementById('msg-input').getBoundingClientRect().bottom, t:document.querySelector('.m-ttl b').textContent, o:getComputedStyle(document.querySelector('.m-tabs')).display })")
        chk("Téléphone : conversation en plein écran, saisie visible, aucun débordement", d["l"] <= 390 and d["i"] <= 844 and "général" in d["t"] and d["o"] == "none", json.dumps(d))
        await m.locator(".mg-b").last.tap(); await m.wait_for_timeout(150); await m.locator(".mg-menu [data-v=rep]").tap(); await m.fill("#msg-input", "Réponse mobile"); await m.locator("#msg-send").tap(); await m.wait_for_timeout(300)
        chk("Téléphone : toucher un message, répondre", any(x["text"] == "Réponse mobile" and x.get("replyToId") for x in await msgs(m)))
        await m.locator("#m-back").tap(); await m.wait_for_timeout(250); chk("Téléphone : retour à la liste", await m.is_visible("#mg-q") and await m.evaluate("()=>view") == "messages")
        await b.close()
    bad = [x for x in log.items if x[1] == "pageerror"]
    chk("Aucune erreur JavaScript", not bad, str(bad[:3]))
    print(f"\n{sum(1 for _,o in R if o)}/{len(R)} réussis")

asyncio.run(main())
