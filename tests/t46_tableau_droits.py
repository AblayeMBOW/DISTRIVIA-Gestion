"""Gestion : le tableau de bord, l'accueil mobile et les alertes n'affichent chiffre d'affaires, marge, caisse,
crédits et valeur du stock qu'aux employés qui en ont le droit. Base isolée (faux Firebase) ; aucune donnée réelle.
Prouve l'AFFICHAGE, pas un contrôle du serveur."""
import asyncio, sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from harness import *
R = []
def chk(n, ok, d=""): R.append((n, bool(ok))); print("OK  " if ok else "FAIL", n, ("" if ok else d))
MARQ = {  # chiffre : textes présents seulement avec le droit
    "ca": ["CA du mois (livré)", "Répartition du CA par famille", "Top 5 clients (CA)"], "marge": ["Marge brute hors TVA du mois"],
    "caisse": ["Solde de caisse", "Encaissé ce mois", "Encaissé vs Dépensé"], "creances": ["Crédit client en cours", "Relances clients", "À encaisser (", "crédit(s) échu(s)"],
    "prix": ["Valeur du stock (coût)"] }
PROFILS = { "livreur": (["orders_deliver", "logistics"], []), "vendeur": (["orders_create"], ["creances"]),
    "caissier": (["orders_pay", "cash_view"], ["caisse", "creances"]), "superviseur": (["monitoring"], ["ca"]),
    "comptable": (["accounting"], list(MARQ)) }
SEED = r"""async()=>{ const D=n=>{ const d=new Date(); d.setDate(d.getDate()-n); return d.toISOString().slice(0,10); };
  const p={id:nid(),name:'Barquette',family:'Restauration',price:3000,cost:1800,stock:0,alert:60}; S.products.push(p); stockMove(p,50,'creation','','init');
  const c={id:nid(),matricule:nextMatricule(),name:'Boutique Test',dial:'+221',local:'771234567',tier:'detail',remise:0,customPrices:{},created:today(),zone:'Médina',address:'Rue 1'}; S.clients.push(c);
  const O=(q,x)=>{ const o=Object.assign({id:nid(),num:'CMD-'+String(S.orderSeq++).padStart(4,'0'),date:today(),clientId:c.id,payMode:'credit',dueDate:'',lines:[{productId:p.id,qty:q,price:3000,name:p.name}],status:'pending',delivered:false,payments:[],createdBy:'test',tvaApplicable:false},x||{}); S.orders.push(o); return o; };
  const a=O(10,{date:D(45),dueDate:D(20)}); recordShipment(a,{[p.id]:10},'Ablaye'); a.deliveredDate=D(40); a.shipments[0].date=D(40); O(5); await save(); }"""

async def login(g, ident, pw):
    await g.fill("#sl-id", ident); await g.fill("#sl-pass", pw); await g.click("#sl-go"); await g.wait_for_timeout(1800)

async def verifier(g, nom, attendus):
    t = await g.evaluate("()=>{ tab='dash'; render(); return document.getElementById('root').textContent; }")
    vus = [k for k in MARQ if all(m in t for m in MARQ[k])]; partiels = [m for k in MARQ if k not in attendus for m in MARQ[k] if m in t]
    chk(f"{nom} : tableau de bord = {attendus or 'aucun chiffre'}", sorted(vus) == sorted(attendus) and not partiels, f"vus={vus} en trop={partiels}")
    chk(f"{nom} : livraisons et stock restent visibles", "À livrer (1)" in t and "Barquette" in t)
    al = await g.evaluate("()=>{ _alertsCache.at=0; const l=currentAlerts().map(a=>a.cat); openAlerts(); const m=document.getElementById('modal').textContent; closeModal(); return [l, m]; }")
    chk(f"{nom} : alertes d'impayés {'visibles' if 'creances' in attendus else 'masquées'}", ("Encaissement" in al[0]) == ("creances" in attendus) and ("Impayé échu" in al[1]) == ("creances" in attendus) and "Stock" in al[0], str(al[0]))
    m = await g.evaluate("()=>vMobileHomeG()")
    chk(f"{nom} : accueil mobile", ("CA du mois" in m) == ("ca" in attendus) and ("impayés" in m) == ("creances" in attendus) and "stock bas" in m)

async def main():
    serve(); log = Log()
    async with async_playwright() as pw:
        b, ctx = await new_ctx(pw); g = await ctx.new_page(); log.attach(g, "gestion")
        await g.goto(url("gestion")); await owner_login(g)
        if await g.locator("#su-name").count():
            await g.fill("#su-name", "Ablaye"); await g.fill("#su-login", "ablaye"); await g.fill("#su-pass", "test1234"); await g.fill("#su-pass2", "test1234"); await g.click("#su-go"); await g.wait_for_timeout(1500)
        for l, (perms, _) in PROFILS.items():
            await g.evaluate("()=>{ tab='users'; render(); }"); await g.wait_for_timeout(300)
            await g.fill("#u-name", "Test " + l); await g.fill("#u-login", l); await g.fill("#u-pass", l + "2026x")
            for k in perms: await g.check("#perm-" + k)
            await g.click("#u-save"); await g.wait_for_timeout(1300)
        await g.evaluate(SEED)
        await verifier(g, "administrateur", list(MARQ))
        t = await g.evaluate("()=>document.querySelectorAll('.cards .card').length")
        chk("administrateur : les six indicateurs, sans carte ajoutée", t == 6, str(t))
        for l, (_, att) in PROFILS.items():
            await deconnecter(g); await g.wait_for_timeout(600); await login(g, l, l + "2026x")
            chk(f"{l} connecté", await g.evaluate("()=>me()&&me().login") == l)
            await verifier(g, l, att)
        await b.close()
    bad = [x for x in log.items if x[1] == "pageerror"]
    chk("Aucune erreur JavaScript", not bad, str(bad[:3]))
    print(f"\n{sum(1 for _,o in R if o)}/{len(R)} réussis")
asyncio.run(main())
