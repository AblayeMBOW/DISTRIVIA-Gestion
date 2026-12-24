"""Promotions : le client du Portail paie le prix affiché (24/12/2026). Le Portail réel calcule le prix, Gestion accepte : les deux doivent être
égaux au franc près avec une remise, un prix négocié, un prix par quantité. Promotion arrêtée ou expirée après la commande, devis, écart signalé.
Faux Firebase : aucune donnée réelle."""
import asyncio, sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from harness import *
R = []
def chk(n, ok, d=""): R.append((n, bool(ok))); print("OK  " if ok else "FAIL", n, "" if ok else d)
N = lambda s: s.replace("\u202f", " ").replace("\xa0", " ")
SEED = r"""async()=>{
  const P=(name,family,price,x)=>{ const p=Object.assign({id:nid(),name,family,price,cost:100,stock:0,alert:1},x||{}); S.products.push(p); stockMove(p,50000,'creation','','init'); return p.id; };
  const a=P('Boîte kraft','Restauration',5000), b=P('Savon liquide','Hygiène',3000), g=P('Gobelet','Restauration',20,{unit:'pièce',packs:[{id:'ct',name:'carton de 1000',size:1000,price:13000}],defPack:'ct',tiers:[{u:'ct',min:3,price:11000},{u:'ct',min:10,price:10000}]});
  const C=(name,email,x)=>{ const c=Object.assign({id:nid(),matricule:nextMatricule(),name,email,dial:'+221',local:'771112233',tier:'detail',remise:0,customPrices:{},created:today(),zone:'Plateau'},x||{}); S.clients.push(c); return c.id; };
  const ids={ det:C('Detail','det@test.sn'), r5:C('Remise 5','r5@test.sn',{remise:5}), r30:C('Remise 30','r30@test.sn',{remise:30}), neg:C('Nego','neg@test.sn',{customPrices:{[a]:4800}}), npc:C('Nego piece','npc@test.sn',{customPrices:{[g]:11}}) };
  S.promos=[{id:nid(),target:'fam:Restauration',pct:20,label:'Fêtes',expire:'',active:true,created:'2026-01-01'},{id:nid(),target:'prod:'+a,pct:10,label:'',expire:'',active:true,created:'2026-01-01'}];
  await save(); return Object.assign({a,b,g,promo:S.promos[0].id},ids);
}"""
WO = "([o])=>{ const c=findWebClient(o), r=webOrderLines(o,c); return { up:r.lines.map(lineUP), t:r.lines.reduce((x,l)=>x+lineAmt(l),0) }; }"

async def main():
    serve(); log = Log()
    async with async_playwright() as pw:
        b, ctx = await new_ctx(pw); g = await ctx.new_page(); log.attach(g, "gestion"); E = g.evaluate; g.on("dialog", lambda d: asyncio.create_task(d.accept()))
        await g.goto(url("gestion")); await owner_login(g)
        if await g.locator("#su-name").count():
            await g.fill("#su-name","Ablaye"); await g.fill("#su-login","ablaye"); await g.fill("#su-pass","test1234"); await g.fill("#su-pass2","test1234"); await g.click("#su-go"); await g.wait_for_timeout(1500)
        I = await E(SEED); A, B, G = I["a"], I["b"], I["g"]
        await until(lambda: E("()=>{ const f=JSON.parse(localStorage.getItem('__fakefs__')); return !!(f.portal_public&&(f.portal_public.catalog||{products:[]}).products.some(p=>p.promoPrice)&&Object.values(f.portal_clientdata||{}).filter(x=>x.pricing).length>=5); }"))
        p = await ctx.new_page(); log.attach(p, "portail"); await p.goto(url("portail")); await p.wait_for_function("()=>catalogLoaded")
        cat = {x["id"]: x for x in await p.evaluate("()=>catalogProducts")}
        chk("Catalogue : promotion la plus forte affichée, produit hors promotion inchangé", cat[A]["promoPrice"] == 4000 and cat[G]["promoPrice"] == 10400 and cat[B]["promoPrice"] is None, json.dumps(cat))
        # le Portail chiffre, Gestion accepte
        async def commande(k, items, email):
            await p.evaluate("([m])=>{ session={kind:'client',id:'u'+m,name:m,email:m}; myPricing=null; myPricingTried=false; _csCache=null; }", [email])
            pr = await E("(id)=>clientPricingPayload(S.clients.find(c=>c.id===id))", I[k])
            return await p.evaluate("([pr,L])=>{ myPricing=pr; const l=L.map(([id,qty])=>{ const x=catalogProducts.find(y=>y.id===id); return Object.assign({ name:x.name, family:x.family, qty }, typeof newLine==='function'?newLine(typeof fv==='function'?fv(x):x,qty):{}); }); return orderRow(l,{delivery:'pickup'}); }", [pr, items])
        att = {"det": [4000, 3000, 10400], "r5": [4000, 2850, 10400], "r30": [3500, 2100, 9100], "neg": [4800, 3000, 10400], "npc": [4000, 3000, 11000]}   # npc : 11 F la pièce négociés, soit 11 000 F le carton
        for k in att:
            o = await commande(k, [[A, 2], [B, 1], [G, 1]], k + "@test.sn"); r = await E(WO, [o])
            chk(f"{k} : Gestion facture le prix affiché, ligne par ligne", r["up"] == [i["estPrice"] for i in o["items"]] == att[k] and r["t"] == o["estTotal"], f"{r} / {o['items']}")
        L = lambda k, q, promo: E("([c,q,m,id])=>priceFor(S.products.find(p=>p.id===id),S.clients.find(x=>x.id===c),packOf(S.products.find(p=>p.id===id),'ct'),q,m).price", [I[k], q, promo, G])
        chk("Prix par quantité et promotion : le plus bas, sans cumul", [await L("det", q, 20) for q in (1, 3, 10)] == [10400, 10400, 10000] and await L("det", 3, 0) == 11000)
        chk("Commande saisie dans Gestion et caisse : la promotion du Portail ne s'applique pas", await E("([c,id])=>newLine(S.products.find(p=>p.id===id),S.clients.find(x=>x.id===c)).price", [I["det"], A]) == 5000)
        q = await E("([c,id])=>{ const cl=S.clients.find(x=>x.id===c), l=webItemLine({qty:2},S.products.find(p=>p.id===id),cl); setLineN(l,5,cl); const a=l.price; l.price=4100; setLineN(l,6,cl); return [a,l.price,l.promo]; }", [I["det"], A])
        chk("Quantité modifiée après coup : la promotion reste ; un prix saisi à la main n'est pas remplacé", q == [4000, 4100, 20], str(q))

        # acceptation réelle, promotion arrêtée entre-temps
        o = await commande("det", [[A, 2]], "det@test.sn"); await g.wait_for_timeout(30)
        await E("()=>{ tab='marketing'; render(); }"); await g.wait_for_timeout(200); sel = f"[data-prtoggle='{I['promo']}']"
        if await g.locator(sel).count(): await g.click(sel)
        await until(lambda: E("(i)=>S.promos.find(x=>x.id===i).active===false", I["promo"]))
        chk("Promotion arrêtée : l'heure est gardée", bool(await E("(i)=>S.promos.find(x=>x.id===i).offAt", I["promo"])))
        await until(lambda: E("(id)=>buildPublicCatalog().products.find(p=>p.id===id).promoPrice===4500", A))
        chk("Commande passée avant l'arrêt : prix vu conservé ; après l'arrêt : l'autre promotion", (await E(WO, [o]))["up"] == [4000] and (await E(WO, [dict(o, created="2099-01-01T00:00:00.000Z")]))["up"] == [4500])
        await E("async(o)=>{ await FB.setDoc('portal_orders', o.id, o); }", o); await until(lambda: E("(r)=>webOrders.some(w=>w.ref===r)", o["ref"]))
        async def ouvrir(ref):
            await E("()=>{ closeModal(); tab='orders'; render(); }"); await g.wait_for_timeout(300)
            await E("(r)=>{ const w=webOrders.find(x=>x.ref===r); let b=document.querySelector(`[data-webaccept='${w._id}']`); if(!b){ b=document.createElement('button'); b.dataset.webaccept=w._id; document.querySelector('#app').append(b); } }", ref)
            await E("(r)=>{ const w=webOrders.find(x=>x.ref===r); document.querySelector(`[data-webaccept='${w._id}']`).click(); }", ref); await g.wait_for_timeout(300); return N(await g.inner_text("#confirm"))
        S_ = await ouvrir(o["ref"]); chk("Acceptation : promotion écrite, 8 000 F, aucun écart signalé", "promotion −20 %" in S_ and "8 000 F" in S_ and await g.locator("#web-ecart").count() == 0, S_)
        await g.click("#cf-yes"); await until(lambda: E("(r)=>S.orders.some(x=>x.webRef===r)", o["ref"])); await g.wait_for_timeout(1300)
        d = await E("(r)=>{ const x=S.orders.find(x=>x.webRef===r); return [orderTotal(x),x.lines[0].promo,x.lines[0].price]; }", o["ref"]); chk("Commande enregistrée au prix de la promotion", d == [8000, 20, 4000], str(d))
        sv = await E("(r)=>{ const f=JSON.parse(localStorage.getItem('__fakefs__')); return Object.keys(f.erp_shards).some(k=>k.startsWith('orders.')&&JSON.parse(f.erp_shards[k].items).some(x=>x.webRef===r&&x.lines[0].price===4000)); }", o["ref"]); chk("Enregistrée aussi côté serveur", sv)

        # écart : promotion supprimée après la commande
        o2 = dict(o, id="ecart1", ref="WEB-2026-ECART", client_email="det@test.sn"); await E("()=>{ S.promos=[]; }")
        await E("async(o)=>{ await FB.setDoc('portal_orders', o.id, o); }", o2); await until(lambda: E("(r)=>webOrders.some(w=>w.ref===r)", o2["ref"])); S_ = await ouvrir(o2["ref"])
        if os.environ.get("DISTRIVIA_SHOTS"): await g.wait_for_timeout(500); await g.locator("#confirm .modal").screenshot(path=os.path.join(os.environ["DISTRIVIA_SHOTS"], "ecart.png"))
        chk("Promotion supprimée : l'écart est annoncé avant d'accepter", "Le client a vu 8 000 F sur le Portail" in S_ and "2 000 F de moins" in S_, S_)
        chk("Un prix envoyé par le navigateur du client n'est jamais repris", (await E(WO, [dict(o2, estTotal=2, items=[dict(o2["items"][0], estPrice=1)])]))["up"] == [5000])
        await E("()=>closeModal()")
        # expiration
        await E("()=>{ S.promos=[{id:nid(),target:'all',pct:15,expire:'2026-12-20',active:true,created:'2026-12-01'}]; }")
        r = [(await E(WO, [dict(o2, created=c)]))["up"][0] for c in ("2026-11-30T10:00:00.000Z", "2026-12-20T10:00:00.000Z", "2026-12-21T10:00:00.000Z")]
        chk("Dates : avant le début, dernier jour, lendemain", r == [5000, 4250, 5000], str(r))
        al = await E("([a])=>{ const p=S.products.find(p=>p.id===a), l={productId:a,qty:1,price:3000,promo:40}; return [refUnitPrice(p,l,l.promo),refUnitPrice(p,l)]; }", [A]); chk("Alerte de remise : une promotion voulue n'est pas une remise anormale", al == [3000, 5000], str(al))
        await b.close()
    err = [x for x in log.items if x[1] == "pageerror"]; chk("Aucune erreur JavaScript", not err, str(err[:3]))
    ko = [n for n, ok in R if not ok]; print(f"\n{len(R)-len(ko)}/{len(R)} réussis"); sys.exit(1 if ko else 0)
asyncio.run(main())
