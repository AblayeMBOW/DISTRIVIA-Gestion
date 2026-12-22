"""P1-2 — un seul calcul : le jeu de contrôle (tests/calcul/jeu-controle.json, résultats calculés à la main)
donne les mêmes chiffres au franc près dans Gestion (tableau de bord, rapports, clôture, objectifs, contrôle,
fiches client) et dans le Workspace (tableau de bord). Données fictives chargées en mémoire, rien n'est enregistré."""
import asyncio, sys, os, json, re
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from harness import *
R = []
def chk(n, ok, d=""): R.append((n, bool(ok))); print("OK  " if ok else "FAIL", n, ("" if ok else d))
J = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "calcul", "jeu-controle.json"), encoding="utf-8"))
A = J["attendu"]
num = lambda t: int(re.sub(r"[^\d-]", "", t) or 0)

async def main():
    serve(); log = Log()
    async with async_playwright() as pw:
        b, ctx = await new_ctx(pw)
        g = await ctx.new_page(); log.attach(g, "gestion")
        await g.goto(url("gestion")); await owner_login(g)
        if await g.locator("#su-name").count():
            await g.fill("#su-name", "Ablaye"); await g.fill("#su-login", "ablaye"); await g.fill("#su-pass", "test1234"); await g.fill("#su-pass2", "test1234"); await g.click("#su-go"); await g.wait_for_timeout(1500)
        # jeu chargé en mémoire seulement (pas d'enregistrement)
        await g.evaluate("""J=>{ window.__saveBlock=true; S.products=J.products; S.clients=J.clients; S.orders=J.orders; S.expenses=[]; S.purchases=[]; }""", J)
        G = await g.evaluate("""()=>({
          version: DistriviaCalcul.VERSION,
          caTotal: sumRows(caRows("",""),"ca"),
          kpiCredit: kpis().credit,
          ctrlDec: controlKpis("2026-12-01","2026-12-31"),
          ctrlNov: controlKpis("2026-11-01","2026-11-30").ca,
          objNov: monthActuals("2026-11").ca, objDec: monthActuals("2026-12").ca,
          clotDec: closingData("2026-12-01","2026-12-31").ca,
          rp: (D=>({ca:D.ca, cost:D.cost, taken:D.taken.amount, ev:D.ev.reduce((a,e)=>a+e.ca,0)}))(rpData("2026-12-01","2026-12-31")),
          rpAll: rpData("2000-01-01","2099-12-31").ca,
          chart: DistriviaCalcul.revenueByMonth(S.orders, ["2026-11","2026-12"]).map(x=>x.ca),
          cli11: clientCA(11), cli12: clientCA(12),
          due: Object.fromEntries(S.orders.map(o=>[o.id, orderDue(o)])),
          avoirA: orderCredit(S.orders.find(o=>o.id===101)),
          enc: (()=>{ let n=0; S.orders.forEach(o=>payEvents(o).forEach(p=>n+=p.amount)); return n; })(),
          etatA: deliveryState(S.orders.find(o=>o.id===101))
        })""")
        chk("Gestion : CA total = 36 501 (livré, net des retours, envois partiels compris)", G["caTotal"] == A["chiffreAffairesTotal"], str(G["caTotal"]))
        chk("Gestion : Contrôle de gestion décembre = 17 751, coût 8 900", G["ctrlDec"]["ca"] == A["chiffreAffairesDecembre"] and G["ctrlDec"]["cost"] == A["coutDecembre"], json.dumps({k: G["ctrlDec"][k] for k in ("ca", "cost")}))
        chk("Gestion : Contrôle novembre = 18 750", G["ctrlNov"] == A["chiffreAffairesNovembre"], str(G["ctrlNov"]))
        chk("Gestion : Objectifs (réalisé) novembre et décembre identiques", G["objNov"] == A["chiffreAffairesNovembre"] and G["objDec"] == A["chiffreAffairesDecembre"], str([G["objNov"], G["objDec"]]))
        chk("Gestion : Clôture de décembre = 17 751", G["clotDec"] == A["chiffreAffairesDecembre"], str(G["clotDec"]))
        chk("Gestion : Rapports décembre = 17 751 (et non plus les commandes prises)", G["rp"]["ca"] == A["chiffreAffairesDecembre"] and G["rp"]["ev"] == G["rp"]["ca"], json.dumps(G["rp"]))
        chk("Gestion : Rapports, « Commandes prises » décembre = 19 001 (C + D + F + G)", G["rp"]["taken"] == 10000 + 7000 + 2000 + 1001, str(G["rp"]["taken"]))
        chk("Gestion : Rapports sur toute la période = 36 501", G["rpAll"] == A["chiffreAffairesTotal"], str(G["rpAll"]))
        chk("Gestion : graphique CA par mois = [18 750, 17 751]", G["chart"] == [A["chiffreAffairesNovembre"], A["chiffreAffairesDecembre"]], str(G["chart"]))
        chk("Gestion : CA par client (fiche client) 27 500 et 9 001", G["cli11"] == 27500 and G["cli12"] == 9001, str([G["cli11"], G["cli12"]]))
        chk("Gestion : créances du tableau de bord = 11 501 (marchandise livrée seulement)", G["kpiCredit"] == A["creances"], str(G["kpiCredit"]))
        chk("Gestion : reste dû par commande identique au calcul à la main", all(G["due"][k] == v for k, v in A["resteDuParCommande"].items()), json.dumps(G["due"]))
        chk("Gestion : avoir du client (retour après paiement) = 5 000", G["avoirA"] == A["avoirClientA"], str(G["avoirA"]))
        chk("Gestion : encaissé reçu = 37 000 (attente non confirmée et échec exclus, annulée comprise)", G["enc"] == A["encaisseRecu"], str(G["enc"]))

        # ----- tableau de bord Gestion affiché : les cartes du mois tirent du même calcul -----
        # (le mois courant dépend de la date du jour : on vérifie la cohérence carte = calcul pour ce mois)
        cur = await g.evaluate("()=>{ const k=kpis(); const R=caRows(...monthBounds(monthKey())); return { card:k.caMonth, calc:sumRows(R,'ca') }; }")
        chk("Gestion : carte « CA du mois » = calcul partagé du mois", cur["card"] == cur["calc"], json.dumps(cur))

        # ----- Workspace : même jeu, même chiffres -----
        w = await ctx.new_page(); log.attach(w, "workspace")
        await w.goto(url("workspace")); await w.wait_for_timeout(1500)
        W = await w.evaluate("""J=>{ gestionState={ orders:J.orders, products:J.products, clients:J.clients };
          const box=document.createElement('div'); box.innerHTML=vDashboard();
          const v=[...box.querySelectorAll('.stat')].map(s=>[s.querySelector('.l').textContent, s.querySelector('.v').textContent]);
          return { version: DistriviaCalcul.VERSION, stats:v,
                   ca: DistriviaCalcul.revenue(J.orders,"","").ca, dec: DistriviaCalcul.revenue(J.orders,"2026-12-01","2026-12-31").ca }; }""", J)
        st = {l: num(v) for l, v in W["stats"]}
        g_ = lambda key: next((v for l, v in st.items() if key in l), None)
        chk("Même version du module dans Gestion et Workspace", W["version"] == G["version"], str([G["version"], W["version"]]))
        chk("Workspace : « Chiffre d'affaires » = 36 501 (comme Gestion)", g_("Chiffre d'affaires") == A["chiffreAffairesTotal"] == G["caTotal"], json.dumps(st))
        chk("Workspace : « Encaissé » = 37 000 (comme la Caisse de Gestion)", g_("Encaissé") == A["encaisseRecu"] == G["enc"], json.dumps(st))
        chk("Workspace : « Impayés » = 11 501 (comme les créances de Gestion)", g_("Impayés") == A["creances"] == G["kpiCredit"], json.dumps(st))
        chk("Workspace : décembre = 17 751 (comme Gestion)", W["dec"] == G["ctrlDec"]["ca"], str(W["dec"]))
        await b.close()
    bad = [x for x in log.items if x[1] == "pageerror"]
    chk("Aucune erreur JavaScript", not bad, str(bad[:3]))
    print(f"\n{sum(1 for _,o in R if o)}/{len(R)} réussis")

asyncio.run(main())
