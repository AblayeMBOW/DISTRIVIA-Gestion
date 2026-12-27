"""Chantier 4, étape 3 : anciennes opérations regroupées en gros blocs. Rien ne change à l'écran (tous les onglets et les calculs
comparés avant et après), beaucoup moins de lectures, opération rangée toujours modifiable, deux postes en même temps, version
plus ancienne de l'application, Workspace. Faux Firebase : aucune donnée réelle."""
import asyncio, sys, os, json, random, datetime
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from harness import *
R = []
def chk(n, ok, d=""): R.append((n, bool(ok))); print("OK  " if ok else "FAIL", n, d if not ok or isinstance(d, str) and d.startswith("(") else "", flush=True)
TABS = ["dash","weborders","quotes","orders","clients","products","suppliers","logistics","cash","accounting","control","reports","marketing","hr","monitoring"]
SECT = "['orders','clients','products','suppliers','purchases','expenses','quotes','cashMoves','stockMoves']"
SEED = """async()=>{ const J=n=>new Date(Date.now()-n*864e5).toISOString().slice(0,10);
  for(let i=0;i<30;i++) S.products.push({id:nid(),name:'Produit '+i,family:'Hygiène',price:1000+i,cost:600,stock:0,__seed:500,alert:5});
  for(let i=0;i<40;i++) S.clients.push({id:nid(),matricule:nextMatricule(),name:'Client '+i,dial:'+221',local:'7700'+i,zone:'Médina',tier:'detail',remise:0,customPrices:{},points:0,created:J(400)});
  // 1 400 commandes de 400 jours à aujourd'hui ; une sur dix n'est pas soldée, une sur vingt est annulée
  for(let i=0;i<1400;i++){ const j=400-Math.floor(i*400/1400), p=S.products[i%30], q=1+i%4, du=q*p.price, x=i%10===0, a=i%20===5;
    S.orders.push({id:nid(),num:'CMD-'+String(S.orderSeq++).padStart(4,'0'),date:J(j),clientId:S.clients[i%40].id,payMode:'comptant',lines:[{productId:p.id,qty:q,price:p.price}],status:a?'cancelled':x?'delivered':'paid',delivered:!a,deliveredDate:a?null:J(j),
      payments:a||x?[]:[{id:nid(),date:J(j),amount:du,method:i%3?'Espèces':'Wave',by:'Ablaye',ts:J(j)+' 10:00'}],createdBy:'Ablaye'}); }
  __seedStock(); S.settings.stockMovesInit=J(400); migrate();
  for(let i=0;i<900;i++){ const j=J(390-Math.floor(i/3)); S.stockMoves.push({id:nid(),date:j,ts:j+' 09:00',productId:S.products[i%30].id,qty:i%60<30?-1:1,type:'inventaire',ref:'',note:'',wh:'principal',by:'Ablaye'}); }
  for(let i=0;i<260;i++) S.expenses.push({id:nid(),date:J(390-i),label:'Transport '+i,amount:1000+i,category:'Transport',method:'Espèces',by:'Ablaye'});
  if(!await save()) throw new Error('jeu refusé : '+JSON.stringify(window.__serverRefusal||window.__saveFail)); }"""
FS = "()=>JSON.parse(localStorage.getItem('__fakefs__'))"
SANS_BLOC = "const B=o=>{ const c=Object.assign({},o); delete c.bloc; return c; };"
VU = lambda v: "()=>{ " + SANS_BLOC + " const o={}; " + SECT + ".forEach(s=>o[s]=(" + v + "[s]||[]).map(B).sort((a,b)=>a.id-b.id)); return JSON.stringify(o); }"
# le serveur, lu bloc par bloc : gros blocs, puis petits blocs qui font foi
VRAI = "()=>{ " + SANS_BLOC + " const f=JSON.parse(localStorage.getItem('__fakefs__')), o={}; " + SECT + ".forEach(s=>{ const m=new Map(), K=Object.keys(f.erp_shards).filter(k=>k.split('.')[0]===s), g=k=>/\\.a\\d/.test(k); K.filter(g).concat(K.filter(k=>!g(k))).forEach(k=>JSON.parse(f.erp_shards[k].items).forEach(x=>m.set(x.id,B(x)))); o[s]=[...m.values()].sort((a,b)=>a.id-b.id); }); return JSON.stringify(o); }"
DOUBLES = "()=>{ const f=JSON.parse(localStorage.getItem('__fakefs__')), n={}; Object.entries(f.erp_shards).forEach(([k,b])=>JSON.parse(b.items).forEach(x=>{ const c=k.split('.')[0]+x.id; n[c]=(n[c]||0)+1; })); return Object.values(n).filter(v=>v>1).length; }"
async def egal(p, v="S", t=9000):
    async def f(): return (await p.evaluate(VU(v))) == (await p.evaluate(VRAI))
    return await until(f, t)
async def ecart(p, v="S"):
    a, b = json.loads(await p.evaluate(VU(v))), json.loads(await p.evaluate(VRAI)); out = [await p.evaluate("()=>typeof _base==='undefined'?'':JSON.stringify([_base.rev,_base.sur,_netState,!!pendingRemoteBlob,!!modalContent,_savingNow,JSON.parse(localStorage.getItem('__fakefs__')).erp.meta.rev,JSON.stringify(window.__serverRefusal||'').slice(0,300)])")]
    for s in b:
        A, B = {x["id"]: x for x in a[s]}, {x["id"]: x for x in b[s]}; D = [i for i in A.keys() | B.keys() if A.get(i) != B.get(i)]
        if D: out.append((s, len(D), A.get(D[0]), B.get(D[0])))
        elif a[s] != b[s]: out.append((s, "ordre"))
    return out
async def ecrans(p):
    out = {}
    for t in TABS:
        await p.evaluate("t=>{ route=null; tab=t; render(); }", t); await p.wait_for_timeout(120)
        await p.evaluate("()=>uiEnhance()")          # la pagination arrive après l'affichage : ne jamais lire l'écran avant elle
        out[t] = await p.evaluate("()=>document.getElementById('root').innerText.replace(/il y a [^\\n]*|\\d\\d:\\d\\d(:\\d\\d)?/g,'')")
    return out
CALCULS = """()=>JSON.stringify([ clientCA(S.clients[3].id), S.clients.map(c=>clientOpenDue(c)), DistriviaCalcul.receivables(S.orders), DistriviaCalcul.ordersTaken(S.orders,'2020-01-01','2099-01-01'),
  S.orders.reduce((a,o)=>a+orderPaid(o),0), S.products.map(p=>availableQty(p)), S.expenses.reduce((a,e)=>a+e.amount,0) ])"""

async def main():
    serve(); log = Log()
    async with async_playwright() as pw:
        b, ctx = await new_ctx(pw, un_processus=True)
        async def gestion(poste="1"):
            g = await ctx.new_page(); await g.add_init_script("(()=>{ const o=IDBFactory.prototype.open; IDBFactory.prototype.open=function(n,...x){ return o.call(this, n+'#" + poste + "', ...x); }; })()")
            log.attach(g, "gestion"); await g.goto(url("gestion")); await owner_login(g)
            await until(lambda: g.evaluate("()=>typeof me==='function' && !!me()"), 9000)
            await g.evaluate("()=>{ publishPortalInvoices=function(){}; publishPublicCatalog=async function(){}; syncWebOrderStatuses=function(){}; }"); await g.wait_for_timeout(700); return g
        g = await ctx.new_page(); log.attach(g, "gestion"); await g.goto(url("gestion")); await owner_login(g)
        await g.fill("#su-name", "Ablaye"); await g.fill("#su-login", "ablaye"); await g.fill("#su-pass", "test1234"); await g.fill("#su-pass2", "test1234"); await g.click("#su-go"); await g.wait_for_timeout(1500)
        await g.evaluate("()=>{ publishPortalInvoices=function(){}; publishPublicCatalog=async function(){}; syncWebOrderStatuses=function(){}; }")
        await g.evaluate(SEED); await g.close(); g = await gestion("1"); a = await gestion("2")

        # ---------- ranger ----------
        await ecrans(g); avant, calc, vu = await ecrans(g), await g.evaluate(CALCULS), await g.evaluate(VU("S")); n0 = len((await g.evaluate(FS))["erp_shards"])
        n = await g.evaluate("()=>rangerAnciennes()"); fs = await g.evaluate(FS); B = fs["erp_shards"]; gros = [k for k in B if ".a" in k]
        chk("Anciennes opérations rangées", n > 1500 and len(gros) >= 3, f"({n} opérations dans {len(gros)} gros blocs ; {n0} blocs avant, {len(B)} après)")
        chk("Moins de la moitié des blocs", len(B) < n0 / 2, (n0, len(B)))
        chk("Aucune donnée changée, aucune en double", await g.evaluate(VU("S")) == vu and await egal(g) and await g.evaluate(DOUBLES) == 0)
        lim = (datetime.date.today() - datetime.timedelta(days=90)).isoformat(); r = [o for k in gros if k.startswith("orders") for o in json.loads(B[k]["items"])]
        chk("Commande récente : jamais rangée", r and all(o["date"] < lim for o in r))
        chk("Taille des gros blocs : au plus 512 Ko", max(len(B[k]["items"].encode()) for k in gros) <= 512 * 1024)
        chk("Deuxième passage : rien à refaire", await g.evaluate("async()=>{ const r=_base.rev; const n=await rangerAnciennes(); return n===0 && _base.rev===r; }"))
        apres = await ecrans(g); diff = [t for t in TABS if avant[t] != apres[t]]
        chk(f"Les {len(TABS)} écrans affichent exactement la même chose", not diff, [(x, y) for t in diff for x, y in zip(avant[t].split("\n"), apres[t].split("\n")) if x != y][:4]); chk("Mêmes calculs : chiffre d'affaires, dus, encaissements, stock", calc == await g.evaluate(CALCULS))
        ok = await egal(a); chk("L'autre poste, resté ouvert, suit", ok, "" if ok else await ecart(a))
        neuf = await gestion("3"); lus = await neuf.evaluate("()=>window.__fsLus.erp_shards")
        chk("Appareil neuf : même base", await egal(neuf), ""); chk("… avec moitié moins de lectures", lus < n0 / 2 + 5, f"({lus} documents au lieu de {n0})"); await neuf.close()

        # ---------- une opération rangée reste modifiable ----------
        ID = await g.evaluate("()=>S.orders.filter(o=>o.bloc)[7].id")
        r0 = {k: v["rev"] for k, v in (await g.evaluate(FS))["erp_shards"].items()}
        await a.evaluate("async id=>{ S.orders.find(o=>o.id===id).note='retour tardif'; await save(); }", ID)
        chk("Commande rangée modifiée : l'autre poste la voit", await until(lambda: g.evaluate("id=>S.orders.find(o=>o.id===id).note==='retour tardif'", ID), 9000) and await egal(a))
        r1 = (await g.evaluate(FS))["erp_shards"]; chk("… un seul bloc réécrit", sum(r1[k]["rev"] != r0.get(k) for k in r1) == 1)
        await a.evaluate("async id=>{ S.orders=S.orders.filter(o=>o.id!==id); await save(); }", ID)
        chk("Commande rangée supprimée : elle ne revient pas", await until(lambda: g.evaluate("id=>!S.orders.some(o=>o.id===id)", ID), 9000) and await egal(g) and await egal(a))

        # ---------- deux postes en même temps ----------
        # 260 commandes de plus ; « rangerAnciennes(-1) » range aussi celles du jour
        AJOUT = "async()=>{ for(let i=0;i<260;i++) S.orders.push({id:nid(),num:'CMD-'+String(S.orderSeq++).padStart(4,'0'),date:today(),clientId:S.clients[i%40].id,payMode:'comptant',lines:[{productId:S.products[i%30].id,qty:1,price:1000}],status:'pending',delivered:false,payments:[],createdBy:'Ablaye'}); await save(); return S.orders.filter(o=>!o.bloc).map(o=>o.id); }"
        L = await g.evaluate(AJOUT); await egal(a)
        await a.evaluate("()=>{ window.__l=FB.listen; StoreV2.listen(()=>{}, ()=>_base); }"); await a.wait_for_timeout(400)      # poste 2 : ne voit pas le rangement arriver
        n = await g.evaluate("()=>rangerAnciennes(-1)"); total = await g.evaluate("()=>S.orders.length")
        await a.evaluate("async id=>{ const o=S.orders.find(o=>o.id===id); o.note='pendant le rangement'; await save(); }", L[3])
        f = json.loads(await a.evaluate(VRAI))["orders"]
        chk("Rangée ici pendant qu'elle est modifiée ailleurs : modification gardée, pas de double", n >= 260 and len(f) == total and next(o for o in f if o["id"] == L[3]).get("note") == "pendant le rangement" and await g.evaluate(DOUBLES) == 0, (n, len(f), total))
        chk("… et la première machine l'affiche", await until(lambda: g.evaluate("id=>S.orders.find(o=>o.id===id).note==='pendant le rangement'", L[3]), 9000) and await egal(g))
        await a.close(); a = await gestion("2"); chk("… comme la seconde, rouverte", await egal(a))
        await g.evaluate(AJOUT); await egal(a); total = await g.evaluate("()=>S.orders.length")
        await asyncio.gather(g.evaluate("()=>rangerAnciennes(-1)"), a.evaluate("()=>rangerAnciennes(-1)"))
        chk("Deux postes rangent en même temps : rien perdu, rien en double", await egal(g) and await egal(a) and await g.evaluate(DOUBLES) == 0 and await g.evaluate("()=>S.orders.length") == total)

        # ---------- version plus ancienne de l'application, restée ouverte ----------
        V = await g.evaluate("""()=>{ const f=JSON.parse(localStorage.getItem('__fakefs__')), k=Object.keys(f.erp_shards).find(k=>/^orders\\.a/.test(k)), o=JSON.parse(f.erp_shards[k].items)[2], p='orders.'+Math.floor(o.id/50);
          o.note='ancienne version'; const L=f.erp_shards[p]?JSON.parse(f.erp_shards[p].items):[]; f.erp.meta.rev++; f.erp_shards[p]={items:JSON.stringify(L.concat([o])),rev:f.erp.meta.rev,updated:1}; f.erp.meta.shards[p]=true; localStorage.setItem('__fakefs__',JSON.stringify(f)); return o.id; }""")
        await g.close(); g = await gestion("1")
        chk("Copie laissée par une ancienne version : une seule commande, la plus récente", await g.evaluate("id=>{ const L=S.orders.filter(o=>o.id===id); return L.length===1 && L[0].note==='ancienne version'; }", V) and await egal(g))
        await g.evaluate("async id=>{ S.orders.find(o=>o.id===id).note='corrigée ensuite'; await save(); }", V); await g.close(); g = await gestion("1")
        chk("… modifiée ensuite : la correction tient", await g.evaluate("id=>S.orders.find(o=>o.id===id).note", V) == "corrigée ensuite" and await egal(g) and await egal(a))

        # ---------- Workspace ----------
        w = await ctx.new_page(); log.attach(w, "workspace"); await w.goto(url("workspace")); await w.wait_for_timeout(1200)
        if await w.locator("#lg-login").count(): await w.fill("#lg-login", OWNER); await w.fill("#lg-pass", "proprio123"); await w.click("#lg-go")
        await until(lambda: w.evaluate("()=>!!(session && gestionState)"), 9000)
        chk("Workspace : mêmes opérations, sans double", await egal(w, "gestionState"))

        # ---------- au hasard, rangement compris ----------
        rnd = random.Random(int(os.environ.get("GRAINE", "72"))); P = [g, a]; ecarts = []
        OPS = ["i=>{ S.orders[i%S.orders.length].note='h'+i; save(); }", "i=>{ const L=S.orders.filter(o=>o.bloc); L[i%L.length].note='r'+i; save(); }", "i=>{ rangerAnciennes(-1); }",
               "i=>{ for(let k=0;k<210;k++) S.orders.push({id:nid(),num:'CMD-'+String(S.orderSeq++).padStart(4,'0'),date:today(),clientId:S.clients[k%40].id,payMode:'comptant',lines:[{productId:S.products[0].id,qty:1,price:900}],status:'pending',delivered:false,payments:[]}); save(); }",
               "i=>{ const L=S.orders.filter(o=>o.bloc), id=L[i%L.length].id; S.orders=S.orders.filter(o=>o.id!==id); save(); }",
               "i=>{ S.orders.push({id:nid(),uid:uidNeuf(),num:'CMD-'+String(S.orderSeq++).padStart(4,'0'),date:today(),clientId:S.clients[i%40].id,payMode:'comptant',lines:[{productId:S.products[0].id,qty:1,price:900}],status:'pending',delivered:false,payments:[]}); save(); }"]
        for tour in range(6):
            for _ in range(6):
                await rnd.choice(P).evaluate("([f,i])=>{ eval('('+f+')')(i); }", [rnd.choice(OPS), rnd.randrange(10000)])
                if rnd.random() < .5: await w.wait_for_timeout(rnd.randrange(300))
            if tour % 2: i = rnd.randrange(2); await P[i].evaluate("()=>_saveChain"); await P[i].close(); P[i] = await gestion(str(i+1))
            for _ in range(3): await asyncio.gather(*[p.evaluate("()=>_saveChain") for p in P]); await P[0].wait_for_timeout(350)
            for nom, p, v in [("poste 1", P[0], "S"), ("poste 2", P[1], "S"), ("Workspace", w, "gestionState")]:
                if not await egal(p, v): ecarts.append((tour, nom))
        chk("36 opérations au hasard, rangements compris : les trois écrans identiques au serveur", not ecarts, str(ecarts))
        await b.close()
    err = [x for x in log.items if x[1] == "pageerror"]; chk("Aucune erreur dans les pages", not err, err[:3])
    ko = [n for n, ok in R if not ok]; print(f"\n{len(R)-len(ko)}/{len(R)}"); sys.exit(1 if ko else 0)
asyncio.run(main())
