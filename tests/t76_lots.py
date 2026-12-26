"""Lots et dates de péremption : choix des produits, stock déjà présent, réception, premier périmé premier sorti, préparation, remise, bon,
caisse, retour, correction, annulation, inventaire, transfert, blocage et rappel, alertes, unité changée, deux postes, téléphone.
DISTRIVIA_SHOTS=dossier pour les captures."""
import asyncio, sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from harness import *
SHOTS = os.environ.get("DISTRIVIA_SHOTS"); R = []
def chk(n, ok, d=""): R.append((n, bool(ok))); print("OK  " if ok else "FAIL", n, ("" if ok else str(d)[:900]), flush=True)

SEED = r"""async()=>{
  const P=(name,family,stock,cost,price,x)=>{ const p=Object.assign({id:nid(),name,family,price,cost,stock:0,alert:1,unit:'boîte'},x||{}); S.products.push(p); if(stock) stockMove(p,stock,'creation','','init'); return p.id; };
  S.products=[]; S.stockMoves=[];
  const g=P('Gants nitrile bleus','Médical',50,2000,3500), l=P('Lingettes désinfectantes','Hygiène & entretien',0,1000,2000), b=P('Gobelets carton','Restauration & take-away',100,10,30,{unit:'pièce'});
  const f={id:nid(),name:'Shenzhen Pack',zone:'Chine',contact:'',cat:'',delay:30,terms:''}; S.suppliers.push(f);
  const C=(name,phone,x)=>{ const c=Object.assign({id:nid(),name,type:'Entreprise',zone:'Plateau',phone,created:today()},x||{}); S.clients.push(c); return c.id; };
  const c1=C('Clinique Baobab','+221 77 000 00 01'), c2=C('Restaurant Le Quai','+221 77 000 00 02');
  await save(); render(); return {g,l,b,f:f.id,c1,c2}; }"""

async def main():
    serve(); log = Log()
    async with async_playwright() as pw:
        br, ctx = await new_ctx(pw, un_processus=True); g = await ctx.new_page(); log.attach(g, "gestion"); g.set_default_timeout(6000); E = g.evaluate
        g.on("pageerror", lambda e: os.environ.get("DISTRIVIA_TRACE") and print("ERREUR", (getattr(e,"stack",None) or str(e))[:500], flush=True))
        g.on("dialog", lambda d: asyncio.create_task(d.accept()))
        await g.goto(url("gestion")); await owner_login(g)
        if await g.locator("#su-name").count():
            await g.fill("#su-name","Ablaye"); await g.fill("#su-login","ablaye"); await g.fill("#su-pass","test1234"); await g.fill("#su-pass2","test1234"); await g.click("#su-go"); await g.wait_for_timeout(1500)
        I = await E(SEED); G, L, B, C1, C2 = I["g"], I["l"], I["b"], I["c1"], I["c2"]
        await E("""()=>{ window.D=n=>{ const d=new Date(today()); d.setUTCDate(d.getUTCDate()+n); return d.toISOString().slice(0,10); }; window.P=i=>S.products.find(p=>p.id===i);
          window.lots=i=>{ const p=P(i), E=LOT.etat(p), r={}; E.lots.forEach(l=>{ if(l.q) r[l.id]=l.q; }); if(E.sansTotal) r['-']=E.sansTotal; return r; };
          window.somme=i=>S.stockMoves.filter(m=>m.productId===i).reduce((a,m)=>a+m.qty,0);
          window.cmd=async(c,L)=>{ const o={id:nid(),num:'CMD-'+String(S.orderSeq++).padStart(4,'0'),date:today(),clientId:c,payMode:'comptant',lines:L.map(([p,q])=>({productId:p,qty:q,price:P(p).price})),status:'pending',delivered:false,payments:[],createdBy:'test'}; S.orders.push(o); await save(); render(); return o.id; };
          window.O=i=>S.orders.find(o=>o.id===i); }""")
        async def w(ms=700): await g.wait_for_timeout(ms)
        txt = lambda s="#root": g.inner_text(s)
        lots = lambda i: E("i=>lots(i)", i)
        async def tab(t): await E(f"()=>{{ closeModal(); if(route) exitRecord(); LOTV.etat.vue=''; tab='{t}'; render(); }}"); await w(200)
        async def shot(n, p=None):
            if SHOTS: await (p or g).wait_for_timeout(2200); await (p or g).screenshot(path=os.path.join(SHOTS, n + ".png"))
        D = lambda n: E("n=>D(n)", n)
        fr = lambda iso: "/".join(reversed(iso.split("-")))

        # ----- règles de saisie -----
        r = await E(r"""()=>[LOT.lireDate('06/2028'),LOT.lireDate('062028'),LOT.lireDate('02/28'),LOT.lireDate('15/06/2028'),LOT.lireDate('31/02/2028'),LOT.lireDate('13/2028'),LOT.lireDate('abc'),
          LOT.lireGS1('(01)06121234567892(17)280600(10)gn 24-05'), LOT.lireGS1(']d201061212345678921728061510GN2405\x1d211234'), LOT.lireGS1('6121234567892'), LOT.lireGS1('0106121234567892'), LOT.norme(' gn 2405-a|"<b> ')]""")
        chk("Dates : mois seul = dernier jour, chiffres seuls, dates impossibles refusées", r[:7] == ["2028-06-30", "2028-06-30", "2028-02-29", "2028-06-15", None, None, None], r[:7])
        chk("Code GS1 : lot et date, jour 00, séparateur, codes ordinaires ignorés", r[7]["lot"] == "GN24-05" and r[7]["exp"] == "2028-06-30" and r[8]["lot"] == "GN2405" and r[8]["exp"] == "2028-06-15" and r[9] is None and r[10] is None and r[11] == "GN2405-AB", r[7:])

        # ----- rien ne change sans suivi ; choix des produits -----
        await tab("products"); t = await txt()
        chk("Proposition : deux produits, rien n'est suivi d'office", "Suivre les lots" in t and "2 produits" in t and await E("()=>S.products.every(p=>!p.track)"), t[:400])
        await g.click("[data-lot='choisir']"); await w(200)
        chk("Choix : gants et lingettes proposés, gobelets non", [await g.input_value(f"#lc-{i}") for i in (G, L, B)] == ["date", "date", ""]); await shot("choisir")
        await g.click("[data-lot='choisirok']"); await w(900)
        chk("Le stock déjà présent est listé « sans lot » et reste vendable", "50 boîtes sans lot" in await txt("#lot-v") and await E("i=>availableQty(P(i))", G) == 50, await txt("#lot-v"))
        await shot("sans-lot")
        await g.click(f"[data-lot='donner:{G}']"); await w(200); await g.fill("#dn-q", "20"); await g.fill("[data-lot-c]", "gn 01"); await g.fill("[data-lot-x]", fr(await D(40)))
        chk("Date proche : prévenu pendant la saisie", "40 jours seulement" in await txt("#lot-dn"), await txt("#lot-dn"))
        await g.click("[data-lot='dnok']"); await w(900)
        chk("Lot noté : le total ne bouge pas", await lots(G) == {"GN01": 20, "-": 30} and await E("i=>P(i).stock===50&&somme(i)===50", G), await lots(G))

        # ----- réception d'achat -----
        await E("""async([f,g,l,b])=>{ const p={id:nid(),num:'ACH-0001',supplierId:f,date:today(),status:'En transit',lines:[{k:'a',productId:g,qty:100,cost:2000},{k:'b',productId:l,qty:40,cost:1000},{k:'c',productId:b,qty:10,cost:10}],fees:[],amount:240100,received:false,stockApplied:false}; S.purchases.push(p); await save(); ACHV.recevoir(p.id); }""", [I["f"], G, L, B]); await w(200)
        chk("Réception : lot demandé pour les produits suivis seulement", await g.locator("#ach-rc .lot-s").count() == 2)
        s = g.locator("#ach-rc .lot-s"); await s.nth(0).locator("[data-lot='ajouter:%s']" % await s.nth(0).get_attribute("data-lot-ed")).click(); await w(100)
        q = s.nth(0).locator("[data-lot-q]"); await q.nth(0).fill("60"); await q.nth(1).fill("30")
        x = s.nth(0).locator("[data-lot-x]"); c = s.nth(0).locator("[data-lot-c]")
        await c.nth(0).fill("GN02"); await x.nth(0).fill(fr(await D(400))); await c.nth(1).fill("GN03"); await x.nth(1).fill(fr(await D(-3)))
        chk("Marchandise périmée refusée à l'arrivée", "ne l'acceptez pas" in await s.nth(0).inner_text(), await s.nth(0).inner_text())
        await g.click("#rc-ok"); await w(300); chk("Rien n'entre tant que c'est faux", await E("i=>P(i).stock", G) == 50)
        await c.nth(1).fill("GN01"); await x.nth(1).fill(fr(await D(90))); chk("Même lot, autre date : signalé", "déjà noté avec la date" in await s.nth(0).inner_text(), await s.nth(0).inner_text())
        await c.nth(1).fill("GN03"); await x.nth(1).fill(fr(await D(200))); chk("Répartition incomplète signalée", "90 boîtes sur 100 boîtes répartis" in await s.nth(0).inner_text(), await s.nth(0).inner_text())
        await q.nth(1).fill("40")
        await s.nth(1).locator("[data-lot-c]").fill("(01)06121234567892(17)" + (await D(300)).replace("-", "")[2:] + "(10)LD9"); await s.nth(1).locator("[data-lot-c]").press("Enter"); await w(150)
        chk("Code du carton lu : lot et date remplis", await s.nth(1).locator("[data-lot-c]").input_value() == "LD9" and await s.nth(1).locator("[data-lot-x]").input_value() == fr(await D(300)))
        await shot("reception"); await w(1300); await g.click("#rc-ok"); await w(1000)
        chk("Reçu lot par lot", await lots(G) == {"GN01": 20, "GN03": 40, "GN02": 60, "-": 30} and await lots(L) == {"LD9": 40} and await E("i=>P(i).stock", B) == 110, [await lots(G), await lots(L)])
        r = await E("()=>S.purchases[0].receipts[0].lines.map(l=>l.lots)"); chk("La réception garde ses lots", r[0] == [{"lot": "GN02", "exp": await D(400), "qty": 60}, {"lot": "GN03", "exp": await D(200), "qty": 40}] and r[2] is None, r)
        chk("Coût moyen inchangé par les lots", await E("i=>P(i).cost", G) == 2000)

        # ----- ordre de sortie -----
        r = await E("i=>LOT.proposer(P(i),100,{min:30})", G); chk("Premier périmé premier sorti, sans lot en dernier", [[k["lot"], k["qty"]] for k in r["picks"]] == [["GN01", 20], ["GN03", 40], ["GN02", 40]] and r["manque"] == 0, r)
        r = await E("i=>LOT.proposer(P(i),130,{min:60})", G); chk("Lot trop court pour le client : écarté, puis le sans lot", [[k["lot"], k["qty"]] for k in r["picks"]] == [["GN03", 40], ["GN02", 60], ["", 30]] and r["courts"] == 20, r)
        o = await E("([c,g,b])=>cmd(c,[[g,25],[b,5]])", [C2, G, B]); await E("i=>openGuide(i)", o); await w(300)
        while "Gants" not in await txt("#scan-body .gd-name"): await g.click("[data-gd='all']"); await w(600)
        t = await txt("#scan-body"); chk("Préparation : le lot à prendre est affiché", "GN01" in t and "GN03" in t and fr(await D(40)) in t, t); await shot("preparation")
        await g.click("#scan-body [data-lot^='pchanger']"); await w(150); await g.locator("[data-lot-pk]").nth(1).select_option("GN02|principal"); await w(200); await shot("preparation-choix")
        await w(500); await g.click("[data-gd='all']"); await w(600)
        while await g.locator("[data-gd='all']").count(): await g.click("[data-gd='all']"); await w(600)
        await g.click("[data-sc='ok']"); await w(900); r = await E("i=>prepOf(O(i)).lots", o)
        chk("Préparation enregistrée avec le lot choisi à la main", [[k["lot"], k["qty"]] for k in r[str(G)]] == [["GN01", 20], ["GN02", 5]] and list(r) == [str(G)], r)
        o2 = await E("([c,g])=>cmd(c,[[g,10]])", [C2, G]); r = await E("([i,o])=>LOT.proposer(P(i),10,{min:30,sauf:o})", [G, o2]); chk("Un lot déjà mis de côté n'est pas proposé à la commande suivante", r["picks"][0]["lot"] == "GN03", r)

        # ----- remise -----
        await E("i=>openDelivery(i)", o); await w(250); t = await txt("#modal"); chk("Remise : reprend les lots préparés", "GN01" in t and "GN02" in t and "GN03" not in t, t); await shot("remise")
        chk("Bon imprimé avant le départ : lots préparés", await E("""i=>{ const T=[]; const d={}; ['setFont','setFontSize','setTextColor','addPage'].forEach(k=>d[k]=()=>{}); d.text=t=>T.push(t); LOTV.surBon(d,O(i),60,210); return T.join('|'); }""", o) == "Lots et dates de péremption|Gants nitrile bleus|Lot GN01|péremption " + fr(await D(40)) + "|20|Gants nitrile bleus|Lot GN02|péremption " + fr(await D(400)) + "|5")
        await remettre(g); await w(1000); chk("Remise : les bons lots sortent", await lots(G) == {"GN03": 40, "GN02": 55, "-": 30} and await E("i=>P(i).stock", G) == 125 and await E("i=>O(i).delivered", o), await lots(G))
        r = await E("([i,p])=>S.stockMoves.filter(m=>m.shipId===O(i).shipments[0].id&&m.productId===p).map(m=>[m.lot,m.qty,m.orderId===i])", [o, G]); chk("Chaque mouvement porte son lot et sa commande", sorted(r) == [["GN01", -20, True], ["GN02", -5, True]], r)
        await E("async([c])=>{ S.clients.find(x=>x.id===c).lotMin=250; await save(); }", [C1]); o3 = await E("([c,g])=>cmd(c,[[g,60]])", [C1, G]); await E("i=>openDelivery(i)", o3); await w(250); t = await txt("[data-lot-dl]")
        chk("Client exigeant : son minimum est respecté, puis le sans lot", "GN02" in t and "GN03" not in t and "Sans lot" in t, t)
        await g.click("[data-lot^='pchanger']"); await w(100); await g.locator("[data-lot-pk]").nth(1).select_option("GN03|principal"); await w(100); chk("Choix hors règle : prévenu, pas bloqué", "au moins 250 jours" in await txt("[data-lot-dl]"), await txt("[data-lot-dl]"))
        await g.locator("[data-lot-pq]").nth(1).fill("2"); await g.locator("[data-lot-pq]").nth(1).dispatch_event("change"); await w(100); await g.click("#dl-ok"); await w(200)
        chk("Lots incomplets : remise refusée", await g.locator("#mt-motif").count() == 0 and "57 boîtes choisi(s) sur 60 boîtes" in await txt("[data-lot-dl]"), await txt("[data-lot-dl]"))
        await w(1300); await g.click("[data-lot^='pfin']"); await w(100); await remettre(g); await w(1000); chk("Remise au client exigeant", await lots(G) == {"GN03": 40, "-": 25}, await lots(G))

        # ----- retour, correction, annulation -----
        await E("i=>openReturn(i)", o); await w(200); i = await E("([i,p])=>O(i).lines.findIndex(l=>l.productId===p)", [o, G]); await g.fill(f"[data-rti='{i}']", "3"); await g.fill("#rt-reason", "Boîtes en trop"); await g.click("#rt-ok"); await w(300)
        chk("Retour : le lot rapporté est demandé", await E("i=>!(O(i).returns||[]).length", o)); await g.select_option(f"[data-rt-lot='{i}']", "GN02"); await shot("retour"); await w(1300); await g.click("#rt-ok"); await w(900)
        if await g.locator("#confirm .btn.b").count(): await g.locator("#confirm .btn.b").click(); await w(900)
        chk("Retour remis dans son lot d'origine", await lots(G) == {"GN03": 40, "GN02": 3, "-": 25} and await E("i=>O(i).returns[0].lines[0].lot", o) == "GN02", await lots(G))
        r = await E("i=>LOT.clients(P(i),'GN02').map(x=>[x.c.name,x.qtes[0].q])", G); chk("Rappel : quantités chez chaque client, retour déduit", sorted(r) == [["Clinique Baobab", 55], ["Restaurant Le Quai", 2]], r)
        o4 = await E("""async([c,g])=>{ const i=await cmd(c,[[g,10]]); recordShipment(O(i),{[g]:10},'',{noProof:'test'},{[g]:[{lot:'',wh:'principal',qty:10}]}); await save(); return i; }""", [C2, G]); av = await lots(G)
        await E("i=>{ startEditOrder(i); draft.lines[0].qty=12; render(); }", o4); await w(300); await g.click("#o-save"); await w(1200); r = await E("([i,p])=>LOT.sortis(O(i),P(p)).map(k=>[k.lot,k.qty]).sort()", [o4, G])
        chk("Correction : ce que le client a déjà reste chez lui, seul l'ajout suit la règle", av == {"GN03": 40, "GN02": 3, "-": 15} and await lots(G) == {"GN03": 38, "GN02": 3, "-": 15} and r == [["", 10], ["GN03", 2]], [av, await lots(G), r])
        await E("i=>cancelOrderWithReason(i)", o4); await w(1300); await g.click("#co-ok"); await w(1000); chk("Annulation : chaque unité revient dans son lot", await lots(G) == {"GN03": 40, "GN02": 3, "-": 25} and await E("i=>P(i).stock===somme(i)", G), await lots(G))

        # ----- caisse -----
        r = await E("""async([c,l])=>{ const n=S.orders.length; posState={clientId:c,lines:[{productId:l,qty:4}],method:'Espèces',paid:null,recv:0,view:'cart'}; S.cashSessions=S.cashSessions||[]; await posValidate(); const o=S.orders[n]; return o?S.stockMoves.filter(m=>m.orderId===o.id).map(m=>[m.type,m.lot,m.qty]):null; }""", [C2, L]); await E("()=>closeModal()")
        chk("Caisse : le lot est noté tout seul", r == [["comptoir", "LD9", -4]], r)

        r = await E("()=>{ LOTV.ouvrir('tous'); LOTV.etat.q='baobab'; const h=LOTV.vue(); LOTV.etat.q=''; return h; }"); chk("Recherche par nom de client : ses lots, même épuisés", "GN02" in r and "GN03" not in r and "LD9" not in r)

        # ----- blocage, rappel, alertes, perte -----
        await tab("products"); await g.click(".lot-k button >> nth=0"); await w(200); await g.click("[data-lot='voir:tous']"); await w(100); await g.fill("#lot-q", "gn02"); await w(150); await g.click("#lot-r [data-lot^='fiche:']"); await w(200)
        chk("Fiche du lot : deux clients avec leur téléphone", "Clinique Baobab" in await txt("#lot-f") and await g.locator("#lot-f a[href^='tel:']").count() == 2, await txt("#lot-f"))
        await g.click("[data-lot='bloquer']"); await w(150); await g.fill("#mt-motif", "Rappel du fabricant"); await g.click("#mt-ok"); await w(1000)
        chk("Lot bloqué : plus vendable, liste à prévenir", await E("i=>availableQty(P(i))", G) == 65 - 10 and "0 prévenu sur 2" in await txt("#lot-f"), [await E("i=>[P(i).stock,availableQty(P(i)),reservedQty(P(i))]", G), await txt("#lot-f")])
        await g.locator("[data-lot-told]").first.check(); await w(900); chk("Client prévenu : noté", "1 prévenu sur 2" in await txt("#lot-f"), await txt("#lot-f")); await shot("rappel")
        r = await E("([i,o])=>[LOT.refus(P(i),1,[{lot:'GN02',wh:'principal',qty:1}]), recordShipment(O(o),{[i]:1},'',{},{[i]:[{lot:'GN02',wh:'principal',qty:1}]}).err]", [G, o2]); chk("Un lot bloqué ne peut pas partir", all("bloqué" in (x or "") for x in r), r)
        await E("async i=>{ const p=P(i); LOT.fiche(p,'GN03').exp=D(-2); await save(); closeModal(); _alertsCache.at=0; render(); }", G); await w(200)
        r = await E("()=>LOT.alertes().map(a=>a.lvl+' '+a.title)"); chk("Alertes : périmé, bloqué, sans lot", "crit 1 lot périmé en stock" in r and "info 1 lot bloqué" in r and any("sans lot" in x for x in r), r)
        chk("Le périmé quitte le stock vendable, ici et sur le Portail", await E("i=>[LOT.vendable(P(i)),publicFormat(P(i)).stock]", G) == [25, 25])
        await E("()=>{ closeModal(); LOTV.ouvrir('surveiller'); render(); }"); await w(200); await shot("a-surveiller"); await E("i=>LOTV.fichelot(i,'GN03')", G); await w(200); await g.click("[data-lot='perte']"); await w(150); await g.fill("#mt-motif", "Détruit sur place"); await g.click("#mt-ok"); await w(1000)
        chk("Sortie en perte", await lots(G) == {"GN02": 3, "-": 25} and await E("i=>P(i).stock===28&&S.stockMoves.at(-1).type==='perte'", G), await lots(G))

        # ----- inventaire, transfert -----
        await E("async()=>{ S.settings.warehouses=[{id:'principal',name:'Entrepôt principal'},{id:'w2',name:'Dépôt Pikine'}]; await save(); }"); await E("i=>openTransfer(i)", G); await w(200); await g.select_option("#lt-l", index=1); await g.fill("#lt-q", "5"); await g.click("#lt-ok"); await w(900)
        chk("Transfert : lot et total gardés", await E("i=>LOT.etat(P(i)).sans", G) == {"principal": 20, "w2": 5} and await E("i=>P(i).stock", G) == 28, await E("i=>LOT.etat(P(i)).sans", G))
        await E("i=>openInventory(i)", G); await w(200); await g.fill("[data-iv='']", "15"); await g.click(".lot-iv-n summary"); await g.fill("#iv-nq", "6"); await g.fill("#lot-iv [data-lot-c]", "GN07"); await g.fill("#lot-iv [data-lot-x]", "12/2030"); await shot("inventaire"); await g.click("[data-lot='ivok']"); await w(900)
        chk("Inventaire lot par lot, lot trouvé compris", await lots(G) == {"GN02": 3, "GN07": 6, "-": 20} and await E("i=>P(i).stock===somme(i)&&P(i).stock===29", G), await lots(G))
        r = await E("""i=>{ const p=P(i); stockMove(p,-2,'inventaire','','essai','principal',{lot:'GN07'}); S.stockMoves.at(-1).qty=-9; p.stock=somme(i); S.stockMoves=S.stockMoves.slice(); return [LOT.etat(p).faux,lots(i)]; }""", G); chk("Lot sorti deux fois : signalé à recompter, jamais négatif", r[0] and all(v > 0 for v in r[1].values()), r)
        await E("i=>openInventory(i)", G); await w(200); await g.fill("[data-iv='GN07']", "4"); await g.fill("[data-iv='']", "10"); await g.click("[data-lot='ivok']"); await w(900); r = await E("i=>[LOT.etat(P(i)).faux,lots(i),P(i).stock,somme(i)]", G); chk("L'inventaire remet le lot d'aplomb", r == [False, {"GN02": 3, "GN07": 4, "-": 15}, 22, 22], r)

        # ----- caméra : vrai code DataMatrix GS1 d'un carton (01, 17, 10 puis 21) filmé par une fausse caméra -----
        await E("""()=>{ const M='2aaaaa/303427/22c114/2cc891/3b1bb6/290643/28e566/3d856f/327a74/3b06c9/2f40de/3aa1a7/285a40/258f69/3e82a2/2869a7/3f4612/33b2b9/21b4be/245fd1/279b96/3fffff'.split('/').map(h=>parseInt(h,16).toString(2).padStart(22,'0'));
          const cv=document.createElement('canvas'), x=cv.getContext('2d'); cv.width=640; cv.height=480; setInterval(()=>{ x.fillStyle='#fff'; x.fillRect(0,0,640,480); x.fillStyle='#000'; M.forEach((r,j)=>[...r].forEach((b,i)=>{ if(b==='1') x.fillRect(210+i*10,130+j*10,10,10); })); },50);
          if(!navigator.mediaDevices) Object.defineProperty(navigator,'mediaDevices',{value:{}}); navigator.mediaDevices.getUserMedia=async()=>cv.captureStream(20); }""")
        await E("i=>LOTV.donner(i)", G); await w(200); await g.click("[data-lot^='lire:']"); await w(200); await g.click("[data-sc='cam']"); await until(lambda: E("()=>!document.getElementById('scanlayer').innerHTML"), 12000)
        chk("Caméra : le carré du carton donne le lot et la date", [await g.input_value("[data-lot-c]"), await g.input_value("[data-lot-x]")] == ["GN2405A", "30/06/2028"], [await g.input_value("[data-lot-c]"), await g.input_value("[data-lot-x]")]); await E("()=>closeModal()")

        # ----- rythme des ventes -----
        r = await E("""async l=>{ const f=()=>LOT.lignes().find(x=>x.l.id==='LD9').perdu, a=f(), m=S.stockMoves.find(m=>m.type==='comptoir'&&m.productId===l), o=S.orders.find(o=>o.id===m.orderId); m.date=D(-60); o.deliveredDate=D(-40); S.stockMoves=S.stockMoves.slice(); const b=f(); m.date=today(); o.deliveredDate=today(); S.stockMoves=S.stockMoves.slice(); return [a,b,36-Math.floor(270*4/60)]; }""", L)
        chk("Vente trop lente : chiffrée après un mois de ventes, sinon rien n'est annoncé", r[1] == r[2] and await E("()=>!LOT.alertes().some(a=>/risque/.test(a.title))"), r)

        # ----- annulation d'une réception, unité changée -----
        r = await E("""async([f,l])=>{ const p={id:nid(),num:'ACH-0002',supplierId:f,date:today(),status:'En transit',lines:[{k:'a',productId:l,qty:20,cost:1000}],fees:[],amount:20000,received:false,stockApplied:false}; S.purchases.push(p);
          ACH.receptionner(p,{a:20},{lots:{a:[{lot:'LD10',exp:D(500),qty:12}]}}); const a=lots(l), b=ACH.blocage(p,p.receipts[0]); ACH.annulerReception(p,p.receipts[0],'erreur'); const c=lots(l); await save(); return [a,b,c]; }""", [I["f"], L]); chk("Réception annulée : chaque lot ressort", r == [{"LD9": 36, "LD10": 12, "-": 8}, "", {"LD9": 36}], r)
        r = await E("""async l=>{ const p=P(l), n=splitUnit(l,{unit:'paquet',size:10,name:'boîte de 10',price:250,title:'Lingettes (paquet)'}); await save(); return [n!==l,lots(l),lots(n),P(n).stock===somme(n),LOT.fiche(P(n),'LD9').exp===LOT.fiche(P(l),'LD9').exp,LOT.clients(P(n),'LD9').map(x=>x.qtes.map(q=>q.q))]; }""", L)
        chk("Unité changée : lots et dates suivent, le rappel retrouve les ventes d'avant", r == [True, {}, {"LD9": 360}, True, True, [[4]]], r)

        # ----- deux postes, règles du serveur -----
        r = await E("""i=>{ const b=JSON.parse(JSON.stringify(S)), l=JSON.parse(JSON.stringify(S)), r=JSON.parse(JSON.stringify(S)), s=S; const sur=(x,f)=>{ S=x; f(P(i)); };
          sur(l,p=>LOT.entrer(p,10,[{lot:'A1',exp:D(300),qty:10}],'reception','','',"principal")); S=s; sur(r,p=>LOT.entrer(p,7,[{lot:'B1',exp:D(200),qty:7}],'reception','','',"principal")); S=s;
          const m=DistriviaMerge.mergeStates(b,l,r); S=m.state; const x=[lots(i),P(i).stock,somme(i)]; S=s; return x; }""", G)
        chk("Deux postes reçoivent deux lots : tout est gardé", r[0].get("A1") == 10 and r[0].get("B1") == 7 and r[1] == r[2] == 39, r)

        # ----- fiche, réglages, téléphone, rechargement -----
        await E("i=>goRecord('product',i)", G); await w(300); await g.click("[data-rectab='Stock']"); await w(150); chk("Fiche produit : ses lots", "GN07" in await txt() and "périmé ou bloqué" in (await txt()).lower(), (await txt())[:900]); await shot("fiche-produit")
        await E("i=>openProductEdit(i)", G); await w(150); await g.fill("#pe-lotmin", "45"); await g.click("#pe-ok"); await w(900); chk("Réglage par produit enregistré", await E("i=>P(i).lotMin", G) == 45)
        await g.reload(); await w(2800); r = await E("i=>{ const p=S.products.find(p=>p.id===i); return [p.track,p.lots.map(l=>l.id).sort(),!!LOT.fiche(p,'GN02').block]; }", G); chk("Page rechargée : tout est gardé", r == ["date", ["GN01", "GN02", "GN03", "GN07"], True], r)
        await g.set_viewport_size({"width": 360, "height": 780}); await E("()=>{ exitRecord(); tab='products'; LOTV.ouvrir('tous'); render(); }"); await w(400)
        for v in ("surveiller", "tous", "identifier", "produits"):
            await E("v=>{ LOTV.ouvrir(v); render(); }", v); await w(150); chk("Téléphone : aucun débordement, " + v, await E("()=>document.documentElement.scrollWidth<=innerWidth"), await E("()=>document.documentElement.scrollWidth")); await shot("tel-" + v)
        await E("i=>LOTV.fichelot(i,'GN02')", G); await w(200); chk("Téléphone : la fiche du lot tient", await E("()=>{ const m=document.querySelector('#modal .modal'); return m.scrollWidth<=m.clientWidth+1; }")); await shot("tel-lot")
        await br.close()
    bad = [x for x in log.items if x[1] == "pageerror"]; chk("Aucune erreur JavaScript", not bad, bad[:3])
    ko = [n for n, ok in R if not ok]; print(f"\n{len(R)-len(ko)}/{len(R)} réussis"); print("échecs:", len(ko))
asyncio.run(main())
