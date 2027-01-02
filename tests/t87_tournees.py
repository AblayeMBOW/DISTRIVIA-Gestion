"""Tournées de livraison (02/01/2027), Gestion et Portail : zones et jours de passage, journée préparée, ordre des arrêts et habitude,
itinéraire, feuille de route, argent à rapporter, clôture avec report, dates annoncées au client."""
import sys, os, re
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from harness import *
R = []
def chk(n, ok, d=""): R.append((n, bool(ok))); print("OK  " if ok else "FAIL", n, "" if ok else str(d)[:900])
N = lambda s: s.replace("\u202f"," ").replace("\xa0"," ")
SHOTS = os.environ.get("SHOTS")
SEED = r"""async()=>{
 const D=n=>new Date(Date.now()-n*864e5).toISOString().slice(0,10), p={id:nid(),name:'Gobelet carton 25cl',family:'Restauration & take-away',unit:'pièce',price:50,cost:30,stock:0,alert:5,packs:[{id:'c',name:'carton',size:1000,price:45000}]}; S.products.push(p); stockMove(p,99999,'creation','','init');
 const cl=(name,zone,i,email)=>{ const c={id:nid(),matricule:nextMatricule(),name,email:email||'',dial:'+221',local:'77111220'+i,phone:'+221 77111220'+i,zone,tier:'detail',remise:0,customPrices:{},creditLimit:900000,payTerms:30,created:D(200)}; S.clients.push(c); return c; };
 const C=[cl('Awa Traiteur','Mermoz',1,'awa@test.sn'),cl('Binta Events','Ouakam',2),cl('Chez Coura','Plateau',3),cl('Dior Resto','Ouest Foire',4),cl('Elhadj Snack','Plateau',5)];
 const O=(c,x)=>{ const o=Object.assign({id:nid(),num:'CMD-'+String(S.orderSeq++).padStart(4,'0'),clientId:c.id,date:D(1),payMode:'comptant',status:'pending',delivered:false,payments:[],lines:[{productId:p.id,qty:2000,price:50}]},x); S.orders.push(o); return o.id; };
 const o=[O(C[0]),O(C[1],{payMode:'credit',dueDate:D(-30)}),O(C[2]),O(C[3]),O(C[4],{deliveryAddr:'Marché Sandaga, Plateau'}),O(C[2],{deliveryMode:'pickup'}),O(C[0],{dlv:{state:'a_preparer',history:[],planned:D(3)}})];
 S.cashSessions=(S.cashSessions||[]).concat([{id:nid(),openedAt:now(),openedBy:me().name,float:0}]);
 await save(); await publishPublicCatalog(true); render(); return o; }"""

async def main():
    serve(); log = Log()
    async with async_playwright() as pw:
        b, ctx = await new_ctx(pw); g = await ctx.new_page(); log.attach(g, "gestion"); G = g.evaluate; g.set_default_timeout(5000)
        await g.goto(url("gestion")); await owner_login(g)
        if await g.locator("#su-name").count():
            for i, v in (("name","Ablaye"),("login","admin"),("pass","test1234"),("pass2","test1234")): await g.fill("#su-"+i, v)
            await g.click("#su-go"); await g.wait_for_timeout(1200)
        O = await G(SEED); clic = lambda s: g.locator(f'[data-tn="{s}"]').first.click()
        async def photo(pg, n):
            if SHOTS: os.makedirs(SHOTS, exist_ok=True); await pg.wait_for_timeout(300); await pg.screenshot(path=f"{SHOTS}/{n}.png", full_page=True)
        txt = lambda: G("()=>document.getElementById('fl-root').innerText")
        async def aller(t): await G(f"()=>{{ closeModal(); flowGo('{t}'); }}"); await g.wait_for_timeout(250); return N(await txt())
        # ---------- calcul pur
        r = await G("""()=>{ const P={h:16,sans:['2027-01-05'],z:[{n:'Foire',q:[],j:[1]},{n:'Ouest Foire',q:['Nord Foire'],j:[2,5]}]}, z=t=>(PASSAGES.zone(P,t)||{}).n, Z=P.z[1], d=s=>PASSAGES.prochain(P,Z,new Date(s));
          return [z('Cité ouest-foire, villa 3'),z('FOIRE'),z('Foirelle')||null,z('nord foire')].concat([d('2027-01-03T10:00:00Z'),d('2027-01-07T15:59:00Z'),d('2027-01-07T16:00:00Z'),PASSAGES.aPartir(P,Z,'2027-01-08')]); }""")
        chk("Zone : quartier le plus précis, mots entiers, accents et tirets ignorés", r[:4]==["Ouest Foire","Foire",None,"Ouest Foire"], r)
        chk("Passage : jour sans tournée sauté, heure limite la veille", r[4:]==["2027-01-08","2027-01-08","2027-01-12","2027-01-08"], r)
        # ---------- sans réglage
        t = await aller("tour"); chk("Sans réglage : commandes sans jour, retard ramené à aujourd'hui, retrait exclu", await G("()=>{ const M=TOUR.journees(), n=g=>Object.values(g||{}).reduce((a,x)=>a+x.L.length,0); return [n(M.sans),n(M[today()])]; }")==[5,1], t)
        chk("Rien n'est annoncé au client tant qu'aucun jour n'est réglé", await G("()=>buildPublicCatalog().passages===null"))
        # ---------- réglages
        await g.locator("#tn-reg summary").click(); await clic("zone:Mermoz"); await g.fill("#tn-q0","Ouakam, Almadies"); auj = await G("()=>PASSAGES.jour(today())"); dem = (auj+1)%7
        await clic(f"passage:0-{auj}"); await clic(f"passage:0-{dem}"); await clic("zone:Plateau"); chk("Ajouter une zone ne perd pas la saisie", await g.input_value("#tn-q0")=="Ouakam, Almadies"); await g.fill("#tn-q1","mermoz"); await clic(f"passage:1-{dem}")
        await clic("regler"); await g.wait_for_timeout(300); chk("Un quartier dans deux zones est refusé", not await G("()=>!!S.settings.tournees")); await g.fill("#tn-q1","Sandaga"); await g.fill("#tn-s","31/02/2027"); await g.wait_for_timeout(1250); await clic("regler"); chk("Date impossible refusée", not await G("()=>!!S.settings.tournees"))
        await g.fill("#tn-s",""); await g.wait_for_timeout(1250); await photo(g, "t1-reglages"); await clic("regler"); await g.wait_for_timeout(700); chk("Zones enregistrées et publiées", await G("()=>JSON.parse(localStorage.getItem('__fakefs__')).portal_public.catalog.passages.z.length")==2)
        # ---------- journée
        t = await aller("tour"); chk("Journée : Mermoz aujourd'hui, 3 livraisons dont une en retard", "3 livraisons" in t and "Jour proposé" in t and "Prévue le" in t, t[:900]); await photo(g, "t2-journee")
        await clic("prevoir"); await g.wait_for_timeout(500); chk("Confirmer le jour : date gardée, étape inchangée", await G(f"()=>{{ const o=S.orders.find(o=>o.id==={O[0]}); return o.dlv.planned===today()&&deliveryState(o)==='a_preparer'; }}"))
        await G(f"()=>{{ [{O[0]},{O[1]},{O[2]},{O[4]},{O[6]}].forEach(i=>{{ const o=S.orders.find(o=>o.id===i); o.dlv=o.dlv||{{state:'a_preparer',history:[]}}; dlvLog(o,'preparee',{{}}); o.dlv.planned=today(); }}); return save(); }}"); await aller("tour")
        await clic("composer"); await g.wait_for_timeout(400); chk("Composer : les commandes prêtes sont choisies, pas les autres", await G("()=>_flowSel.size")==5)
        await g.select_option("#fl-driver", label="Ablaye"); await g.click("#fl-depart"); await g.wait_for_timeout(800)
        T = await G("()=>TOUR.toutes().map(t=>({ id:t.id, du:t.du, L:t.L.map(x=>[x.o.id,x.rang]) }))"); chk("Départ : une tournée de 5 arrêts, 400 000 F à encaisser, crédit exclu", len(T)==1 and T[0]["du"]==400000 and [x[1] for x in T[0]["L"]]==[1,2,3,4,5], T)
        z = await G("()=>TOUR.toutes()[0].L.map(x=>TOUR.zone(x.o).n)"); chk("Arrêts : les zones restent groupées", sum(1 for i in range(1,5) if z[i]!=z[i-1])==1, z)
        t = await aller("road"); chk("En livraison : tournée, arrêts, somme", "Tournée d'Ablaye" in t and "0 sur 5 arrêts" in t and "400 000 F" in t, t[:900]); await photo(g, "t3-route")
        u = await G("()=>TOUR.trajets(TOUR.toutes()[0])"); chk("Itinéraire : arrêts au même endroit réunis, une seule adresse de carte", len(u)==1 and "destination=" in u[0]["url"] and u[0]["url"].count("%7C")==2 and len(u[0]["url"])<2048, u)
        a, d2 = T[0]["L"][0][0], T[0]["L"][1][0]; await clic(f"bas:{a}"); await g.wait_for_timeout(500); chk("Changer l'ordre : enregistré, le clavier reste sur la même commande", await G("()=>TOUR.toutes()[0].L.map(x=>x.o.id).slice(0,2)")==[d2,a] and await G("()=>document.activeElement.dataset.tn")==f"bas:{a}", await G("()=>TOUR.toutes()[0].L.map(x=>x.o.id)"))
        async with g.expect_download() as dl: await clic("feuille:"+T[0]["id"])
        chk("Feuille de route en PDF", open(await (await dl.value).path(),"rb").read(5)==b"%PDF-")
        # ---------- livrer, encaisser, clôturer
        await G(f"()=>{{ const o=S.orders.find(o=>o.id==={d2}); o.payments=[{{id:nid(),amount:100000,date:today(),method:'Espèces',ts:now()}}]; }}"); await G(f"()=>openDelivery({d2})"); await g.wait_for_timeout(300)
        await g.click("#dl-ok"); await g.fill("#mt-motif","Téléphone déchargé"); await g.click("#mt-ok"); await g.wait_for_timeout(700)
        t = await aller("road"); chk("Avancement : 1 sur 5", "1 sur 5 arrêts" in t, t[:500])
        await clic("cloturer:"+T[0]["id"]); m = N(await g.inner_text(".modal")); du = await G("()=>{ const t=TOUR.toutes()[0]; return [t.du,t.recu]; }"); chk("Clôture : livrées, encaissé, manque", "1 sur 5" in m and du[1]==100000 and "300 000 F" in m and "4 commandes reviennent" in m, [m,du]); await photo(g, "t4-cloture")
        v = await G("()=>[...document.querySelectorAll('[data-tnp]')].every(x=>x.value>today())"); chk("Clôture : prochain passage proposé, jamais aujourd'hui", v)
        await g.wait_for_timeout(1250); await clic("clore"); await g.wait_for_timeout(700); chk("Commandes reportées avec leur raison, stock intact, tournée finie", await G("()=>S.orders.filter(o=>deliveryState(o)==='reportee'&&o.dlv.history.slice(-1)[0].motif).length")==4 and await G("()=>TOUR.enCours().length")==0)
        t = await aller("tour"); chk("Historique des tournées", "Tournées terminées" in t)
        chk("Habitude : le premier client livré repasse en premier", await G(f"()=>{{ const L=S.orders.filter(o=>!o.delivered&&o.deliveryMode!=='pickup'&&TOUR.zone(o).n===TOUR.zone(S.orders.find(o=>o.id==={d2})).n); const t=TOUR.toutes()[0], n=x=>t.L.findIndex(y=>y.o.clientId===x.clientId); const r=TOUR.ranger(L.filter(x=>n(x)>=0)).map(n); return r.every((x,i)=>!i||x>=r[i-1]); }}"))
        L = await G("()=>{ tab='logistics'; flowTab=''; render(); return document.body.innerText; }"); chk("Logistique : par zone, avec les jours de passage", "passage le" in L and "Retrait à l'entrepôt" in L)
        # ---------- Portail
        p = await ctx.new_page(); log.attach(p, "portail"); P = p.evaluate; p.set_default_timeout(5000); await p.goto(url("portail")); await p.wait_for_timeout(1200)
        t = N(await P("()=>document.body.innerText")); chk("Portail, accueil : jours réellement réglés", "Tournées à jour fixe : Mermoz" in t and "Plateau le" in t, t[-1500:])
        h = await P("()=>[psgHTML('Rue 10, Ouakam'),psgHTML('Thiès'),PASSAGES.prochain(passages,passages.z[0])]"); chk("Portail : passage annoncé dans la zone, rien ailleurs, même date que Gestion", "Prochaine livraison prévue" in h[0] and "Mermoz" in h[0] and h[1]=="" and h[2]==await G("()=>PASSAGES.prochain(TOUR.reglages(),TOUR.reglages().z[0])"), h)
        await P("()=>{ cart=[]; cartPut(catalogProducts[0],1); go('cart'); }") if await P("()=>typeof vCart==='function'") else None
        for l in ("en","zh","es"): x = await P(f"()=>{{ lang='{l}'; return psgHTML('Mermoz')+psgService(); }}"); chk(f"Langue {l}", "{" not in x and "undefined" not in x and "jusqu" not in x, x)
        await P("()=>{ lang='fr'; }")
        for pg, nom in ((g,"Gestion"),):
            await pg.bring_to_front(); await pg.set_viewport_size({"width":390,"height":844}); await aller("tour"); chk("Téléphone : pas de débordement", await G("()=>document.documentElement.scrollWidth<=innerWidth+1")); await photo(g, "t5-mobile")
        err = [i for i in log.items if i[1]=="pageerror" or (i[1]=="console.error" and "ERR_" not in i[2])]; chk("Aucune erreur dans les consoles", not err, err[:5]); await b.close()
    k = sum(1 for _, o in R if not o); print(f"\n{len(R)-k}/{len(R)} réussis"); return k
if __name__ == "__main__": sys.exit(1 if asyncio.run(main()) else 0)
