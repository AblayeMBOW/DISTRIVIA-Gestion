"""Logistique : historique détaillé des livraisons effectuées (filtres, recherche, export), réceptions fournisseurs ;
barre du haut bleu nuit + barre signature ; logo toujours visible."""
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
        await g.evaluate("""async()=>{
          const D=n=>new Date(Date.now()-n*864e5).toISOString().slice(0,10);
          const p={id:nid(),name:'Gobelet carton 8oz',family:'Restauration & take-away',price:5000,cost:3000,stock:0,__seed:200,alert:5}; S.products.push(p);
          const a={id:nid(),matricule:nextMatricule(),name:'Restaurant Teranga',zone:'Plateau',phone:'+221771112233',tier:'detail',remise:0,customPrices:{}}; S.clients.push(a);
          const c={id:nid(),matricule:nextMatricule(),name:'Hôtel Le Djoloff',zone:'Fann',tier:'detail',remise:0,customPrices:{}}; S.clients.push(c);
          const O=(cl,opt)=>{ const o=Object.assign({id:nid(),num:'CMD-'+String(S.orderSeq++).padStart(4,'0'),date:D(6),clientId:cl.id,payMode:'comptant',lines:[{productId:p.id,qty:2,price:5000}],status:'pending',delivered:false,payments:[]},opt); S.orders.push(o); return o; };
          O(a,{delivered:true,deliveredDate:D(4),deliveredBy:'Moussa',status:'done',payments:[{id:nid(),amount:10000,date:D(4)}]});
          O(c,{delivered:true,deliveredDate:D(1),deliveredBy:'Awa',payMode:'credit'});
          O(a,{delivered:true,deliveredDate:D(40),date:D(45),deliveredBy:'Moussa'});
          O(c,{});                                                   // pas encore livrée
          O(a,{delivered:true,deliveredDate:D(2),status:'cancelled'}); // annulée : exclue
          S.suppliers.push({id:nid(),name:'Guangzhou Pack Co.'});
          S.purchases.push({id:nid(),num:'ACH-0001',date:D(10),receivedAt:D(8),supplierId:S.suppliers[S.suppliers.length-1].id,ref:'Conteneur 20',amount:900000,status:'Reçu',lines:[{productId:p.id,qty:100,cost:3000}],stockApplied:true});
          __seedStock(); await save(); tab='logistics'; render(); }""")
        await g.wait_for_timeout(500)
        H = "#deliv-history"
        rows = lambda: g.evaluate("()=>[...document.querySelectorAll('#deliv-history tr')].slice(1).filter(r=>!r.querySelector('.empty')).map(r=>r.innerText.replace(/\\s+/g,' '))")
        r = await rows()
        chk("Historique : les 3 livraisons effectuées (annulée et non livrée exclues)", len(r) == 3, str(r))
        chk("Historique : la plus récente en premier", r and "Hôtel Le Djoloff" in r[0], r[0] if r else "")
        chk("Historique : livreur, délai, montant et état du paiement affichés", r and "Awa" in r[0] and "5 j" in r[0] and "Reste" in r[0], r[0] if r else "")
        chk("Historique : commande soldée signalée", any("Moussa" in x and "Soldée" in x for x in r))
        chk("Résumé : total livré", "30 000 F livrés" in (await g.inner_text(H)).replace(" "," ").replace("\xa0"," "))
        await g.select_option("#lh-zone", "Plateau"); await g.wait_for_timeout(400)
        chk("Filtre par zone", len(await rows()) == 2)
        await g.evaluate("()=>resetLogiHist()"); await g.wait_for_timeout(300)
        d10 = await g.evaluate("()=>new Date(Date.now()-10*864e5).toISOString().slice(0,10)")
        await g.fill("#lh-from", d10); await g.dispatch_event("#lh-from", "change"); await g.wait_for_timeout(400)
        chk("Filtre par période (10 derniers jours)", len(await rows()) == 2)
        await g.evaluate("()=>resetLogiHist()"); await g.wait_for_timeout(300)
        await g.fill("#lh-q", "djoloff"); await g.wait_for_timeout(900)
        r = await rows()
        chk("Recherche (client) sans perdre le curseur", len(r) == 1 and await g.evaluate("()=>document.activeElement.id")=="lh-q")
        await g.evaluate("()=>resetLogiHist()"); await g.wait_for_timeout(300)
        async with g.expect_download() as dl:
            await g.click("text=Exporter (CSV)")
        f = await dl.value; path = await f.path(); txt = open(path, encoding="utf-8-sig").read()
        chk("Export CSV de l'historique (en-tête + 3 lignes)", txt.count("\n") == 3 and "Livreur" in txt and "Awa" in txt, txt[:120])
        chk("Lien vers le détail de la commande", await g.evaluate("()=>!!document.querySelector('#deliv-history a[data-odetail]')"))
        chk("Indicateur « Livrées ce mois »", "Livrées ce mois" in await g.inner_text("main"))
        txt = await g.inner_text("main")
        chk("Réceptions fournisseurs effectuées listées", "Réceptions effectuées (1)" in txt.replace("RÉCEPTIONS EFFECTUÉES", "Réceptions effectuées") and "ACH-0001" in txt and "Entré en stock" in txt)
        # barre du haut + logo
        st = await g.evaluate("()=>{const h=document.querySelector('.gmain header'); const s=getComputedStyle(h); return [s.backgroundColor, s.borderBottomColor, s.borderBottomWidth]}")
        chk("Barre du haut bleu nuit avec barre signature terracotta", st == ["rgb(15, 42, 74)", "rgb(173, 79, 29)", "3px"], str(st))
        await g.evaluate("()=>{ const n=document.querySelector('.gside'); n.style.height='300px'; n.scrollTop=400; }"); await g.wait_for_timeout(200)
        top = await g.evaluate("()=>{ const b=document.querySelector('.gside .brand').getBoundingClientRect(); const n=document.querySelector('.gside').getBoundingClientRect(); return Math.round(b.top-n.top) }")
        chk("Logo fixe en haut du menu même quand le menu défile", top == 0, f"écart {top}px")
        hb = await g.evaluate("()=>[document.querySelector('.gside .brand').getBoundingClientRect().height, document.querySelector('.gmain header').getBoundingClientRect().height]")
        chk("Logo et barre du haut alignés (même hauteur)", abs(hb[0]-hb[1]) < 1, str(hb))
        errs = [x for x in log.items if x[1] == "pageerror"]
        chk("Aucune erreur JavaScript", not errs, str(errs[:3]))
        await b.close()
    print(f"{sum(1 for _, o in R if o)}/{len(R)} réussis")
    sys.exit(0 if all(o for _, o in R) else 1)

asyncio.run(main())
