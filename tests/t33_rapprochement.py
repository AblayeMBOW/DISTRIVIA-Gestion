"""Chantier réconciliation — le rapport de rapprochement (lecture seule) retrouve et chiffre les anomalies historiques.
Historique SAIN d'abord : aucun constat (pas de fausse alerte). Puis anomalies injectées avec les fonctions réelles
de Gestion (montants connus) : chacune doit être retrouvée avec le bon montant. La base n'est jamais modifiée par l'outil."""
import asyncio, sys, os, json, subprocess, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from harness import *
R = []
def chk(n, ok, d=""): R.append((n, bool(ok))); print("OK  " if ok else "FAIL", n, d)
TOOL = os.path.join(ROOT, "distrivia-gestion", "tools", "sauvegarde", "distrivia-sauvegarde.js")
RAP = os.path.join(ROOT, "distrivia-gestion", "tools", "rapprochement", "rapprochement.js")
FS = "()=>localStorage.getItem('__fakefs__')"

async def rapport(g, tag, precedente=None):
    await g.add_script_tag(path=TOOL)
    async def stable():                      # l'application a fini ses écritures de fond (publications, suivi)
        a = await g.evaluate(FS); await g.wait_for_timeout(800); return a == await g.evaluate(FS)
    await until(stable)
    before = await g.evaluate(FS)
    bk = await g.evaluate("async()=>JSON.stringify(await DistriviaSauvegarde.exporter(firebase.firestore(),{auteur:'test'}))")
    d = tempfile.mkdtemp(); f = os.path.join(d, "s.json"); open(f, "w").write(bk)
    out = subprocess.run(["node", RAP, f, d] + (["--precedente", precedente] if precedente else []), capture_output=True, text=True)
    after = await g.evaluate(FS)
    r = json.load(open(os.path.join(d, "rapprochement.json")))
    print(f"   [{tag}] {len(r['constats'])} constat(s) :", {k: (v['nombre'], v['montant']) for k, v in r['par_code'].items()})
    r["_fichier"] = f
    return r, before == after, out

async def _nonempty(c): return len(await c) > 0
async def main():
    serve()
    async with async_playwright() as pw:
        b, ctx = await new_ctx(pw)
        g = await ctx.new_page(); await g.goto(url("gestion")); await owner_login(g)
        if await g.locator("#su-name").count():
            await g.fill("#su-name","Audit"); await g.fill("#su-login","admin"); await g.fill("#su-pass","test1234"); await g.fill("#su-pass2","test1234"); await g.click("#su-go"); await g.wait_for_timeout(1200)
        E = g.evaluate
        # ---------- historique sain ----------
        await E("""async()=>{
          S.products.push({id:9001,name:'Gobelet 25cl',family:'Restauration & take-away',price:10000,cost:6000,stock:0,alert:2});
          stockMove(S.products.find(p=>p.id===9001), 100, 'réception', 'INIT', 'stock initial');
          S.clients.push({id:9101,matricule:nextMatricule(),name:'Restaurant Teranga',email:'teranga@test.sn',tier:'detail',remise:0,customPrices:{}});
          S.clients.push({id:9102,matricule:nextMatricule(),name:'Boutique Fass',email:'fass@test.sn',tier:'detail',remise:0,customPrices:{}});
          await save(); }""")
        NEW = """async([id,qty,cid])=>{ S.orders.push({id,num:'CMD-'+String(S.orderSeq++).padStart(4,'0'),date:today(),clientId:cid||9101,payMode:'comptant',
            lines:[{productId:9001,qty,price:10000}],status:'pending',delivered:false,payments:[],createdBy:'test'}); await save(); return S.orders.at(-1).num; }"""
        PAY = """async([id,a,m])=>{ const o=S.orders.find(x=>x.id===id); o.payments.push({id:nid(),date:today(),amount:a,method:m||'Espèces',by:me().name,ts:now()}); refreshStatus(o); await save(); }"""
        for i in range(6):
            await E(NEW, [7000+i, 2, 9101 if i % 2 else 9102]); await E("async(id)=>{ await deliverOrder(id); }", 7000+i)
            await E(PAY, [7000+i, 20000]); await g.wait_for_timeout(60)
        await E("async()=>{ _invPubMap={}; await _publishPortalInvoicesNow(); }")
        r0, ro0, _ = await rapport(g, "sain")
        chk("R20 sain : dossiers publiés au Portail relus et identiques aux montants de Gestion", r0["portail"]["dossiers_compares"] == 2 and not any(c["code"] == "R20" for c in r0["constats"]), str(r0["portail"]))
        chk("Historique sain : aucun constat (pas de fausse alerte)", len(r0["constats"]) == 0, str(r0["constats"][:2]))
        chk("Outil en lecture seule : base identique avant/après (sain)", ro0)
        # ---------- anomalies injectées avec les fonctions de Gestion ----------
        # 1. commande payée 15 000 puis annulée (flux actuel : pas d'avoir)
        await E(NEW, [7100, 2]); await E(PAY, [7100, 15000])
        await E("async()=>{ const o=S.orders.find(x=>x.id===7100); o.status='cancelled'; o.cancelReason='test'; log('Commande annulée : '+o.num); await save(); }")
        # 2. versement de 20 000, PUBLIÉ au client, puis effacé avec la fonction réelle cancelPayment
        #    alors que la publication Portail est en échec (simulé) : ce que voit le client reste figé
        await E(NEW, [7101, 3]); await E(PAY, [7101, 20000])
        await E("async()=>{ _invPubMap={}; await _publishPortalInvoicesNow(); }")
        # échec de publication simulé sur TOUS les onglets et après rechargement (sinon un autre poste republierait)
        OFF = "clearTimeout(_invPubTimer); publishPortalInvoices=function(){}; _publishPortalInvoicesNow=async function(){};"
        await ctx.add_init_script("document.addEventListener('DOMContentLoaded',()=>{ try{ " + OFF + " }catch(e){} });")
        await E("()=>{ " + OFF + " }")
        await E("()=>{ const o=S.orders.find(x=>x.id===7101); cancelPayment(o.id, o.payments[0].id); }"); await g.wait_for_timeout(300)
        await g.click("#cf-yes"); await g.wait_for_timeout(800)
        # 2 bis. versement de l'historique SAIN (présent dans la sauvegarde précédente) effacé
        n7000 = await E("()=>S.orders.find(x=>x.id===7000).num")
        await E("()=>{ const o=S.orders.find(x=>x.id===7000); cancelPayment(o.id, o.payments[0].id); }"); await g.wait_for_timeout(300)
        await g.click("#cf-yes"); await g.wait_for_timeout(800)
        # 3. commande payée 40 000 puis réduite à 10 000 (trop-perçu 30 000)
        await E(NEW, [7102, 4]); await E(PAY, [7102, 40000])
        await E("async()=>{ const o=S.orders.find(x=>x.id===7102); o.lines=[{productId:9001,qty:1,price:10000}]; refreshStatus(o); await save(); }")
        # 4. livraison simultanée sur deux postes (double sortie de 5)
        await E(NEW, [7103, 5])
        g2 = await ctx.new_page(); await g2.goto(url("gestion")); await g2.wait_for_timeout(2500)
        DELIV = """async(oid)=>{ const o=S.orders.find(x=>x.id===oid); if(o.delivered) return; o.lines.forEach(l=>{ const p=S.products.find(p=>p.id===l.productId); stockOut(p,l.qty,'vente',o.num); });
          o.delivered=true; o.deliveredDate=today(); refreshStatus(o); await save(); }"""
        await asyncio.gather(E(DELIV, 7103), g2.evaluate(DELIV, 7103))
        num3 = await E("()=>S.orders.find(x=>x.id===7103).num")
        async def one_move():
            f = await E("()=>JSON.parse(localStorage.getItem('__fakefs__'))")
            return [m["qty"] for k, v in f["erp_shards"].items() if k.startswith("stockMoves.") for m in json.loads(v["items"]) if m.get("ref") == num3]
        await until(lambda: _nonempty(one_move()))
        await g.wait_for_timeout(1500); mv = await one_move()
        chk("Application actuelle : livraison simultanée sur deux postes → une seule sortie de stock (A03 bloquée par le serveur)", mv == [-5], str(mv))
        await g2.close()
        # … puis l'état que produisait l'ancien code (deux sorties pour un stock diminué une fois), injecté dans la base
        await E("""(num)=>{ const f=JSON.parse(localStorage.getItem('__fakefs__')); const id=880001, k='stockMoves.'+Math.floor(id/50);   // bloc calculé comme StoreV2
          const it=f.erp_shards[k]?JSON.parse(f.erp_shards[k].items):[]; it.push({id,date:today(),ts:now(),productId:9001,qty:-5,type:'vente',ref:num,wh:'principal',by:'ancien code'});
          f.erp_shards[k]={items:JSON.stringify(it),rev:f.erp.meta.rev+1,updated:Date.now()}; f.erp.meta.shards[k]=true; f.erp.meta.rev+=1; localStorage.setItem('__fakefs__',JSON.stringify(f)); }""", num3)
        await g.reload(); await g.wait_for_timeout(2500)
        # 5. livraison au-delà du stock (reste 78 → on en livre 80 : 2 non sortis)
        stock = await E("()=>S.products.find(p=>p.id===9001).stock")
        h = stock // 2 + 1
        await E("async([id,h])=>{ S.orders.push({id,num:'CMD-'+String(S.orderSeq++).padStart(4,'0'),date:today(),clientId:9101,payMode:'comptant',lines:[{productId:9001,qty:h,price:10000},{productId:9001,qty:h,price:10000}],status:'pending',delivered:false,payments:[],createdBy:'test'}); await save(); await deliverOrder(id); }", [7104, h])
        print("   stock avant la livraison 7104 :", stock, "— 2 lignes de", h)
        # 6. session de caisse clôturée, puis un versement de la session effacé après clôture
        await E("""async()=>{ S.cashSessions=S.cashSessions||[]; const o=S.orders.find(x=>x.id===7000);
          S.cashSessions.push({id:nid(),openedAt:'2000-01-01 00:00',openedBy:'test',openingFloat:0,closedAt:'2999-01-01 00:00',closedBy:'test',
            totalIn:S.orders.reduce((a,o)=>a+(o.payments||[]).filter(p=>p.method!=='Avoir client').reduce((x,p)=>x+p.amount,0),0)+10000,
            cashIn:null,cashOut:null,gap:-5000}); await save(); }""")
        r1, ro1, out = await rapport(g, "anomalies", precedente=r0["_fichier"])
        if out.returncode: print(out.stderr[-800:])
        C = r1["constats"]
        def has(code, amount=None, needle=None):
            return any(c["code"] == code and (amount is None or c["montant"] == amount) and (needle is None or needle in (c["objet"] + c["detail"])) for c in C)
        num = lambda i: f"CMD-{i:04d}"
        chk("R03 versement non remboursé sur commande annulée : 15 000", has("R03", 15000))
        chk("R11 argent du client perdu sur commande annulée : 15 000 (Restaurant Teranga)", has("R11", 15000, "Teranga"))
        chk("R08 versement effacé retrouvé dans le journal : 20 000", has("R08", 20000))
        chk("R04 trop-perçu après réduction de commande : 30 000", has("R04", 30000))
        chk("R16 sortie de stock en double retrouvée : +5", has("R16", 5, "double"))
        chk("R16 livraison au-delà du stock retrouvée (sortie incomplète)", has("R16", stock - 2*h, "incomplète"), str([c for c in C if c["code"]=="R16"]))
        chk("R15 conséquence de la double sortie : stock affiché ≠ somme des mouvements (écart −5)", has("R15", -5, "somme des mouvements"), str([c for c in C if c["code"]=="R15"]))
        chk("R12 caisse clôturée puis modifiée : écart de −10 000 retrouvé", has("R12", -10000))
        chk("R13 manquant de 5 000 au comptage retrouvé", has("R13", -5000))
        chk("R14 caisse ≠ rapports : 15 000 de versements exclus des rapports", has("R14", 15000))
        chk("Outil en lecture seule : base identique avant/après (anomalies)", ro1)
        n7101 = await E("()=>S.orders.find(o=>o.id===7101).num")
        chk("R08 journal serveur : le retrait du versement de 20 000 est tracé par la fonction erpCommit", any(c["code"]=="R08" and c["montant"]==20000 and "journal serveur" in c["detail"] for c in C))
        chk("R20 : le client voit encore 20 000 payés sur " + n7101 + " alors que Gestion n'en a plus (versement effacé après publication)", any(c["code"]=="R20" and c["objet"]==n7101 and c["montant"]==20000 and c["gravite"]=="critique" for c in C), str([c for c in C if c["code"]=="R20"][:3]))
        r21 = [c for c in C if c["code"]=="R21"]
        chk("R21 : le versement de 20 000 de " + n7000 + ", présent dans la sauvegarde précédente, est signalé disparu", any(c["objet"]==n7000 and c["montant"]==20000 for c in r21), str(r21[:3]))
        chk("R21 : aucune autre disparition signalée à tort", len(r21) == 1, str(r21))
        chk("Rapport HTML et CSV produits", os.path.exists(os.path.join(os.path.dirname(out.args[2]), "rapprochement.html")) and os.path.exists(os.path.join(os.path.dirname(out.args[2]), "rapprochement.csv")))
        await b.close()
    bad = [n for n, ok in R if not ok]
    print(f"\n{len(R)-len(bad)}/{len(R)} réussis")
    print("échecs:", len(bad))
asyncio.run(main())
