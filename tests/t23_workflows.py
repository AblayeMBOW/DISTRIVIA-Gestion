"""Workflows inter-modules de bout en bout (Gestion), avec contrôles de cohérence après chaque étape :
commande → réservation → livraison (stock) → encaissement partiel → retour/avoir → remboursement → avoir client utilisé
→ annulation → achat réceptionné → transfert → inventaire → comptabilité équilibrée → stock = somme des mouvements
→ tableau de bord. Plus : double clic, montants invalides, droits, confirmation honnête hors connexion."""
import asyncio, sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from harness import *
R = []
def chk(n, ok, d=""): R.append((n, bool(ok))); print("OK  " if ok else "FAIL", n, d)

CONSIST = """()=>{
  const bad=[];
  S.products.forEach(p=>{ const sum=(S.stockMoves||[]).filter(m=>m.productId===p.id).reduce((a,m)=>a+m.qty,0); if(sum!==p.stock) bad.push(p.name+': stock '+p.stock+' ≠ mouvements '+sum);
    const by=stockByWh(p); Object.entries(by).forEach(([w,q])=>{ if(q<0) bad.push(p.name+': entrepôt '+w+' négatif '+q); });
    const t=Object.values(by).reduce((a,b)=>a+b,0); if(t!==p.stock) bad.push(p.name+': total entrepôts '+t+' ≠ stock '+p.stock); });
  const E=buildEntries(); E.forEach(e=>{ const d=e.lines.reduce((a,l)=>a+(+l.debit||0),0), c=e.lines.reduce((a,l)=>a+(+l.credit||0),0); if(Math.abs(d-c)>0.5) bad.push('écriture '+e.num+' déséquilibrée '+d+'/'+c); });
  S.orders.forEach(o=>{ const due=orderDue(o); if(due<0) bad.push(o.num+' reste dû négatif'); if(!Number.isInteger(orderTotal(o))) bad.push(o.num+' total non entier '+orderTotal(o)); });
  return bad; }"""

async def main():
    serve(); log = Log()
    async with async_playwright() as pw:
        b, ctx = await new_ctx(pw)
        g = await ctx.new_page(); log.attach(g, "g")
        await g.goto(url("gestion")); await owner_login(g)
        if await g.locator("#su-name").count():
            await g.fill("#su-name","Ablaye"); await g.fill("#su-login","admin"); await g.fill("#su-pass","test1234"); await g.fill("#su-pass2","test1234"); await g.click("#su-go"); await g.wait_for_timeout(1200)
        E = g.evaluate
        await E("""async()=>{ S.products.push({id:nid(),name:'Gobelet carton 8oz',family:'Restauration & take-away',price:5000,cost:3000,stock:0,alert:2});
          S.clients.push({id:nid(),matricule:nextMatricule(),name:'Restaurant Teranga',dial:'+221',local:'771112233',phone:'+221 771112233',tier:'detail',remise:0,customPrices:{}});
          const p=S.products[S.products.length-1]; stockMove(p, 10, 'creation', '', 'stock initial');
          S.cashSessions=(S.cashSessions||[]).concat([{id:nid(),openedAt:now(),openedBy:me().name,float:0}]);
          await save(); }""")
        P = "S.products[S.products.length-1]"; C = "S.clients[S.clients.length-1]"
        toast = lambda: g.evaluate("()=>document.getElementById('toast').innerText")
        async def new_order(qty, payMode="comptant"):
            await E(f"()=>{{ if(location.hash) history.replaceState(null,'',location.pathname); tab='orders'; editOrder=null; orderFormOpen=true; draft={{clientId:{C}.id, date:today(), payMode:'{payMode}', dueDate:'', lines:[{{productId:{P}.id, qty:{qty}, price:5000}}], tvaApplicable:true}}; render(); }}")
            await g.wait_for_timeout(200); await g.click("#o-save"); await g.wait_for_timeout(1400)
        # 1. Commande : réservation sans sortie de stock
        n0 = await E("()=>S.orders.length")
        await new_order(6)
        o1 = await E("()=>{ const o=S.orders[S.orders.length-1]; return {id:o.id,num:o.num,status:o.status} }")
        st = await E(f"()=>[{P}.stock, reservedQty({P}), availableQty({P})]")
        chk("Commande créée (numéro unique, à livrer)", await E("()=>S.orders.length")==n0+1 and o1["status"]=="pending" and o1["num"].startswith("CMD-"), str(o1))
        chk("Commande : stock réservé, pas encore sorti (10 en stock, 6 réservés, 4 disponibles)", st==[10,6,4], str(st))
        # 2. Contrôle du disponible : une 2e commande de 5 est refusée, de 4 acceptée
        await new_order(5)
        chk("2e commande au-delà du disponible refusée avec explication", await E("()=>S.orders.length")==n0+1 and "disponible" in await toast(), await toast())
        await new_order(4)
        o2 = await E("()=>S.orders[S.orders.length-1].id")
        chk("2e commande dans le disponible acceptée", await E("()=>S.orders.length")==n0+2)
        await new_order(0)
        chk("Quantité nulle refusée", await E("()=>S.orders.length")==n0+2)
        # 3. Livraison : sortie de stock + mouvement tracé
        await E(f"()=>deliverOrder({o1['id']})"); await g.wait_for_timeout(900)
        r = await E(f"()=>{{ const o=S.orders.find(x=>x.id=={o1['id']}); return [o.delivered,{P}.stock,(S.stockMoves||[]).filter(m=>m.ref===o.num&&m.type==='vente').reduce((a,m)=>a+m.qty,0)] }}")
        chk("Livraison : stock diminué de 6 et mouvement « vente » tracé", r==[True,4,-6], str(r))
        # 4. Encaissement partiel (via la fenêtre réelle) + double clic
        await E(f"()=>{{ tab='cash'; render(); openPayment({o1['id']}); }}"); await g.wait_for_timeout(400)
        await g.fill("#py-amt", "10000"); await g.dispatch_event("#py-amt","input")
        await E("()=>{ const b=document.getElementById('py-ok'); b.click(); b.click(); }"); await g.wait_for_timeout(1400)
        r = await E(f"()=>{{ const o=S.orders.find(x=>x.id=={o1['id']}); return [o.payments.length, orderPaid(o), orderDue(o), S.orders.filter(x=>x.clientId==={C}.id&&x.delivered&&x.status!=='cancelled').reduce((a,x)=>a+orderDue(x),0)] }}")
        chk("Encaissement partiel enregistré une seule fois malgré le double clic", r==[1,10000,20000,20000], str(r))
        await E("()=>closeModal()")
        await E(f"()=>{{ openPayment({o1['id']}); }}"); await g.wait_for_timeout(400)
        await g.fill("#py-amt", "25000"); await g.click("#py-ok"); await g.wait_for_timeout(1300)
        chk("Encaissement supérieur au reste dû refusé", await E(f"()=>S.orders.find(x=>x.id=={o1['id']}).payments.length")==1 and "supérieur" in await toast(), await toast())
        await g.fill("#py-amt", "-5"); await g.click("#py-ok"); await g.wait_for_timeout(1300)
        chk("Montant négatif refusé", await E(f"()=>S.orders.find(x=>x.id=={o1['id']}).payments.length")==1)
        await E("()=>closeModal()")
        # 5. Retour partiel (2 unités revendables) : avoir, stock, reste dû
        await E(f"()=>{{ location.hash='fiche/order/{o1['id']}'; render(); }}"); await g.wait_for_timeout(300)
        chk("Fiche commande livrée : bouton « Retour / avoir »", await g.locator("text=Retour / avoir").count()>0)
        await g.click("text=Retour / avoir"); await g.wait_for_timeout(300)
        await g.fill("[data-rti='0']", "2"); await g.dispatch_event("[data-rti='0']","input")
        await g.click("#rt-ok"); await g.wait_for_timeout(300)
        chk("Retour sans motif refusé", await E(f"()=>(S.orders.find(x=>x.id=={o1['id']}).returns||[]).length")==0)
        await g.wait_for_timeout(1300)   # garde anti double-clic (1,2 s) de l'application
        await g.fill("#rt-reason", "Erreur de commande"); await g.click("#rt-ok"); await g.wait_for_timeout(1200)
        r = await E(f"()=>{{ const o=S.orders.find(x=>x.id=={o1['id']}); const a=o.returns[0]; return [a.num,a.amount,orderTotal(o),orderDue(o),{P}.stock,(S.stockMoves||[]).filter(m=>m.ref===a.num&&m.type==='retour').reduce((x,m)=>x+m.qty,0)] }}")
        chk("Retour : avoir AV-0001 de 10 000, total net 20 000, reste dû 10 000, +2 en stock tracé", r==["AV-0001",10000,20000,10000,6,2], str(r))
        await E(f"()=>{{ openReturn({o1['id']}); }}"); await g.wait_for_timeout(300)
        await g.fill("[data-rti='0']", "9"); await g.dispatch_event("[data-rti='0']","input")
        chk("Retour de plus que livré (net) impossible", await E("()=>document.getElementById('rt-ok').disabled"))
        await E("()=>closeModal()")
        chk("Modification bloquée après un retour", await E(f"()=>{{ startEditOrder({o1['id']}); return !editOrder; }}"))
        # 6. Solde puis retour avec excédent remboursé (sortie de caisse)
        await E(f"()=>{{ tab='cash'; render(); openPayment({o1['id']}); }}"); await g.wait_for_timeout(400)
        await g.click("#py-ok"); await g.wait_for_timeout(1300); await E("()=>closeModal()")
        chk("Commande soldée (statut payé)", await E(f"()=>{{ const o=S.orders.find(x=>x.id=={o1['id']}); return orderDue(o)===0 && o.status==='paid' }}"))
        await E(f"()=>openReturn({o1['id']})"); await g.wait_for_timeout(300)
        await g.fill("[data-rti='0']", "1"); await g.dispatch_event("[data-rti='0']","input"); await g.fill("#rt-reason", "Produit abîmé")
        await g.select_option("#rt-stock", "0"); await g.select_option("#rt-refund", "cash"); await g.dispatch_event("#rt-refund","change")
        await g.click("#rt-ok"); await g.wait_for_timeout(1300)
        r = await E(f"""()=>{{ const o=S.orders.find(x=>x.id=={o1['id']}); const a=o.returns[1]; const mv=cashMovesBetween(today()+' 00:00', today()+' 23:59');
            return [a.refund, orderDue(o), orderCredit(o), {P}.stock, mv.outs.filter(m=>m.kind==='refund').reduce((x,m)=>x+m.amount,0)] }}""")
        chk("Retour d'un article abîmé payé : remboursé 5 000 en caisse, pas remis en stock, rien dû, aucun avoir", r==[5000,0,0,6,5000], str(r))
        # 7. Retour laissé en avoir puis avoir utilisé sur une autre commande
        await E(f"()=>openReturn({o1['id']})"); await g.wait_for_timeout(300)
        await g.fill("[data-rti='0']", "1"); await g.dispatch_event("[data-rti='0']","input"); await g.fill("#rt-reason", "Surplus")
        await g.select_option("#rt-refund", "credit"); await g.dispatch_event("#rt-refund","change")
        await g.click("#rt-ok"); await g.wait_for_timeout(1300)
        chk("Retour laissé en avoir : 5 000 disponibles pour le client", await E(f"()=>clientCreditAvail({C}.id)")==5000)
        await E(f"()=>deliverOrder({o2})"); await g.wait_for_timeout(800)
        ins0 = await E("()=>cashMovesBetween(today()+' 00:00', today()+' 23:59').ins.reduce((a,m)=>a+m.amount,0)")
        await E(f"()=>{{ openPayment({o2}); }}"); await g.wait_for_timeout(400)
        chk("Moyen de paiement « Avoir client » proposé", await g.locator("[data-pm='Avoir client']").count()==1)
        await g.click("[data-pm='Avoir client']"); await g.fill("#py-amt", "8000"); await g.click("#py-ok"); await g.wait_for_timeout(1300)
        chk("Avoir utilisé au-delà du disponible refusé", "insuffisant" in await toast(), await toast())
        await g.fill("#py-amt", "5000"); await g.click("#py-ok"); await g.wait_for_timeout(1300); await E("()=>closeModal()")
        ins1 = await E("()=>cashMovesBetween(today()+' 00:00', today()+' 23:59').ins.reduce((a,m)=>a+m.amount,0)")
        r = await E(f"()=>[clientCreditAvail({C}.id), orderDue(S.orders.find(o=>o.id=={o2}))]")
        chk("Avoir utilisé : disponible 0, reste dû de la 2e commande 15 000, aucune entrée d'argent en caisse", r==[0,15000] and ins1==ins0, str(r)+" caisse "+str(ins0)+"→"+str(ins1))
        # 8. Annulation d'une commande livrée : retour en stock
        s0 = await E(f"()=>{P}.stock")
        await E(f"""async()=>{{ const o=S.orders.find(o=>o.id=={o2}); o.payments.filter(p=>p.reversalOf==null&&!isReversed(o,p)).forEach(p=>o.payments.push({{ id:nid(), date:today(), ts:now(), amount:-p.amount, method:p.method, reversalOf:p.id, motif:'annulation de la commande', by:'test' }})); refreshStatus(o); await save(); cancelOrderWithReason({o2}); }}"""); await g.wait_for_timeout(300)
        if await g.locator("#co-reason").count():
            await g.select_option("#co-reason", "Annulation client")
            btn = g.locator("#co-ok")
            if await btn.count(): await btn.click()
        await g.wait_for_timeout(1200)
        r = await E(f"()=>[S.orders.find(o=>o.id=={o2}).status, {P}.stock]")
        chk("Annulation d'une commande livrée : statut annulé et 4 articles remis en stock", r==["cancelled", s0+4], str(r)+" (avant "+str(s0)+")")
        # 9. Achat réceptionné → stock + coût moyen pondéré
        await E(f"""async()=>{{ S.suppliers.push({{id:nid(),name:'Guangzhou Pack Co.'}}); const sp=S.suppliers[S.suppliers.length-1];
            const pu={{id:nid(),num:'ACH-0001',date:today(),supplierId:sp.id,ref:'C20',amount:40000,status:'Commandé',lines:[{{productId:{P}.id,qty:10,cost:4000}}]}}; S.purchases.push(pu);
            applyPurchaseStock(pu); await save(); }}""")
        r = await E(f"()=>[{P}.stock, {P}.cost]")
        chk("Achat réceptionné : +10 en stock, coût moyen pondéré recalculé", r[0]==s0+14 and r[1]==round((s0+4)*3000/(s0+14)+10*4000/(s0+14)), str(r))
        # 10. Transfert entre entrepôts
        await E("()=>{ S.settings.warehouses=[{id:'principal',name:'Entrepôt principal'},{id:'pikine',name:'Dépôt Pikine'}]; }")
        await E(f"()=>openTransfer({P}.id)"); await g.wait_for_timeout(300)
        await g.fill("#tr-qty","5"); await g.click("#tr-ok"); await g.wait_for_timeout(900)
        r = await E(f"()=>{{ const b=stockByWh({P}); return [b.principal,b.pikine,{P}.stock] }}")
        chk("Transfert : −5 entrepôt principal, +5 Pikine, stock total inchangé", r[1]==5 and r[0]+r[1]==r[2], str(r))
        await E(f"()=>openTransfer({P}.id)"); await g.wait_for_timeout(300)
        await g.fill("#tr-qty","999"); await g.click("#tr-ok"); await g.wait_for_timeout(1300)
        chk("Transfert supérieur au stock de l'entrepôt refusé", await E(f"()=>stockByWh({P}).pikine")==5)
        await E("()=>closeModal()")
        # 11. Vente qui vide le principal : la sortie prend aussi sur Pikine (aucun entrepôt négatif)
        pr = await E(f"()=>stockByWh({P}).principal")
        await new_order(pr+2); o3 = await E("()=>S.orders[S.orders.length-1].id")
        await E(f"()=>deliverOrder({o3})"); await g.wait_for_timeout(900)
        r = await E(f"()=>{{ const b=stockByWh({P}); return [b.principal,b.pikine] }}")
        chk("Livraison répartie sur les entrepôts (principal vidé, 2 pris à Pikine)", r==[0,3], str(r))
        # 12. Inventaire
        await E(f"()=>openInventory({P}.id)"); await g.wait_for_timeout(300)
        await g.select_option("#inv-wh","pikine"); await g.dispatch_event("#inv-wh","change"); await g.fill("#inv-qty","1"); await g.click("#inv-ok"); await g.wait_for_timeout(900)
        r = await E(f"()=>[stockByWh({P}).pikine, (S.stockMoves||[]).filter(m=>m.type==='inventaire'&&m.productId=={P}.id).reduce((a,m)=>a+m.qty,0)]")
        chk("Inventaire : Pikine ajusté à 1 (écart −2 tracé)", r==[1,-2], str(r))
        # 13. Cohérence globale
        bad = await E(CONSIST)
        chk("Cohérence : stock = somme des mouvements, aucun entrepôt négatif, écritures équilibrées, montants entiers", not bad, str(bad[:4]))
        r = await E(f"""()=>{{ const sales=S.orders.filter(o=>o.status!=='cancelled'&&o.delivered); const E=buildEntries();
           const v411=E.reduce((a,e)=>a+e.lines.filter(l=>l.account==='411').reduce((x,l)=>x+l.debit-l.credit,0),0);
           const due=sales.reduce((a,o)=>a+orderDue(o),0) - S.orders.filter(o=>o.status!=='cancelled').reduce((a,o)=>a+orderCredit(o),0) + S.orders.reduce((a,o)=>a+(o.payments||[]).filter(p=>p.method==='Avoir client').reduce((x,p)=>x+p.amount,0),0);
           return [Math.round(v411), Math.round(due)] }}""")
        chk("Comptabilité : solde du compte clients 411 = restes dus − avoirs disponibles", r[0]==r[1], str(r))
        # 14. Tableau de bord = opérations enregistrées
        await E("()=>{ location.hash=''; history.replaceState(null,'',location.pathname); tab='dash'; render(); }"); await g.wait_for_timeout(300)
        ca = await E("()=>{ const m=today().slice(0,7); return S.orders.filter(o=>o.status!=='cancelled'&&o.delivered&&String(o.deliveredDate||o.date).slice(0,7)===m).reduce((a,o)=>a+orderTotal(o),0) }")
        dash = (await g.inner_text("main")).replace(" "," ").replace("\xa0"," ")
        chk("Tableau de bord : CA du mois = ventes livrées nettes des avoirs", (await E(f"()=>fmt({ca})")).replace(" "," ").replace("\xa0"," ") in dash, f"CA attendu {ca}")
        # 15. Droits : un employé sans droit d'encaissement ne peut pas encaisser
        await E("""async()=>{ S.users.push({id:nid(),name:'Awa',login:'awa',role:'employee',perms:['orders','orders_view']}); }""")
        r = await E("""()=>{ const u0=session; session={userId:S.users[S.users.length-1].id}; const ok=can('orders_pay'); openPayment(S.orders[0].id); const t=document.getElementById('toast').innerText; session=u0; return [ok,t]; }""")
        chk("Droits : encaissement refusé à un employé non autorisé", r[0] is False and "Droit insuffisant" in r[1], str(r))
        # 16. Confirmation honnête quand l'enregistrement échoue
        r = await E("""()=>{ setNetState('offline'); toast('Commande CMD-9999 enregistrée ✓'); const t=document.getElementById('toast').innerText; setNetState('ok'); return t; }""")
        chk("Hors connexion : pas de « ✓ », message « gardé sur cet appareil »", "✓" not in r and "gardé sur cet appareil" in r, r)
        r = await E("""()=>{ setNetState('denied'); toast('Paiement enregistré ✓'); const t=document.getElementById('toast').innerText; setNetState('ok'); return t; }""")
        chk("Refus du serveur : message « NON enregistré »", "NON enregistré" in r, r)
        # 17. Fiche client avec un téléphone non découpé (cas réel d'import) : plus de plantage
        r = await E("""()=>{ S.clients.push({id:nid(),matricule:nextMatricule(),name:'Client importé',phone:'77 123 45 67',tier:'detail',remise:0,customPrices:{}}); location.hash='fiche/client/'+S.clients[S.clients.length-1].id; try{ render(); return document.querySelector('main').innerText.includes('Client importé') && !!document.querySelector('a[href^="https://wa.me/771234567"]'); }catch(e){ return 'ERREUR '+e.message; } }""")
        chk("Fiche client sans indicatif séparé : affichée, lien WhatsApp correct", r is True, str(r))
        errs = [x for x in log.items if x[1] == "pageerror"]
        chk("Aucune erreur JavaScript", not errs, str(errs[:3]))
        await b.close()
    print(f"{sum(1 for _, o in R if o)}/{len(R)} réussis")
    sys.exit(0 if all(o for _, o in R) else 1)

asyncio.run(main())
