"""Chantier 4, étape 5 : application ouverte sans réseau sur une base de plus de 1 Mo. La vente faite hors connexion part toute seule
au retour du réseau, sans rouvrir l'application (elle se croyait sur l'ancien format, limité à 1 Mo : « Base pleine »).
Faux Firebase : aucune donnée réelle."""
import asyncio, sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from harness import *
R = []
def chk(n, ok, d=""): R.append((n, bool(ok))); print("OK  " if ok else "FAIL", n, "" if ok else d, flush=True)
SEED = """async()=>{ for(let i=0;i<30;i++) S.products.push({id:nid(),name:'Produit '+i,family:'Hygiène',price:1000+i,cost:600,stock:0,__seed:500,alert:5});
  for(let i=0;i<40;i++) S.clients.push({id:nid(),matricule:nextMatricule(),name:'Client '+i,dial:'+221',local:'7700'+i,zone:'Médina',tier:'detail',remise:0,customPrices:{},points:0,created:today()});
  for(let i=0;i<3200;i++) S.orders.push({id:nid(),num:'CMD-'+String(S.orderSeq++).padStart(4,'0'),date:today(),clientId:S.clients[i%40].id,payMode:'comptant',lines:[{productId:S.products[i%30].id,qty:1,price:1000}],status:'pending',delivered:false,payments:[],createdBy:'Ablaye',note:'x'.repeat(160)});
  __seedStock(); S.settings.stockMovesInit=today(); migrate(); return await save(); }"""
MUETS = "()=>{ publishPortalInvoices=function(){}; publishPublicCatalog=async function(){}; syncWebOrderStatuses=function(){}; }"
SERVEUR = "note=>{ let n=0; Object.entries(JSON.parse(localStorage.getItem('__fakefs__')).erp_shards).forEach(([k,b])=>{ if(k.startsWith('orders.')) n+=JSON.parse(b.items).filter(o=>o.note===note).length; }); return n; }"
VENTE = "note=>{ S.orders.push({id:nid(),uid:uidNeuf(),num:'CMD-'+String(S.orderSeq++).padStart(4,'0'),date:today(),clientId:S.clients[3].id,payMode:'comptant',lines:[{productId:S.products[2].id,qty:2,price:1002}],status:'pending',delivered:false,payments:[],createdBy:'Ablaye',note}); return save(); }"

async def main():
    serve(); log = Log()
    async with async_playwright() as pw:
        b, ctx = await new_ctx(pw, un_processus=True)
        g = await ctx.new_page(); log.attach(g, "gestion"); await g.goto(url("gestion")); await owner_login(g)
        for k, v in (("name", "Ablaye"), ("login", "ablaye"), ("pass", "test1234"), ("pass2", "test1234")): await g.fill("#su-" + k, v)
        await g.click("#su-go"); await until(lambda: g.evaluate("()=>!!me()"), 9000); await g.evaluate(MUETS)
        ok = await g.evaluate(SEED); mo = await g.evaluate("()=>dbBytes()/1048576"); chk("Base de plus de 1 Mo enregistrée", ok and mo > 1, (ok, mo)); await g.wait_for_timeout(800)
        async def rouvrir():
            await g.reload(); await until(lambda: g.evaluate("()=>typeof me==='function' && !!me() && S.orders.length>=3200"), 20000); await g.evaluate(MUETS)
        await g.evaluate("()=>__reseau(false)"); await rouvrir()
        chk("Sans réseau : l'application s'ouvre sur sa copie", await g.evaluate("()=>_netState") == "offline")
        await g.evaluate(VENTE, "hors ligne"); await g.wait_for_timeout(500)
        chk("Vente gardée, message « hors connexion » et jamais « base pleine »", await g.evaluate("()=>_netState") == "offline" and "Hors connexion" in await g.inner_text("#netbanner"), await g.inner_text("#netbanner"))
        await rouvrir(); chk("Rouverte encore sans réseau : la vente est là", await g.evaluate("()=>S.orders.filter(o=>o.note==='hors ligne').length") == 1)
        await g.evaluate("()=>__reseau(true)")
        chk("Réseau revenu : la vente part toute seule, une seule fois", await until(lambda: g.evaluate(SERVEUR, "hors ligne"), 15000) == 1, await g.evaluate("()=>_netState"))
        chk("… l'application le sait", await until(lambda: g.evaluate("()=>_netState==='ok'"), 5000))
        await g.evaluate(VENTE, "ensuite"); chk("Vente suivante enregistrée normalement", await until(lambda: g.evaluate(SERVEUR, "ensuite"), 9000) == 1 and await g.evaluate(SERVEUR, "hors ligne") == 1)
        await b.close()
    err = [x for x in log.items if x[1] == "pageerror"]; chk("Aucune erreur dans les pages", not err, err[:3])
    ko = [n for n, ok in R if not ok]; print(f"\n{len(R)-len(ko)}/{len(R)}"); sys.exit(1 if ko else 0)
asyncio.run(main())
