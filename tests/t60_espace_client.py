"""Espace client du Portail — suivi des livraisons, page d'une commande, reste dû par commande, signalement d'un problème.
Vérifie aussi ce que Gestion publie : étapes, quantités, nom du réceptionnaire ; jamais le livreur, les motifs internes,
la signature ni la photo ; et qu'un client ne lit que son dossier."""
import asyncio, sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from harness import *
R = []
def chk(n, ok, d=""): R.append((n, bool(ok))); print("OK  " if ok else "FAIL", n, "" if ok else d)
N = lambda s: s.replace("\u202f"," ").replace("\xa0"," ")
FS = "JSON.parse(localStorage.getItem('__fakefs__'))"

SEED = r"""async()=>{
 const D=n=>new Date(Date.now()-n*864e5).toISOString().slice(0,10), T=n=>new Date(Date.now()-n*864e5).toISOString();
 const mk=(name,family,price,packs)=>{ const p={id:nid(),name,family,unit:'pièce',price,cost:price*.6,stock:0,alert:5}; if(packs) p.packs=packs; S.products.push(p); stockMove(p,99999,'creation','','init'); return p; };
 const A=mk('Gobelet carton 25cl','Restauration & take-away',35,[{id:'c',name:'carton',size:1000,price:32000}]);
 const B=mk('Boîte kraft 1000 ml','Restauration & take-away',95), C=mk('Sac papier brun','Emballages',60), E=mk('Serviettes blanches (paquet)','Hygiène',750);
 const c={id:nid(),matricule:nextMatricule(),name:'Awa Traiteur',email:'awa@test.sn',dial:'+221',local:'771112233',phone:'+221 771112233',zone:'Mermoz',tier:'detail',remise:0,customPrices:{},creditLimit:900000,payTerms:30,created:D(200)}; S.clients.push(c);
 const c2=Object.assign({},c,{id:nid(),matricule:nextMatricule(),name:'Binta Events',email:'binta@test.sn'}); S.clients.push(c2);
 const O=(cl,opt)=>{ const o=Object.assign({id:nid(),num:'CMD-'+String(S.orderSeq++).padStart(4,'0'),clientId:cl.id,payMode:'credit',status:'pending',delivered:false,payments:[]},opt); S.orders.push(o); return o; };
 const L=(p,q,pk)=>({productId:p.id,qty:q,price:pk?32:p.price,...(pk?{pack:{id:'c',name:'carton',size:1000}}:{})});
 const H=(s,n,x)=>Object.assign({ts:T(n),by:'Moussa',state:s},x||{});
 const pf=(n,name)=>({id:'x'+n,name,at:T(n),sig:true,photo:n<10,hash:'h'});
 const o1=O(c,{date:D(48),dueDate:D(18),lines:[L(A,4000,1),L(B,600)],delivered:true,deliveredDate:D(46),status:'partial',payments:[{id:nid(),amount:100000,date:D(40),method:'Wave'}],dlv:{state:'livree',driver:'Moussa',history:[H('preparee',47),H('expediee',46),H('livree',46)]},shipments:[{id:nid(),date:D(46),ts:T(46),by:'Moussa',driver:'Moussa',lines:[{productId:A.id,qty:4000},{productId:B.id,qty:600}],proof:pf(46,'Fatou Sarr')}]});
 const o2=O(c,{date:D(20),dueDate:D(-10),lines:[L(C,1500),L(E,40)],delivered:true,deliveredDate:D(18),status:'paid',payments:[{id:nid(),amount:120000,date:D(18),method:'Orange Money'}],shipments:[{id:nid(),date:D(18),ts:T(18),by:'M',driver:'M',lines:[{productId:C.id,qty:1500},{productId:E.id,qty:40}],noProof:'téléphone déchargé'}]});
 const o3=O(c,{date:D(4),dueDate:D(-26),lines:[L(A,3000,1),L(B,1000),L(E,60)],dlv:{state:'partielle',driver:'Moussa',planned:D(-2),history:[H('preparee',3),H('expediee',2),H('partielle',2),H('reportee',1,{planned:D(-2),motif:'camion en panne INTERNE'})]},shipments:[{id:nid(),date:D(2),ts:T(2),by:'Moussa',driver:'Moussa',lines:[{productId:A.id,qty:2000},{productId:B.id,qty:1000}],proof:pf(2,'Awa Ndiaye')}]});
 o3.dlv.state='reportee';
 const o4=O(c,{date:D(1),payMode:'comptant',lines:[L(C,800),L(E,12)],payments:[{id:nid(),amount:20000,date:D(1),method:'Espèces'}],dlv:{state:'expediee',driver:'Moussa',history:[H('preparee',.3),H('expediee',.1)]}});
 const o5=O(c2,{date:D(4),lines:[L(C,100)]});
 S.orders.forEach(o=>(o.shipments||[]).forEach(sh=>{ const b=(S.stockMoves||[]).length; sh.lines.forEach(l=>stockOut(S.products.find(p=>p.id===l.productId),l.qty,'vente',o.num,'Livraison')); S.stockMoves.slice(b).forEach(m=>{m.shipId=sh.id;}); }));
 S.cashSessions=(S.cashSessions||[]).concat([{id:nid(),openedAt:now(),openedBy:me().name,float:0}]);
 await save(); await _publishPortalInvoicesNow(); await publishPublicCatalog(); return [o1,o2,o3,o4,o5].map(o=>o.num); }"""

async def signup(p, name, email):
    await p.evaluate("()=>{ go('client-auth'); switchAuth('signup'); }"); await p.wait_for_timeout(300)
    await p.fill("#a-name", name); await p.fill("#a-phone","+221771112233"); await p.fill("#a-email", email); await p.fill("#a-pass","secret12")
    await p.evaluate("()=>doSignup('client')"); await p.wait_for_timeout(1300)
    await p.evaluate(f"()=>{{ window.__fakeVerify('{email}'); return recheckVerified(); }}"); await p.wait_for_timeout(800)

async def main():
    serve(); log = Log()
    async with async_playwright() as pw:
        b, ctx = await new_ctx(pw)
        g = await ctx.new_page(); log.attach(g, "gestion")
        await g.goto(url("gestion")); await owner_login(g)
        if await g.locator("#su-name").count():
            await g.fill("#su-name","Ablaye"); await g.fill("#su-login","admin"); await g.fill("#su-pass","test1234"); await g.fill("#su-pass2","test1234"); await g.click("#su-go"); await g.wait_for_timeout(1200)
        O1,O2,O3,O4,O5 = await g.evaluate(SEED)
        # ---------- Ce que Gestion publie
        docs = await g.evaluate(f"()=>Object.values({FS}.portal_clientdata)")
        awa = next(d for d in docs if d.get("ownerEmail")=="awa@test.sn"); bin_ = next(d for d in docs if d.get("ownerEmail")=="binta@test.sn")
        brut = json.dumps(awa, ensure_ascii=False)
        chk("Publié : ni livreur, ni motif interne, ni motif d'absence de preuve", not any(x in brut for x in ["Moussa","INTERNE","camion","déchargé"]), brut[:600])
        chk("Publié : ni image, ni empreinte, ni identifiant de preuve", not any(x in brut for x in ["data:image","hash","proof","preuve","\"x2\"","\"x46\""]))
        inv = {i["num"]: i for i in awa["orders"]}; i3 = inv[O3]
        chk("Publié : champs d'une livraison strictement limités", all(set(s)<={"date","at","lines","by","sig","photo"} and all(set(l)<={"name","qty"} for l in s["lines"]) for i in awa["orders"] for s in i.get("ships",[])))
        chk("Publié : étapes sans autre champ que l'étape, la date et la nouvelle date", all(set(x)<={"t","at","planned"} for i in awa["orders"] for x in i.get("track",[])))
        chk("Publié : livraison partielle, déjà livré et reste en unités de vente", [l["qty"] for l in i3["ships"][0]["lines"]]==[2,1000] and [l["qty"] for l in i3["left"]]==[1,60], str(i3))
        chk("Publié : reste dû sur le livré seulement (159 000 sur 236 000)", i3["owed"]==159000 and i3["due"]==236000, str((i3["owed"],i3["due"])))
        chk("Publié : le dossier de Binta ne contient que sa commande", [i["num"] for i in bin_["orders"]]==[O5])
        track = await g.evaluate(f"()=>JSON.stringify({FS}.portal_track||{{}})")
        chk("Lien public de suivi inchangé : ni réceptionnaire, ni montants dus", "Awa Ndiaye" not in track and "owed" not in track)
        # ---------- Accueil
        p = await ctx.new_page(); log.attach(p, "portail"); P = p.evaluate
        await p.goto(url("portail")); await p.wait_for_timeout(1000); await signup(p, "Awa Traiteur", "awa@test.sn")
        async def body(tab=None):
            if tab: await P(f"()=>{{ go('client'); setTab('{tab}'); }}")
            await p.wait_for_timeout(700); return N(await p.inner_text("#acct-body"))
        t = await body("home")
        chk("Accueil : livraisons en cours en premier, avec leur situation", "En route vers vous" in t and "Livraison reportée" in t and t.index("Vos livraisons")<t.index("Ce qui a changé"), t[:300])
        chk("Accueil : déjà livré et reste à livrer", "2 × Gobelet carton 25cl (carton)" in t and "1 × Gobelet carton 25cl (carton)" in t)
        chk("Accueil : à régler maintenant 244 000, dont 85 000 en retard, 114 000 après livraison", "244 000 F" in t and "Dont 85 000 F en retard" in t and "114 000 F de plus" in t)
        chk("Accueil : aucune commande d'un autre client", O5 not in t)
        # ---------- Commandes et page d'une commande
        t = await body("orders"); chk("Commandes : les 4 commandes d'Awa, pas celle de Binta", all(x in t for x in [O1,O2,O3,O4]) and O5 not in t)
        await p.locator("[data-vieworder]", has_text=O3).first.click(); t = await body()
        chk("Commande : suivi daté, réceptionnaire, preuve annoncée", all(x in t for x in ["Préparée à l'entrepôt","Partie en livraison","Livrée en partie","Reçue par Awa Ndiaye","Signature et photo conservées"]), t)
        chk("Commande : reste à livrer, reste à payer 236 000 dont 159 000 livrés", "Reste à livrer" in t and "236 000 F" in t and "159 000 F" in t)
        chk("Commande : ni livreur, ni motif interne", "Moussa" not in t and "INTERNE" not in t)
        for fn, nom in (("downloadInvoicePDF","Bon de commande"),("downloadDeliveryPDF","Détail des livraisons")):
            async with p.expect_download() as dl: await p.locator(f"[onclick*={fn}]").click()
            d = await dl.value; pth = await d.path(); chk(f"{nom} téléchargé en PDF ({d.suggested_filename})", open(pth,"rb").read(5)==b"%PDF-")
        await p.go_back(); t = await body(); chk("Retour du navigateur : revient à la liste, reste dans l'espace client", await P("()=>view+acctTab+!esOrd")=="clientorderstrue" and O1 in t)
        await p.go_forward(); await p.wait_for_timeout(500); chk("Avancer : rouvre la même commande", await p.locator("#es-ot").count()==1)
        await p.click(".es-back"); await p.wait_for_timeout(500); chk("Bouton Retour : revient à la liste", await P("()=>!esOrd"))
        # ---------- Paiements
        t = await body("invoices")
        chk("Paiements : en retard, à régler, puis après livraison", 0<t.find("Échéances dépassées")<t.find("À régler avant") or 0<t.find("Échéances dépassées")<t.find("À régler après livraison"))
        chk("Paiements : crédit disponible 542 000", "542 000 F" in t)
        # ---------- Signaler un problème, avec une réponse de l'équipe arrivée entre-temps
        await body("claims"); await p.fill(".es-chat-f textarea","Bonjour"); await p.locator(".es-chat-f .btn").click(); await p.wait_for_timeout(900)
        await P("""()=>{ const f=JSON.parse(localStorage.getItem('__fakefs__')); Object.values(f.portal_threads)[0].messages.push({from:'admin',text:'Réponse équipe',date:new Date().toISOString()}); localStorage.setItem('__fakefs__',JSON.stringify(f)); }""")
        await body("orders"); await p.locator("[data-vieworder]", has_text=O3).first.click(); await p.wait_for_timeout(500)
        await p.locator("[onclick^=esReport]").click(); await p.click("#rp-ok"); chk("Signalement : type de problème obligatoire", N(await p.inner_text("#rp-err")).strip()!="")
        await p.check("[value=broken]"); await p.wait_for_timeout(1300); await p.click("#rp-ok"); await p.wait_for_timeout(200)
        chk("Signalement : article obligatoire", await p.locator("#rp-ok").count()==1 and N(await p.inner_text("#rp-err")).strip()!="")
        await p.locator("#rp-it [type=checkbox]").first.check(); q = p.locator("#rp-it [type=number]").first; await q.fill("9"); await p.wait_for_timeout(1300); await p.click("#rp-ok"); await p.wait_for_timeout(300)
        chk("Signalement : quantité supérieure à la commande refusée", await p.locator("#rp-ok").count()==1)
        await q.fill("2"); await p.wait_for_timeout(1300); await P("()=>{ const x=el('rp-ok'); x.click(); x.click(); }"); await p.wait_for_timeout(1200)
        ms = await P(f"()=>Object.values({FS}.portal_threads)[0].messages.map(m=>m.text)")
        chk("Signalement : un seul message, avec commande, article et quantité", sum("Problème sur la commande" in m for m in ms)==1 and O3 in ms[-1] and "2 × Gobelet" in ms[-1], str(ms))
        chk("Conversation : la réponse arrivée entre-temps est conservée", ms[:2]==["Bonjour","Réponse équipe"], str(ms))
        # Dossier publié par une ancienne version de Gestion : rien d'inventé
        await P("""()=>{ const f=JSON.parse(localStorage.getItem('__fakefs__')); window.name=JSON.stringify(f.portal_clientdata); Object.values(f.portal_clientdata).forEach(d=>(d.orders||[]).forEach(i=>['owed','state','planned','track','ships','left'].forEach(k=>delete i[k]))); localStorage.setItem('__fakefs__',JSON.stringify(f)); }""")
        await p.reload(); await p.wait_for_timeout(1500); t = await body("home"); chk("Ancien dossier sans détail de livraison : l'espace s'ouvre", "Vos livraisons" in t and "undefined" not in t and "NaN" not in t)
        await body("orders"); await p.locator("[data-vieworder]", has_text=O3).first.click(); t = await body()
        chk("Ancien dossier : aucune étape ni quantité inventée", "Partie en livraison" not in t and "Reste à livrer" not in t and "undefined" not in t and "NaN" not in t, t)
        await P("()=>{ const f=JSON.parse(localStorage.getItem('__fakefs__')); f.portal_clientdata=JSON.parse(window.name); window.name=''; localStorage.setItem('__fakefs__',JSON.stringify(f)); }")
        # ---------- Cloisonnement
        await P("()=>logout()"); await p.wait_for_timeout(700); await signup(p, "Binta Events", "binta@test.sn")
        ts = [await body(x) for x in ("home","orders","invoices","notifs","claims")]
        chk("Autre client : rien d'Awa sur aucune page", O5 in ts[1] and not any(x in y for y in ts for x in [O1,O2,O3,O4,"Awa","Réponse équipe"]))
        await P(f"()=>{{ history.pushState({{cmd:'{O3}'}},''); esPop(); }}"); chk("Autre client : l'adresse d'une commande d'Awa ne s'ouvre pas", O3 not in await body())
        # ---------- Écrans, langues, thème sombre
        await P("()=>logout()"); await p.wait_for_timeout(500); await P("()=>go('client-auth')"); await p.wait_for_timeout(300)
        await P("()=>switchAuth('login')"); await p.wait_for_timeout(200); await p.fill("#a-email","awa@test.sn"); await p.fill("#a-pass","secret12"); await P("()=>doLogin('client')"); await p.wait_for_timeout(1500)
        bad = []
        for w in (360,390,768,1024,1440):
            await p.set_viewport_size({"width":w,"height":844})
            for tab in ("home","orders","ord","invoices","claims","more"):
                await P(f"()=>{{ go('client'); setTab('{'orders' if tab=='ord' else tab}'); }}"); await p.wait_for_timeout(250)
                if tab=="ord": await P("()=>showOrder(clientOrders().find(o=>o.ref==='%s').key)" % O3); await p.wait_for_timeout(250)
                if await P("()=>document.documentElement.scrollWidth>innerWidth+1"): bad.append((w,tab,"débordement"))
                if tab=="ord" and not await p.locator("#es-ot").is_visible(): bad.append((w,tab,"titre caché"))
                if await P("()=>[...document.querySelectorAll('.es-card')].some(c=>c.offsetParent&&!c.matches('.es-list')&&parseFloat(getComputedStyle(c).paddingLeft)<14)"): bad.append((w,tab,"carte sans marge"))
        chk("360 à 1440 px : aucun débordement, titres visibles, cartes avec marges", not bad, str(bad))
        miss = []
        for lg in ("en","zh","es"):
            await P(f"()=>{{ lang='{lg}'; go('client'); setTab('home'); }}"); t = await body()
            if any(x in t for x in ["Vos livraisons","À régler","es_","undefined"]) or re_raw(t): miss.append(lg)
        chk("Anglais, chinois et espagnol : aucun texte français ni clé oubliée sur l'accueil", not miss, str(miss))
        await b.close()
    errs = [x for x in log.items if x[1]=="pageerror"]
    chk("Aucune erreur JavaScript", not errs, str(errs[:3]))
    print(f"\n{sum(ok for _,ok in R)}/{len(R)} réussis")

def re_raw(t): return "{d}" in t or "{x}" in t or "{n}" in t
if __name__ == "__main__": asyncio.run(main())
