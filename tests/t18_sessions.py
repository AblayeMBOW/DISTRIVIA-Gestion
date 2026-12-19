"""Sessions : un client connecté au Portail ne doit jamais remplacer le compte du personnel dans Gestion
(bug du 29/11/2026 : paiement d'une commande web refusé). Et si la session du personnel change dans un
autre onglet, Gestion se verrouille en gardant les saisies, puis les envoie après reconnexion."""
import asyncio, sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from harness import *
R=[]
def chk(n, ok, d=""): R.append((n,bool(ok))); print("OK  " if ok else "FAIL", n, d)
async def main():
    serve(); log=Log()
    async with async_playwright() as pw:
        b, ctx = await new_ctx(pw)
        g = await ctx.new_page(); log.attach(g,"gestion"); await g.goto(url("gestion")); await owner_login(g)
        await g.fill("#su-name","Admin"); await g.fill("#su-login","admin"); await g.fill("#su-pass","test1234"); await g.fill("#su-pass2","test1234"); await g.click("#su-go"); await g.wait_for_timeout(1200)
        await g.evaluate("async()=>{ S.products.push({id:nid(),name:'Gobelet',family:'R',price:5000,cost:3000,stock:0,__seed:40,alert:5}); S.clients.push({id:nid(),matricule:nextMatricule(),name:'Awa',email:'awa@test.sn',tier:'detail',remise:0,customPrices:{}}); __seedStock(); await save(); await publishPublicCatalog(true); }")
        owner_uid = await g.evaluate("()=>firebase.auth().currentUser.uid")
        # même navigateur, autre onglet : un client se connecte au Portail et commande
        p = await ctx.new_page(); log.attach(p,"portail"); await p.goto(url("portail")); await p.wait_for_timeout(1500)
        await p.evaluate("()=>{ go('client-auth'); switchAuth('signup'); }"); await p.wait_for_timeout(300)
        await p.fill("#a-name","Awa"); await p.fill("#a-phone","+221771112233"); await p.fill("#a-email","awa@test.sn"); await p.fill("#a-pass","secret12")
        await p.evaluate("()=>doSignup('client')"); await p.wait_for_timeout(1500)
        await p.evaluate("()=>{ window.__fakeVerify('awa@test.sn'); return recheckVerified(); }"); await p.wait_for_timeout(600)
        await p.evaluate("async()=>{ await loadCatalog(true); cart=[{name:'Gobelet',family:'R',qty:2}]; await _doSubmitOrder(); }"); await p.wait_for_timeout(1500)
        chk("Portail : client connecté sur sa propre session", await p.evaluate("()=>fbApp.auth().currentUser && fbApp.auth().currentUser.email")=="awa@test.sn")
        await g.wait_for_timeout(800)
        chk("Gestion : toujours le compte du personnel (pas remplacé par le client)", await g.evaluate("()=>firebase.auth().currentUser && firebase.auth().currentUser.uid")==owner_uid)
        # accepter puis encaisser la commande web
        await g.evaluate("()=>{ tab='orders'; render(); }"); await g.wait_for_timeout(500)
        await g.click("[data-webaccept]"); await g.wait_for_timeout(400); await g.click("#cf-yes"); await g.wait_for_timeout(1500)
        await g.evaluate("async()=>{ const o=S.orders.find(o=>o.webRef); o.payments.push({id:nid(),date:today(),amount:orderDue(o),method:'Wave',by:me().name,ts:now()}); refreshStatus(o); await save(); }"); await g.wait_for_timeout(1000)
        st = await g.evaluate("()=>({net:_netState, rev:_base.rev})")
        srv = await g.evaluate("""()=>{ const f=JSON.parse(localStorage.getItem('__fakefs__')); const sh=f.erp_shards||{}; let n=0; Object.entries(sh).forEach(([k,v])=>{ if(k.startsWith('orders.')) JSON.parse(v.items).forEach(o=>{ if(o.webRef) n+=(o.payments||[]).length; }); }); return n; }""")
        chk("Paiement d'une commande web enregistré sur le serveur", st["net"]=="ok" and srv==1, json.dumps(st))
        # la session du personnel est fermée dans un autre onglet Gestion
        g2 = await ctx.new_page(); log.attach(g2,"gestion2"); await g2.goto(url("gestion")); await g2.wait_for_timeout(2500)
        await g.evaluate("()=>{ const o=S.orders.find(o=>o.webRef); o.note='saisie pendant la fermeture'; }")   # saisie locale non encore envoyée
        await g2.click("#logout"); await g2.wait_for_timeout(1200)
        locked = await g.evaluate("()=>!!document.getElementById('sl-go') && document.body.innerText.includes('session a été fermée')")
        chk("Gestion : verrouillée dès que la session est fermée dans un autre onglet", locked)
        await g.fill("#sl-id", OWNER); await g.fill("#sl-pass","proprio123"); await g.click("#sl-go"); await g.wait_for_timeout(3000)
        await g.wait_for_timeout(1500)
        srvnote = await g.evaluate("""()=>{ const f=JSON.parse(localStorage.getItem('__fakefs__')); let v=null; Object.entries(f.erp_shards||{}).forEach(([k,x])=>{ if(k.startsWith('orders.')) JSON.parse(x.items).forEach(o=>{ if(o.webRef) v=o.note||null; }); }); return v; }""")
        chk("Après reconnexion : la saisie gardée est envoyée automatiquement", srvnote=="saisie pendant la fermeture", str(srvnote))
        # Workspace verrouillé aussi
        w = await ctx.new_page(); log.attach(w,"ws"); await w.goto(url("workspace")); await w.wait_for_timeout(2500)
        ok1 = await w.evaluate("()=>!!session")
        await g.click("#logout"); await g.wait_for_timeout(1500)
        chk("Workspace : verrouillé quand la session du personnel est fermée ailleurs", ok1 and await w.evaluate("()=>!session"))
        await b.close()
    for x in log.items:
        if "404" not in x[2] and "Auth" not in x[2] and "ERR_FAILED" not in x[2]: print(x[:3])
    print(f"\n{sum(ok for _,ok in R)}/{len(R)} réussis")
asyncio.run(main())
