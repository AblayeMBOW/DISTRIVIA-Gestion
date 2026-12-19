"""Lot 0 — Sauvegarde complète (lecture seule) et restauration vérifiée, sur base simulée.
Prouve : l'export n'écrit rien ; un fichier modifié est détecté ; la restauration refuse la production
et une base non vide ; une restauration dans une base vide redonne exactement les mêmes documents
et Gestion y retrouve les mêmes commandes, versements, stocks et caisse."""
import asyncio, sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from harness import *
R = []
def chk(n, ok, d=""): R.append((n, bool(ok))); print("OK  " if ok else "FAIL", n, d)
TOOL = os.path.join(ROOT, "distrivia-gestion", "tools", "sauvegarde", "distrivia-sauvegarde.js")
FS = "()=>localStorage.getItem('__fakefs__')"
SNAP = """()=>JSON.stringify({ o:S.orders.map(o=>[o.num,o.status,o.delivered,orderTotal(o),orderPaid(o),(o.payments||[]).length,(o.returns||[]).length]),
  p:S.products.map(p=>[p.name,p.stock]), m:(S.stockMoves||[]).length, c:S.clients.map(c=>c.name), cash:(S.cashSessions||[]).length+'/'+(S.cashMoves||[]).length })"""

async def main():
    serve()
    async with async_playwright() as pw:
        b, ctx = await new_ctx(pw)
        g = await ctx.new_page(); await g.goto(url("gestion")); await owner_login(g)
        if await g.locator("#su-name").count():
            await g.fill("#su-name","Audit"); await g.fill("#su-login","admin"); await g.fill("#su-pass","test1234"); await g.fill("#su-pass2","test1234"); await g.click("#su-go"); await g.wait_for_timeout(1200)
        E = g.evaluate
        # Jeu de données : 60 commandes (assez pour plusieurs blocs), versements, livraisons, un retour.
        await E("""async()=>{
          S.products.push({id:9001,name:'Gobelet 25cl',family:'Restauration & take-away',price:1000,cost:600,stock:0,alert:2});
          stockMove(S.products.find(p=>p.id===9001), 500, 'réception', 'INIT', 'stock initial');
          for(let c=0;c<5;c++) S.clients.push({id:9100+c,matricule:nextMatricule(),name:'Client '+c,tier:'detail',remise:0,customPrices:{}});
          for(let i=0;i<60;i++){ const o={id:7000+i,num:'CMD-'+String(S.orderSeq++).padStart(4,'0'),date:today(),clientId:9100+(i%5),payMode:'comptant',
              lines:[{productId:9001,qty:1+(i%4),price:1000}],status:'pending',delivered:false,payments:[],createdBy:'test'};
            S.orders.push(o);
            if(i%2===0){ stockOut(S.products.find(p=>p.id===9001), o.lines[0].qty, 'vente', o.num); o.delivered=true; o.deliveredDate=today(); }
            if(i%3===0) o.payments.push({id:nid(),date:today(),amount:500,method:i%2?'Wave':'Espèces',by:'test',ts:now()+':'+i});
            refreshStatus(o); }
          await save(); }""")
        await E("""async()=>{ const db=firebase.firestore();
          await db.collection('portal_payproofs').doc('pp1').set({client_id:'u1',amount:500,status:'submitted',orderNum:'CMD-0001'});
          await db.collection('ws_tasks').doc('t1').set({title:'Inventaire',done:false});
          await db.collection('portal_clients').doc('u1').set({email:'c@test.sn',name:'Client web'}); }""")
        before_app = await E(SNAP)
        await g.add_script_tag(path=TOOL)
        fs0 = await E(FS)
        bk = await E("async()=>JSON.stringify(await DistriviaSauvegarde.exporter(firebase.firestore(),{auteur:'test'}))")
        fs1 = await E(FS)
        chk("Export en lecture seule : la base est identique avant/après", fs0 == fs1)
        B = json.loads(bk)
        c = B["controle"]
        print("   collections :", {k: v["documents"] for k, v in B["collections"].items() if v["documents"]})
        print("   contrôle    :", {k: c[k] for k in ("rev","blocs_index","blocs_presents","commandes","montant_lignes","versements","montant_versements","stock_total","mouvements_stock")})
        chk("Export : base Gestion complète (blocs index = blocs présents, aucun manquant)", c["blocs_index"] == c["blocs_presents"] and not c["blocs_manquants"] and c["commandes"] == 60)
        chk("Export : collections Portail et Workspace incluses", B["collections"]["portal_payproofs"]["documents"] == 1 and B["collections"]["ws_tasks"]["documents"] == 1)
        v = await E("async(b)=>DistriviaSauvegarde.verifier(JSON.parse(b))", bk)
        chk("Vérification du fichier intact : OK", v["ok"], str(v["erreurs"][:2]))
        T = json.loads(bk); k = next(iter(T["donnees"]["erp_shards"])); T["donnees"]["erp_shards"][k]["items"] = T["donnees"]["erp_shards"][k]["items"].replace("1000", "1001", 1)
        v2 = await E("async(b)=>DistriviaSauvegarde.verifier(JSON.parse(b))", json.dumps(T))
        chk("Vérification d'un fichier modifié (un prix changé) : détecté", not v2["ok"], str(v2["erreurs"][:1]))
        # Restauration : refus production
        r1 = await E("async(b)=>{ try{ await DistriviaSauvegarde.restaurer(firebase.firestore(), JSON.parse(b)); return 'écrit'; }catch(e){ return e.message; } }", bk)
        chk("Restauration refusée sur la base de production sans phrase de confirmation", "PRODUCTION" in r1, r1[:90])
        fs2 = await E(FS); chk("… et rien n'a été écrit", fs2 == fs0)
        # Base de démonstration non vide → refus
        await E("()=>{ firebase.app().options.projectId='distrivia-demo'; }")
        r2 = await E("async(b)=>{ try{ await DistriviaSauvegarde.restaurer(firebase.firestore(), JSON.parse(b)); return 'écrit'; }catch(e){ return e.message; } }", bk)
        chk("Restauration refusée sur une base non vide", "pas vide" in r2, r2[:90])
        # Base vide → restauration complète et relecture identique
        await E("()=>{ localStorage.removeItem('__fakefs__'); }")
        res = await E("async(b)=>DistriviaSauvegarde.restaurer(firebase.firestore(), JSON.parse(b))", bk)
        print("   restauration :", {k: res[k] for k in ("projet","documents_ecrits","identique")}, "différents :", res["documents_differents"][:3])
        chk("Restauration dans une base vide : tous les documents relus identiques (empreintes)", res["identique"] and res["documents_ecrits"] == len(B["empreintes"]))
        # Gestion rouvre la base restaurée et retrouve exactement les mêmes données métier
        g2 = await ctx.new_page(); await g2.goto(url("gestion")); await g2.wait_for_timeout(2500)
        after_app = await g2.evaluate(SNAP)
        chk("Gestion rouvert sur la base restaurée : commandes, versements, retours, stock, clients et caisse identiques", after_app == before_app)
        await b.close()
    bad = [n for n, ok in R if not ok]
    print(f"\n{len(R)-len(bad)}/{len(R)} réussis")
    print("échecs:", len(bad))
asyncio.run(main())
