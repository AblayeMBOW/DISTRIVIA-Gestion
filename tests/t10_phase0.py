import asyncio, sys, json
sys.path.insert(0, __import__("os").path.dirname(__import__("os").path.abspath(__file__)))
from harness import *
R=[]
def chk(n, ok, d=""): R.append((n,bool(ok))); print("OK  " if ok else "FAIL", n, d)
SEED = """async()=>{ S.products.push({id:nid(),name:"Gobelet",family:"R",price:5000,cost:3000,stock:0,__seed:10,alert:5});
  S.clients.push({id:nid(),matricule:nextMatricule(),name:"Client A",email:"a@test.sn",tier:"detail",remise:0,customPrices:{},created:today()});
  S.clients.push({id:nid(),matricule:nextMatricule(),name:"Client B",email:"b@test.sn",tier:"detail",remise:0,customPrices:{},created:today()});
  for(let i=0;i<5;i++) S.orders.push({id:nid(),num:"CMD-"+String(S.orderSeq++).padStart(4,"0"),date:"2026-01-0"+(i+1),clientId:S.clients[0].id,lines:[{productId:S.products[0].id,qty:1,price:1000}],payments:[{id:nid(),amount:1000,date:"2026-01-01"}],delivered:true,status:"paid"});
  S.orders.push({id:nid(),num:"CMD-"+String(S.orderSeq++).padStart(4,"0"),date:today(),clientId:S.clients[0].id,payMode:"comptant",lines:[{productId:S.products[0].id,qty:8,price:5000}],status:"pending",delivered:false,payments:[]});
  S.quotes=S.quotes||[]; S.quotes.push({id:nid(),num:"DEV-0001",clientId:S.clients[0].id,date:today(),status:"envoyé",lines:[{productId:S.products[0].id,qty:4,price:100}]});
  __seedStock(); await save(); }"""
async def setup(ctx):
    g = await ctx.new_page(); await g.goto(url("gestion")); await g.wait_for_timeout(1200)
    await owner_login(g); await g.fill("#su-name","Admin"); await g.fill("#su-login","admin"); await g.fill("#su-pass","test1234"); await g.fill("#su-pass2","test1234")
    await g.click("#su-go"); await g.wait_for_timeout(1000); await g.evaluate(SEED); return g
async def blob(g):
    return await g.evaluate("""()=>{ const f=JSON.parse(localStorage.getItem('__fakefs__')); if(f.erp&&f.erp.meta){ const core=JSON.parse(f.erp.meta.core), sh={}; Object.entries(f.erp_shards||{}).forEach(([k,v])=>sh[k]=JSON.parse(v.items)); return StoreV2.assemble(core, sh); } return JSON.parse(f.distrivia.etat.blob); }""")
async def fsdoc(g, c, d): return await g.evaluate(f"()=>{{const f=JSON.parse(localStorage.getItem('__fakefs__')); return (f['{c}']||{{}})['{d}']||null;}}")
async def archive(g):
    # l'archivage ne sert plus que pour une base d'un seul bloc : elle est simulée le temps du contrôle d'entrée
    await g.evaluate("()=>{ const v=StoreV2.isActive; StoreV2.isActive=()=>false; try{ archiveOrders('2026-02-01'); } finally{ StoreV2.isActive=v; } }"); await g.wait_for_timeout(300)
    if await g.locator("#cf-yes").count(): await g.click("#cf-yes")
    await g.wait_for_timeout(1200)
async def main():
    serve()
    async with async_playwright() as pw:
        # ---- A-03 archivage ----
        b, ctx = await new_ctx(pw); g = await setup(ctx)
        await g.evaluate("()=>archiveOrders('2026-02-01')"); await g.wait_for_timeout(500); n=len((await blob(g))["orders"])
        chk("Base en blocs : rien n'est archivé, la comptabilité garde toutes les commandes", n==6 and not await g.locator("#cf-yes").count(), f"{n} commandes")
        await g.evaluate("()=>{ window._w=DISTRIVIA_FB.appendArchiveVerified; DISTRIVIA_FB.appendArchiveVerified=async()=>{ throw new Error('refusé (simulation)'); }; }")
        await archive(g); n=len((await blob(g))["orders"])
        chk("A-03 écriture de l'archive refusée → aucune commande retirée", n==6, f"{n} commandes")
        await g.evaluate("()=>{ DISTRIVIA_FB.appendArchiveVerified=window._w; window._r=DISTRIVIA_FB.getArchiveStrict; DISTRIVIA_FB.getArchiveStrict=async()=>{ throw new Error('réseau'); }; }")
        await archive(g); n=len((await blob(g))["orders"])
        chk("A-03 lecture de l'archive impossible → aucune commande retirée", n==6, f"{n} commandes")
        await g.evaluate("()=>{ DISTRIVIA_FB.getArchiveStrict=window._r; }")
        await archive(g); st=await blob(g); arc=await fsdoc(g,"distrivia","archive")
        na=len(json.loads(arc["blob"])) if arc else 0
        chk("A-03 archivage normal → 5 commandes déplacées et présentes dans l'archive", len(st["orders"])==1 and na==5, f"base {len(st['orders'])}, archive {na}")
        await archive(g); arc=await fsdoc(g,"distrivia","archive")
        chk("A-03 archive conservée (pas d'écrasement, pas de doublon)", len(json.loads(arc["blob"]))==5)
        await g.evaluate("()=>{ DISTRIVIA_FB.ok=false; }")
        # ---- A-13 devis d'un autre client ----
        await g.evaluate("()=>{ DISTRIVIA_FB.ok=true; }")
        r = await g.evaluate("""()=>{ const cb=S.clients.find(c=>c.name==='Client B'), ca=S.clients.find(c=>c.name==='Client A');
            const wo={ref:'WEB-X',fromDevisRef:'DEV-0001',items:[{name:'Gobelet',qty:4}]};
            const x=webOrderLines(wo, cb); const y=webOrderLines({ref:'WEB-Y',fromDevisRef:'DEV-0001',items:[]}, ca);
            return {autre:x.lines.map(l=>l.price), src:!!x.srcQuote, flag:wo._foreignQuote, proprio:y.lines.map(l=>l.price)}; }""")
        chk("A-13 devis cité par un autre client → ignoré, prix normal", r["autre"]==[5000] and not r["src"] and r["flag"]=="DEV-0001", json.dumps(r))
        chk("A-13 devis cité par son client → prix négociés appliqués", r["proprio"]==[100])
        # ---- A-08 clé par nom ----
        await g.evaluate("async()=>{ _invPubMap={}; await _publishPortalInvoicesNow(); }")
        kn = await g.evaluate("async()=>invoiceKey('n','Client A')"); ke = await g.evaluate("async()=>invoiceKey('e','a@test.sn')")
        dn = await fsdoc(g,"portal_clientdata",kn); de = await fsdoc(g,"portal_clientdata",ke)
        chk("A-08 document par nom vidé", dn is not None and not (dn.get("client") or {}).get("name"))
        chk("A-08 document par e-mail toujours publié", de and de["client"]["name"]=="Client A")
        await b.close()
        # ---- A-05 double encaissement ----
        b, ctx = await new_ctx(pw); g1 = await setup(ctx)
        g2 = await ctx.new_page(); await g2.goto(url("gestion")); await g2.wait_for_timeout(1500)
        PUSH = "(by)=>{ const o=S.orders.find(o=>o.num==='CMD-0006'); const a=orderDue(o); o.payments.push({ id:nid(), date:today(), amount:a, method:'Espèces', by, ts:now() }); refreshStatus(o); return a; }"
        await g1.evaluate(PUSH, "Caissier 1"); await g2.evaluate(PUSH, "Caissier 2")
        await g2.evaluate("()=>save()"); await g1.evaluate("()=>save()"); await g1.wait_for_timeout(800)
        o = [x for x in (await blob(g1))["orders"] if x["num"]=="CMD-0006"][0]
        chk("A-05 encaissement simultané → un seul versement conservé", [p["amount"] for p in o["payments"]]==[40000], str([(p["amount"],p["by"]) for p in o["payments"]]))
        modal = await g1.evaluate("()=>document.getElementById('modal').innerText")
        chk("A-05 le second caissier est prévenu", "déjà réglée" in modal.lower(), modal[:80].replace("\n"," "))
        lg = await g1.evaluate("()=>S.logs.slice(0,3).map(l=>l.a).join(' | ')")
        chk("A-05 rejet tracé dans le journal", "REJETÉ" in lg)
        # paiement partiel des deux côtés (légitime) : 15 000 + 15 000 sur 40 000 → les deux gardés
        # remise à zéro par CONTREPASSATION (un versement n'est jamais effacé, même par un administrateur)
        await g1.evaluate("async()=>{ const o=S.orders.find(o=>o.num==='CMD-0006'); o.payments.filter(p=>p.reversalOf==null&&!isReversed(o,p)).forEach(p=>o.payments.push({ id:nid(), date:today(), ts:now(), amount:-p.amount, method:p.method, reversalOf:p.id, motif:'remise à zéro du scénario', by:'test' })); refreshStatus(o); await save(); }")
        await g2.reload(); await g2.wait_for_timeout(1500); await g1.reload(); await g1.wait_for_timeout(1500)
        P2 = "(by)=>{ const o=S.orders.find(o=>o.num==='CMD-0006'); o.payments.push({ id:nid(), date:today(), amount:15000, method:'Wave', by, ts:now() }); refreshStatus(o); }"
        await g1.evaluate(P2,"C1"); await g2.evaluate(P2,"C2"); await g2.evaluate("()=>save()"); await g1.evaluate("()=>save()"); await g1.wait_for_timeout(800)
        o = [x for x in (await blob(g1))["orders"] if x["num"]=="CMD-0006"][0]
        chk("A-05 deux acomptes légitimes simultanés → les deux conservés", sorted(p["amount"] for p in o["payments"] if p.get("method")=="Wave")==[15000,15000], str([(p["amount"], p.get("reversalOf")) for p in o["payments"]]))
        await b.close()
    print(f"\n{sum(ok for _,ok in R)}/{len(R)} réussis")
asyncio.run(main())
