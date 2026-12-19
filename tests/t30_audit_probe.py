"""AUDIT P0 — reproductions des anomalies financières et opérationnelles (Gestion).
Chaque scénario tourne sur un Firebase simulé (aucune donnée réelle). Un « FAIL » ici = anomalie CONFIRMÉE.
Ce fichier sert de preuve d'audit ; les corrections rendront ces contrôles verts."""
import asyncio, sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from harness import *
R = []
def chk(n, ok, d=""): R.append((n, bool(ok))); print("OK  " if ok else "FAIL", n, d)

SETUP = """async()=>{
  S.products.push({id:9001,name:'Gobelet 25cl',family:'Restauration & take-away',price:10000,cost:6000,stock:0,alert:2});
  S.clients.push({id:9101,matricule:nextMatricule(),name:'Restaurant Teranga',dial:'+221',local:'771112233',phone:'+221 771112233',email:'teranga@test.sn',tier:'detail',remise:0,customPrices:{}});
  stockMove(S.products.find(p=>p.id===9001), 100, 'réception', 'AUDIT', 'stock initial');
  await save(); }"""
NEWORDER = """async([id,num,qty,lines])=>{ S.orders.push({id,num,date:today(),clientId:9101,payMode:'comptant',
  lines: lines || [{productId:9001,qty:qty,price:10000}], status:'pending',delivered:false,payments:[],createdBy:'audit'}); await save(); return id; }"""
PAY = """async([oid,amt,method])=>{ const o=S.orders.find(x=>x.id===oid); o.payments.push({id:nid(),date:today(),amount:amt,method:method||'Espèces',by:me().name,ts:now()+':'+Math.random()}); refreshStatus(o); await save();
  return { paid:orderPaid(o), due:orderDue(o), status:o.status, label:payLabel(o).replace(/<[^>]+>/g,'') }; }"""

async def setup_page(ctx, first):
    g = await ctx.new_page()
    await g.goto(url("gestion")); await owner_login(g)
    if first and await g.locator("#su-name").count():
        await g.fill("#su-name","Audit"); await g.fill("#su-login","admin"); await g.fill("#su-pass","test1234"); await g.fill("#su-pass2","test1234"); await g.click("#su-go"); await g.wait_for_timeout(1200)
    await g.wait_for_timeout(1500)
    return g

async def main():
    serve()
    async with async_playwright() as pw:
        b, ctx = await new_ctx(pw)
        g = await setup_page(ctx, True); E = g.evaluate
        await E(SETUP)

        # ---------- A1 : paiements partiels 40 / 20 / 40 (exigence A)
        oid = await E(NEWORDER, [7001, "CMD-A001", 10, None])
        r1 = await E(PAY, [oid, 40000]); r2 = await E(PAY, [oid, 20000]); r3 = await E(PAY, [oid, 40000])
        print("   A1 états :", r1, r2, r3)
        chk("A1a 1er versement : payé 40 000 / reste 60 000 / « Partiel »", r1["paid"]==40000 and r1["due"]==60000 and "Partiel" in r1["label"])
        chk("A1b 2e versement : payé 60 000 / reste 40 000 / « Partiel »", r2["paid"]==60000 and r2["due"]==40000 and "Partiel" in r2["label"])
        chk("A1c 3e versement : payé 100 000 / reste 0 / « Payée »", r3["paid"]==100000 and r3["due"]==0 and "Payée" in r3["label"])
        pl = await E("()=>{ const c=S.clients.find(x=>x.id===9101); const p=clientInvoicesPayload(c); return p.orders.find(o=>o.num==='CMD-A001'); }")
        chk("A1d Portail (données publiées) = Gestion : payé 100 000 / reste 0", pl and pl["paid"]==100000 and pl["due"]==0)

        # ---------- A2 : annulation d'un versement = suppression physique (pas d'écriture corrective)
        oid2 = await E(NEWORDER, [7002, "CMD-A002", 5, None])
        await E(PAY, [oid2, 20000])
        await E("""async(oid)=>{ const o=S.orders.find(x=>x.id===oid); const p=o.payments[0];
          o.payments = o.payments.filter(x=>x.id!==p.id); refreshStatus(o); await save(); }""", oid2)   # = cancelPayment après confirmation
        tr = await E("()=>{ const o=S.orders.find(x=>x.num==='CMD-A002'); return { nb:(o.payments||[]).length, trace:JSON.stringify(o).includes('20000') }; }")
        chk("A2 l'annulation d'un versement laisse une écriture corrective traçable dans la commande", tr["trace"], str(tr))

        # ---------- A3 : versement sur une commande ANNULÉE
        oid3 = await E(NEWORDER, [7003, "CMD-A003", 2, None])
        await E("async(oid)=>{ const o=S.orders.find(x=>x.id===oid); o.status='cancelled'; o.cancelReason='audit'; await save(); }", oid3)
        can_pay = await E("(oid)=>{ const o=S.orders.find(x=>x.id===oid); return orderDue(o); }", oid3)
        chk("A3 une commande annulée n'a plus de reste dû encaissable", can_pay==0, f"reste dû calculé = {can_pay}")

        # ---------- A4 : annulation d'une commande partiellement payée → l'argent du client disparaît
        oid4 = await E(NEWORDER, [7004, "CMD-A004", 3, None])
        await E(PAY, [oid4, 15000])
        before = await E("()=>({ avoir:clientCreditAvail(9101), encours:orderDueClient(S.clients.find(c=>c.id===9101)) })")
        await E("async(oid)=>{ const o=S.orders.find(x=>x.id===oid); o.status='cancelled'; o.cancelReason='audit'; await save(); }", oid4)   # = cancelOrderWithReason
        after = await E("()=>({ avoir:clientCreditAvail(9101), encours:orderDueClient(S.clients.find(c=>c.id===9101)) })")
        print("   A4 avant/après :", before, after)
        chk("A4 annuler une commande payée 15 000 crée un avoir ou un remboursement de 15 000", after["avoir"]-before["avoir"]==15000)

        # ---------- A5 : modification d'une commande déjà payée → trop-perçu silencieux, client changé
        oid5 = await E(NEWORDER, [7005, "CMD-A005", 4, None])
        await E(PAY, [oid5, 40000])
        res5 = await E("""async(oid)=>{ const o=S.orders.find(x=>x.id===oid); o.lines=[{productId:9001,qty:1,price:10000}]; refreshStatus(o); await save();
          return { total:orderTotal(o), paid:orderPaid(o), due:orderDue(o), credit:orderCredit(o) }; }""", oid5)
        print("   A5 :", res5)
        allowed = await E("()=>{ const src=String(startEditOrder); return !/orderPaid\\(o\\)\\s*>\\s*0|payments/.test(src); }")
        chk("A5 une commande payée ne peut pas être réduite sous le montant déjà encaissé sans décision tracée", not allowed, "startEditOrder n'a aucun contrôle sur les versements")

        # ---------- A6 : double livraison sur deux postes → double sortie de stock
        oid6 = await E(NEWORDER, [7006, "CMD-A006", 5, None])
        g2 = await setup_page(ctx, False)
        st0 = await E("()=>S.products.find(p=>p.id===9001).stock")
        DELIV = """async(oid)=>{ const o=S.orders.find(x=>x.id===oid); if(o.delivered) return 'déjà';
          o.lines.forEach(l=>{ const p=S.products.find(p=>p.id===l.productId); if(p) stockOut(p,l.qty,'vente',o.num); });
          o.delivered=true; o.deliveredDate=today(); refreshStatus(o); await save(); return 'ok'; }"""
        await g2.wait_for_timeout(1500)
        await asyncio.gather(E(DELIV, oid6), g2.evaluate(DELIV, oid6))
        await g.wait_for_timeout(2500)
        st1 = await E("()=>S.products.find(p=>p.id===9001).stock")
        mv = await E("()=>(S.stockMoves||[]).filter(m=>m.ref==='CMD-A006').map(m=>m.qty)")
        print("   A6 stock avant/après :", st0, st1, "mouvements :", mv)
        chk("A6 livrer la même commande sur deux postes ne sort le stock qu'une fois (−5)", st0-st1==5 and len(mv)==1, f"sorties = {mv}")

        # ---------- A7 : double encaissement sur deux postes → un versement réellement reçu est effacé
        oid7 = await E(NEWORDER, [7007, "CMD-A007", 3, None])
        await g2.wait_for_timeout(1500)
        await asyncio.gather(E(PAY, [oid7, 30000, "Espèces"]), g2.evaluate(PAY, [oid7, 30000, "Wave"]))
        await g.wait_for_timeout(2500)
        p7 = await E("()=>{ const o=S.orders.find(x=>x.num==='CMD-A007'); return { pays:o.payments.map(p=>p.method+':'+p.amount), flagged:JSON.stringify(S).includes('trop-perçu')||JSON.stringify(S).includes('overpay') }; }")
        print("   A7 :", p7)
        chk("A7 un encaissement concurrent n'est jamais effacé : il est conservé en trop-perçu / à rembourser", len(p7["pays"])==2 or p7["flagged"], str(p7))

        # ---------- A8 : livraison avec deux lignes du même produit > stock → déstockage partiel silencieux
        await E("async()=>{ const p=S.products.find(p=>p.id===9001); const d=p.stock-10; stockMove(p,-d,'ajustement','AUDIT','ramener à 10'); await save(); }")
        oid8 = await E(NEWORDER, [7008, "CMD-A008", 0, [{"productId":9001,"qty":6,"price":10000},{"productId":9001,"qty":6,"price":10000}]])
        res8 = await E("async(oid)=>{ await deliverOrder(oid); const o=S.orders.find(x=>x.id===oid); return { delivered:o.delivered, stock:S.products.find(p=>p.id===9001).stock, out:(S.stockMoves||[]).filter(m=>m.ref===o.num).reduce((a,m)=>a+m.qty,0) }; }", oid8)
        print("   A8 :", res8)
        chk("A8 on ne peut pas livrer 12 unités quand 10 seulement sont en stock", (not res8["delivered"]) or res8["out"]==-12, str(res8))

        # ---------- A9 : justificatif client validé deux fois (mise à jour portail en échec) → double versement
        oid9 = await E(NEWORDER, [7009, "CMD-A009", 10, None])
        res9 = await E("""async(oid)=>{ const o=S.orders.find(x=>x.id===oid);
          const src=String(bindPayProofs); return { idem:/proofId|proof_id|fromProof/.test(src) }; }""", oid9)
        chk("A9 la validation d'un paiement déclaré est idempotente (référence au justificatif sur le versement)", res9["idem"], "aucun lien versement ↔ justificatif : une 2e validation crée un 2e versement")

        # ---------- A10 : statuts de paiement (en attente / échoué / annulé) inexistants
        has_status = await E("()=>/p\\.status|payment.*status|status.*confirm/.test(String(orderPaid))")
        chk("A10 seuls les versements CONFIRMÉS diminuent le reste dû (statut de versement)", has_status, "orderPaid additionne tous les versements, sans statut")

        # ---------- A11 : règle anti double encaissement ≠ règle de calcul (retours ignorés)
        same_rule = await E("()=>/orderTotal|orderReturned|returns/.test(String(DistriviaMerge.mergeStates)+'' ) ")
        src_guard = open(os.path.join(ROOT, "distrivia-gestion", "index.html"), encoding="utf-8").read()
        i = src_guard.find("function guardOverpayments"); seg = src_guard[i:i+1400]
        chk("A11 le contrôle de double encaissement utilise le même total que la caisse (retours déduits)", "returns" in seg or "orderTotal" in seg, "guardOverpayments recalcule le total brut des lignes")

        # ---------- A12 : livraison partielle / échouée / reportée inexistante
        dl = await E("()=>({ partial:/deliveredQty|qtyDelivered|partial/.test(String(deliverOrder)), failed:/failed|échou/.test(String(deliverOrder)+String(orderStage)) })")
        chk("A12 livraisons partielles, échouées et reportées gérées", dl["partial"] and dl["failed"], str(dl))

        await b.close()
    bad = [n for n, ok in R if not ok]
    print("\nanomalies confirmées :", len(bad), "/", len(R))
    print("échecs:", len(bad))
asyncio.run(main())
