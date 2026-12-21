"""Lot 2 — argent et stock justes (21/12/2026). Chaque anomalie de l'audit du 19/12 est rejouée :
A01 commande payée annulée · A03 livraison sur deux postes · A06/A07 encaissements simultanés
A08 versement en attente · A09 justificatif encaissé deux fois · A10 commande payée modifiée · A11 livraison au-delà du stock.
Base de test isolée (faux Firebase dans le navigateur) ; aucune donnée réelle."""
import asyncio, sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from harness import *
R = []
def chk(n, ok, d=""): R.append((n, bool(ok))); print("OK  " if ok else "FAIL", n, ("" if ok else d))

SEED = r"""async()=>{
  const P=(name,price,stock)=>{ const p={id:nid(),name,family:'Hygiène',price,cost:Math.round(price*0.6),stock:0,alert:2}; S.products.push(p); if(stock>0) stockMove(p,stock,'creation','','init'); return p; };
  const pa=P('Gants nitrile',5000,10), pb=P('Serviettes',2000,50);
  const C=(name)=>{ const c={id:nid(),matricule:nextMatricule(),name,dial:'+221',local:'77'+String(Math.floor(Math.random()*1e7)).padStart(7,'0'),tier:'detail',remise:0,customPrices:{},created:today()}; S.clients.push(c); return c; };
  const c1=C('Awa Traiteur'), c2=C('Boutique Ndiaye');
  const O=(cid,lines)=>{ const o={id:nid(),num:'CMD-'+String(S.orderSeq++).padStart(4,'0'),date:today(),clientId:cid,payMode:'comptant',dueDate:'',lines,status:'pending',delivered:false,payments:[],createdBy:'test',tvaApplicable:false}; S.orders.push(o); return o; };
  const L=(p,q)=>({productId:p.id,qty:q,price:p.price,name:p.name});
  const o1=O(c1.id,[L(pa,2)]);            // 10 000 F, payée puis annulée → avoir
  const o2=O(c1.id,[L(pb,5)]);            // 10 000 F, payée puis annulée → remboursement
  const o3=O(c2.id,[L(pb,10)]);           // 20 000 F, payée puis modifiée à la baisse
  const o4=O(c2.id,[L(pa,6),L(pa,6)]);    // 12 gants pour 10 en stock (cumul)
  const o5=O(c1.id,[L(pb,1)]);            // ancienne annulation payée, sans suite
  const pay=(o,a,m)=>o.payments.push({id:nid(),date:today(),amount:a,method:m||'Espèces',by:'test',ts:now()});
  pay(o1,10000); pay(o2,10000); pay(o3,20000); pay(o5,2000);
  if(!S.cashSessions) S.cashSessions=[];
  await save();
  // ancienne annulation (avant le lot 2) : commande payée annulée sans suite
  o5.status='cancelled'; o5.cancelReason='Erreur de saisie'; o5.cancelledAt=now();
  await save();
  return {pa:pa.id,pb:pb.id,c1:c1.id,c2:c2.id,o1:o1.id,o2:o2.id,o3:o3.id,o4:o4.id,o5:o5.id};
}"""

async def main():
    serve(); log = Log()
    async with async_playwright() as pw:
        b, ctx = await new_ctx(pw)
        g = await ctx.new_page(); log.attach(g, "gestion")
        await g.goto(url("gestion")); await owner_login(g)
        if await g.locator("#su-name").count():
            await g.fill("#su-name", "Ablaye"); await g.fill("#su-login", "ablaye"); await g.fill("#su-pass", "test1234"); await g.fill("#su-pass2", "test1234"); await g.click("#su-go"); await g.wait_for_timeout(1500)
        ids = await g.evaluate(SEED); E = g.evaluate
        chk("Jeu de test créé", bool(ids.get("o1")), json.dumps(ids))
        # ouverture de la caisse (fond de caisse 0)
        await E("()=>openCashSession(()=>{})"); await g.wait_for_timeout(400)
        await g.fill("#co-float", "0"); await g.click("#co-ok"); await g.wait_for_timeout(800)
        await E("()=>closeModal&&closeModal()")
        chk("Caisse ouverte", await E("()=>!!cashSession()"))

        # ---------- A01 : annulation d'une commande payée ----------
        av0 = await E(f"()=>clientCreditAvail({ids['c1']})")
        await E(f"()=>cancelOrderWithReason({ids['o1']})"); await g.wait_for_timeout(300)
        chk("A01 annulation : le choix « avoir / remboursement » est proposé", await g.locator("input[name='cs-mode']").count() == 2)
        await g.click("#co-ok"); await g.wait_for_timeout(800)
        o1 = await E(f"()=>{{ const o=S.orders.find(o=>o.id==={ids['o1']}); return {{st:o.status, cs:o.cancelSettle, pays:o.payments.length}}; }}")
        av1 = await E(f"()=>clientCreditAvail({ids['c1']})")
        chk("A01 avoir : versement conservé, avoir client de 10 000 F", o1["st"] == "cancelled" and o1["pays"] == 1 and (o1["cs"] or {}).get("mode") == "credit" and av1 - av0 == 10000, json.dumps([o1, av0, av1]))
        pub = await E(f"()=>{{ const c=S.clients.find(c=>c.id==={ids['c1']}); return clientCreditAvail(c.id); }}")
        chk("A01 avoir : utilisable à la caisse et publié au Portail (même calcul)", pub == av1)
        out0 = await E("()=>cashMovesBetween(null,null).outs.filter(m=>m.kind==='refund').reduce((a,m)=>a+m.amount,0)")
        await E(f"()=>cancelOrderWithReason({ids['o2']})"); await g.wait_for_timeout(300)
        await g.check("input[name='cs-mode'][value='refund']"); await g.wait_for_timeout(100)
        chk("A01 remboursement : choix du moyen de paiement affiché", await g.locator("#cs-method").is_visible())
        await g.select_option("#cs-method", "Wave"); await g.click("#co-ok"); await g.wait_for_timeout(800)
        out1 = await E("()=>cashMovesBetween(null,null).outs.filter(m=>m.kind==='refund').reduce((a,m)=>a+m.amount,0)")
        o2 = await E(f"()=>S.orders.find(o=>o.id==={ids['o2']}).cancelSettle")
        chk("A01 remboursement : sortie de caisse Wave de 10 000 F tracée", out1 - out0 == 10000 and o2.get("mode") == "refund" and o2.get("method") == "Wave" and o2.get("by"), json.dumps(o2))
        chk("A01 remboursement : aucun avoir créé en plus", await E(f"()=>clientCreditAvail({ids['c1']})") == av1)
        # ancienne annulation payée restée sans suite : alerte + régularisation
        alert = await E("()=>distriviaAlerts(S, today()).filter(a=>a.title.startsWith('Annulée mais payée')).map(a=>a.title)")
        chk("A01 historique : l'ancienne annulation payée est signalée", any("Annulée mais payée" in a for a in alert), json.dumps(alert))
        await E(f"()=>settleCancelledOrder({ids['o5']})"); await g.wait_for_timeout(300)
        await g.click("#cs-ok"); await g.wait_for_timeout(800)
        chk("A01 historique : régularisée en avoir, alerte levée", await E(f"()=>S.orders.find(o=>o.id==={ids['o5']}).cancelSettle.mode") == "credit"
            and not await E("()=>distriviaAlerts(S, today()).some(a=>a.title.startsWith('Annulée mais payée'))"))

        # ---------- A09 : justificatif encaissé deux fois ----------
        await E(f"""()=>{{ webPayProofs=[{{_id:'proof-1', client_id:'x', client_email:'b@x.sn', client_name:'Boutique Ndiaye', orderNum:S.orders.find(o=>o.id==={ids['o4']}).num, amount:5000, method:'Wave', status:'submitted'}}];
            window.proofOrder = ()=>S.orders.find(o=>o.id==={ids['o4']}); }}""")
        await E(f"()=>openPayment({ids['o4']}, {{amount:5000, method:'Wave', proofId:'proof-1'}})"); await g.wait_for_timeout(400)
        await g.click("#py-ok"); await g.wait_for_timeout(900); await E("()=>closeModal()")
        await E(f"()=>openPayment({ids['o4']}, {{amount:5000, method:'Wave', proofId:'proof-1'}})"); await g.wait_for_timeout(400)
        await g.click("#py-ok"); await g.wait_for_timeout(700); await E("()=>closeModal()")
        n = await E(f"()=>S.orders.find(o=>o.id==={ids['o4']}).payments.filter(p=>p.proofId==='proof-1').length")
        chk("A09 même poste : le justificatif n'est encaissé qu'une fois", n == 1, str(n))

        # ---------- A06 / A07 / A09 / A03 : fusion entre deux postes ----------
        mr = await E(r"""()=>{
          const base={ seq:100, orders:[{id:1,num:'CMD-9001',clientId:7,lines:[{productId:5,qty:10,price:1000}],payments:[],returns:[],status:'pending',delivered:false}],
                       products:[{id:5,name:'Gobelet',stock:50}], stockMoves:[], logs:[] };
          const clone=x=>JSON.parse(JSON.stringify(x));
          // A06 : 10 000 F encaissés sur chacun des deux postes (Wave reçu deux fois)
          const loc=clone(base), rem=clone(base);
          loc.orders[0].payments.push({id:201,amount:10000,method:'Espèces',ts:'2026-12-21T10:00:01',by:'Poste A'});
          rem.orders[0].payments.push({id:301,amount:10000,method:'Wave',ts:'2026-12-21T10:00:00',by:'Poste B'});
          const m1=DistriviaMerge.mergeStates(base,loc,rem);
          // A09 : même justificatif validé sur deux postes
          const loc2=clone(base), rem2=clone(base);
          loc2.orders[0].payments.push({id:202,amount:4000,method:'Wave',proofId:'p-9',ts:'2026-12-21T11:00:01',by:'Poste A'});
          rem2.orders[0].payments.push({id:302,amount:4000,method:'Wave',proofId:'p-9',ts:'2026-12-21T11:00:00',by:'Poste B'});
          const m2=DistriviaMerge.mergeStates(base,loc2,rem2);
          // A07 : retour de 4 000 F déjà fait ; 10 000 F versés → 4 000 F de trop
          const b3=clone(base); b3.orders[0].returns=[{num:'RET-1',amount:4000,refund:0,lines:[]}];
          const l3=clone(b3), r3=clone(b3); l3.orders[0].payments.push({id:203,amount:4000,method:'Espèces',ts:'2026-12-21T12:00:01',by:'Poste A'});
          r3.orders[0].payments.push({id:303,amount:6000,method:'Wave',ts:'2026-12-21T12:00:00',by:'Poste B'});
          const m3=DistriviaMerge.mergeStates(b3,l3,r3);
          // A03 : livrée en même temps sur deux postes
          const l4=clone(base), r4=clone(base);
          for(const st of [l4,r4]){ st.orders[0].delivered=true; st.products[0].stock=40; }
          l4.stockMoves.push({id:401,productId:5,qty:-10,type:'vente',ref:'CMD-9001',by:'Poste A'});
          r4.stockMoves.push({id:501,productId:5,qty:-10,type:'vente',ref:'CMD-9001',by:'Poste B'});
          const m4=DistriviaMerge.mergeStates(base,l4,r4);
          const sum=o=>o.payments.reduce((a,p)=>a+p.amount,0);
          return { a06:{pays:m1.state.orders[0].payments.length, total:sum(m1.state.orders[0]), kinds:m1.rejectedPayments.map(r=>r.kind), excess:(m1.rejectedPayments[0]||{}).amount},
                   a09:{pays:m2.state.orders[0].payments.length, kept:m2.state.orders[0].payments.map(p=>p.id), kinds:m2.rejectedPayments.map(r=>r.kind)},
                   a07:{kinds:m3.rejectedPayments.map(r=>r.kind), excess:(m3.rejectedPayments[0]||{}).amount, pays:m3.state.orders[0].payments.length},
                   a03:{stock:m4.state.products[0].stock, moves:m4.state.stockMoves.length, sumMoves:m4.state.stockMoves.reduce((a,m)=>a+m.qty,0), kinds:m4.rejectedPayments.map(r=>r.kind)} };
        }""")
        a = mr["a06"]
        chk("A06 encaissements simultanés : seul le versement déjà enregistré sur le serveur est gardé (règle A-05)", a["pays"] == 1 and a["total"] == 10000, json.dumps(a))
        chk("A06 le versement de ce poste est refusé et signalé (10 000 F)", a["kinds"] == ["rej"] and a["excess"] == 10000, json.dumps(a))
        a = mr["a09"]
        chk("A09 même justificatif validé sur deux postes : un seul versement, celui du serveur", a["pays"] == 1 and a["kept"] == [302] and a["kinds"] == ["dup"], json.dumps(a))
        a = mr["a07"]
        chk("A07 le contrôle utilise le montant NET (retours déduits) : 6 000 + 4 000 F sur 6 000 F nets → 4 000 F refusés", a["kinds"] == ["rej"] and a["excess"] == 4000 and a["pays"] == 1, json.dumps(a))
        a = mr["a03"]
        chk("A03 livraison sur deux postes : stock sorti une seule fois (50 → 40)", a["stock"] == 40 and a["moves"] == 1 and a["sumMoves"] == -10 and a["kinds"] == ["deliv"], json.dumps(a))
        # message affiché à l'utilisateur
        await E("()=>notifyRejectedPayments([{kind:'rej',num:'CMD-9001',amount:10000,method:'Wave'},{kind:'deliv',num:'CMD-9002',amount:0}])"); await g.wait_for_timeout(300)
        txt = await g.inner_text("body")
        chk("Message clair : versement non enregistré (commande déjà réglée), stock sorti une fois", "déjà réglée" in txt and "qu'une fois" in txt)
        await E("()=>closeModal()")

        # ---------- A10 : modification d'une commande payée ----------
        await E(f"()=>startEditOrder({ids['o3']})"); await g.wait_for_timeout(600)
        chk("A10 client verrouillé sur une commande déjà payée", await g.locator("#o-client").is_disabled())
        await E(f"()=>{{ draft.clientId={ids['c1']}; }}")
        await g.wait_for_timeout(1300); await E("()=>document.getElementById('o-save').click()"); await g.wait_for_timeout(400)
        chk("A10 changement de client refusé", await E(f"()=>S.orders.find(o=>o.id==={ids['o3']}).clientId") == ids["c2"])
        await E(f"()=>{{ draft.clientId={ids['c2']}; draft.lines[0].qty=4; const t=document.getElementById('toast'); if(t) t.textContent=''; }}")
        await g.wait_for_timeout(1300); await E("()=>document.getElementById('o-save').click()"); await g.wait_for_timeout(400)
        chk("A10 motif obligatoire, montant du trop-perçu annoncé", await g.locator("#mt-motif").count() == 1 and "avoir client" in await g.inner_text("#confirm"))
        await g.fill("#mt-motif", "Client a réduit sa commande"); await g.click("#mt-ok"); await g.wait_for_timeout(900)
        o3 = await E(f"()=>{{ const o=S.orders.find(o=>o.id==={ids['o3']}); return {{tot:orderTotal(o), credit:orderCredit(o), pays:o.payments.length, edits:o.edits}}; }}")
        chk("A10 modification enregistrée avec trace avant/après et motif", o3["tot"] == 8000 and o3["pays"] == 1 and o3["edits"] and o3["edits"][-1]["motif"] == "Client a réduit sa commande" and o3["edits"][-1]["before"]["total"] == 20000, json.dumps(o3)[:300])
        chk("A10 les 12 000 F versés en trop restent en avoir client", o3["credit"] == 12000 and await E(f"()=>clientCreditAvail({ids['c2']})") >= 12000)

        # ---------- A08 : versement « en attente » (Wave/OM pas encore vu sur le compte) ----------
        oid = ids['o4']
        paid0 = await E(f"()=>orderPaid(S.orders.find(o=>o.id==={oid}))")
        await E(f"()=>openPayment({oid}, {{amount:3000, method:'Wave'}})"); await g.wait_for_timeout(400)
        chk("A08 case « pas encore reçu : à confirmer » proposée pour un paiement mobile", await g.locator("#py-pend").is_visible())
        await g.check("#py-pend"); await g.click("#py-ok"); await g.wait_for_timeout(900); await E("()=>closeModal()")
        a = await E(f"()=>{{ const o=S.orders.find(o=>o.id==={oid}); return {{paid:orderPaid(o), pend:payPending(o).map(p=>p.amount), status:o.payments[o.payments.length-1].status}}; }}")
        chk("A08 versement en attente : enregistré mais NON compté comme payé", a["paid"] == paid0 and a["pend"] == [3000] and a["status"] == "pending", json.dumps(a))
        await E(f"()=>openOrderDetail({oid})"); await g.wait_for_timeout(500)
        mtxt = await E("()=>document.body.textContent")
        chk("A08 fiche commande : badge « en attente » + boutons Confirmer / Échec", "en attente" in mtxt and await g.locator("[data-payok]").count() == 1 and await g.locator("[data-payko]").count() == 1, mtxt[-300:])
        ncp = await g.locator("[data-cancelpay]").count()
        chk("A08 un versement non confirmé ne peut pas être contrepassé", ncp == await E(f"()=>{{ const o=S.orders.find(o=>o.id==={oid}); return o.payments.filter(p=>p.status!=='pending' && p.reversalOf==null && p.confirmOf==null && p.failOf==null && !isReversed(o,p)).length; }}"), str(ncp))
        await g.locator("[data-payok]").click(); await g.wait_for_timeout(900)
        a = await E(f"()=>{{ const o=S.orders.find(o=>o.id==={oid}); return {{paid:orderPaid(o), pend:payPending(o).length, n:o.payments.length, ev:o.payments.filter(p=>p.confirmOf!=null).length}}; }}")
        chk("A08 confirmation : compté +3 000 F, écriture de confirmation séparée (rien de modifié)", a["paid"] == paid0 + 3000 and a["pend"] == 0 and a["ev"] == 1, json.dumps(a))
        await E("()=>closeModal()")
        await E(f"()=>openPayment({oid}, {{amount:1000, method:'Wave'}})"); await g.wait_for_timeout(400)
        await g.check("#py-pend"); await g.click("#py-ok"); await g.wait_for_timeout(900); await E("()=>closeModal()")
        pid = await E(f"()=>payPending(S.orders.find(o=>o.id==={oid}))[0].id")
        await E(f"()=>resolvePayment({oid}, {pid}, false)"); await g.wait_for_timeout(300)
        await g.fill("#mt-motif", "Transfert jamais reçu"); await g.click("#mt-ok"); await g.wait_for_timeout(900)
        a = await E(f"()=>{{ const o=S.orders.find(o=>o.id==={oid}); const p=o.payments.find(p=>p.id==={pid}); return {{paid:orderPaid(o), kept:!!p, st:payResolution(o,p).state, motif:(o.payments.find(x=>x.failOf==={pid})||{{}}).motif}}; }}")
        chk("A08 échec : versement gardé dans l'historique, jamais compté, motif tracé", a["paid"] == paid0 + 3000 and a["kept"] and a["st"] == "failed" and a["motif"] == "Transfert jamais reçu", json.dumps(a))
        cm = await E(f"()=>cashMovesBetween(null,null).ins.filter(m=>m.oid==={oid}).map(m=>m.amount).sort((a,b)=>a-b)")
        chk("A08 caisse : seuls les versements réellement reçus entrent (5 000 + 3 000)", cm == [3000, 5000], json.dumps(cm))
        await E(f"()=>{{ const o=S.orders.find(o=>o.id==={oid}); o.payments.push({{id:nid(), date:'2026-12-10', ts:'2026-12-10T10:00:00', amount:500, method:'Wave', status:'pending', by:'test'}}); }}")
        al = await E("()=>distriviaAlerts(S, today()).filter(a=>a.title.startsWith('Versement à confirmer')).length")
        chk("A08 alerte : versement en attente depuis plus de 2 jours", al == 1, str(al))

        # ---------- A11 : livraison au-delà du stock ----------
        st0 = await E(f"()=>S.products.find(p=>p.id==={ids['pa']}).stock")
        await E(f"()=>deliverOrder({ids['o4']})"); await g.wait_for_timeout(600)
        o4 = await E(f"()=>{{ const o=S.orders.find(o=>o.id==={ids['o4']}); return {{d:o.delivered}}; }}")
        chk("A11 cumul contrôlé : 2 lignes de 6 pour 10 en stock → livraison refusée", not o4["d"] and await E(f"()=>S.products.find(p=>p.id==={ids['pa']}).stock") == st0, json.dumps([o4, st0]))
        await E(f"()=>{{ const p=S.products.find(p=>p.id==={ids['pa']}); stockMove(p, -999, 'test', 'T-1', 'mouvement trop grand'); }}"); await g.wait_for_timeout(200)
        chk("A11 un mouvement tronqué n'est plus silencieux (journal)", await E("()=>S.logs.slice(0,5).some(l=>String(l.a||'').includes('ANOMALIE stock'))"))
        chk("Stock jamais négatif", await E("()=>S.products.every(p=>(+p.stock||0)>=0)"))
        await b.close()
    bad = [x for x in log.items if x[1] == "pageerror"]
    chk("Aucune erreur JavaScript", not bad, str(bad[:3]))
    print(f"\n{sum(1 for _,o in R if o)}/{len(R)} réussis")

asyncio.run(main())
