"""Marges hors TVA (demande du 25/12/2026) : la TVA comprise dans les prix revient à l'État, elle n'est plus comptée comme un gain.
Un même jeu de ventes doit donner la même marge partout : tableau de bord, contrôle de gestion, rapports, fiches, exports, clôture, assistant.
DISTRIVIA_SHOTS=dossier pour les captures."""
import asyncio, sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from harness import *
SHOTS = os.environ.get("DISTRIVIA_SHOTS"); R = []
def chk(n, ok, d=""): R.append((n, bool(ok))); print("OK  " if ok else "FAIL", n, ("" if ok else str(d)[:900]), flush=True)
def nb(t): return re.sub(r"[\s\u00a0\u202f]", "", t)

# A : 10 gobelets à 3 540 F TTC (3 000 hors TVA), coût 1 500 -> 15 000 de marge, 50 %.
# B : 10 barquettes à 1 180 F TTC (1 000 hors TVA), coût 1 100 -> perte de 1 000 F, que la TVA cachait (80 F de « gain » par pièce).
# C : 5 gobelets à 3 000 F, commande dispensée de TVA -> 7 500 de marge.
SEED = r"""async()=>{ S.settings.tvaEnabled=true; S.settings.tvaRate=18;
  const P=(name,family,cost,price)=>{ const p={id:nid(),name,family,price,cost,stock:0,alert:1,unit:'pièce'}; S.products.push(p); stockMove(p,100,'creation','','init'); return p; };
  const a=P('Gobelet','Restauration',1500,3540), b=P('Barquette','Emballage',1100,1180);
  const c={id:nid(),matricule:nextMatricule(),name:'Boutique Test',dial:'+221',local:'771234567',tier:'detail',remise:0,customPrices:{},created:today()}; S.clients.push(c);
  const O=(p,qty,price,x)=>{ const o=Object.assign({id:nid(),num:'CMD-'+String(S.orderSeq++).padStart(4,'0'),date:today(),clientId:c.id,payMode:'credit',dueDate:'',lines:[{productId:p.id,qty,price,name:p.name}],status:'pending',delivered:false,payments:[],createdBy:'test',tvaApplicable:true},x||{}); S.orders.push(o); recordShipment(o,{[p.id]:qty},'Ablaye'); return o; };
  O(a,10,3540); O(b,10,1180); O(a,5,3000,{tvaApplicable:false});
  await save(); render(); return {a:a.id,b:b.id,c:c.id}; }"""
LIRE = r"""(I)=>{ const T=h=>{ const d=document.createElement('div'); d.innerHTML=h; return d.textContent; }, m=today().slice(0,7), du=m+'-01', au=m+'-31', K=controlKpis('',''), C=closingData(du,au), D=rpData(du,au), A=monthActuals(m);
  const cg=(ctrlPeriod={from:'',to:''}, T(vControl())); repFrom=du; repTo=au;
  return { ca:K.ca, cout:K.cost, tableau:kpis().margeMonth, controle:K.marge, objectifs:A.marge, rapport:D.margin, cloture:C.ventesHT-C.cogs, tvaClot:Math.round(C.tva), tvaCtrl:K.tva,
    produits:Object.values(D.byProd).reduce((s,p)=>s+p.margin,0), clients:Object.values(D.byCli).reduce((s,p)=>s+p.margin,0),
    calcul:DistriviaCalcul.revenue(S.orders,'','',costOfProduct,tvaRate()).marge,
    ecranControle:cg, repVentes:T(repSales()), repProduits:T(repProducts()), liste:T(vProducts()), ficheA:T(recProductPage(I.a)), ficheB:T(recProductPage(I.b)), client:T(recClientPage(I.c)), dash:T(vDash()),
    alertes:distriviaAlerts(S,today()).filter(x=>/sous le co/.test(JSON.stringify(x))).map(x=>JSON.stringify(x)) }; }"""

async def main():
    serve(); log = Log()
    async with async_playwright() as pw:
        br, ctx = await new_ctx(pw); g = await ctx.new_page(); log.attach(g, "gestion"); E = g.evaluate
        await g.goto(url("gestion")); await owner_login(g)
        if await g.locator("#su-name").count():
            await g.fill("#su-name","Ablaye"); await g.fill("#su-login","ablaye"); await g.fill("#su-pass","test1234"); await g.fill("#su-pass2","test1234"); await g.click("#su-go"); await g.wait_for_timeout(1500)
        I = await E(SEED); await g.wait_for_timeout(600); V = await E(LIRE, I)
        # 35 400 + 11 800 + 15 000 = 62 200 TTC ; hors TVA 30 000 + 10 000 + 15 000 = 55 000 ; coût 15 000 + 11 000 + 7 500 = 33 500 ; marge 21 500 (39 %)
        chk("Le chiffre d'affaires ne change pas : 62 200, coût 33 500", V["ca"] == 62200 and V["cout"] == 33500, [V["ca"], V["cout"]])
        M = {k: round(V[k], 2) for k in ("tableau", "controle", "objectifs", "rapport", "cloture", "produits", "clients", "calcul")}
        chk("Même marge partout : 21 500", all(x == 21500 for x in M.values()), M)
        chk("TVA retirée une seule fois : 7 200, comme à la clôture", V["tvaCtrl"] == 7200 and V["tvaClot"] == 7200, [V["tvaCtrl"], V["tvaClot"]])
        t = nb(V["ecranControle"]); chk("Contrôle de gestion : la TVA apparaît entre le chiffre d'affaires et la marge", "TVAàreverseràl'État7200" in t and "21500" in t and "39%" in t and "MargebrutehorsTVA" in t, t[:900])
        chk("Tableau de bord et rapport des ventes : 21 500 et 39 %", "21500F" in nb(V["dash"]) and "21500F" in nb(V["repVentes"]) and "39%" in nb(V["repVentes"]), nb(V["repVentes"])[:300])
        t = nb(V["repProduits"]); chk("Rapport des produits : 22 500 F à 50 % et perte de 1 000 F à -10 %", "22500F50%" in t and ("-1000F-10%" in t or "−1000F−10%" in t or "-1000F-10%" in t.replace("\u2212", "-")), t[:500])
        chk("Liste des produits : 50 % et -10 %", "50%" in nb(V["liste"]) and "-10%" in nb(V["liste"]).replace("\u2212", "-"), nb(V["liste"])[:700])
        chk("Fiche produit : marge unitaire 1 500 F, 50 %", "MargeunitairehorsTVA50%(1500F" in nb(V["ficheA"]) and "22500F" in nb(V["ficheA"]), nb(V["ficheA"])[:900])
        chk("Fiche d'un produit vendu à perte : marge faible signalée", "Margefaible" in nb(V["ficheB"]), nb(V["ficheB"])[:600])
        chk("Fiche client : 21 500 F, 39 %", "21500F(39%)" in nb(V["client"]), nb(V["client"])[:900])
        chk("Alerte : la vente à perte cachée par la TVA est signalée, pas les autres", len(V["alertes"]) == 1 and "1 vente(s)" in V["alertes"][0] and "Barquette" in V["alertes"][0], V["alertes"])

        # saisie d'une vente : 1 180 TTC couvre le coût seulement en apparence ; dispensée de TVA, elle le couvre
        S1 = "(x)=>{ const c=S.clients[0]; tab='orders'; vtShow('order',{clientId:c.id,date:today(),payMode:'comptant',dueDate:'',lines:[{productId:x.id,qty:1,price:1180,name:'Barquette'}],tvaApplicable:x.tva}); render(); return document.getElementById('root').textContent; }"
        t = await E(S1, {"id": I["b"], "tva": True}); chk("Saisie d'une vente : prix sous le coût d'achat signalé hors TVA", "hors TVA : sous le coût d'achat" in t, t[-1500:])
        t = await E(S1, {"id": I["b"], "tva": False}); chk("Même prix sans TVA : pas d'avertissement", "le coût d'achat (" not in t)
        await E("()=>{ vtReset&&vtReset(); orderFormOpen=false; tab='dash'; render(); }")

        # assistant : mêmes chiffres que le tableau de bord
        t = await E(r"""async()=>{ await chargerAssistant(); const s=document.createElement('div'); return DistriviaCalcul.revenue(S.orders,today().slice(0,8)+'01',today(),costOfProduct,DistriviaCalcul.tauxTVA(S.settings)).marge; }""")
        chk("Assistant : le taux de TVA vient des réglages, marge 21 500", t == 21500, t)

        if SHOTS:
            for n, js in (("controle", "()=>{ tab='control'; render(); }"), ("tableau-de-bord", "()=>{ tab='dash'; render(); }"), ("produits", "()=>{ tab='products'; render(); }")):
                await E(js); await g.wait_for_timeout(1900); await g.screenshot(path=os.path.join(SHOTS, n + ".png"), full_page=True)
        # entreprise non assujettie : anciens chiffres, sans mention de TVA
        await E("()=>{ S.settings.tvaEnabled=false; }"); V = await E(LIRE, I); M = {k: round(V[k], 2) for k in ("tableau", "controle", "objectifs", "rapport", "cloture", "produits", "clients", "calcul")}
        chk("TVA désactivée : marge = 62 200 - 33 500 partout, sans parler de TVA", all(x == 28700 for x in M.values()) and "TVA à reverser" not in V["ecranControle"] and "hors TVA" not in V["ecranControle"], M)
        await br.close()
    bad = [x for x in log.items if x[1] == "pageerror"]; chk("Aucune erreur JavaScript", not bad, bad[:3])
    print(f"\n{sum(o for _, o in R)}/{len(R)} réussis")
asyncio.run(main())
