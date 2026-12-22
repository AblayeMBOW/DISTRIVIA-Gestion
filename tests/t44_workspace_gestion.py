"""P1-3 — Workspace ↔ Gestion, une seule source :
- note de frais : demandée et approuvée dans le Workspace, remboursée à la Caisse de Gestion (dépense liée, une seule fois),
  et le Workspace affiche « Remboursée » en lisant Gestion ;
- livraisons : le Workspace lit les commandes de Gestion (états P1-1, livreur, partielles) et suit leurs changements ;
- relances : reliées aux fiches clients de Gestion, créances à relancer proposées d'après Gestion.
Base isolée (faux Firebase, politique serveur réelle) ; aucune donnée réelle."""
import asyncio, sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from harness import *
R = []
NB = lambda t: (t or "").replace("\u202f", " ").replace("\xa0", " ")
def chk(n, ok, d=""): R.append((n, bool(ok))); print("OK  " if ok else "FAIL", n, ("" if ok else d))

async def ws_login(w, login, pw):
    await w.evaluate("()=>{ try{ logout(); }catch(e){} }"); await w.wait_for_timeout(500)
    await w.goto(url("workspace")); await w.wait_for_timeout(1500)
    if await w.locator("#lg-login").count():
        await w.fill("#lg-login", login); await w.fill("#lg-pass", pw); await w.click("#lg-go"); await w.wait_for_timeout(2000)
    return await w.evaluate("()=>session && session.login")

SEED = r"""async()=>{
  const p={id:nid(),name:'Barquette alu',family:'Restauration',price:3000,cost:1800,stock:0,alert:1}; S.products.push(p); stockMove(p,50,'creation','','init');
  const C=(name)=>{ const c={id:nid(),matricule:nextMatricule(),name,dial:'+221',local:'77'+String(Math.floor(Math.random()*1e7)).padStart(7,'0'),tier:'detail',remise:0,customPrices:{},created:today(),zone:'Médina',address:'Rue 11'}; S.clients.push(c); return c; };
  const k=C('Boutique Keur Massar'), r=C('Restaurant Ndar');
  const D=n=>{ const d=new Date(); d.setDate(d.getDate()-n); return d.toISOString().slice(0,10); };
  const O=(c,q,extra)=>{ const o=Object.assign({id:nid(),num:'CMD-'+String(S.orderSeq++).padStart(4,'0'),date:today(),clientId:c.id,payMode:'credit',dueDate:'',lines:[{productId:p.id,qty:q,price:3000,name:p.name}],status:'pending',delivered:false,payments:[],createdBy:'test',tvaApplicable:false},extra||{}); S.orders.push(o); return o; };
  const old=O(k,10,{date:D(12)}); const sh=recordShipment(old,{[p.id]:10},'Ablaye'); old.deliveredDate=D(10); old.shipments[0].date=D(10);
  const part=O(r,5); recordShipment(part,{[p.id]:2},'Ablaye');
  const todo=O(r,3);
  await save();
  return {k:k.id, r:r.id, old:old.id, part:part.id, todo:todo.id, oldNum:old.num, partNum:part.num, todoNum:todo.num};
}"""

async def main():
    serve(); log = Log()
    async with async_playwright() as pw:
        b, ctx = await new_ctx(pw)
        g = await ctx.new_page(); log.attach(g, "gestion")
        await g.goto(url("gestion")); await owner_login(g)
        if await g.locator("#su-name").count():
            await g.fill("#su-name", "Ablaye"); await g.fill("#su-login", "ablaye"); await g.fill("#su-pass", "test1234"); await g.fill("#su-pass2", "test1234"); await g.click("#su-go"); await g.wait_for_timeout(1500)
        await g.evaluate("()=>{ tab='users'; render(); }"); await g.wait_for_timeout(400)
        await g.fill("#u-name", "Moussa Ndiaye"); await g.fill("#u-login", "moussa"); await g.fill("#u-pass", "moussa2026x"); await g.click("#u-save"); await g.wait_for_timeout(1500)
        ids = await g.evaluate(SEED)
        chk("Gestion : clients, commande livrée il y a 10 jours (impayée), commande livrée en partie, commande à préparer", bool(ids.get("part")), json.dumps(ids))

        await g.click("#logout"); await g.wait_for_timeout(800)
        # ---------- Workspace : livraisons lues dans Gestion ----------
        w = await ctx.new_page(); log.attach(w, "workspace")
        who = await ws_login(w, "moussa", "moussa2026x")
        chk("Moussa connecté au Workspace", who == "moussa", str(who))
        await w.evaluate("async()=>{ await loadGestion(); view='deliveries'; render(); }"); await w.wait_for_timeout(700)
        txt = NB(await w.evaluate("()=>document.getElementById('content').textContent"))
        chk("Livraisons : la commande à préparer de Gestion apparaît (« À préparer »)", ids["todoNum"] in txt and "À préparer" in txt, txt[:300])
        chk("Livraisons : la commande livrée en partie apparaît avec 2/5 et le livreur", ids["partNum"] in txt and "Livrée en partie 2/5" in txt and "Ablaye" in txt, txt[:400])
        chk("Livraisons : plus de bouton « Nouvelle livraison » (une seule source)", await w.locator("#dlv-new").count() == 0)

        # ---------- note de frais : demande ----------
        await w.evaluate("()=>{ view='expenses'; render(); }"); await w.wait_for_timeout(500)
        await w.click("#exp-new"); await w.wait_for_timeout(500)
        await w.fill("#ex-amount", "12500"); await w.select_option("#ex-cat", "Carburant"); await w.fill("#ex-desc", "Gasoil livraison Pikine")
        await w.click("#ex-save"); await w.wait_for_timeout(1200)
        n = await w.evaluate("()=>wsExpenses.filter(e=>e.status==='pending').length")
        chk("Workspace : note de frais de 12 500 F demandée (en attente)", n == 1, str(n))

        # ---------- approbation par l'administrateur ----------
        who = await ws_login(w, OWNER, "proprio123")
        await w.evaluate("()=>{ view='expenses'; expFilter='all'; render(); }"); await w.wait_for_timeout(600)
        await w.locator("[data-expok]").first.click(); await w.wait_for_timeout(1200)
        st = await w.evaluate("()=>wsExpenses.map(e=>e.status)")
        chk("Workspace : note approuvée par l'administrateur", st == ["approved"], str(st))
        t = NB(await w.evaluate("()=>document.getElementById('content').textContent"))
        chk("Workspace : la note indique « À rembourser à la Caisse (Gestion) »", "À rembourser à la Caisse" in t)

        # ---------- relances reliées à Gestion ----------
        await w.evaluate("async()=>{ await loadGestion(); view='crm'; render(); }"); await w.wait_for_timeout(600)
        t = NB(await w.evaluate("()=>document.getElementById('content').textContent"))
        chk("Relances : « Créances à relancer » propose Boutique Keur Massar (30 000 F sur du livré)", "Créances à relancer" in t and "Boutique Keur Massar" in t and "30 000" in t, t[:400])
        chk("Relances : la commande livrée en partie (dû 6 000 F, livrée aujourd'hui) n'est pas encore proposée", "Restaurant Ndar" not in t.split("Créances à relancer")[1].split("Aucune relance")[0] if "Créances à relancer" in t else False)
        await w.locator("[data-crmsg]").first.click(); await w.wait_for_timeout(400)
        chk("Relance préremplie : client, téléphone, note de créance", (await w.input_value("#crm-client")) == "Boutique Keur Massar" and (await w.input_value("#crm-phone")).startswith("+221") and "30 000" in NB(await w.input_value("#crm-note")))
        await w.click("#crm-save"); await w.wait_for_timeout(1000)
        c = await w.evaluate("()=>crmList().map(c=>({client:c.client, clientId:c.clientId}))")
        chk("Relance enregistrée et reliée à la fiche client de Gestion (clientId)", c == [{"client": "Boutique Keur Massar", "clientId": ids["k"]}], json.dumps(c))
        await w.evaluate("()=>render()"); await w.wait_for_timeout(300)
        t = NB(await w.evaluate("()=>document.getElementById('content').textContent"))
        chk("Relance : la carte affiche « Doit 30 000 F » lu dans Gestion, et la suggestion disparaît", "Doit 30 000 F" in t and "Créer la relance" not in t, t[:400])

        # ---------- Gestion : remboursement à la Caisse ----------
        await g.goto(url("gestion")); await owner_login(g)
        await g.evaluate("()=>{ tab='cash'; render(); }"); await g.wait_for_timeout(1500)
        await g.evaluate("()=>render()"); await g.wait_for_timeout(500)
        chk("Gestion Caisse : « Notes de frais à rembourser » liste la note de Moussa (12 500 F)", await g.locator("[data-wsreimb]").count() == 1 and "Moussa" in await g.evaluate("()=>document.body.textContent"))
        before = await g.evaluate("()=>S.expenses.length")
        await g.locator("[data-wsreimb]").first.click(); await g.wait_for_timeout(500)
        if await g.locator("#co-float").count():
            await g.fill("#co-float", "50000"); await g.click("#co-ok"); await g.wait_for_timeout(900)
            if not await g.locator("#ox-amt").count():
                await g.locator("[data-wsreimb]").first.click(); await g.wait_for_timeout(500)
        a = await g.evaluate("()=>({ amt:document.getElementById('ox-amt').value, ro:document.getElementById('ox-amt').readOnly, lbl:document.getElementById('ox-lbl').value, title:document.querySelector('#modal h3').textContent })")
        chk("Remboursement prérempli : 12 500 F verrouillés, libellé de la note", a["amt"] == "12500" and a["ro"] and "Moussa" in a["lbl"] and "Remboursement" in a["title"], json.dumps(a))
        await g.click("#ox-ok"); await g.wait_for_timeout(1200)
        e = await g.evaluate("()=>S.expenses.filter(x=>x.wsId!=null).map(x=>({amount:x.amount, cat:x.category, method:x.method, emp:x.wsEmployee}))")
        chk("Dépense écrite dans Gestion, liée à la note (Transport / carburant, 12 500 F, Espèces)", len(e) == 1 and e[0]["amount"] == 12500 and e[0]["cat"] == "Transport / carburant" and e[0]["method"] == "Espèces", json.dumps(e))
        chk("La note n'est plus « à rembourser » dans la Caisse", await g.locator("[data-wsreimb]").count() == 0)
        await g.evaluate("()=>{ const e=wsApprovedExpenses[0]; if(e) openCashOut({ws:e}); }"); await g.wait_for_timeout(400)
        if await g.locator("#ox-ok").count(): await g.click("#ox-ok"); await g.wait_for_timeout(800)
        chk("Deuxième remboursement de la même note : refusé", await g.evaluate("()=>S.expenses.filter(x=>x.wsId!=null).length") == 1)
        sorties = await g.evaluate("()=>{ const s=cashSession(); return cashTotals(sessionMovements(s.openedAt,null), s.openingFloat).sorties; }")
        chk("La sortie de caisse compte 12 500 F (une fois)", sorties == 12500, str(sorties))

        # ---------- le Workspace lit le remboursement et suit les changements de Gestion ----------
        await g.evaluate(f"async()=>{{ const o=S.orders.find(o=>o.id==={ids['todo']}); dlvLog(o,'preparee',{{driver:'Ablaye'}}); await save(); }}"); await g.wait_for_timeout(800)
        await w.evaluate("()=>{ view='expenses'; render(); }"); await w.wait_for_timeout(5000)
        t = NB(await w.evaluate("()=>document.getElementById('content').textContent"))
        chk("Workspace : la note affiche « Remboursée le … (Espèces) », lu dans Gestion sans recharger la page", "Remboursée le" in t and "Espèces" in t, t[:300])
        await w.evaluate("()=>{ view='deliveries'; render(); }"); await w.wait_for_timeout(400)
        cols = await w.evaluate("()=>[...document.querySelectorAll('.kcol')].map(c=>[c.querySelector('h4').textContent.trim(), c.textContent])")
        prep = next((c for h, c in cols if h.startswith("Préparées")), "")
        chk("Workspace : la commande préparée dans Gestion passe en « Préparées »", ids["todoNum"] in prep, json.dumps([h for h, _ in cols]))

        # ---------- deux postes remboursent la même note en même temps ----------
        mr = await g.evaluate(r"""()=>{
          const base={ seq:10, orders:[], expenses:[], logs:[] }, clone=x=>JSON.parse(JSON.stringify(x));
          const loc=clone(base), rem=clone(base);
          rem.expenses.push({id:501,label:'Note',category:'Autre',amount:9000,method:'Espèces',wsId:'ws-77',wsEmployee:'Moussa'});
          loc.expenses.push({id:401,label:'Note',category:'Autre',amount:9000,method:'Espèces',wsId:'ws-77',wsEmployee:'Moussa'});
          loc.expenses.push({id:402,label:'Carburant',category:'Autre',amount:3000,method:'Espèces'});
          const m=DistriviaMerge.mergeStates(base,loc,rem);
          return { ids:m.state.expenses.map(e=>e.id).sort(), kinds:m.rejectedPayments.map(r=>r.kind) };
        }""")
        chk("Deux postes : la note n'est remboursée qu'une fois, l'autre sortie de caisse est gardée", mr["ids"] == [402, 501] and mr["kinds"] == ["wsexp"], json.dumps(mr))
        await b.close()
    bad = [x for x in log.items if x[1] == "pageerror"]
    chk("Aucune erreur JavaScript", not bad, str(bad[:3]))
    print(f"\n{sum(1 for _,o in R if o)}/{len(R)} réussis")

asyncio.run(main())
