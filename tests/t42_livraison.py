"""P1-1 — cycle de livraison complet (22/12/2026) : préparée, en livraison, partielle, échec, report, livrée,
livreur, historique ; paiement et livraison suivis séparément ; Portail informé ; annulation et modification
d'une commande livrée en partie ; deux postes qui livrent en même temps.
Base de test isolée (faux Firebase dans le navigateur, politique serveur réelle) ; aucune donnée réelle."""
import asyncio, sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from harness import *
R = []
async def signup(p, name, email):
    await p.evaluate("()=>{ go('client-auth'); switchAuth('signup'); }"); await p.wait_for_timeout(300)
    await p.fill("#a-name", name); await p.fill("#a-phone","+221771112233"); await p.fill("#a-email", email); await p.fill("#a-pass","secret12")
    await p.evaluate("()=>doSignup('client')"); await p.wait_for_timeout(1500)
    await p.evaluate(f"()=>{{ window.__fakeVerify('{email}'); return recheckVerified(); }}"); await p.wait_for_timeout(800)
def chk(n, ok, d=""): R.append((n, bool(ok))); print("OK  " if ok else "FAIL", n, ("" if ok else d))

SEED = r"""async()=>{
  const p={id:nid(),name:'Gobelets 25cl (carton)',family:'Restauration',price:5000,cost:3000,stock:0,alert:1}; S.products.push(p); stockMove(p,6,'creation','','init');
  const c={id:nid(),matricule:nextMatricule(),name:'Restaurant Teranga',email:'teranga@test.sn',dial:'+221',local:'77'+String(Math.floor(Math.random()*1e7)).padStart(7,'0'),tier:'detail',remise:0,customPrices:{},created:today(),zone:'Plateau'}; S.clients.push(c);
  const O=(q)=>{ const o={id:nid(),num:'CMD-'+String(S.orderSeq++).padStart(4,'0'),date:today(),clientId:c.id,payMode:'comptant',dueDate:'',lines:[{productId:p.id,qty:q,price:5000,name:p.name}],status:'pending',delivered:false,payments:[],createdBy:'test',tvaApplicable:false}; S.orders.push(o); return o; };
  const o1=O(10), o2=O(5);
  const legacy={id:nid(),num:'CMD-'+String(S.orderSeq++).padStart(4,'0'),date:'2026-11-02',clientId:c.id,payMode:'comptant',dueDate:'',lines:[{productId:p.id,qty:2,price:5000,name:p.name}],status:'delivered',delivered:true,deliveredDate:'2026-11-03',payments:[],createdBy:'test',tvaApplicable:false};
  S.orders.push(legacy);
  await save();
  return {p:p.id,c:c.id,o1:o1.id,o2:o2.id,legacy:legacy.id};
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
        chk("Jeu de test créé (stock 6, commande de 10)", bool(ids.get("o1")), json.dumps(ids))
        o1, o2, pid = ids["o1"], ids["o2"], ids["p"]
        st = lambda oid: E(f"()=>deliveryState(S.orders.find(o=>o.id==={oid}))")
        stock = lambda: E(f"()=>S.products.find(p=>p.id==={pid}).stock")
        async def persisted(oid):
            return await E(f"""()=>{{ const f=JSON.parse(localStorage.getItem('__fakefs__')); for(const k of Object.keys(f.erp_shards)){{ if(!k.startsWith('orders.')) continue;
                const o=JSON.parse(f.erp_shards[k].items).find(x=>x.id==={oid}); if(o) return o; }} return null; }}""")

        # ----- héritage : une commande livrée avant le 22/12 reste « Livrée », sans reste à livrer -----
        chk("Commande livrée avant P1-1 : état « Livrée », rien à livrer", await st(ids["legacy"]) == "livree" and await E(f"()=>Object.keys(remainingQty(S.orders.find(o=>o.id==={ids['legacy']}))).length") == 0)

        # ----- préparée, en livraison avec livreur -----
        chk("Nouvelle commande : « À préparer »", await st(o1) == "a_preparer")
        await E(f"()=>openDelivery({o1})"); await g.wait_for_timeout(300)
        chk("Fenêtre de livraison : quantité proposée = min(reste 10, stock 6)", await g.input_value(f"[data-dq='{pid}']") == "6")
        await g.click("#dl-prep"); await g.wait_for_timeout(700)
        chk("Préparée : état et historique", await st(o1) == "preparee" and await E(f"()=>S.orders.find(o=>o.id==={o1}).dlv.history.length") == 1)
        await E(f"()=>openDelivery({o1})"); await g.wait_for_timeout(300)
        await g.select_option("#dl-driver", "Ablaye"); await g.click("#dl-ship"); await g.wait_for_timeout(700)
        d = await E(f"()=>S.orders.find(o=>o.id==={o1}).dlv")
        chk("En livraison : livreur attribué et tracé", await st(o1) == "expediee" and d["driver"] == "Ablaye" and d["history"][-1]["driver"] == "Ablaye", json.dumps(d))

        # ----- remise partielle -----
        await E(f"()=>openDelivery({o1})"); await g.wait_for_timeout(300)
        await g.click("#dl-ok"); await g.wait_for_timeout(900)
        a = await E(f"()=>{{ const o=S.orders.find(o=>o.id==={o1}); return {{del:o.delivered, n:o.shipments.length, rem:remainingQty(o), status:o.status, pay:payState(o), stage:orderStage(o), note:deliveryNote(o)}}; }}")
        chk("Livraison partielle : 6 remis, 4 restent, commande toujours ouverte", a["del"] is False and a["n"] == 1 and a["rem"] == {str(pid): 4} and await st(o1) == "partielle", json.dumps(a))
        chk("Stock sorti à la remise : 6 → 0, mouvements rattachés à l'envoi", await stock() == 0 and await E(f"()=>S.stockMoves.filter(m=>m.type==='vente'&&m.shipId!=null).reduce((a,m)=>a-m.qty,0)") == 6)
        chk("Paiement et livraison séparés : « À payer » ≠ « Livrée en partie »", a["pay"] == "a_payer" and a["status"] == "pending", json.dumps(a))
        chk("Portail : étape « en livraison » + note « Livrée en partie : 6 article(s) sur 10 »", a["stage"] == "shipping" and "6 article(s) sur 10" in a["note"], json.dumps(a))
        po = await persisted(o1)
        chk("Enregistré sur le serveur (politique réelle) : envoi présent", po and len(po.get("shipments") or []) == 1)

        # ----- Portail : le client voit la livraison partielle -----
        await E("()=>_publishPortalInvoicesNow()"); await g.wait_for_timeout(600)
        p = await ctx.new_page(); log.attach(p, "portail")
        await p.goto(url("portail")); await p.wait_for_timeout(1200)
        await signup(p, "Teranga", "teranga@test.sn")
        await p.evaluate("()=>{ go('client'); setTab('orders'); }"); await p.wait_for_timeout(1800)
        ptxt = await p.evaluate("()=>document.getElementById('acct-body').textContent")
        chk("Portail (espace client) : « Livrée en partie : 6 article(s) sur 10, le reste suit »", "Livrée en partie : 6 article(s) sur 10" in ptxt and await p.locator(".dlvnote").count() >= 1, ptxt[:300])
        await p.close()

        # ----- échec : aucun stock ne bouge, motif obligatoire -----
        await E(f"()=>openDelivery({o1})"); await g.wait_for_timeout(300)
        await g.click("#dl-fail"); await g.wait_for_timeout(300)
        await g.fill("#mt-motif", "Client absent, boutique fermée"); await g.click("#mt-ok"); await g.wait_for_timeout(900)
        chk("Échec : état « échouée », motif tracé, stock inchangé", await st(o1) == "echouee" and await stock() == 0
            and await E(f"()=>S.orders.find(o=>o.id==={o1}).dlv.history.at(-1).motif") == "Client absent, boutique fermée")

        # ----- report : date obligatoire puis motif -----
        tomorrow = await E("()=>{ const d=new Date(); d.setDate(d.getDate()+1); return d.toISOString().slice(0,10); }")
        await E(f"()=>openDelivery({o1})"); await g.wait_for_timeout(300)
        await g.fill("#dl-planned", ""); await g.click("#dl-later"); await g.wait_for_timeout(300)
        chk("Report sans date : refusé", await g.locator("#mt-motif").count() == 0 and await st(o1) == "echouee")
        await g.fill("#dl-planned", tomorrow); await g.wait_for_timeout(1300); await g.click("#dl-later"); await g.wait_for_timeout(300)
        await g.fill("#mt-motif", "Client demande demain matin"); await g.click("#mt-ok"); await g.wait_for_timeout(900)
        a = await E(f"()=>{{ const o=S.orders.find(o=>o.id==={o1}); return {{st:deliveryState(o), pl:o.dlv.planned, note:deliveryNote(o), lab:deliveryLabel(o)}}; }}")
        chk("Report : état « reportée » avec la nouvelle date, Portail informé", a["st"] == "reportee" and a["pl"] == tomorrow and "reportée" in a["note"], json.dumps(a))

        # ----- Logistique -----
        await E("()=>{ tab='logistics'; render(); }"); await g.wait_for_timeout(500)
        body = await E("()=>document.body.textContent")
        chk("Logistique : badge de l'état + bouton « Livrer le reste »", "Reportée" in body and "Livrer le reste" in body and "Partielles, échouées ou reportées" in body)

        # ----- modification sous le déjà-livré : refusée -----
        await E(f"()=>startEditOrder({o1})"); await g.wait_for_timeout(500)
        await E("()=>{ draft.lines[0].qty=5; }"); await g.wait_for_timeout(1300); await E("()=>document.getElementById('o-save').click()"); await g.wait_for_timeout(500)
        chk("Modification : impossible de descendre sous les 6 déjà livrés", await E(f"()=>S.orders.find(o=>o.id==={o1}).lines[0].qty") == 10)
        await E("()=>{ editOrder=null; draft=null; orderFormOpen=false; render(); }")

        # ----- réception puis livraison du reste -----
        await E(f"async()=>{{ stockMove(S.products.find(p=>p.id==={pid}), 9, 'reception', '', 'test'); await save(); }}"); await g.wait_for_timeout(400)
        await E(f"()=>openDelivery({o1})"); await g.wait_for_timeout(300)
        chk("Reste à livrer proposé : 4", await g.input_value(f"[data-dq='{pid}']") == "4")
        await g.click("#dl-ok"); await g.wait_for_timeout(900)
        a = await E(f"()=>{{ const o=S.orders.find(o=>o.id==={o1}); return {{del:o.delivered, n:o.shipments.length, st:deliveryState(o), status:o.status, out:S.stockMoves.filter(m=>m.type==='vente'&&m.ref===o.num).reduce((a,m)=>a-m.qty,0)}}; }}")
        chk("Dernier envoi : commande entièrement livrée (2 envois, 10 sortis du stock)", a["del"] is True and a["n"] == 2 and a["st"] == "livree" and a["out"] == 10 and a["status"] == "delivered", json.dumps(a))
        chk("Stock juste : 6 + 9 − 10 = 5", await stock() == 5)
        po = await persisted(o1)
        chk("Serveur : livrée, 2 envois, historique complet", po and po.get("delivered") is True and len(po.get("shipments") or []) == 2 and len((po.get("dlv") or {}).get("history") or []) >= 6, json.dumps((po or {}).get("dlv")))

        # ----- annulation d'une commande livrée en partie : le stock revient -----
        await E(f"()=>openDelivery({o2})"); await g.wait_for_timeout(300)
        await g.fill(f"[data-dq='{pid}']", "2"); await g.click("#dl-ok"); await g.wait_for_timeout(900)
        s0 = await stock()
        await E(f"()=>cancelOrderWithReason({o2})"); await g.wait_for_timeout(300)
        await g.click("#co-ok"); await g.wait_for_timeout(900)
        chk("Annulation d'une commande livrée en partie : les 2 cartons reviennent en stock", await stock() == s0 + 2 and await st(o2) == "annulee", str([s0, await stock()]))

        # ----- deux postes livrent en même temps -----
        mr = await E(r"""()=>{
          const base={ seq:100, orders:[{id:1,num:'CMD-9001',clientId:7,lines:[{productId:5,qty:10,price:1000}],payments:[],returns:[],status:'pending',delivered:false,shipments:[]}],
                       products:[{id:5,name:'Gobelet',stock:20}], stockMoves:[], logs:[] };
          const clone=x=>JSON.parse(JSON.stringify(x));
          const loc=clone(base), rem=clone(base);
          rem.orders[0].shipments.push({id:301,ts:'2026-12-22T10:00:00',by:'B',lines:[{productId:5,qty:7}]}); rem.stockMoves.push({id:302,productId:5,qty:-7,type:'vente',ref:'CMD-9001',shipId:301}); rem.products[0].stock=13;
          loc.orders[0].shipments.push({id:201,ts:'2026-12-22T10:00:01',by:'A',lines:[{productId:5,qty:6}]}); loc.stockMoves.push({id:202,productId:5,qty:-6,type:'vente',ref:'CMD-9001',shipId:201}); loc.products[0].stock=14;
          const m=DistriviaMerge.mergeStates(base,loc,rem);
          // cas légitime : 3 + 4 sur 10 → les deux envois gardés
          const l2=clone(base), r2=clone(base);
          r2.orders[0].shipments.push({id:311,ts:'t1',lines:[{productId:5,qty:3}]}); r2.stockMoves.push({id:312,productId:5,qty:-3,type:'vente',ref:'CMD-9001',shipId:311}); r2.products[0].stock=17;
          l2.orders[0].shipments.push({id:211,ts:'t2',lines:[{productId:5,qty:4}]}); l2.stockMoves.push({id:212,productId:5,qty:-4,type:'vente',ref:'CMD-9001',shipId:211}); l2.products[0].stock=16;
          const m2=DistriviaMerge.mergeStates(base,l2,r2);
          return { a:{ships:m.state.orders[0].shipments.map(s=>s.id), stock:m.state.products[0].stock, moves:m.state.stockMoves.map(x=>x.id), kinds:m.rejectedPayments.map(r=>r.kind)},
                   b:{ships:m2.state.orders[0].shipments.map(s=>s.id).sort(), stock:m2.state.products[0].stock, kinds:m2.rejectedPayments.map(r=>r.kind)} };
        }""")
        chk("Deux postes : 7 + 6 sur 10 → l'envoi de ce poste est refusé, stock 20 − 7 = 13", mr["a"]["ships"] == [301] and mr["a"]["stock"] == 13 and mr["a"]["moves"] == [302] and mr["a"]["kinds"] == ["ship"], json.dumps(mr["a"]))
        chk("Deux postes : 3 + 4 sur 10 → les deux envois gardés, stock 20 − 7 = 13", mr["b"]["ships"] == [211, 311] and mr["b"]["stock"] == 13 and mr["b"]["kinds"] == [], json.dumps(mr["b"]))
        await b.close()
    bad = [x for x in log.items if x[1] == "pageerror"]
    chk("Aucune erreur JavaScript", not bad, str(bad[:3]))
    print(f"\n{sum(1 for _,o in R if o)}/{len(R)} réussis")

asyncio.run(main())
