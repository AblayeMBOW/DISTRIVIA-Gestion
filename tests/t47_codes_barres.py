"""Chantier 8 — codes-barres (22/12/2026) : lecture par caméra (vraie image, vraie bibliothèque), lecteur USB/Bluetooth,
réception, contrôle d'un achat, inventaire, préparation, caisse, commande, association, codes internes, étiquettes.
Base de test isolée (faux Firebase, politique serveur réelle) ; la caméra filme une image de code-barres dessinée par le test."""
import asyncio, sys, os, json, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from harness import *
R = []
def chk(n, ok, d=""): R.append((n, bool(ok))); print("OK  " if ok else "FAIL", n, ("" if ok else d))

SEED = r"""async()=>{
  const P=(name,stock,barcode)=>{ const p={id:nid(),name,family:'Restauration',price:5000,cost:3000,stock:0,alert:1}; if(barcode) p.barcode=barcode; S.products.push(p); if(stock) stockMove(p,stock,'creation','','init'); return p.id; };
  const a=P('Gobelets 25cl',10,'3017620422003'), b=P('Boîtes kraft',10,'036000291452'), n=P('Serviettes blanches',4,'');
  const c={id:nid(),matricule:nextMatricule(),name:'Restaurant Teranga',dial:'+221',local:'771112233',tier:'detail',remise:0,customPrices:{},created:today(),zone:'Plateau'}; S.clients.push(c);
  const o={id:nid(),num:'CMD-'+String(S.orderSeq++).padStart(4,'0'),date:today(),clientId:c.id,payMode:'comptant',dueDate:'',lines:[{productId:a,qty:2,price:5000},{productId:b,qty:1,price:5000}],status:'pending',delivered:false,payments:[],createdBy:'test',tvaApplicable:false}; S.orders.push(o);
  const s={id:nid(),name:'Fournisseur test',zone:'Chine',contact:'',cat:'',delay:0,terms:''}; S.suppliers.push(s);
  const pu={id:nid(),num:'ACH-0001',supplierId:s.id,ref:'',amount:30000,status:'Commandé',date:today(),by:'test',lines:[{productId:a,qty:6,cost:3000},{productId:b,qty:4,cost:3000}],received:false,stockApplied:false}; S.purchases.push(pu); S.poSeq=2;
  await save(); render(); return {a,b,n,c:c.id,o:o.id,pu:pu.id};
}"""
# Fausse caméra : un flux vidéo réel tiré d'un dessin (fond gris, code-barres sur étiquette blanche, léger biais)
CAM = r"""()=>{ const cv=document.createElement('canvas'); cv.width=1280; cv.height=720; const cx=cv.getContext('2d'); let img=null, tilt=0;
  window.__show=(code,t)=>new Promise(ok=>{ tilt=t||0; if(!code){ img=null; return ok(); } const i=new Image(); i.onload=()=>{ img=i; ok(); }; i.src='data:image/svg+xml;utf8,'+encodeURIComponent(bcSVG(code).replace('<svg ','<svg width="460" height="180" ')); });
  setInterval(()=>{ cx.fillStyle='#8a7a66'; cx.fillRect(0,0,1280,720); if(img){ cx.save(); cx.translate(640,360); cx.rotate(tilt); cx.fillStyle='#fff'; cx.fillRect(-260,-120,520,240); cx.drawImage(img,-230,-90,460,180); cx.restore(); } },50);
  window.__tracks=[]; navigator.mediaDevices.getUserMedia=async c=>{ window.__asked=c; if(window.__deny){ const e=new Error(); e.name='NotAllowedError'; throw e; } const s=cv.captureStream(20); window.__tracks.push(...s.getTracks()); return s; }; }"""

async def main():
    serve(); log = Log()
    async with async_playwright() as pw:
        b, ctx = await new_ctx(pw)
        g = await ctx.new_page(); log.attach(g, "gestion"); E = g.evaluate
        g.on("dialog", lambda d: asyncio.create_task(d.accept()))
        await g.goto(url("gestion")); await owner_login(g)
        if await g.locator("#su-name").count():
            await g.fill("#su-name","Ablaye"); await g.fill("#su-login","ablaye"); await g.fill("#su-pass","test1234"); await g.fill("#su-pass2","test1234"); await g.click("#su-go"); await g.wait_for_timeout(1500)
        I = await E(SEED); A, B, N = I["a"], I["b"], I["n"]
        stock = lambda i: E(f"()=>S.products.find(p=>p.id==={i}).stock")
        cdp = await ctx.new_cdp_session(g)
        async def gun(code, end="Enter"):
            # vraies touches, datées toutes les 5 ms comme le fait un lecteur : une lenteur de la machine de test ne coupe plus le code
            t0 = time.time()
            for i, c in enumerate([*code, end]):
                k = {"key": c, "code": c if c == end else "Digit"+c, "windowsVirtualKeyCode": {"Enter": 13, "Tab": 9}.get(c) or ord(c), "timestamp": t0+i*.005}
                await cdp.send("Input.dispatchKeyEvent", {**k, "type": "keyDown" if c != "Tab" else "rawKeyDown", **({} if c == "Tab" else {"text": "\r" if c == "Enter" else c})})
                await cdp.send("Input.dispatchKeyEvent", {**k, "type": "keyUp"})
            await g.wait_for_timeout(250)
        async def msg(): return await g.inner_text("#scan-msg") if await g.locator("#scan-msg").count() else ""
        async def tab(t): await E(f"()=>{{ exitRecord(); tab='{t}'; render(); }}"); await g.wait_for_timeout(200)
        async def persisted(sec, i):
            return await E(f"""()=>{{ const f=JSON.parse(localStorage.getItem('__fakefs__')); for(const k of Object.keys(f.erp_shards)){{ if(!k.startsWith('{sec}.')) continue; const o=JSON.parse(f.erp_shards[k].items).find(x=>x.id==={i}); if(o) return o; }} return null; }}""")

        # ----- règles des codes -----
        chk("Clé de contrôle EAN/UPC", await E("()=>bcValid('3017620422003')&&bcValid('036000291452')&&bcValid('96385074')&&!bcValid('3017620422004')"))
        chk("UPC 12 chiffres et EAN 13 chiffres : même produit", await E("()=>productByCode('0036000291452').id") == B)
        chk("Étiquette GS1 (01)… : le code article est extrait", await E("()=>bcRead(']C10103017620422003'+'17261231')") == "03017620422003")
        chk("Zéros seuls, lettres, trop court : refusés", await E("()=>[bcProblem('000000'),bcProblem('12ab'),bcProblem('123')].every(Boolean)"))

        # ----- lecteur USB / Bluetooth hors formulaire -----
        await tab("products")
        await gun("3017620422003")
        chk("Lecteur USB : la fiche du produit s'ouvre", f"/product/{A}" in g.url, g.url)
        await tab("products"); await g.focus("#globalsearch"); await gun("036000291452", "Tab")
        chk("Lecteur avec touche Tab, curseur dans la recherche : fiche ouverte, recherche non polluée", f"/product/{B}" in g.url and await g.input_value("#globalsearch") == "", g.url)
        await tab("products"); await g.focus("#globalsearch"); await g.keyboard.type("3017620422003", delay=70); await g.keyboard.press("Enter"); await g.wait_for_timeout(300)
        chk("Saisie humaine au clavier : jamais prise pour un scan", "/product/" not in g.url and await g.input_value("#globalsearch") == "3017620422003", g.url)
        await E("()=>{searchQ='';render()}")
        az = {"0":"à","1":"&","2":"é","3":'"',"4":"'","6":"-","7":"è"}
        await E("(c)=>{ const m=" + json.dumps(az) + "; for(const d of c) document.dispatchEvent(new KeyboardEvent('keydown',{code:'Digit'+d,key:m[d]||d,bubbles:true})); document.dispatchEvent(new KeyboardEvent('keydown',{key:'Enter',code:'Enter',bubbles:true})); }", "3017620422003"); await g.wait_for_timeout(300)
        chk("Lecteur réglé en anglais sur clavier français : code lu quand même", f"/product/{A}" in g.url, g.url)

        # ----- réception par scan -----
        await tab("products"); await g.click("#scan-panel >> text=Réception par scan")
        for _ in range(3): await gun("3017620422003")
        await gun("036000291452"); await g.fill(f"[data-scv='{B}']", "20")
        chk("Réception : compteur du bouton à jour pendant la saisie", "(23)" in await g.inner_text("[data-sc=ok]"), await g.inner_text("[data-sc=ok]"))
        chk("Réception : rien n'entre en stock avant la validation", await stock(A) == 10 and await stock(B) == 10)
        await g.fill("#scan-ref", "BL-77"); await g.click("[data-sc=close]"); await g.reload(); await g.wait_for_timeout(2500)
        if await g.locator("#sl-go").count(): await owner_login(g)
        await E("()=>openScan('recv')")
        chk("Comptage repris après fermeture et rechargement", await g.input_value(f"[data-scv='{B}']") == "20" and await g.input_value("#scan-ref") == "BL-77" and "repris" in await msg(), await msg())
        await g.fill(f"[data-scv='{B}']", "5"); await g.click("[data-sc=ok]"); await g.wait_for_timeout(900)
        chk("Clic sur Valider juste après une saisie : stock 13 et 15", await stock(A) == 13 and await stock(B) == 15, f"{await stock(A)} {await stock(B)}")
        mv = await E(f"()=>S.stockMoves.filter(m=>m.type==='reception').map(m=>[m.productId,m.qty,m.ref])")
        chk("Réception : un mouvement par produit, bon fournisseur noté", sorted(mv) == sorted([[A,3,"BL-77"],[B,5,"BL-77"]]), json.dumps(mv))
        chk("Réception enregistrée sur le serveur (politique réelle)", (await persisted("products", A))["stock"] == 13)
        await E("()=>openScan('recv')"); chk("Brouillon effacé après validation", await g.locator("[data-scv]").count() == 0); await g.keyboard.press("Escape")
        chk("Échap ferme l'écran de scan", await g.locator(".scan").count() == 0)

        # ----- code inconnu : association -----
        await E("()=>openScan('recv')"); await gun("5449000000996")
        chk("Code inconnu signalé", "5449000000996" in await msg(), await msg())
        await g.fill("#scan-link", "Serviettes blanches"); await g.click("[data-sc=link]"); await g.wait_for_timeout(900)
        chk("Code associé puis compté, historique tenu", await E(f"()=>{{const p=S.products.find(p=>p.id==={N});return p.barcode==='5449000000996'&&p.history.length===1}}") and await g.input_value(f"[data-scv='{N}']") == "1")
        await g.click("[data-sc=reset]"); await g.click("#cf-yes"); await g.click("[data-sc=close]")

        # ----- contrôle d'un achat -----
        await tab("suppliers"); await E("()=>document.querySelector('[data-ach^=\"scan:\"]').click()"); await g.wait_for_timeout(200)
        await gun("5449000000996"); chk("Produit hors achat refusé", "pas attendu dans cet achat" in await msg() and await g.locator("[data-scv]").count() == 2, await msg())
        await gun("036000291452"); await g.fill(f"[data-scv='{B}']", "4"); await gun("3017620422003"); await g.fill(f"[data-scv='{A}']", "5"); await g.click("[data-sc=ok]"); await g.wait_for_timeout(200)
        t = await g.inner_text("#confirm"); chk("Écart annoncé avant validation", "5 reçu(s) sur 6" in t, t)
        await g.click("#cf-yes"); await g.wait_for_timeout(900)
        pu = await persisted("purchases", I["pu"])
        chk("Achat : seules les quantités comptées entrent (18 et 19)", await stock(A) == 18 and await stock(B) == 19 and not pu["stockApplied"] and [l["qty"] for l in pu["receipts"][0]["lines"]] == [5,4], json.dumps(pu))
        chk("Achat : reçu en partie, le manque reste attendu", pu["status"] == "Reçu en partie" and "Reçu en partie" in await g.inner_text("#ach-liste"))
        await E(f"async()=>{{ ACH.clore(ACH.parId({I['pu']}), false); await save(); }}")
        await E(f"()=>openScan('purch',{{id:{I['pu']}}})"); chk("Achat déjà reçu : pas de deuxième contrôle", await g.locator(".scan").count() == 0)

        # ----- inventaire -----
        await E("()=>openScan('count')")
        await gun("3017620422003"); await g.fill(f"[data-scv='{A}']", "16"); await g.press(f"[data-scv='{A}']", "Tab")
        chk("Inventaire : écart affiché", "écart −2" in await g.inner_text("#scan-body"), await g.inner_text("#scan-body"))
        chk("Inventaire : produits restants listés", "2 produit(s) en stock pas encore compté(s)" in await g.inner_text("#scan-body"))
        await E(f"async()=>{{ stockMove(S.products.find(p=>p.id==={A}),-1,'correction','TEST','vente pendant le comptage'); await save(); }}")
        await g.click("[data-sc=ok]"); chk("Stock changé pendant le comptage : recompter est demandé", "a bougé" in await msg() and not await g.inner_html("#confirm"), await msg())
        await g.click("[data-sc=ok]"); await g.click("#cf-yes"); await g.wait_for_timeout(900)
        chk("Inventaire : 17 → 16, produit non compté inchangé", await stock(A) == 16 and await stock(B) == 19 and (await persisted("products", A))["stock"] == 16, str(await stock(A)))

        # ----- préparation -----
        await tab("orders"); await E(f"()=>openDelivery({I['o']})"); await g.wait_for_timeout(200)
        await gun("5449000000996"); chk("Préparation au lecteur : article étranger refusé", "pas dans cette commande" in await msg(), await msg())
        for _ in range(3): await gun("3017620422003")
        chk("Préparation : le 3e article sur 2 est refusé", "déjà complet" in await msg() and await g.input_value(f"[data-scv='{A}']") == "2", await msg())
        chk("Préparation : manque signalé", "manque 1" in await g.inner_text("[data-sc=ok]"))
        await gun("036000291452"); await g.click("[data-sc=ok]"); await g.wait_for_timeout(200)
        chk("Préparation : quantités reportées", await g.input_value(f"[data-dq='{A}']") == "2" and "complet" in await g.inner_text("#dl-scanres"))
        await g.click("#dl-prep"); await g.wait_for_timeout(900); o = await persisted("orders", I["o"])
        chk("Préparée : contrôle gardé dans l'historique, stock inchangé", o["dlv"]["state"] == "preparee" and o["dlv"]["history"][-1].get("scan") == "2/2" and await stock(A) == 16, json.dumps(o["dlv"]))
        await E(f"()=>openDelivery({I['o']})"); await E(f"()=>openScan('prep',{{id:{I['o']}}})"); await gun("3017620422003"); await gun("3017620422003"); await g.click("[data-sc=ok]"); await g.wait_for_timeout(150)
        await g.fill(f"[data-dq='{A}']", "1"); await g.fill(f"[data-dq='{B}']", "1"); await remettre(g); await g.wait_for_timeout(900); o = await persisted("orders", I["o"])
        chk("Quantités changées après le scan : pas de mention de contrôle", "scan" not in o["dlv"]["history"][-1] and o["dlv"]["state"] == "partielle", json.dumps(o["dlv"]["history"][-1]))

        # ----- commande et caisse -----
        await tab("orders"); await g.click("#ord-new"); await g.wait_for_timeout(300)
        await gun("3017620422003"); await gun("3017620422003"); await gun("036000291452")
        chk("Commande : lignes ajoutées et cumulées", await E("()=>JSON.stringify(draft.lines.map(l=>[l.productId,l.qty]))") == json.dumps([[A,2],[B,1]], separators=(",",":")), await E("()=>JSON.stringify(draft.lines)"))
        await E("()=>{ draft=null; orderFormOpen=false; render(); openPOS(); }"); await g.wait_for_timeout(400)
        if await g.locator("#pos-root").count() == 0:
            await E("()=>{ S.cashSessions=(S.cashSessions||[]).concat([{id:nid(),openedAt:now(),openedBy:'test',float:0}]); closeModal(); openPOS(); }"); await g.wait_for_timeout(400)
        await g.focus("#pos-q"); await gun("3017620422003"); await gun("3017620422003")
        chk("Caisse au lecteur : 2 au panier, recherche vide", await E("()=>posState.lines[0].qty") == 2 and await g.input_value("#pos-q") == "", await E("()=>JSON.stringify(posState)"))
        await g.click("#pos-scan"); await g.wait_for_timeout(200)
        av = await E(f"()=>availableQty(S.products.find(p=>p.id==={A}))"); await E(f"()=>{{ posState.lines[0].qty={av}; }}"); await gun("3017620422003")
        chk("Caisse : impossible de scanner plus que le disponible", "disponible" in await msg() and await E("()=>posState.lines[0].qty") == av, await msg())
        await g.click("[data-sc=close]"); await E("()=>{ posState=null; closeModal(); }")

        # ----- champs et doublons -----
        await tab("products"); await g.click("[data-addtoggle=products]"); await g.fill("#p-name", "Produit doublon"); await g.wait_for_timeout(150); await gun("0036000291452")
        chk("Nouveau produit : le lecteur remplit le code-barres, le nom saisi reste intact", await g.input_value("#p-barcode") == "0036000291452" and await g.input_value("#p-name") == "Produit doublon")
        await g.click("#p-add"); await g.wait_for_timeout(300)
        chk("Même article en 12 ou 13 chiffres : doublon refusé", "déjà utilisé" in await g.inner_text("#toast") and await E("()=>S.products.length") == 3, await g.inner_text("#toast"))
        await g.fill("#p-barcode", ""); await g.wait_for_timeout(1300); await g.click("#p-add"); await g.wait_for_timeout(900)
        D = await E("()=>S.products.find(p=>p.name==='Produit doublon').id")

        # ----- codes internes et étiquettes -----
        await E("()=>{ window.print=()=>{ window.__printed=document.getElementById('printarea').innerHTML; }; }")
        await E("()=>openLabels()"); await g.click("#lb-gen"); await g.click("#cf-yes"); await g.wait_for_timeout(1000)
        ic = await E(f"()=>S.products.find(p=>p.id==={D}).barcode")
        chk("Code interne créé : EAN 13 valide, préfixe 20", ic and ic.startswith("20") and await E("c=>bcValid(c)", ic), str(ic))
        chk("Codes existants conservés", await E(f"()=>S.products.find(p=>p.id==={A}).barcode") == "3017620422003")
        await g.fill(f"[data-lb='{A}']", "25"); await g.fill(f"[data-lb='{D}']", "1"); await g.click("#lb-print")
        n = await E("()=>[(window.__printed.match(/class=\"lbl\"/g)||[]).length,(window.__printed.match(/class=\"lblp\"/g)||[]).length]")
        chk("Étiquettes : 26 sur 2 feuilles", n == [26, 2], str(n)); await E("()=>closeModal()")

        # ----- caméra : vraie image, vraie bibliothèque -----
        await E(CAM); await E("()=>openScan('recv')"); await E("()=>__show('3017620422003',0.12)"); await g.click("[data-sc=cam]")
        q = lambda i: E(f"()=>((SCAN.lines.find(l=>l.pid==={i})||{{}}).qty||0)")
        async def reads(i, n): return await until(lambda: _eq(q(i), n), timeout=12000)
        chk("Caméra : code lu, étiquette penchée", await reads(A, 1), await g.inner_text(".scan"))
        chk("Caméra arrière demandée, sans micro", await E("()=>__asked.video.facingMode.ideal==='environment'&&__asked.audio===false"))
        await g.wait_for_timeout(2500); chk("Caméra : un carton resté devant n'est compté qu'une fois", await q(A) == 1, str(await q(A)))
        await E("()=>__show(null)"); await g.wait_for_timeout(1900); await E("()=>__show('3017620422003')")
        chk("Caméra : carton suivant identique compté", await reads(A, 2))
        await E("()=>__show('036000291452')"); chk("Caméra : UPC lu", await reads(B, 1))
        await E("c=>__show(c)", ic); chk("Caméra : étiquette interne imprimée relue", await reads(D, 1))
        for c, lab in (("96385074","EAN 8"),("6191234567890","code sans clé valable (Code 128)"),("13017620422000","carton 14 chiffres (Code 128)")):
            await E("([i,c])=>{ S.products.find(p=>p.id===i).barcode=c; SCAN.lines=[]; }", [N, c]); await E("c=>__show(c)", c)
            chk("Étiquette relue par la caméra : " + lab, await reads(N, 1), await msg())
        await g.click("[data-sc=close]"); chk("Caméra éteinte à la fermeture", await E("()=>__tracks.every(t=>t.readyState==='ended')"))
        await E("()=>{ window.__deny=true; openScan('find'); }"); await g.click("[data-sc=cam]"); await g.wait_for_timeout(300)
        chk("Caméra refusée : explication claire, saisie toujours possible", "bloquée" in await g.inner_text("#scan-cam") and await g.locator("#scan-code").is_visible()); await g.click("[data-sc=close]")

        # ----- droits -----
        r = await E("()=>{ const u=me(), r=u.role, p=u.perms; u.role='staff'; u.perms={}; const k=isAdmin(); openScan('recv'); const a=!!SCAN; openScan('count'); const b=!!SCAN; if(SCAN) scanClose(); u.role=r; u.perms=p; return [k,a,b]; }")
        chk("Sans droit sur le stock : ni réception ni inventaire", r == [False, False, False], str(r))

        # ----- mobile -----
        b2, c2 = await new_ctx(pw, mobile=True); m = await c2.new_page(); log.attach(m, "mobile")
        await m.goto(url("gestion")); await owner_login(m)
        if await m.locator("#su-name").count():
            await m.fill("#su-name","Ablaye"); await m.fill("#su-login","ablaye"); await m.fill("#su-pass","test1234"); await m.fill("#su-pass2","test1234"); await m.click("#su-go"); await m.wait_for_timeout(1500)
        await m.evaluate(SEED); await m.evaluate(CAM); await m.evaluate("()=>{ tab='products'; render(); return __show('3017620422003'); }")
        await m.click(".mg-actions [aria-label='Scanner un code-barres']")
        ok = await until(lambda: m.evaluate("()=>location.hash.includes('/product/')"), timeout=12000)
        chk("Téléphone : la caméra s'ouvre seule et la fiche s'affiche", ok)
        await m.evaluate("()=>{ exitRecord(); render(); openScan('count'); }"); await m.wait_for_timeout(1500)
        w = await m.evaluate("()=>[document.documentElement.scrollWidth, innerWidth, Math.min(...[...document.querySelectorAll('.scan-q button,.scan-f .btn')].map(b=>b.getBoundingClientRect().height))]")
        chk("Téléphone : pas de débordement, boutons d'au moins 44 px", w[0] <= w[1] and w[2] >= 44, str(w))
        if os.environ.get("SHOTS"):
            await m.evaluate("()=>__show('036000291452')"); await m.wait_for_timeout(1500); await m.screenshot(path=os.environ["SHOTS"] + "/mobile-inventaire.png")
            await tab("products"); await g.screenshot(path=os.environ["SHOTS"] + "/produits.png")
            await E("()=>{ openScan('count'); }"); await gun("036000291452"); await g.screenshot(path=os.environ["SHOTS"] + "/inventaire.png"); await g.click("[data-sc=close]")
            await E("h=>{ document.body.innerHTML='<div style=\"background:#fff\">'+h+'</div>'; }", await E("()=>window.__printed")); await g.screenshot(path=os.environ["SHOTS"] + "/etiquettes.png")
        errs = [x for x in log.items if x[1] == "pageerror"]
        chk("Aucune erreur JavaScript", not errs, str(errs[:2]))
        await b2.close(); await b.close()
    bad = [n for n, ok in R if not ok]
    print(f"\n{len(R)-len(bad)}/{len(R)} réussis")
    print("échecs:", len(bad))
async def _eq(c, v): return (await c) == v
asyncio.run(main())
