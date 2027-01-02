"""Camion suivi en direct (02/01/2027), Gestion et Portail reliés : réglage, partage de la position par le livreur, heures d'arrivée, ce que voit chaque
client et ce qu'il ne voit pas, arrêt livré, point de livraison appris ou posé, réseau coupé, page rouverte, effacement des positions, écran de l'équipe."""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from harness import *
from t86_devis_suivis import signup
R = []
def chk(n, ok, d=""): R.append((n, bool(ok))); print("OK  " if ok else "FAIL", n, "" if ok else str(d)[:900])
N = lambda s: (s or "").replace("\u202f"," ").replace("\xa0"," ")
SHOTS = os.environ.get("SHOTS")
MERMOZ, OUAKAM, PLATEAU, DEPART = (14.7065,-17.4745), (14.7240,-17.4890), (14.6680,-17.4350), (14.7165,-17.4560)
SEED = r"""async()=>{
 const p={id:nid(),name:'Gobelet carton 25cl',family:'Restauration & take-away',unit:'pièce',price:50,cost:30,stock:0,alert:5}; S.products.push(p); stockMove(p,99999,'creation','','init');
 const cl=(name,zone,i,email)=>{ const c={id:nid(),matricule:nextMatricule(),name,email,dial:'+221',local:'77111220'+i,phone:'+221 77111220'+i,zone,tier:'detail',remise:0,customPrices:{},created:today()}; S.clients.push(c); return c; };
 const C=[cl('Awa Traiteur','Mermoz',1,'awa@test.sn'),cl('Binta Events','Ouakam',2,'binta@test.sn'),cl('Chez Coura','Plateau',3,'coura@test.sn')];
 const o=C.map(c=>{ const o={id:nid(),num:'CMD-'+String(S.orderSeq++).padStart(4,'0'),clientId:c.id,date:today(),payMode:'comptant',status:'pending',delivered:false,payments:[],lines:[{productId:p.id,qty:200,price:50}]}; S.orders.push(o); return o; });
 await save(); await publishPublicCatalog(true); await _publishPortalInvoicesNow(); render(); return o.map(x=>x.id); }"""

async def main():
    serve(); log = Log()
    async with async_playwright() as pw:
        b, ctx = await new_ctx(pw, un_processus=True); await ctx.grant_permissions(["geolocation"]); pos = lambda p, acc=12: ctx.set_geolocation({"latitude":p[0],"longitude":p[1],"accuracy":acc}); await pos(DEPART)
        g = await ctx.new_page(); log.attach(g, "gestion"); G = g.evaluate; g.set_default_timeout(5000); await g.goto(url("gestion")); await owner_login(g)
        if await g.locator("#su-name").count():
            for i, v in (("name","Ablaye"),("login","admin"),("pass","test1234"),("pass2","test1234")): await g.fill("#su-"+i, v)
            await g.click("#su-go"); await g.wait_for_timeout(1200)
        O = await G(SEED)
        async def photo(pg, n, full=True):
            if SHOTS: os.makedirs(SHOTS, exist_ok=True); await pg.wait_for_timeout(900); await pg.screenshot(path=f"{SHOTS}/{n}.png", full_page=full)
        base = lambda c: g.evaluate(f"()=>(JSON.parse(localStorage.getItem('__fakefs__'))||{{}})['{c}']||{{}}")
        async def aller(t): await g.bring_to_front(); await G(f"()=>{{ closeModal(); flowGo('{t}'); }}"); await g.wait_for_timeout(350); return N(await g.inner_text("#fl-root"))
        cles = await G("async()=>{ const r={}; for(const o of S.orders) r[o.id]=await invoiceKey('t',o.trackToken); return r; }")
        async def camion(i): return (await base("portal_camion")).get(cles[str(O[i])])
        envoi = lambda: G("()=>DIR.envoyer(true)")
        # ---------- arrêté par défaut
        t = await aller("live"); chk("Arrêté au départ : réglages seuls, rien de publié", "Réglages du suivi" in t and "CDP" in t and await g.locator("suivi-direct").count()==0 and await G("()=>!('direct' in buildPublicCatalog())"), t)
        await G("()=>{ const f=firebase.firestore(); window.__c=f.collection; f.collection=n=>/livreurs_direct/.test(n)?{ limit:()=>({ get:async()=>{ throw {code:'permission-denied'}; } }) }:__c.call(f,n); }"); await g.select_option("#dr-on","1"); await g.locator('[data-dr="regler"]').click(); await g.wait_for_timeout(300)
        chk("Règles v2.7 absentes : mise en route refusée", await G("()=>!S.settings.direct")); await G("()=>{ firebase.firestore().collection=__c; }"); await g.fill("#dr-ar","10"); await g.select_option("#dr-vi","0"); await g.wait_for_timeout(1250); await g.locator('[data-dr="regler"]').click(); await g.wait_for_timeout(800)
        chk("En route : réglages gardés et annoncés au Portail", await G("()=>S.settings.direct.on && buildPublicCatalog().direct===1") and (await base("portal_public"))["catalog"].get("direct")==1)
        # ---------- départ
        await G(f"()=>{{ {json.dumps(O)}.forEach(i=>dlvLog(S.orders.find(o=>o.id===i),'preparee',{{}})); return save(); }}"); await aller("ready"); await G(f"()=>{{ {json.dumps(O)}.forEach(i=>flowPick(i,true)); el('fl-driver').value=me().name; return flowDepart(); }}"); await g.wait_for_timeout(600)
        await G(f"()=>{{ {json.dumps(O)}.forEach((i,k)=>S.orders.find(o=>o.id===i).dlv.rang=k+1); return save(); }}"); await G("()=>_publishPortalInvoicesNow()"); t = await aller("road"); chk("Livreur : partage proposé, jamais commencé seul", "Partager ma position" in t and not await base("livreurs_direct"), t[:400])
        await g.locator('[data-dr="partager"]').click(); await until(lambda: base("livreurs_direct")); await g.wait_for_timeout(600); D = await base("livreurs_direct"); d = list(D.values())[0]; t = N(await g.inner_text("#dr-p")); chk("Position partagée, prochain arrêt et heure", "Position partagée" in t and "Awa Traiteur" in t and "vers" in t and abs(d["la"]-DEPART[0])<1e-4, [t, d]); await photo(g, "g1-livreur")
        A, B, C = [await camion(i) for i in range(3)]; chk("Ordre et heures croissantes", [A["av"],B["av"],C["av"]]==[0,1,2] and A["eta"]<B["eta"]<C["eta"], [A,B,C]); chk("Seul le client vers qui va le camion reçoit sa position", A["cam"] and not B["cam"] and not C["cam"], [A,B,C])
        chk("Document client : ni nom, ni livreur, ni adresse, ni autres arrêts", all(set(x)=={"st","av","eta","mg","at","dest","cam"} for x in (A,B,C)), A); chk("Point approximatif tant que le client n'est pas connu", A["dest"]["sur"] is False, A)
        # ---------- Portail
        p = await ctx.new_page(); log.attach(p, "portail"); P = p.evaluate; p.set_default_timeout(5000); await p.goto(url("portail")); await p.wait_for_timeout(700); await signup(p, "Awa Traiteur", "awa@test.sn"); await P("()=>{ acctTab='home'; go('client'); }"); ok = await until(lambda: p.locator("suivi-camion .carte.prete").count()); await p.wait_for_timeout(500)
        t = N(await p.inner_text("suivi-camion")); chk("Client : heure, marge et carte ouverte", ok and "Arrivée vers" in t and "Entre" in t and "Le camion vient vers vous" in t and "OpenStreetMap" in t, t); await photo(p, "p1-accueil")
        x0 = await P("()=>document.querySelector('suivi-camion .carte-cam').closest('.carte-p').style.transform"); await P("()=>{ window.__k=document.querySelector('suivi-camion canvas'); renderAcctBody(); }"); await p.wait_for_timeout(700); chk("La carte survit à un nouvel affichage de la page", await P("()=>document.querySelector('suivi-camion canvas')===__k && __k.width>0"))
        # le client pose son point
        await P("()=>{ document.querySelector('[data-vieworder]').click(); }"); await p.wait_for_timeout(700); await p.locator('[data-cm^="poser"]').click(); await until(lambda: p.locator(".cm-f .carte.prete").count()); await pos(MERMOZ); await p.locator('[data-cm="moi"]').click(); await p.wait_for_timeout(700); await photo(p, "p2-point", False); await p.locator('[data-cm="garder"]').click(); await p.wait_for_timeout(600)
        x = [v for v in (await base("portal_clients")).values() if v.get("email")=="awa@test.sn"][0].get("geo"); chk("Point de livraison posé par le client", x and abs(x["la"]-MERMOZ[0])<2e-4 and abs(x["lo"]-MERMOZ[1])<2e-4, x); await pos(DEPART)
        await g.bring_to_front(); await G("()=>{ DIR.etat().lu=1; return DIR.envoyer(true); }"); await g.wait_for_timeout(1500); await envoi(); await g.wait_for_timeout(500); A = await camion(0); chk("Le livreur reçoit ce point : heure plus précise", A["dest"]["sur"] and abs(A["dest"]["la"]-MERMOZ[0])<2e-4, A)
        # ---------- lien de suivi sans compte
        tok = await G(f"()=>S.orders.find(o=>o.id==={O[1]}).trackToken"); q = await ctx.new_page(); log.attach(q, "lien"); await q.goto(url("portail")+"?cmd="+tok); await until(lambda: q.locator("suivi-camion h3").count()); t = N(await q.inner_text("suivi-camion")); chk("Lien sans compte : heure et rang, pas de carte", "1 arrêt avant vous" in t and await q.locator("suivi-camion canvas").count()==0, t); await photo(q, "p3-lien")
        # ---------- écran de l'équipe
        t = await aller("live"); await until(lambda: g.locator("suivi-direct .carte.prete").count()); await g.wait_for_timeout(900); t = N(await g.inner_text("suivi-direct")); chk("Équipe : camion, trois arrêts, heures, points à préciser", "En direct" in t and "3 arrêts à faire" in t and "Point approximatif : centre de Ouakam" in t and await g.locator(".carte-n").count()==3 and await g.locator(".carte-cam").count()==1, t); await photo(g, "g2-equipe")
        w = await g.locator('.dr-a a').nth(1).get_attribute("href"); chk("Prévenir : message avec l'heure et le lien", "wa.me/221771112202" in w and "cmd%3D" in w and "arriv" in w, w)
        await g.locator(f'[data-dr="placer:{O[1]}"]').click(); await g.wait_for_timeout(500); c = g.locator("suivi-direct canvas"); bb = await c.bounding_box(); await g.mouse.click(bb["x"]+bb["width"]/2, bb["y"]+bb["height"]/2+30); await g.wait_for_timeout(700)
        chk("Point placé par l'équipe", await G(f"()=>Object.values(S.clients.find(c=>c.name==='Binta Events').geo||{{}}).map(x=>x.s).join()")=="equipe", await G("()=>S.clients.map(c=>c.geo)"))
        await G(f"()=>DIR.poserGeo(S.orders.find(o=>o.id==={O[1]}),{{la:{OUAKAM[0]},lo:{OUAKAM[1]}}},'equipe')"); chk("Point hors de Dakar refusé", await G(f"()=>DIR.poserGeo(S.orders.find(o=>o.id==={O[1]}),{{la:48.8,lo:2.3}},'equipe')") is False)
        # ---------- arriver, livrer
        await pos(MERMOZ); await g.wait_for_timeout(300); await envoi(); await g.wait_for_timeout(500); A = await camion(0); chk("Sur place : le client est prévenu", A["st"]=="ici", A); await p.bring_to_front(); await p.wait_for_timeout(500); t = N(await p.inner_text("suivi-camion")); chk("Portail : le camion est arrivé", "Le camion est arrivé" in t, t)
        await g.bring_to_front(); await G(f"()=>openDelivery({O[0]})"); await g.wait_for_timeout(300); await remettre(g); await g.wait_for_timeout(1800); A, B = await camion(0), await camion(1); chk("Livré : position effacée chez ce client, le suivant ne voit pas d'où part le camion", A["st"]=="fini" and not A["cam"] and not A["dest"] and B["av"]==0 and not B["cam"], [A,B]); await pos((14.7120,-17.4790)); await g.wait_for_timeout(300); await envoi(); await g.wait_for_timeout(400); B = await camion(1); chk("Après 400 m, le client suivant voit le camion", bool(B["cam"]), B)
        chk("Point posé par le client gardé", await G("()=>Object.values(S.clients.find(c=>c.name==='Awa Traiteur').geo).map(x=>x.s).join()")=="client"); await p.bring_to_front(); await p.wait_for_timeout(600); chk("Portail : suivi retiré une fois livré", not await p.locator("suivi-camion .cm:visible").count())
        # ---------- réseau coupé, puis revenu
        await g.bring_to_front(); await aller("road"); await G("()=>{ const f=firebase.firestore(); window.__b=f.batch; f.batch=()=>({ set(){}, delete(){}, commit:async()=>{ throw new Error('reseau'); } }); return DIR.envoyer(true); }"); t = N(await g.inner_text("#dr-p")); chk("Réseau coupé : dit au livreur, partage gardé", "Pas de réseau" in t and await G("()=>DIR.actif()"), t); await G("()=>{ firebase.firestore().batch=__b; return DIR.envoyer(true); }"); chk("Réseau revenu : envoi repris", "Position partagée" in N(await g.inner_text("#dr-p")))
        # ---------- position ancienne
        await G(f"()=>{{ const k='__fakefs__', f=JSON.parse(localStorage.getItem(k)); f.portal_camion['{cles[str(O[1])]}'].at=Date.now()-9*6e4; localStorage.setItem(k,JSON.stringify(f)); }}"); await q.bring_to_front(); await q.reload(); await until(lambda: q.locator("suivi-camion h3").count()); await q.wait_for_timeout(700); t = N(await q.inner_text("suivi-camion")); chk("Position ancienne : dite au client", "il y a 9 min" in t and await q.locator(".carte-cam.vieux").count()==1, t)
        await G(f"()=>{{ const k='__fakefs__', f=JSON.parse(localStorage.getItem(k)); f.portal_camion['{cles[str(O[1])]}'].at=Date.now()-25*6e4; localStorage.setItem(k,JSON.stringify(f)); }}"); await q.reload(); await until(lambda: q.locator("suivi-camion h3").count()); t = N(await q.inner_text("suivi-camion")); chk("Position perdue : plus d'heure ni de carte", "n'arrive plus" in t and "Arrivée vers" not in t and not await q.locator("suivi-camion canvas").count(), t)
        # ---------- page rouverte en pleine tournée
        await g.bring_to_front(); await g.reload(); await g.wait_for_timeout(2500)
        if await g.locator("#sl-go").count(): await owner_login(g)
        chk("Page rouverte : le partage reprend", await until(lambda: G("()=>DIR.actif()"))); await g.wait_for_timeout(800)
        # ---------- droits du client sur l'affichage, langues, téléphone
        await q.reload(); await until(lambda: q.locator("suivi-camion .carte.prete").count())
        for l in ("en","zh","es"): await q.evaluate(f"()=>{{ lang='{l}'; render(); }}"); await q.wait_for_timeout(400); t = N(await q.inner_text("suivi-camion")); chk("Langue "+l, "Arrivée" not in t and "undefined" not in t and "{" not in t and "Agrandir"!=await q.get_attribute('suivi-camion [data-ct="plus"]',"title"), t)
        await q.evaluate("()=>{ lang='fr'; render(); }"); await q.set_viewport_size({"width":360,"height":780}); await q.wait_for_timeout(900); chk("Portail, 360 px : rien ne déborde", await q.evaluate("()=>document.documentElement.scrollWidth<=361")); await photo(q, "p4-mobile"); await q.locator('suivi-camion [data-ct="plein"]').click(); await q.wait_for_timeout(500); chk("Plein écran : toute la fenêtre, puis retour", await q.evaluate("()=>document.querySelector('.carte.plein canvas').getBoundingClientRect().height===innerHeight")); await photo(q, "p5-plein", False); await q.keyboard.press("Escape"); chk("Échap : plein écran quitté", not await q.locator(".carte.plein").count())
        await g.set_viewport_size({"width":390,"height":844}); await aller("live"); await g.wait_for_timeout(900); chk("Gestion, 390 px : rien ne déborde", await G("()=>document.documentElement.scrollWidth<=391")); await photo(g, "g3-mobile"); h = await G("()=>[...document.querySelectorAll('.dr button:not(.carte-p),.dr a.btn')].filter(b=>b.offsetParent&&b.getBoundingClientRect().height<43.5).map(b=>b.textContent+b.getBoundingClientRect().height)"); chk("Téléphone : boutons de 44 px", not h, h); await G("()=>{ document.documentElement.dataset.theme='dark'; }"); await photo(g, "g4-sombre"); await G("()=>{ document.documentElement.dataset.theme='light'; }")
        # ---------- arrêter : tout est effacé
        await G("()=>DIR.arreter()"); await g.wait_for_timeout(600); D, V = await base("livreurs_direct"), await base("portal_camion"); chk("Arrêt : aucune position gardée nulle part", not D and all(not v["cam"] and not v["dest"] for v in V.values()) and await G("()=>!localStorage.getItem('distrivia-direct')"), [D, V]); await q.wait_for_timeout(600); chk("Portail : suivi retiré", not await q.locator("suivi-camion .cm:visible").count())
        # ---------- téléphone éteint, page fermée : effacé par l'équipe après 12 heures
        await G(f"()=>{{ const k='__fakefs__', f=JSON.parse(localStorage.getItem(k)), K='{cles[str(O[2])]}'; f.livreurs_direct={{ x:{{ uid:'x', n:'Modou', tour:'T', la:14.7, lo:-17.45, acc:9, at:Date.now()-13*36e5, depuis:1, tr:'', et:{{}}, cles:[K] }} }}; f.portal_camion[K]={{ st:'route', av:0, eta:1, mg:5, at:1, dest:{{la:14.7,lo:-17.4,sur:true}}, cam:{{la:14.7,lo:-17.4}} }}; localStorage.setItem(k,JSON.stringify(f)); }}"); await aller("prep"); await g.wait_for_timeout(700); await aller("live"); chk("Position oubliée : effacée par l'équipe", await until(lambda: G("()=>{ const f=JSON.parse(localStorage.getItem('__fakefs__')); return !Object.keys(f.livreurs_direct||{}).length; }")) and not (await camion(2))["cam"], await base("livreurs_direct"))
        # ---------- fin de tournée
        await aller("road"); await g.locator('[data-dr="partager"]').click(); await until(lambda: base("livreurs_direct")); await g.wait_for_timeout(500)
        for i, pt in ((1, OUAKAM), (2, PLATEAU)): await pos(pt); await g.wait_for_timeout(400); await G(f"()=>openDelivery({O[i]})"); await g.wait_for_timeout(300); await remettre(g); await g.wait_for_timeout(1700)
        chk("Dernier arrêt livré : partage arrêté tout seul", not await G("()=>DIR.actif()") and not await base("livreurs_direct")); x = await G("()=>Object.values(S.clients.find(c=>c.name==='Chez Coura').geo||{})[0]"); chk("Lieu de livraison appris pour la prochaine fois", x and x["s"]=="livraison" and abs(x["la"]-PLATEAU[0])<1e-4, x)
        chk("Position des clients jamais publiée au Portail", "geo" not in json.dumps(await base("portal_clientdata")) and not any("jeton" in o for v in (await base("portal_clientdata")).values() for o in v.get("orders",[]) if o.get("state")=="livree"))
        # ---------- position refusée
        await ctx.clear_permissions(); await G("()=>{ const o=Object.assign({},S.orders[0],{ id:nid(), num:'CMD-9000', delivered:false, shipments:[], dlv:{state:'a_preparer',history:[]}, status:'pending' }); delete o.trackToken; S.orders.push(o); dlvLog(o,'preparee',{}); dlvLog(o,'expediee',{ driver:me().name, ...TOUR.depart([o])(o) }); return save(); }"); await aller("road"); await g.wait_for_timeout(1000); await g.locator('[data-dr="partager"]').click(); await until(lambda: G("()=>!DIR.actif()")); chk("Position refusée : expliqué au livreur", "refusée" in N(await g.inner_text("#dr-p")), await g.inner_text("#dr-p"))
        # ---------- fichiers communs
        lire = lambda a, f: open(os.path.join(ROOT, "distrivia-"+a, f), "rb").read(); F = ["partage/distrivia-carte.js","partage/distrivia-carte.css"]+["carte/"+f for f in sorted(os.listdir(os.path.join(ROOT,"distrivia-gestion","carte")))]; chk("Carte identique dans Gestion et le Portail", all(lire("gestion",f)==lire("portail",f) for f in F))
        r = await G("()=>{ const q=CARTE.quartier, t=CARTE.trajet(q('Médina'),q('Cité Ouest-Foire, villa 3'),Date.parse('2027-01-02T12:00:00Z')), h=CARTE.trajet(q('Médina'),q('Ouest Foire'),Date.parse('2027-01-02T18:00:00Z')); return [t.m/1000,t.s/60,h.s/60,!!t.direct,q('Rue sans quartier')]; }"); chk("Trajet par les rues, plus long aux heures chargées", 8<r[0]<15 and 12<r[1]<40 and r[2]>r[1]*1.3 and not r[3] and r[4] is None, r)
        err = [i for i in log.items if i[1]=="pageerror" or (i[1]=="console.error" and "ERR_" not in i[2])]; chk("Aucune erreur dans les consoles", not err, err[:5]); await b.close()
    k = sum(1 for _, o in R if not o); print(f"\n{len(R)-k}/{len(R)} réussis"); return k
if __name__ == "__main__": sys.exit(1 if asyncio.run(main()) else 0)
