"""Création de commandes et de devis (24/12/2026) : un seul écran, au clavier, au doigt ou au lecteur.
Client cherché ou ajouté sur place, prix du client, stock réservé par les autres commandes, brouillon gardé sur l'appareil,
passage de commande à devis, modification et reprise d'un devis, droits, téléphone.
Base de test isolée (faux Firebase, politique serveur réelle)."""
import asyncio, sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from harness import *
R = []
def chk(n, ok, d=""): R.append((n, bool(ok))); print("OK  " if ok else "FAIL", n, ("" if ok else d))

SEED = r"""async()=>{
  const P=(name,stock,price,cost,x)=>{ const p=Object.assign({id:nid(),name,family:'Restauration',price,cost,stock:0,alert:1,unit:'pièce'},x||{}); S.products.push(p); if(stock) stockMove(p,stock,'creation','','init'); return p.id; };
  const a=P('Gobelet carton 25 cl',12000,20,9.5,{packs:[{id:'k1',name:'paquet de 50',size:50,price:900},{id:'k2',name:'carton de 1000',size:1000,price:13000}],defPack:'k2',tiers:[{u:'k2',min:3,price:12500}]});
  const z=P('Serviettes blanches',100,1500,900,{sku:'SER-2P'}), f=P('Film étirable',5,8500,6100);
  const C=(name,local,x)=>{ const c=Object.assign({id:nid(),matricule:nextMatricule(),name,type:'Autre',dial:'+221',local,phone:'+221 '+local,tier:'detail',remise:0,customPrices:{},created:today(),zone:'Plateau'},x||{}); S.clients.push(c); return c.id; };
  const t=C('Restaurant Teranga','771112233'), s=C('Grossiste Sandaga','771112244',{remise:10}), m=C('Boulangerie <Médina>','775558899',{creditLimit:10000});
  S.orders.push({id:nid(),num:'CMD-0001',date:today(),clientId:t,payMode:'comptant',dueDate:'',status:'pending',delivered:false,payments:[],createdBy:'test',tvaApplicable:false,lines:[{productId:a,qty:4000,price:12.5,pack:{id:'k2',name:'carton de 1000',size:1000}},{productId:z,qty:10,price:1400}]}); S.orderSeq=2;
  await save(); render(); return {a,z,f,t,s,m};
}"""

async def main():
    serve(); log = Log()
    async with async_playwright() as pw:
        async def ouvrir(mobile=False):
            b, ctx = await new_ctx(pw, mobile); g = await ctx.new_page(); log.attach(g, "mobile" if mobile else "gestion")
            g.on("dialog", lambda d: asyncio.create_task(d.accept()))
            await g.goto(url("gestion")); await owner_login(g)
            if await g.locator("#su-name").count():
                await g.fill("#su-name","Ablaye"); await g.fill("#su-login","ablaye"); await g.fill("#su-pass","test1234"); await g.fill("#su-pass2","test1234"); await g.click("#su-go"); await g.wait_for_timeout(1500)
            return b, g, await g.evaluate(SEED)
        b, g, I = await ouvrir(); E = g.evaluate
        D = lambda x: E(f"()=>{{ const d=vtD(); return {x}; }}")
        async def tab(t): await E(f"()=>{{ closeModal(); exitRecord(); tab='{t}'; render(); }}"); await g.wait_for_timeout(150)
        async def attendre(): await g.wait_for_timeout(1400)
        val = lambda s: g.input_value(s)

        # ----- client et produits au clavier -----
        await tab("orders"); await g.click("#ord-new"); await g.wait_for_timeout(100)
        chk("Aucun client choisi d'avance", await D("d.clientId") is None and await g.locator("#o-clientq").count() == 1)
        await g.fill("#o-addsearch", "serviettes"); await g.press("#o-addsearch", "Enter")
        await g.click("#o-save"); await g.wait_for_timeout(100)
        chk("Sans client : rien n'est enregistré, la recherche du client s'ouvre", await E("()=>S.orders.length") == 1 and await E("()=>document.activeElement.id") == "o-clientq")
        await g.fill("#o-clientq", "77 111 22 44"); chk("Client retrouvé par téléphone", await g.locator("[data-vt-cli]").count() == 1 and "Sandaga" in await g.inner_text("#vt-cdrop"))
        await g.fill("#o-clientq", "medina"); chk("Nom du client affiché tel quel, sans balise", "Boulangerie <Médina>" in await g.inner_text("#vt-cdrop"))
        await g.fill("#o-clientq", "sandaga"); await g.press("#o-clientq", "Enter"); await g.wait_for_timeout(100)
        chk("Client au clavier, ligne au tarif du client", await D("d.clientId") == I["s"] and await val("[data-lprice='0']") == "1350")
        await g.fill("#o-addsearch", "3x gobelet"); await g.press("#o-addsearch", "Enter")
        chk("« 3x gobelet » ajoute 3 cartons, recherche vidée et prête", await val("[data-lqty='1']") == "3" and await val("#o-addsearch") == "" and await E("()=>document.activeElement.id") == "o-addsearch")
        await g.fill("#o-addsearch", "gobelet"); await g.click(f"[data-vt-add='{I['a']}|k1']"); await g.click(f"[data-vt-add='{I['a']}|k1']")
        chk("Format choisi dans la liste, deux appuis rapides = 2 paquets", await val("[data-lqty='2']") == "2" and await D("d.lines[2].pack.size") == 50)
        await g.fill("#o-addsearch", "zzz"); chk("Recherche sans résultat expliquée", "Aucun produit" in await g.inner_text("#vt-pdrop"))
        await g.press("#o-addsearch", "Escape"); await g.fill("#o-addsearch", "")

        # ----- saisie sans perte de curseur, total en direct -----
        await g.fill("[data-lqty='0']", "20")
        chk("Total à jour pendant la frappe, curseur gardé", await E("()=>document.activeElement.dataset.lqty") == "0" and await E("()=>document.querySelector('.vt-sum .tot b').textContent===fmt(quoteTotal(vtD()))") and await D("d.lines[0].qty") == 20)
        for _ in range(3): await g.click("[data-vt-step='0|1']")
        chk("Après une frappe, trois appuis rapides sur + comptent tous", await val("[data-lqty='0']") == "23", await val("[data-lqty='0']"))
        await g.fill("[data-lprice='0']", "800"); await g.press("[data-lprice='0']", "Tab")
        note = await g.inner_text("[data-vt-line='0'] .vt-note")
        chk("Prix saisi à la main signalé, sous le coût d'achat aussi", "saisi à la main" in note and "hors TVA : sous le coût" in note, note)
        await g.click("#o-client"); await g.fill("#o-clientq", "teranga"); await g.press("#o-clientq", "Enter"); await g.wait_for_timeout(100)
        chk("Changer de client garde le prix saisi et recalcule les autres", await val("[data-lprice='0']") == "800" and await val("[data-lprice='1']") == "12500" and await val("[data-lprice='2']") == "900")
        await g.click("[data-vt-tarif='0']"); chk("Le tarif se remet en un appui", await val("[data-lprice='0']") == "1500")

        # ----- stock : les autres commandes à livrer réservent -----
        await g.fill("[data-lqty='1']", "9"); note = await g.inner_text("[data-vt-line='1'] .vt-note")
        chk("Stock réservé compté pendant la saisie (12 000 − 4 000 − 100)", "Stock insuffisant" in note and "Mettre 7" in note, note)
        await g.click("#o-save"); await g.wait_for_timeout(200); chk("Commande au-delà du disponible refusée", await E("()=>S.orders.length") == 1)
        await g.click("[data-vt-fit]"); chk("« Mettre 7 » corrige la ligne", await val("[data-lqty='1']") == "7" and "insuffisant" not in await g.inner_text("#vt-lines"))

        # ----- brouillon -----
        avant = await D("JSON.stringify(d)")
        await g.click("#ord-formclose"); await g.wait_for_timeout(150)
        chk("Fermer garde la saisie et la propose dans la liste", "en cours de saisie" in await g.inner_text(".vt-done.wait") and await E("()=>editeurOuvert()") is False)
        await g.reload(); await g.wait_for_timeout(2500); await owner_login(g); await tab("orders"); await g.click("[data-vt-resume='order']"); await g.wait_for_timeout(150)
        chk("Page rechargée : brouillon identique", await D("JSON.stringify(d)") == avant)
        await E(f"()=>{{ vtClose(); S.products.find(p=>p.id==={I['z']}).unit='lot'; vtNew('order'); }}"); await g.wait_for_timeout(100)
        chk("Unité changée entre-temps : ligne retirée et annoncée", await D("d.lines.length") == 2 and "retiré" in await g.inner_text("#vt-info"))
        await E(f"()=>{{ S.products.find(p=>p.id==={I['z']}).unit='pièce'; }}")

        # ----- crédit et enregistrement -----
        await g.click("[data-vt-pay='credit']"); await g.click("[data-vt-due='15']")
        chk("Crédit : échéance en un appui", await D("d.payMode") == "credit" and await val("#o-due") == await E("()=>vtPlus(15)"))
        total = await D("quoteTotal(d)"); await g.wait_for_timeout(1300); await g.press("#o-due", "Control+Enter"); await attendre()
        o = await E("()=>S.orders[S.orders.length-1]")
        chk("Commande enregistrée une seule fois, montant affiché = montant enregistré", await E("()=>S.orders.length") == 2 and await E("()=>orderTotal(S.orders[1])") == total and o["clientId"] == I["t"] and o["payMode"] == "credit", json.dumps(o))
        chk("Suite proposée : fiche, PDF, WhatsApp ; brouillon effacé", o["num"] in await g.inner_text(".vt-done") and "wa.me/221771112233" in await g.get_attribute(".vt-done a[target]", "href") and await E("()=>vtSaved('order')") is None)

        # ----- client ajouté pendant la vente, limite de crédit annoncée -----
        await g.click("#ord-new"); await g.click("#o-clientq"); await g.fill("#o-clientq", "Chez Awa"); await g.click("#vt-cdrop [data-vt-neu]")
        await g.fill("#vn-local", "77 111 22 33"); chk("Numéro déjà connu : le client existant est proposé", "Restaurant Teranga" in await g.inner_text("#vn-dup"))
        await g.fill("#vn-local", "70 123 45 67"); await g.click("#vn-ok"); await attendre()
        n = await E("()=>S.clients[S.clients.length-1]")
        chk("Client créé et choisi sans quitter la commande", n["name"] == "Chez Awa" and n["local"] == "701234567" and await D("d.clientId") == n["id"])
        await E(f"()=>vtSetClient({I['m']})"); await g.fill("#o-addsearch", "2x film"); await g.press("#o-addsearch", "Enter"); await g.click("[data-vt-pay='credit']")
        chk("Limite de crédit dépassée : dit avant d'enregistrer", "Limite de crédit dépassée" in await g.inner_text("#vt-block"))

        # ----- commande → devis -----
        await g.click("[data-vt-to='quote']"); await g.wait_for_timeout(200)
        chk("La même saisie devient un devis", await E("()=>vtKind()") == "quote" and await D("d.lines.length") == 1 and await D("d.clientId") == I["m"] and await E("()=>vtSaved('order')") is None)
        await g.fill("[data-lqty='0']", "8"); chk("Devis au-delà du stock : simple avertissement", "À réapprovisionner" in await g.inner_text("#vt-lines"))
        await g.click("[data-vt-valid='15']"); await g.click("#q-save"); await attendre()
        q = await E("()=>S.quotes[S.quotes.length-1]")
        chk("Devis enregistré", q["status"] == "en attente" and q["lines"][0]["qty"] == 8 and q["validity"] == await E("()=>vtPlus(15)"))

        # ----- modifier, refaire un devis -----
        await E("()=>{ S.quotes[0].status='accepté'; render(); }"); await g.click(f"[data-qedit='{q['id']}']"); await g.wait_for_timeout(100)
        chk("Devis accepté : le retour en attente est annoncé", "repassera en attente" in await g.inner_text("#vt-block"))
        await g.fill("[data-lqty='0']", "3"); await g.click("#ord-formclose"); await g.wait_for_timeout(100)
        chk("Quitter une modification demande confirmation, le devis est intact", await g.locator("#cf-yes").count() == 1 and await E("()=>S.quotes[0].lines[0].qty") == 8)
        await g.click("#cf-no"); await g.click("#q-save"); await attendre()
        q2 = await E("()=>S.quotes[0]")
        chk("Devis modifié : même numéro, en attente", q2["num"] == q["num"] and q2["lines"][0]["qty"] == 3 and q2["status"] == "en attente" and await E("()=>S.quotes.length") == 1)
        await E(f"()=>{{ S.products.find(p=>p.id==={I['f']}).price=9000; }}"); await g.click(f"[data-qredo='{q['id']}']"); await g.wait_for_timeout(150)
        chk("Refaire : mêmes articles, prix du jour", await val("[data-lprice='0']") == "9000" and "prix du jour" in await g.inner_text("#vt-info"))
        await E("()=>{ vtForget('quote'); quoteDraft=null; quoteFormOpen=false; S.quotes[0].status='converti'; startEditQuote(S.quotes[0].id); }")
        chk("Devis converti : plus modifiable", await E("()=>!editeurOuvert()"))

        # ----- devis demandé sur le Portail -----
        await E(f"()=>{{ webDevis=[{{_id:'w1',ref:'DW-1',status:'processed',localQuoteNum:S.quotes[0].num}}]; S.quotes[0].status='en attente'; window.__env=[]; const u=FB.updateDoc; FB.updateDoc=(c,i,v)=>{{ __env.push([c,i,v]); return Promise.resolve(); }}; startEditQuote(S.quotes[0].id); }}")
        await g.fill("[data-lqty='0']", "2"); await g.click("#q-save"); await attendre()
        env = await E("()=>__env.filter(x=>x[0]==='portal_devis')")
        chk("Devis du Portail modifié : le client reçoit la nouvelle version", len(env) == 1 and env[0][1] == "w1" and env[0][2]["quoteLines"][0]["qty"] == 2, json.dumps(env))
        await E("()=>{ webDevis[0].status='accepted'; startEditQuote(S.quotes[0].id); }"); chk("Déjà commandé par le client : devis non modifiable", await E("()=>!editeurOuvert()"))

        # ----- promotion venue du Portail : gardée dans l'écran -----
        await E(f"()=>{{ const c=clientById({I['t']}); quoteDraft=Object.assign(vtFresh('quote',c.id),{{ lines:[newLine(S.products.find(p=>p.id==={I['z']}),c,null,2,20)], webDevisId:'w2', webDevisRef:'DW-2' }}); editQuote=null; vtReset(); quoteFormOpen=true; tab='quotes'; render(); }}")
        await g.click("[data-vt-step='0|1']"); note = await g.inner_text("#vt-lines")
        chk("Promotion du Portail : prix gardé, expliqué, pas pris pour un prix à la main", await val("[data-lprice='0']") == "1200" and "Promotion du Portail" in note and "saisi à la main" not in note, note)
        await E(f"()=>{{ vtSetClient({I['s']}); vtSetClient({I['t']}); }}"); chk("Promotion gardée quand on change de client", await val("[data-lprice='0']") == "1200" and await D("d.lines[0].promo") == 20)
        await E("()=>{ vtForget('quote'); quoteDraft=null; quoteFormOpen=false; render(); }")

        # ----- lecteur de codes, droits -----
        await E(f"()=>{{ S.products.find(p=>p.id==={I['f']}).barcode='3017620422003'; vtNew('quote'); openScan('order'); }}"); await g.fill("#scan-code", "3017620422003"); await g.press("#scan-code", "Enter"); await until(lambda: D("d.lines.length"), 4000)
        chk("Le lecteur remplit aussi un devis", await D("d.lines.length") == 1, await E("()=>JSON.stringify([vtD(), el('scanlayer').innerText.slice(0,300)])")); await E("()=>{ scanClose(); vtForget('quote'); quoteDraft=null; quoteFormOpen=false; render(); }")
        await E("()=>{ window.__r=me().role; me().role='employee'; me().perms={orders_deliver:true}; tab='orders'; orderFormOpen=true; draft=null; render(); }")
        chk("Sans le droit : pas d'écran de création", await g.locator(".vt").count() == 0 and await g.locator("#ord-new").count() == 0)
        await b.close()

        # ----- téléphone -----
        b, g, I = await ouvrir(True); E = g.evaluate
        await E("()=>{ tab='orders'; render(); }"); await g.click("#ord-new"); await g.click("#o-clientq"); await g.click(f"[data-vt-cli='{I['t']}']")
        await g.click("#vt-again"); await g.wait_for_timeout(150)
        chk("Téléphone : dernière commande reprise aux prix du jour", await E("()=>JSON.stringify(draft.lines.map(l=>[l.qty,lineUP(l)]))") == "[[4000,12500],[10,1500]]", await E("()=>JSON.stringify(draft.lines)"))
        m = await E("()=>{ const W=innerWidth, r=[...document.querySelectorAll('.vt *')].filter(x=>!x.closest('#vt-usual')).filter(x=>{ const b=x.getBoundingClientRect(); return b.width && b.right>W+1; }).length, q=document.querySelector('.vt-qty button').getBoundingClientRect(), b=document.getElementById('vt-go2').getBoundingClientRect(); return [document.documentElement.scrollWidth<=W, r, q.height, b.bottom<=innerHeight-60]; }")
        chk("Téléphone : rien ne déborde, boutons de 44 px, total toujours visible", m[0] and m[1] == 0 and m[2] >= 43.5 and m[3], json.dumps(m))
        await g.click("#vt-go2"); await attendre(); chk("Téléphone : commande enregistrée depuis la barre du bas", await E("()=>S.orders.length") == 2)
        await g.click("#ord-new"); await g.click("#mg-back"); chk("Téléphone : retour ferme la saisie et reste dans Commandes", await E("()=>tab==='orders' && !editeurOuvert()"))
        await b.close()
    err = [x for x in log.items if x[1] == "pageerror"]
    chk("Aucune erreur dans la page", not err, str(err[:3]))
    ko = [n for n, ok in R if not ok]; print(f"\n{len(R)-len(ko)}/{len(R)} vérifications réussies"); sys.exit(1 if ko else 0)
asyncio.run(main())
