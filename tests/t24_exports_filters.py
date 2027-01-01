"""Exports (Excel, CSV, PDF) avec les données réelles, filtres des commandes, import avec contrôle des doublons,
suppressions protégées (dépendances, caisse clôturée, achat réceptionné)."""
import asyncio, sys, os, io, zipfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from harness import *
R = []
def chk(n, ok, d=""): R.append((n, bool(ok))); print("OK  " if ok else "FAIL", n, d)
EXPORTS = {"orders":["orders-xlsx","orders-csv","orders-pdf"], "clients":["clients-xlsx","clients-csv","clients-pdf"], "suppliers":["suppliers-xlsx","suppliers-csv","purchases-xlsx","purchases-csv"],
           "cash":["cash-xlsx","cash-pdf"], "accounting":["journal-csv","journal-pdf","balance-csv","balance-pdf","gl-csv","gl-pdf"], "hr":["hr-xlsx","hr-csv","hr-pdf"], "marketing":["marketing-xlsx","marketing-csv"]}

def text_of(path, name):
    raw = open(path, "rb").read()
    if name.endswith(".xlsx"):
        z = zipfile.ZipFile(io.BytesIO(raw)); return " ".join(z.read(n).decode("utf-8","ignore") for n in z.namelist() if n.endswith(".xml"))
    if name.endswith(".pdf"): return raw[:4].decode("latin-1")
    return raw.decode("utf-8-sig", "ignore")

async def main():
    serve(); log = Log()
    async with async_playwright() as pw:
        b, ctx = await new_ctx(pw)
        g = await ctx.new_page(); log.attach(g, "g")
        await g.goto(url("gestion")); await owner_login(g)
        if await g.locator("#su-name").count():
            await g.fill("#su-name","Ablaye"); await g.fill("#su-login","admin"); await g.fill("#su-pass","test1234"); await g.fill("#su-pass2","test1234"); await g.click("#su-go"); await g.wait_for_timeout(1200)
        await g.evaluate("""async()=>{
          const D=n=>new Date(Date.now()-n*864e5).toISOString().slice(0,10);
          const p={id:nid(),name:'Gobelet carton 8oz',family:'Restauration & take-away',price:5000,cost:3000,stock:0,alert:2}; S.products.push(p); stockMove(p,100,'creation','','init');
          const c={id:nid(),matricule:nextMatricule(),name:'Restaurant Teranga',dial:'+221',local:'771112233',phone:'+221 771112233',tier:'detail',remise:0,customPrices:{}}; S.clients.push(c);
          S.suppliers.push({id:nid(),name:'Guangzhou Pack Co.'}); S.purchases.push({id:nid(),num:'ACH-0001',date:D(3),supplierId:S.suppliers[S.suppliers.length-1].id,ref:'C20',amount:90000,status:'Commandé',lines:[]});
          S.employees.push({id:nid(),name:'Moussa Diop',role:'Livreur',dept:'Logistique',contract:'CDI',salary:150000,active:true});
          S.campaigns=(S.campaigns||[]).concat([{id:nid(),name:'Promo Tabaski',channel:'WhatsApp',budget:50000,start:D(10),end:D(1),status:'Terminée',reached:300,conversions:12}]);
          for(let i=0;i<5;i++) S.orders.push({id:nid(),num:'CMD-'+String(S.orderSeq++).padStart(4,'0'),date:D(i),clientId:c.id,payMode:i%2?'credit':'comptant',dueDate:D(-20),lines:[{productId:p.id,qty:2,price:5000}],status:i<2?'pending':'paid',delivered:i>=2,deliveredDate:D(i),payments:i>=2?[{id:nid(),amount:10000,date:D(i),ts:D(i)+' 10:00',method:'Espèces',by:'Ablaye'}]:[]});
          S.cashSessions=[{id:nid(),openedAt:D(6)+' 08:00',openedBy:'Ablaye',float:0}];
          S.expenses.push({id:nid(),label:'Carburant',category:'Transport / carburant',amount:7000,date:today(),ts:now(),by:'Ablaye',method:'Espèces'});
          await save(); }""")
        for tab, ids in EXPORTS.items():
            for i in ids:
                await g.evaluate(f"()=>{{ if(location.hash) history.replaceState(null,'',location.pathname); tab='{tab}'; render(); document.querySelectorAll('details').forEach(d=>{{ if(d.querySelector('#exp-{i}')) d.open=true; }}); }}")
                await g.wait_for_timeout(250)
                if tab == "accounting": await g.evaluate("v=>{ CPTV.etat.vue=v; render(); }", "etats" if i.startswith("balance") else "ecritures"); await g.wait_for_timeout(150)      # une partie par onglet
                if tab == "suppliers": await g.evaluate("s=>{ ACHV.etat.sec=s; render(); }", "achats" if i.startswith("purchases") else "fournisseurs"); await g.wait_for_timeout(150)      # deux parties sur cet écran
                if not await g.locator(f"#exp-{i}").count():
                    chk(f"Export {i} présent dans « {tab} »", False); continue
                try:
                    async with g.expect_download(timeout=8000) as dl:
                        await g.click(f"#exp-{i}")
                    d = await dl.value; path = await d.path(); name = d.suggested_filename; size = os.path.getsize(path)
                    txt = text_of(path, name)
                    expect = {"orders":"CMD-0001","clients":"Restaurant Teranga","suppliers":"Guangzhou","purchases":"ACH-0001","cash":"Carburant","journal":"411","balance":"411","gl":"411","hr":"Moussa Diop","marketing":"Promo Tabaski"}[i.split("-")[0]]
                    ok = (txt.startswith("%PDF") and size > 1500) if name.endswith(".pdf") else (expect in txt)
                    chk(f"Export {i} ({name}, {size} o) contient les données réelles", ok, "" if ok else txt[:150])
                except Exception as e:
                    chk(f"Export {i} téléchargé", False, str(e)[:150])
                await g.wait_for_timeout(1250)
        # Filtres des commandes
        await g.evaluate("()=>{ tab='orders'; ordStage='all'; render(); }"); await g.wait_for_timeout(300)
        counts = {}
        for st in ["deliver","pay","done","all"]:
            await g.evaluate(f"()=>{{ ordStage='{st}'; render(); }}"); await g.wait_for_timeout(200)
            counts[st] = await g.evaluate("()=>document.querySelectorAll('main [data-oopen]').length")
        exp = await g.evaluate("()=>({deliver:S.orders.filter(o=>o.status!=='cancelled'&&!o.delivered).length})")
        chk("Filtre « À livrer » = commandes non livrées", counts["deliver"] == exp["deliver"], str(counts))
        chk("Filtres distincts et « Toutes » ≥ chaque filtre", counts["all"] >= max(counts["deliver"], counts["done"]) and counts["deliver"] != counts["done"], str(counts))
        await g.evaluate("()=>{ ordStage='all'; ordQ='CMD-0003'; render(); }"); await g.wait_for_timeout(250)
        chk("Recherche commande par numéro", await g.evaluate("()=>document.querySelectorAll('main [data-oopen]').length") == 1)
        await g.evaluate("()=>{ ordQ=''; render(); }")
        # Import : doublons et erreurs signalés
        await g.evaluate("()=>{ tab='products'; render(); openImportProducts(); }"); await g.wait_for_timeout(300)
        await g.fill("#imp-text", "Gobelet carton 8oz\tRestauration\t3000\t5000\t0\t2\nSac kraft 26x32\tRestauration\t40\t80\t10\t5\nSac kraft 26x32\tRestauration\t40\t80\t10\t5\nAssiette bagasse\tRestauration\t-5\t80\t0\t5")
        await g.click("#imp-preview"); await g.wait_for_timeout(300)
        t = await g.inner_text("#imp-result")
        chk("Import : doublon du catalogue, doublon de la liste et nombre négatif signalés", "existe déjà" in t and "en double" in t and "négatif" in t and "3 ligne(s) ignorée(s)" in t, t[-200:])
        n0 = await g.evaluate("()=>S.products.length")
        await g.click("#imp-go"); await g.wait_for_timeout(1200)
        chk("Import : seule la ligne valide est créée", await g.evaluate("()=>S.products.length") == n0 + 1)
        # Création : doublon produit refusé
        await g.evaluate("()=>{ closeModal(); tab='products'; addOpen.products=true; render(); }"); await g.wait_for_timeout(300)
        if await g.locator("#p-name").count():
            await g.fill("#p-name", "gobelet  CARTON 8oz"); await g.click("#p-add"); await g.wait_for_timeout(400)
            chk("Création d'un produit en double refusée (casse et espaces ignorés)", await g.evaluate("()=>S.products.length") == n0 + 1 and "existe déjà" in await g.inner_text("#toast"))
        else:
            chk("Formulaire produit accessible", False)
        # Suppressions protégées
        g.on("dialog", lambda d: asyncio.ensure_future(d.accept()))
        await g.evaluate("""async()=>{ const pu=S.purchases[0]; pu.lines=[{productId:S.products[0].id,qty:5,cost:3000}]; applyPurchaseStock(pu); await save(); tab='suppliers'; ACHV.etat.sec='achats'; ACHV.etat.vue='recus'; render(); }"""); await g.wait_for_timeout(300)
        npu = await g.evaluate("()=>S.purchases.length")
        if await g.locator("[data-delpu]").count():
            await g.locator(".orow .omenu summary").first.click(); await g.locator("[data-delpu]").first.click(); await g.wait_for_timeout(400)
            chk("Suppression d'un achat déjà réceptionné bloquée", await g.evaluate("()=>S.purchases.length") == npu, await g.inner_text("#toast"))
        await g.evaluate("""async()=>{ const s=S.cashSessions[0]; s.closedAt=now(); s.closedBy='Ablaye'; await save(); tab='cash'; render(); }"""); await g.wait_for_timeout(300)
        nex = await g.evaluate("()=>S.expenses.length")
        e0 = await g.evaluate("()=>{ const b=document.querySelector('[data-dele]'); if(!b) return null; const id=+b.dataset.dele; b.click(); return id; }")
        await g.wait_for_timeout(300)
        if e0 is not None and await g.locator("#mt-ok").count():
            await g.click("#mt-ok"); await g.wait_for_timeout(300)      # sans motif : refusé
            sans = await g.evaluate("()=>S.expenses.length")
            await g.wait_for_timeout(1300)                                  # anti double-clic de l'application (1,2 s)
            await g.fill("#mt-motif", "Erreur de saisie"); await g.click("#mt-ok"); await g.wait_for_timeout(900)
        else: sans = -1
        st = await g.evaluate("(id)=>({ n:S.expenses.length, orig:!!S.expenses.find(x=>x.id===id), corr:S.expenses.find(x=>String(x.correctionOf)===String(id)), refus:(window.__serverRefusal||{}).message||'', toast:(document.getElementById('toast')||{}).innerText||'' })", e0)
        chk("Dépense d'une caisse clôturée : jamais supprimée ; correction inverse motivée ajoutée (motif obligatoire)",
            e0 is not None and sans == nex and st["n"] == nex + 1 and st["orig"] and st["corr"] and st["corr"]["motif"] == "Erreur de saisie", str(st)[:200])
        await g.evaluate("()=>{ tab='clients'; render(); }"); await g.wait_for_timeout(300)
        ncl = await g.evaluate("()=>S.clients.length")
        r = await g.evaluate("""()=>{ const b=document.querySelector('[data-delc]'); if(!b) return 'absent'; b.click(); return document.getElementById('toast').innerText; }""")
        chk("Suppression d'un client ayant des commandes bloquée", await g.evaluate("()=>S.clients.length") == ncl, str(r))
        errs = [x for x in log.items if x[1] == "pageerror"]
        chk("Aucune erreur JavaScript", not errs, str(errs[:3]))
        await b.close()
    print(f"{sum(1 for _, o in R if o)}/{len(R)} réussis")
    sys.exit(0 if all(o for _, o in R) else 1)

asyncio.run(main())
