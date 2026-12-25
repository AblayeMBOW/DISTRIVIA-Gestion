import asyncio, sys, json
sys.path.insert(0, __import__("os").path.dirname(__import__("os").path.abspath(__file__)))
from harness import *
R=[]
def chk(n, ok, d=""): R.append((n,bool(ok))); print("OK  " if ok else "FAIL", n, d)
async def main():
    serve(); log=Log()
    async with async_playwright() as pw:
        b, ctx = await new_ctx(pw); g = await ctx.new_page(); log.attach(g,"g")
        await g.goto(url("gestion")); await owner_login(g)
        await g.fill("#su-name","Admin"); await g.fill("#su-login","admin"); await g.fill("#su-pass","test1234"); await g.fill("#su-pass2","test1234"); await g.click("#su-go"); await g.wait_for_timeout(1200)
        await g.evaluate("""async()=>{
          const D=n=>new Date(Date.now()-n*864e5).toISOString().slice(0,10);
          const P=(name,stock,alert,price,cost)=>{ const p={id:nid(),name,family:'R',price,cost,stock:0,alert}; S.products.push(p); if(stock) stockMove(p, stock, 'réception', 'JEU-TEST', 'stock initial du jeu de test'); return p; };
          const a=P('Gobelet',0,5,5000,3000), b=P('Gants',3,5,12000,8000), c=P('Kraft',10,0,4000,2500), d=P('Nappes',15,5,3000,1700);
          const C=name=>{ const c={id:nid(),matricule:nextMatricule(),name,tier:'detail',remise:0,customPrices:{}}; S.clients.push(c); return c; };
          const t=C('Teranga'), m=C('Modou'), r=C('Régulier');
          const O=(cli,lines,opt)=>{ const o=Object.assign({id:nid(),num:'CMD-'+String(S.orderSeq++).padStart(4,'0'),date:D(1),clientId:cli.id,payMode:'comptant',lines,status:'pending',delivered:false,payments:[]},opt||{}); S.orders.push(o); return o; };
          O(t,[{productId:c.id,qty:15,price:4000}],{date:D(5)});                                    // non livrable (réservé 15 > 10) + retard 5 j
          O(m,[{productId:d.id,qty:2,price:1500}],{delivered:true,deliveredDate:D(10),date:D(10),payMode:'credit',dueDate:D(3)}); // vente à perte + impayé échu
          O(t,[{productId:d.id,qty:1,price:2100}],{delivered:true,deliveredDate:D(2),date:D(2),payments:[{id:nid(),amount:2100}]}); // remise 30 %, encore au-dessus du coût hors TVA (1 780 F)
          for(let i=0;i<30;i++) O(m,[{productId:d.id,qty:3,price:3000}],{delivered:true,deliveredDate:D(i%28+1),date:D(i%28+1),payments:[{id:nid(),amount:9000}]}); // ventes rapides → couverture courte
          for(let i=0;i<3;i++) O(r,[{productId:d.id,qty:1,price:3000}],{delivered:true,deliveredDate:D(90+i),date:D(90+i),payments:[{id:nid(),amount:3000}]}); // client inactif
          S.cashSessions.push({id:nid(),openedAt:D(2)+' 08:00',closedAt:D(2)+' 19:00',closedBy:'Moussa',gap:-15000,countedAmount:85000,expectedCash:100000});
          S.objectives[today().slice(0,7)]={ca:50000000,marge:0,orders:0,encaissement:0,newClients:0};
          S.logs.unshift({d:now(),u:'X',a:'Versement REJETÉ (double encaissement) : CMD-0001'});
          await save(); tab='dash'; render(); }""")
        await g.wait_for_timeout(800)
        al = await g.evaluate("()=>distriviaAlerts(S, today()).map(a=>[a.lvl,a.cat,a.title])")
        titles = " | ".join(x[2] for x in al)
        print(json.dumps(al, ensure_ascii=False, indent=0)[:1600])
        def has(lvl, txt): return any(x[0]==lvl and txt in x[2] for x in al)
        chk("Rupture détectée (critique)", has("crit","Rupture : Gobelet"))
        chk("Stock bas détecté", has("warn","Stock bas : Gants"))
        chk("Commande non livrable détectée (réservé > stock)", has("crit","Commandes non livrables : Kraft"))
        chk("Couverture courte détectée (rythme de vente)", has("warn","Couverture courte : Nappes"))
        chk("Livraison en retard détectée", any(x[1]=="Livraison" for x in al))
        chk("Impayé échu détecté", any("Impayé échu : Modou" in x[2] for x in al))
        chk("Vente sous le coût détectée", any("sous le coût" in x[2] for x in al))
        chk("Remise inhabituelle détectée", any("remise" in x[2] for x in al))
        chk("Écart de caisse détecté (critique ≥ 10 000 F)", has("crit","Écart de caisse"))
        chk("Double encaissement bloqué signalé", any("double" in x[2] for x in al))
        chk("Objectif de CA en retard détecté", any("Objectif de CA" in x[2] for x in al) or int(__import__('datetime').date.today().day)<5)
        chk("Client régulier inactif détecté", any("inactif" in x[2] or "sans commande" in x[2] for x in al))
        chk("Alertes triées : critiques d'abord", [x[0] for x in al]==sorted([x[0] for x in al], key=lambda v:{"crit":0,"warn":1,"info":2}[v]))
        txt = await g.evaluate("()=>document.querySelector('main').innerText")
        chk("Tableau de bord : panneau d'alertes affiché", "ALERTES INTELLIGENTES" in txt.upper())
        await g.screenshot(path=__import__("os").path.join(__import__("os").path.dirname(__import__("os").path.abspath(__file__)),"shots","gestion-alertes.png"))
        print("DEBUG", await g.evaluate("()=>({n:document.querySelectorAll('[data-alert]').length, html:(document.querySelector('[data-alert]')||{}).outerHTML?.slice(0,200)})"))
        await g.click("[data-alert='0']"); await g.wait_for_timeout(500)
        chk("Clic sur une alerte → ouvre la fiche concernée", await g.evaluate("()=>!!parseRoute()"))
        await g.evaluate("()=>{ exitRecord(); tab='dash'; render(); openAlerts(); }"); await g.wait_for_timeout(400)
        chk("Cloche : liste complète des alertes", await g.locator("#modal [data-alert]").count()==len(al))
        w = await ctx.new_page(); log.attach(w,"ws"); await w.goto(url("workspace")); await w.wait_for_timeout(2500)
        wt = await w.evaluate("()=>document.getElementById('content').innerText")
        chk("Workspace : alertes de l'activité sur l'accueil", "Alertes de l'activité" in wt and "Rupture : Gobelet" in wt)
        await b.close()
    for x in log.items:
        if "404" not in x[2] and "Auth" not in x[2] and "ERR_FAILED" not in x[2]: print(x[:3])
    print(f"\n{sum(ok for _,ok in R)}/{len(R)} réussis")
asyncio.run(main())
