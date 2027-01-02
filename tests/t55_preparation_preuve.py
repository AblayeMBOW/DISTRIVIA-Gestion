"""Chantier 10 — préparation guidée et preuve de livraison (24/12/2026).
File de travail (à préparer, prêtes, en livraison), un article à la fois dans l'ordre des emplacements, scan, manque
confirmé, reprise ; départ groupé ; signature et photo gardées hors de la base commune, envoi différé sans réseau,
empreinte contrôlée, bon de livraison signé, droits, téléphone. Base isolée (faux Firebase, politique serveur réelle)."""
import asyncio, sys, os, json, struct, zlib
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from harness import *
R = []
def chk(n, ok, d=""): R.append((n, bool(ok))); print("OK  " if ok else "FAIL", n, ("" if ok else d))
SHOTS = os.environ.get("DISTRIVIA_SHOTS")

def png(w, h):
    """Grande image de test (dégradé bruité), plus lourde qu'une photo réduite."""
    import random; rnd = random.Random(1); raw = b"".join(b"\0" + bytes(v for x in range(w) for v in ((x*255//w) ^ rnd.randrange(24), y*255//h, 120)) for y in range(h))
    c = lambda t, d: struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d))
    return b"\x89PNG\r\n\x1a\n" + c(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)) + c(b"IDAT", zlib.compress(raw, 1)) + c(b"IEND", b"")

SEED = r"""async()=>{
  const P=(name,stock,price,x)=>{ const p=Object.assign({id:nid(),name,family:'Restauration',price,cost:Math.round(price*.6),stock:0,alert:1},x||{}); S.products.push(p); if(stock) stockMove(p,stock,'creation','','init'); return p.id; };
  const a=P('Gobelet carton 25 cl',5000,13,{barcode:'3017620422003',unit:'pièce',place:'B-10',packs:[{id:'c',name:'carton',size:1000,price:13000,barcode:'036000291452'}]}), b=P('Serviettes blanches',40,1500,{place:'A-2',unit:'paquet de 50'}), z=P('Boîte kraft',30,5000,{place:'A-10'}), n=P('Pailles papier',2,900);
  const C=(name,o)=>{ const c=Object.assign({id:nid(),matricule:nextMatricule(),name,dial:'+221',local:'771112233',tier:'detail',remise:0,customPrices:{},created:today(),zone:'Plateau',address:'12 rue Carnot'},o||{}); S.clients.push(c); return c.id; };
  const c1=C('Restaurant Teranga',{contactName:'Awa Ndiaye'}), c2=C('Hôtel des Almadies',{zone:'Almadies',address:'Route de Ngor',local:'771112244'});
  const O=(cid,L,x)=>{ const o=Object.assign({id:nid(),num:'CMD-'+String(S.orderSeq++).padStart(4,'0'),date:today(),clientId:cid,payMode:'comptant',dueDate:'',lines:L.map(([p,q,pr])=>({productId:p,qty:q,price:pr})),status:'pending',delivered:false,payments:[],createdBy:'test',tvaApplicable:false},x||{}); S.orders.push(o); return o.id; };
  const o1=O(c1,[[n,5,900],[a,2500,13],[z,3,5000],[b,4,1500]]), o2=O(c2,[[b,2,1500]]), o3=O(c1,[[z,1,5000]],{date:'2026-01-05'});
  await save(); render(); return {a,b,z,n,o1,o2,o3};
}"""

async def main():
    serve(); log = Log()
    async with async_playwright() as pw:
        br, ctx = await new_ctx(pw)
        g = await ctx.new_page(); log.attach(g, "gestion"); E = g.evaluate
        await g.goto(url("gestion")); await owner_login(g)
        if await g.locator("#su-name").count():
            await g.fill("#su-name","Ablaye"); await g.fill("#su-login","ablaye"); await g.fill("#su-pass","test1234"); await g.fill("#su-pass2","test1234"); await g.click("#su-go"); await g.wait_for_timeout(1500)
        I = await E(SEED); A, B, Z, N, O1, O2, O3 = (I[k] for k in ("a","b","z","n","o1","o2","o3"))
        async def shot(n, p=None):
            if SHOTS: p = p or g; await p.wait_for_timeout(1700); await p.screenshot(path=os.path.join(SHOTS, n + ".png"))
        async def persisted(i):
            return await E(f"""()=>{{ const f=JSON.parse(localStorage.getItem('__fakefs__')); for(const k of Object.keys(f.erp_shards)){{ if(!k.startsWith('orders.')) continue; const o=JSON.parse(f.erp_shards[k].items).find(x=>x.id==={i}); if(o) return o; }} return null; }}""")
        preuves = lambda: E("()=>Object.entries(JSON.parse(localStorage.getItem('__fakefs__')).distrivia||{}).filter(([k])=>k.startsWith('preuve-')).map(([k,v])=>v)")
        T = lambda s: g.inner_text(s)
        async def gun(code): await E("c=>scanHandle(c)", code); await g.wait_for_timeout(60)
        async def tap(sel): await g.click(sel); await g.wait_for_timeout(560)

        # ----- file de travail -----
        await E("()=>{ tab='orders'; render(); }"); await g.click("text=Préparer et livrer"); await g.wait_for_timeout(300)
        t = await T("#fl-root")
        chk("File : 3 commandes à préparer, la plus ancienne d'abord et en retard", "À préparer (3)" in t and await g.locator(".fl-card").first.get_attribute("data-fl") == str(O3) and "En retard" in await g.locator(".fl-card").first.inner_text(), t)
        chk("File : stock insuffisant annoncé avant de commencer", "Pailles papier (2 pour 5)" in t, t)
        await shot("1-file")

        # ----- guidage -----
        card = lambda i: f".fl-card[data-fl='{i}']"
        await g.click(card(O1) + " >> text=Préparer"); await g.wait_for_timeout(200)
        order = await E("()=>guideSteps()")
        chk("Ordre des emplacements : A-2, A-10, B-10, puis sans emplacement", order == [str(B), str(Z), str(A), str(N)], json.dumps(order))
        chk("Premier article affiché avec son emplacement", "A-2" in await T(".gd-item") and "Serviettes" in await T(".gd-name"))
        await g.click("[data-gd=all]"); await g.click("[data-gd=all]"); await g.wait_for_timeout(100)
        chk("Double appui : seul le premier article est validé", await E("()=>guideLeft().length") == 3 and "Boîte kraft" in await T(".gd-name"), await T("#scan-body"))
        await g.wait_for_timeout(550)
        for _ in range(2): await g.click(f"[data-scq='{Z}|1']")
        await g.click("[data-sc=close]"); await g.wait_for_timeout(200)
        chk("Fermé en route : la file propose de reprendre", "Reprendre (2 sur 4)" in await T(card(O1)) or await E("()=>{ render(); return document.getElementById('fl-root').innerText; }") and "Reprendre (2 sur 4)" in await T(card(O1)), await T(card(O1)))
        await g.click(card(O1) + " >> text=Reprendre"); await g.wait_for_timeout(200)
        chk("Reprise au bon article, quantité gardée", "Boîte kraft" in await T(".gd-name") and await g.input_value("[data-scv]") == "2")
        await tap("[data-gd=all]")
        chk("Quantité dite en formats : 2 cartons + 500 pièces", "2 cartons + 500 pièces" in await T(".gd-qty"), await T(".gd-qty")); await shot("2-guide")
        await gun("5449000000996"); chk("Code inconnu signalé", "5449000000996" in await T("#scan-body")); await g.click("[data-sc=skip]")
        await gun("036000291452"); await gun("036000291452")
        chk("Deux cartons scannés : 2000 sur 2500", await g.input_value("[data-scv]") == "2000")
        await gun("036000291452"); chk("Troisième carton refusé", "il ne manque que" in await T("#scan-msg"), await T("#scan-msg"))
        await tap("[data-gd=all]")
        await g.click(f"[data-scq='{N}|1']"); await g.click(f"[data-scq='{N}|1']")
        await g.click("[data-gd=miss]"); await g.wait_for_timeout(100)
        chk("Manque : confirmation chiffrée", "2 sur 5" in (await T("#confirm")), await T("#confirm")); await g.click("#cf-yes"); await g.wait_for_timeout(200)
        chk("Récapitulatif : le manque est rappelé", "Il manque : Pailles papier (3 sur 5)" in await T("#scan-body"), await T("#scan-body")); await shot("3-recapitulatif")
        await g.fill("#gd-colis", "4"); await g.click("[data-sc=ok]"); await g.wait_for_timeout(1000)
        o = await persisted(O1); h = o["dlv"]["history"][-1]
        chk("Enregistré (politique réelle) : préparée, demandé, manque, colis, scan", o["dlv"]["state"] == "preparee" and h["prep"]["miss"] == {str(N): 3} and h["prep"]["colis"] == 4 and h.get("scan") == "1/4", json.dumps(o["dlv"]))
        chk("Aucun stock ne sort à la préparation", await E(f"()=>S.products.find(p=>p.id==={A}).stock") == 5000)
        chk("File à jour : 2 à préparer, 1 prête", "À préparer (2)" in await T("#fl-root") and "Prêtes (1)" in await T("#fl-root"))
        await E(f"()=>openGuide({O1})"); chk("Déjà préparée : refaire demande une confirmation", "déjà été préparée" in await T("#confirm")); await g.click("#cf-no")

        # ----- commande modifiée après la préparation -----
        await E(f"()=>{{ const o=S.orders.find(o=>o.id==={O1}); o.lines[3].qty=6; render(); }}")
        chk("Commande modifiée depuis : elle revient à préparer", await E(f"()=>flowStage(S.orders.find(o=>o.id==={O1}))") == "prep")
        await E(f"()=>{{ const o=S.orders.find(o=>o.id==={O1}); o.lines[3].qty=4; render(); }}")

        # ----- départ groupé -----
        await E(f"()=>openGuide({O2})"); await tap("[data-gd=all]"); await g.click("[data-sc=ok]"); await g.wait_for_timeout(900)
        await E("()=>flowGo('ready')"); await g.wait_for_timeout(200)
        chk("Prêtes : départ impossible sans sélection", await g.is_disabled("#fl-depart"))
        for i in (O1, O2): await g.check(card(i) + " input")
        await shot("4-pretes"); await g.click("#fl-depart"); await g.wait_for_timeout(1000)
        a, b = await persisted(O1), await persisted(O2)
        chk("Départ groupé : deux commandes en livraison, livreur noté", all(x["dlv"]["state"] == "expediee" and x["dlv"]["driver"] == "Ablaye" for x in (a, b)), json.dumps([a["dlv"], b["dlv"]]))
        t = await T("#fl-root"); chk("En livraison : adresse, appel et itinéraire", "12 rue Carnot, Plateau" in t and await g.locator("a[href^='tel:+221771112233']").count() == 1 and await g.locator("a[href*='google.com/maps/search']").count() == 2, t); await shot("5-en-livraison")

        # ----- remise signée, sans réseau -----
        async def signer(p):
            await p.wait_for_timeout(1250); await p.click("#dl-sign"); await p.wait_for_timeout(200); x = await p.locator("#pod-cv").bounding_box()
            await p.mouse.move(x["x"]+x["width"]*.2, x["y"]+x["height"]*.6); await p.mouse.down()
            for i in range(1, 40): await p.mouse.move(x["x"]+x["width"]*(.2+i*.014), x["y"]+x["height"]*(.6+(.22 if i % 6 < 3 else -.22)*(1-i/60)))
            await p.mouse.up()
        await g.click(card(O1) + " >> text=Livrer"); await g.wait_for_timeout(250)
        chk("Quantités proposées = quantités préparées", await g.input_value(f"[data-dq='{N}']") == "2" and await g.input_value(f"[data-dq='{A}']") == "2500")
        await g.click("#dl-sign"); await g.click("#pod-yes"); chk("Signature vide refusée", await g.locator("#pod-cv").count() == 1); await g.click("#pod-no")
        await signer(g); await shot("6-signature"); await g.click("#pod-yes"); await g.wait_for_timeout(150)
        await g.click("#dl-ok"); await g.wait_for_timeout(150); chk("Signature sans nom : le nom est demandé", await g.locator("#dl-ok").count() == 1 and not await g.inner_html("#confirm"))
        await g.set_input_files("#dl-file", files=[{"name":"p.png","mimeType":"image/png","buffer":png(1800,1300)}])
        await until(lambda: g.locator(".pod-th img").count(), 8000)
        await g.fill("#dl-recv", "Awa Ndiaye"); await g.press("#dl-recv", "Tab"); await g.wait_for_timeout(200)
        await g.evaluate("()=>closeModal()"); await E(f"()=>openDelivery({O1})"); await until(lambda: g.locator(".pod-th img").count(), 4000)
        chk("Fenêtre fermée par accident : signature, photo et nom retrouvés", await g.locator(".pod-th").count() == 2 and await g.input_value("#dl-recv") == "Awa Ndiaye")
        await shot("7-remise")
        await E("()=>{ window.__set=FB.setDoc; FB.setDoc=async(c,i,d)=>c==='distrivia'?false:window.__set.call(FB,c,i,d); }")
        await g.click("#dl-ok"); await g.wait_for_timeout(1300); o = await persisted(O1); sh = o["shipments"][0]
        chk("Livraison enregistrée avec un résumé seulement", sh["proof"]["name"] == "Awa Ndiaye" and sh["proof"]["sig"] and sh["proof"]["photo"] and len(sh["proof"]["hash"]) == 64 and len(json.dumps(sh["proof"])) < 300, json.dumps(sh))
        chk("Livraison partielle : seul le manque reste à préparer", await E(f"()=>{{ const o=S.orders.find(o=>o.id==={O1}); return JSON.stringify(remainingQty(o))+flowStage(o); }}") == json.dumps({str(N): 3}, separators=(",",":")) + "prep")
        chk("Sans réseau : la preuve attend sur l'appareil, l'écran le dit", len(await preuves()) == 0 and "1 preuve de livraison attend le réseau" in await T("#fl-root"), await T("#fl-root"))
        await E(f"()=>openProof({O1})"); await g.wait_for_timeout(500); chk("Preuve lisible avant son envoi", await g.locator(".pod-view img").count() == 1); await E("()=>closeModal()")
        await E("async()=>{ FB.setDoc=window.__set; await podFlush(); }"); d = await preuves()
        chk("Retour du réseau : preuve envoyée une fois, file vide", len(d) == 1 and d[0]["orderNum"] == o["num"] and await E("async()=>(await podDB.keys()).length") == 0, str(len(d)))
        chk("Document sous la limite (photo réduite)", 1000 < len(d[0]["photo"]) <= 600000 and len(json.dumps(d[0])) < 700000, str(len(d[0]["photo"])))
        fs = await E("()=>{ const f=JSON.parse(localStorage.getItem('__fakefs__')); return JSON.stringify(f.erp||{})+JSON.stringify(f.erp_shards)+JSON.stringify(f.portal_clientdata||{})+JSON.stringify(f.portal_public||{})+JSON.stringify(f.portal_track||{}); }")
        chk("Ni photo ni signature dans la base commune ou au Portail", d[0]["photo"][:200] not in fs and d[0]["sig"]["d"][:60] not in fs)
        chk("Emplacement et preuve absents du catalogue public", "A-10" not in await E("()=>JSON.stringify(buildPublicCatalog())"))

        # ----- consultation, falsification, bon -----
        await E(f"()=>goRecord('order',{O1})"); await g.wait_for_timeout(400); await g.click(".recfield >> text=Voir"); await g.wait_for_timeout(700)
        chk("Fiche commande : preuve vérifiée", "Vérifiée" in await T(".modal") and await g.locator(".pod-view svg").count() == 1 and await g.locator(".pod-view img").count() == 1, await T(".modal")); await shot("8-preuve"); await E("()=>closeModal()")
        pages = await E(f"async()=>{{ const o=S.orders.find(o=>o.id==={O1}); const n=x=>x.output().length; const r=await podForPdf(o); return [r.length, !!r[0].d, n(pdfDeliveryNote({{...o,blNum:'BL-1'}},r)), n(pdfDeliveryNote({{...o,blNum:'BL-1'}}))]; }}")
        chk("Bon de livraison : signature dessinée", pages[0] == 1 and pages[1] and pages[2] > pages[3] + 500, json.dumps(pages))
        await E("()=>{ const f=JSON.parse(localStorage.getItem('__fakefs__')); const k=Object.keys(f.distrivia).find(k=>k.startsWith('preuve-')); f.distrivia[k].receiver='Quelqu\\'un d\\'autre'; localStorage.setItem('__fakefs__',JSON.stringify(f)); }")
        await E(f"()=>openProof({O1})"); await g.wait_for_timeout(500); chk("Preuve modifiée après coup : signalée", "a été modifiée" in await T(".modal"), await T(".modal")); await E("()=>closeModal()")

        # ----- sans preuve -----
        await E(f"()=>openDelivery({O2})"); await g.click("#dl-ok"); await g.wait_for_timeout(150)
        chk("Sans signature ni photo : motif demandé", await g.locator("#mt-motif").count() == 1); await g.fill("#mt-motif", "Client pressé, téléphone déchargé"); await g.click("#mt-ok"); await g.wait_for_timeout(1000)
        o = await persisted(O2); chk("Motif gardé dans l'envoi et le journal", o["delivered"] and o["shipments"][0]["noProof"].startswith("Client pressé") and await E("()=>S.logs.some(l=>/SANS PREUVE/.test(l.a))"), json.dumps(o["shipments"]))
        chk("L'historique des livraisons ouvre la preuve", await E(f"()=>{{ const o=S.orders.find(o=>o.id==={O1}); return podField(o).includes('openProof'); }}"))

        # ----- droits -----
        dr = await E(f"""()=>{{ const u=me(), r=u.role, p=u.perms; u.role='employee'; u.perms={{orders_create:true}}; exitRecord(); tab='orders'; flowTab='prep'; render();
          const o=S.orders.find(o=>o.id==={O1}), out={{ file:!!document.getElementById('fl-root'), bouton:document.getElementById('root').innerText.includes('Préparer et livrer'), champ:podField(o), }}; openGuide({O3}); out.scan=!!SCAN; openProof({O1}); out.modal=document.getElementById('modal').innerHTML; u.role=r; u.perms=p; flowTab=''; render(); return out; }}""")
        chk("Sans le droit de livrer : ni file, ni guidage, ni preuve", dr == {"file":False,"bouton":False,"champ":"","scan":False,"modal":""}, json.dumps(dr))

        # ----- saisie d'une commande et file de travail -----
        await E("()=>{ exitRecord(); flowGo('prep'); vtNew('order'); }"); await g.wait_for_timeout(300)
        v1 = await g.locator("#fl-root").count() == 0 and await E("()=>orderFormOpen && !!draft")
        await E("()=>flowGo('road')"); await g.wait_for_timeout(200); v2 = await g.locator("#fl-root").count() == 1
        await g.click("nav button[data-tab=orders]"); await g.wait_for_timeout(300); v3 = await g.locator("#fl-root").count() == 0 and await E("()=>orderFormOpen && !!draft")
        chk("Commande en cours de saisie : ouverte depuis la file, retrouvée après un passage par « En livraison »", v1 and v2 and v3, json.dumps([v1, v2, v3]))

        # ----- téléphone -----
        br2, c2 = await new_ctx(pw, mobile=True); m = await c2.new_page(); log.attach(m, "mobile")
        await m.goto(url("gestion")); await owner_login(m)
        if await m.locator("#su-name").count():
            await m.fill("#su-name","Ablaye"); await m.fill("#su-login","ablaye"); await m.fill("#su-pass","test1234"); await m.fill("#su-pass2","test1234"); await m.click("#su-go"); await m.wait_for_timeout(1500)
        J = await m.evaluate(SEED); await m.evaluate("()=>flowGo('prep')"); await m.wait_for_timeout(300); await shot("m1-file", m)
        large = lambda: m.evaluate("()=>document.documentElement.scrollWidth<=innerWidth+1")
        chk("Téléphone : file sans débordement", await large())
        await m.evaluate(f"()=>openGuide({J['o1']})"); await m.wait_for_timeout(400)
        v = await m.evaluate("()=>{ const r=document.querySelector('.gd-qty').getBoundingClientRect(), f=document.querySelector('[data-gd=all]').getBoundingClientRect(); return [r.top>0&&r.bottom<f.top, f.bottom<=innerHeight, f.height]; }")
        chk("Téléphone : quantité et bouton visibles sans défiler", v[0] and v[1] and v[2] >= 38, json.dumps(v)); await shot("m2-guide", m)
        for _ in range(4): await m.click("[data-gd=all]"); await m.wait_for_timeout(560)
        await m.click("[data-sc=ok]"); await m.wait_for_timeout(900)
        await m.evaluate(f"()=>openDelivery({J['o1']})"); await m.wait_for_timeout(300)
        v = await m.evaluate("()=>[...document.querySelectorAll('[data-dq]')].every(i=>{ const r=i.getBoundingClientRect(), t=i.closest('.tablewrap').getBoundingClientRect(); return r.right<=t.right+1; })")
        chk("Téléphone : quantités remises visibles sans glisser le tableau", v); await signer(m); await shot("m3-signature", m); chk("Téléphone : signature sans débordement", await large())
        await m.click("#pod-yes"); await m.fill("#dl-recv", "Awa Ndiaye"); await m.locator("#dl-ok").scroll_into_view_if_needed(); await shot("m4-remise", m); await m.click("#dl-ok")
        await until(lambda: m.evaluate("()=>S.orders.some(o=>(o.shipments||[]).some(s=>s.proof))"), 4000)
        chk("Téléphone : livraison signée enregistrée", await m.evaluate(f"()=>S.orders.find(o=>o.id==={J['o1']}).shipments[0].proof.sig"))
        await br2.close()
        err = [x for x in log.items if x[1] == "pageerror"]
        chk("Aucune erreur JavaScript", not err, json.dumps(err[:4], ensure_ascii=False)); await br.close()
    ko = [n for n, ok in R if not ok]; print(f"\n{len(R)-len(ko)}/{len(R)} réussis"); print("échecs:", len(ko)); sys.exit(1 if ko else 0)
asyncio.run(main())
