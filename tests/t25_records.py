"""Fiches détaillées (client, produit, fournisseur) : onglets, indicateurs calculés sur les données réelles, notes internes,
historique des modifications ; limite de crédit et impayés échus ; modification produit contrôlée ; recherche multicritère."""
import asyncio, sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from harness import *
R = []
def chk(n, ok, d=""): R.append((n, bool(ok))); print("OK  " if ok else "FAIL", n, d)

async def main():
    serve(); log = Log()
    async with async_playwright() as pw:
        b, ctx = await new_ctx(pw)
        g = await ctx.new_page(); log.attach(g, "g")
        await g.goto(url("gestion")); await owner_login(g)
        if await g.locator("#su-name").count():
            await g.fill("#su-name","Ablaye"); await g.fill("#su-login","admin"); await g.fill("#su-pass","test1234"); await g.fill("#su-pass2","test1234"); await g.click("#su-go"); await g.wait_for_timeout(1200)
        E = g.evaluate
        ids = await E("""async()=>{
          const D=n=>new Date(Date.now()-n*864e5).toISOString().slice(0,10);
          const p={id:nid(),name:'Gobelet carton 8oz',family:'Restauration & take-away',price:5000,cost:3000,stock:0,alert:5}; S.products.push(p); stockMove(p,200,'creation','','init');
          const d={id:nid(),name:'Nappe papier',family:'Événementiel & cérémonies',price:2000,cost:1500,stock:0,alert:2}; S.products.push(d); stockMove(d,40,'creation','','init');
          const c={id:nid(),matricule:nextMatricule(),name:'Restaurant Teranga',dial:'+221',local:'771112233',phone:'+221 771112233',tier:'detail',remise:0,customPrices:{},created:D(200)}; S.clients.push(c);
          const O=(opt)=>{ const o=Object.assign({id:nid(),num:'CMD-'+String(S.orderSeq++).padStart(4,'0'),clientId:c.id,payMode:'comptant',lines:[{productId:p.id,qty:10,price:5000}],status:'paid',delivered:true,payments:[]},opt); o.deliveredDate=o.deliveredDate||o.date; S.orders.push(o); stockMove(p,-o.lines[0].qty,'vente',o.num); return o; };
          // 3 commandes livrées : 60 j, 30 j, 5 j ; un crédit payé à temps, un crédit payé en retard
          O({date:D(60),payMode:'credit',dueDate:D(40),payments:[{id:nid(),amount:50000,date:D(45),method:'Wave'}]});
          O({date:D(30),payMode:'credit',dueDate:D(20),payments:[{id:nid(),amount:50000,date:D(10),method:'Espèces'}]});
          O({date:D(5),payments:[{id:nid(),amount:50000,date:D(5),method:'Espèces'}]});
          S.suppliers.push({id:nid(),name:'Guangzhou Pack Co.',delay:20}); const sp=S.suppliers[S.suppliers.length-1];
          S.purchases.push({id:nid(),num:'ACH-0001',date:D(80),receivedAt:D(62),supplierId:sp.id,ref:'C20',amount:300000,status:'Reçu',lines:[{productId:p.id,qty:100,cost:3000}],stockApplied:true});
          S.purchases.push({id:nid(),num:'ACH-0002',date:D(50),receivedAt:D(20),supplierId:sp.id,ref:'C21',amount:300000,status:'Reçu',lines:[{productId:p.id,qty:100,cost:3000}],stockApplied:true});
          S.purchases.push({id:nid(),num:'ACH-0003',date:D(40),supplierId:sp.id,ref:'C22',amount:150000,status:'En transit',lines:[{productId:d.id,qty:50,cost:1500}]});
          await save(); return {p:p.id,d:d.id,c:c.id,s:sp.id}; }""")
        P, Dn, C, Sp = ids["p"], ids["d"], ids["c"], ids["s"]
        go = lambda t,i: E(f"()=>{{ location.hash='fiche/{t}/{i}'; render(); }}")
        # --- Fiche client
        await go("client", C); await g.wait_for_timeout(300)
        tabs = await E("()=>[...document.querySelectorAll('[data-rectab]')].map(b=>b.dataset.rectab)")
        chk("Fiche client en onglets", tabs[:4]==["Synthèse","Commandes","Paiements","Avoirs"] and "Notes" in tabs and "Historique" in tabs, str(tabs))
        txt = (await g.inner_text("main")).replace(" "," ").replace("\xa0"," ")
        chk("Indicateurs : CA 150 000, marge hors TVA 37 119 (29 %)", "150 000" in txt and "37 119" in txt and "(29 %)" in txt)
        chk("Fréquence d'achat calculée (tous les 28 jours)", "tous les 28 jours" in txt)
        chk("Ponctualité : 1 crédit sur 2 payé à l'échéance (50 %)", "50 %" in txt and "1/2" in txt)
        await g.click("[data-rectab='Paiements']"); await g.wait_for_timeout(150)
        vis = await E("()=>[...document.querySelectorAll('.reccard')].filter(c=>!c.hidden).map(c=>c.querySelector('.reccard-h').innerText)")
        chk("Changement d'onglet sans rechargement (seule la section Paiements est visible)", len(vis)==1 and "Paiements" in vis[0], str(vis))
        chk("Paiements : 3 versements avec moyen et commande", await E("()=>document.querySelectorAll('.reccard:not([hidden]) tr[data-rec-order]').length")==3)
        await g.click("[data-rectab='Produits']"); await g.wait_for_timeout(150)
        chk("Produits achetés : 30 gobelets agrégés", "30" in await E("()=>document.querySelector('.reccard:not([hidden]) tr[data-rec-product]').innerText"))
        # --- Conditions commerciales + historique
        await E(f"()=>openClientTerms({C})"); await g.wait_for_timeout(200)
        await g.fill("#ct-email","pas-un-email"); await g.click("#ct-ok"); await g.wait_for_timeout(300)
        chk("E-mail invalide refusé", await E(f"()=>!S.clients.find(c=>c.id=={C}).email"))
        await g.wait_for_timeout(1300)
        await g.fill("#ct-email","teranga@exemple.sn"); await g.fill("#ct-limit","100000"); await g.fill("#ct-terms","15"); await g.click("#ct-ok"); await g.wait_for_timeout(900)
        r = await E(f"()=>{{ const c=S.clients.find(c=>c.id=={C}); return [c.creditLimit,c.payTerms,c.email,(c.history||[]).length,(c.history||[])[0]?c.history[0].ch.length:0] }}")
        chk("Conditions enregistrées et historisées (3 champs en une entrée)", r==[100000,15,"teranga@exemple.sn",1,3], str(r))
        await g.click("[data-rectab='Historique']"); await g.wait_for_timeout(150)
        chk("Onglet Historique : avant / après visibles", "Limite de crédit" in await g.inner_text("main") and "100 000" in (await g.inner_text("main")).replace(" "," ").replace("\xa0"," "))
        # --- Notes internes
        await g.click("[data-rectab='Notes']"); await g.wait_for_timeout(150)
        await g.click("[data-note-add]"); await g.wait_for_timeout(300)
        chk("Note vide refusée", await E(f"()=>!(S.clients.find(c=>c.id=={C}).notes||[]).length"))
        await g.wait_for_timeout(1300)
        await g.fill("#note-txt","Préfère être livré avant 10 h"); await g.click("[data-note-add]"); await g.wait_for_timeout(900)
        r = await E(f"()=>{{ const n=(S.clients.find(c=>c.id=={C}).notes||[]); return [n.length, n[0]&&n[0].text, n[0]&&n[0].by] }}")
        chk("Note ajoutée, signée et datée, toujours sur l'onglet Notes", r==[1,"Préfère être livré avant 10 h","Ablaye"] and await E("()=>document.querySelector('[data-rectab].on').dataset.rectab")=="Notes", str(r))
        # --- Limite de crédit : commande à crédit refusée puis autorisée par l'administrateur (tracé)
        async def credit_order(qty, accept):
            async def on_dialog(dlg): await (dlg.accept() if accept else dlg.dismiss())
            g.on("dialog", on_dialog)
            await E(f"()=>{{ history.replaceState(null,'',location.pathname); tab='orders'; editOrder=null; orderFormOpen=true; draft={{clientId:{C}, date:today(), payMode:'credit', dueDate:'', lines:[{{productId:{P}, qty:{qty}, price:5000}}], tvaApplicable:true}}; render(); }}")
            await g.wait_for_timeout(200); n0 = await E("()=>S.orders.length"); await g.click("#o-save"); await g.wait_for_timeout(1400)
            g.remove_listener("dialog", on_dialog)
            return await E("()=>S.orders.length") - n0
        chk("Vente à crédit au-delà de la limite (encours 0 + 150 000 > 100 000) refusée si l'administrateur n'autorise pas", await credit_order(30, False) == 0)
        added = await credit_order(30, True)
        lg = await E("()=>S.logs.slice(0,6).map(l=>l.a).join(' | ')")
        chk("Autorisée par l'administrateur et tracée au journal", added == 1 and "Dépassement de crédit autorisé" in lg, lg[:160])
        due = await E("()=>S.orders[S.orders.length-1].dueDate")
        exp = await E("()=>{ const d=new Date(); d.setDate(d.getDate()+15); return d.toISOString().slice(0,10); }")
        chk("Échéance proposée selon le délai de paiement du client (15 jours)", due == exp, f"{due} / {exp}")
        # --- Impayé échu : bloque le crédit, y compris au comptoir pour un employé
        await E("""async()=>{ const o=S.orders[S.orders.length-1]; o.dueDate=new Date(Date.now()-3*864e5).toISOString().slice(0,10); o.delivered=true; o.deliveredDate=today(); await save(); }""")
        r = await E(f"()=>creditCheck(S.clients.find(c=>c.id=={C}), 1000, null)")
        chk("Impayé échu : vente à crédit bloquée avec explication", r and "impayé(s) échu(s)" in r, str(r))
        # --- Fiche produit
        await go("product", P); await g.wait_for_timeout(300)
        txt = (await g.inner_text("main")).replace(" "," ").replace("\xa0"," ")
        chk("Fiche produit : rotation et couverture affichées", "vendu sur 30 jours" in txt.lower() and "couverture du stock" in txt.lower())
        st = await E(f"()=>productStats(S.products.find(p=>p.id=={P}))")
        chk("Rotation calculée sur les livraisons réelles (30 j : 10+10+30 ; 90 j : +10)", st["q90"]==60 and st["q30"]==50 and st["cover"] is not None, str({k:st[k] for k in ("q30","q90","cover","rotation")}))
        await g.click("[data-rectab='Achats']"); await g.wait_for_timeout(150)
        t2 = await g.inner_text("main")
        chk("Onglet Achats : fournisseur et achats du produit", "Guangzhou Pack Co." in t2 and "ACH-0001" in t2 and "ACH-0002" in t2)
        stD = await E(f"()=>productStats(S.products.find(p=>p.id=={Dn}))")
        chk("Produit sans vente avec du stock signalé dormant", stD["dormant"] is True)
        # --- Modification produit contrôlée
        await E(f"""async()=>{{ S.products.find(p=>p.id=={Dn}).sku='NAP-120'; await save(); openProductEdit({P}); }}"""); await g.wait_for_timeout(300)
        await g.fill("#pe-sku","nap-120"); await g.click("#pe-ok"); await g.wait_for_timeout(300)
        chk("Référence interne en double refusée (casse ignorée)", "déjà utilisée" in await g.inner_text("#toast"))
        await g.wait_for_timeout(1300)
        await g.fill("#pe-sku","GOB-8OZ"); await g.fill("#pe-barcode","12ab"); await g.click("#pe-ok"); await g.wait_for_timeout(300)
        chk("Code-barres invalide refusé", "Code-barres" in await g.inner_text("#toast"))
        await g.wait_for_timeout(1300)
        stock0 = await E(f"()=>S.products.find(p=>p.id=={P}).stock")
        await g.fill("#pe-barcode","6191234567890"); await g.fill("#pe-price","5500"); await g.click("#pe-ok"); await g.wait_for_timeout(900)
        r = await E(f"()=>{{ const p=S.products.find(p=>p.id=={P}); return [p.sku,p.barcode,p.price,p.stock,(p.history||[]).length] }}")
        chk("Produit modifié, stock inchangé, changement historisé", r==["GOB-8OZ","6191234567890",5500,stock0,1], str(r))
        await g.click("[data-rectab='Prix']"); await g.wait_for_timeout(150)
        chk("Historique des prix : 5 000 → 5 500", "5 500" in (await g.inner_text("main")).replace(" "," ").replace("\xa0"," "))
        # --- Fiche fournisseur : performance
        await go("supplier", Sp); await g.wait_for_timeout(300)
        txt = (await g.inner_text("main")).replace(" "," ").replace("\xa0"," ")
        chk("Fournisseur : délai réel moyen 24 j (18 et 30) et 50 % dans les délais (20 j)", "24 jours" in txt and "50 %" in txt, "")
        chk("Fournisseur : achat en transit au-delà du délai signalé en retard", "ACH-0003" in txt and "en retard" in txt)
        await E(f"""async()=>{{ history.replaceState(null,'',location.pathname); tab='suppliers'; editSupplierId={Sp}; render(); }}"""); await g.wait_for_timeout(300)
        await g.fill("#s-delay","25"); await g.click("#s-add"); await g.wait_for_timeout(900)
        chk("Modification fournisseur historisée (délai 20 → 25)", await E(f"()=>{{ const h=(S.suppliers.find(s=>s.id=={Sp}).history||[]); return h.length==1 && h[0].ch.some(c=>c[0]==='delay'&&c[1]==20&&c[2]==25) }}"))
        # --- Recherche multicritère
        async def search(q):
            await E(f"()=>{{ searchQ={q!r}; const r=document.getElementById('hsearch-results'); r.innerHTML=globalSearchHTML(); return r.innerText; }}")
            return await E("()=>document.getElementById('hsearch-results').innerText")
        chk("Recherche par référence interne", "Gobelet carton 8oz" in await search("gob-8oz"))
        chk("Recherche par code-barres", "Gobelet carton 8oz" in await search("619123456"))
        chk("Recherche fournisseur et achat (sans accents)", "Guangzhou" in await search("guangzhou") and "ACH-0003" in await search("ach-0003"))
        chk("Recherche client par e-mail", "Restaurant Teranga" in await search("teranga@exemple"))
        errs = [x for x in log.items if x[1] == "pageerror"]
        chk("Aucune erreur JavaScript", not errs, str(errs[:3]))
        await b.close()
    print(f"{sum(1 for _, o in R if o)}/{len(R)} réussis")
    sys.exit(0 if all(o for _, o in R) else 1)

asyncio.run(main())
