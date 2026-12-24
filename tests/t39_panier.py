"""Panier client du Portail : quantités, calculs, disponibilités, suppression, persistance par client,
erreurs d'envoi, double soumission, validation, et rendu 390 / 768 / 1024 / 1440 px.
Mode « avant » : captures uniquement. Base de test isolée (faux Firebase en mémoire du navigateur)."""
import asyncio, sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from harness import *
R = []
def chk(n, ok, d=""): R.append((n, bool(ok))); print("OK  " if ok else "FAIL", n, ("" if ok else d))
N = lambda s: s.replace("\u202f", " ").replace("\xa0", " ")
SHOTS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "shots")
MODE = sys.argv[1] if len(sys.argv) > 1 else "apres"
WIDTHS = [390, 768, 1024, 1440]

SEED = r"""async()=>{
  const img=(c,t)=>'data:image/svg+xml;utf8,'+encodeURIComponent(`<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 120 120"><rect width="120" height="120" fill="#F6F4EF"/><rect x="30" y="22" width="60" height="78" rx="8" fill="${c}"/><text x="60" y="68" font-size="16" text-anchor="middle" fill="#fff" font-family="sans-serif">${t}</text></svg>`);
  const P=(name,family,price,stock,pic)=>{ const p={id:nid(),name,family,price,cost:Math.round(price*0.6),stock:0,alert:5,img:pic||null}; S.products.push(p); if(stock>0) stockMove(p,stock,'creation','','init'); return p; };
  P('Gobelet carton 8oz (carton de 1000)','Restauration & take-away',25000,120,img('#AD4F1D','8oz'));
  P('Boîte kraft repas 750 ml (carton de 300)','Restauration & take-away',32000,3,img('#7F5F18','750'));
  P('Serviettes papier 2 plis (carton de 2400)','Hygiène',18500,60,img('#24466A','2P'));
  P('Gants nitrile M (boîte de 100)','Médical',6500,0,img('#2E6B3E','M'));
  P('Assiettes bagasse 23 cm (carton de 500)','Écologique',41000,40,null);
  const c={id:nid(),matricule:nextMatricule(),name:'Awa Traiteur',email:'awa@test.sn',dial:'+221',local:'771112233',phone:'+221 771112233',tier:'detail',remise:0,customPrices:{},created:today()}; S.clients.push(c);
  await save(); await publishPublicCatalog(true); await _publishPortalInvoicesNow(); return S.products.length; }"""

async def signup(p, name, email):
    await p.evaluate("()=>{ go('client-auth'); switchAuth('signup'); }"); await p.wait_for_timeout(300)
    await p.fill("#a-name", name); await p.fill("#a-phone", "+221771112233"); await p.fill("#a-email", email); await p.fill("#a-pass", "secret12")
    await p.evaluate("()=>doSignup('client')"); await p.wait_for_timeout(1500)
    await p.evaluate(f"()=>{{ window.__fakeVerify('{email}'); return recheckVerified(); }}"); await p.wait_for_timeout(800)

FILL = r"""()=>{ const by=s=>catalogProducts.find(p=>p.name.startsWith(s));
  cart=[]; const add=(s,q)=>{ const p=by(s); cart.push({name:p.name,family:p.family,qty:q}); };
  add('Gobelet',4); add('Boîte kraft',5); add('Serviettes',2); add('Gants',1);
  if(typeof cartSave==='function') cartSave(); setTab('new'); return cart.length; }"""

async def shoot(ctx_pages, tag):
    for w in WIDTHS:
        p = ctx_pages
        await p.set_viewport_size({"width": w, "height": 900}); await p.wait_for_timeout(500)
        await p.screenshot(path=os.path.join(SHOTS, f"panier-{tag}-{w}.png"), full_page=True)

async def main():
    serve(); log = Log()
    async with async_playwright() as pw:
        b, ctx = await new_ctx(pw)
        g = await ctx.new_page(); log.attach(g, "gestion")
        await g.goto(url("gestion")); await owner_login(g)
        if await g.locator("#su-name").count():
            await g.fill("#su-name", "Ablaye"); await g.fill("#su-login", "admin"); await g.fill("#su-pass", "test1234"); await g.fill("#su-pass2", "test1234"); await g.click("#su-go"); await g.wait_for_timeout(1200)
        n = await g.evaluate(SEED); chk("Catalogue de test publié", n >= 5, str(n))
        p = await ctx.new_page(); log.attach(p, "portail")
        await p.goto(url("portail")); await p.wait_for_timeout(1500)
        await signup(p, "Awa", "awa@test.sn")
        await p.evaluate("()=>{ go('client'); setTab('new'); }"); await p.wait_for_timeout(1500)
        chk("Catalogue chargé dans le Portail", await p.evaluate("()=>catalogProducts.length") >= 5)
        if MODE == "avant":
            await p.evaluate("()=>{ cart=[]; setTab('new'); }"); await p.wait_for_timeout(600)
            await p.screenshot(path=os.path.join(SHOTS, "panier-avant-vide-1440.png"), full_page=True)
            await p.evaluate(FILL); await p.wait_for_timeout(800)
            await shoot(p, "avant")
            print(f"\n{sum(1 for _,o in R if o)}/{len(R)} réussis (captures avant)"); await b.close(); return
        if MODE == "shots":
            await p.evaluate("()=>{ cart=[]; cartSave(); setTab('new'); }"); await p.wait_for_timeout(600)
            await p.screenshot(path=os.path.join(SHOTS, "panier-apres-vide-1440.png"), full_page=True)
            await p.evaluate(FILL); await p.wait_for_timeout(800)
            await shoot(p, "apres"); await b.close(); return
        await run_checks(p, g, ctx, log)
        await b.close()
    bad = [x for x in log.items if x[1] == "pageerror"]
    chk("Aucune erreur JavaScript", not bad, str(bad[:3]))
    print(f"\n{sum(1 for _,o in R if o)}/{len(R)} réussis")

ORDERS = "()=>Object.values((JSON.parse(localStorage.getItem('__fakefs__'))||{}).portal_orders||{})"
DEVIS = "()=>Object.values((JSON.parse(localStorage.getItem('__fakefs__'))||{}).portal_devis||{})"
IDX = "(s)=>cart.findIndex(l=>l.name.startsWith(s))"

async def run_checks(p, g, ctx, log):
    P = p.evaluate
    async def line(s): return await P(IDX, s)
    async def txt(): return N(await p.inner_text(".ck"))
    # --- panier vide
    await P("()=>{ cart=[]; cartSave(); setTab('new'); }"); await p.wait_for_timeout(700)
    chk("Panier vide : bouton « Panier » de l'en-tête masqué", await P("()=>{ const b=document.getElementById('ck-hdr-btn'); return !b || getComputedStyle(b).display==='none'; }"))
    chk("Panier vide : état dédié et accès aux produits", "Votre panier est vide" in await txt() and await p.locator("#ck-shop .ck-pill").count() >= 5)
    chk("Produit en rupture non ajoutable depuis la liste", await p.locator(".ck-pill.out[disabled]").count() == 1)
    # ajout par clic
    await p.click(".ck-pill[data-add^='Serviettes']"); await p.wait_for_timeout(400)
    chk("Après ajout : bouton « Panier (1) » visible dans l'en-tête", await P("()=>{ const b=document.getElementById('ck-hdr-btn'); return !!b && getComputedStyle(b).display!=='none' && b.textContent.includes('(1)'); }"))
    chk("Ajout par clic : une ligne, sans doublon au second clic", await P("()=>cart.length")==1)
    await p.click(".ck-pill[data-add^='Serviettes']"); await p.wait_for_timeout(300)
    chk("Second clic : quantité 2 sur la même ligne", await P("()=>cart.length===1 && cart[0].qty===2"))
    # --- panier complet
    await P(FILL); await p.wait_for_timeout(900)
    T = await txt()
    chk("4 lignes avec photo, nom, référence, prix unitaire, disponibilité", await p.locator(".ck-line").count()==4 and await p.locator(".ck-line .ck-img img").count()==4 and "Réf." in T and any(u in T for u in ("/ unité", "/ carton", "/ paquet", "/ boîte", "/ colis")))
    chk("Total estimé = règle existante cartEstimate (303 500 F)", "303 500 F" in N(await p.inner_text("#ck-sum")) and await P("()=>cartEstimate()")==303500)
    chk("Nombre d'articles (12) affiché", "12 articles" in T)
    chk("Stock insuffisant signalé (5 pour 3)", "Stock insuffisant : 3 disponibles" in T)
    chk("Produit indisponible signalé", "Indisponible actuellement" in T)
    chk("Validation bloquée tant qu'il reste des articles à corriger", await P("()=>document.getElementById('ck-order').disabled") and "2 articles à corriger" in T)
    chk("Aucune fausse remise ni faux frais (tarif public)", "Remises" not in T and "Frais" not in T)
    i = await line("Boîte kraft")
    chk("Bouton + désactivé quand la quantité dépasse le stock", await P(f"()=>document.querySelector('[data-ckstep=\"{i}|1\"]').disabled"))
    await p.click(f"[data-ckfix='{i}']"); await p.wait_for_timeout(300)
    chk("« Ajuster à 3 » corrige la quantité et le total (239 500 F)", await P(f"()=>cart[{i}].qty")==3 and "239 500 F" in N(await p.inner_text("#ck-sum")))
    # --- saisie directe
    gi = await line("Gobelet")
    inp = f"[data-ckqty='{gi}']"
    await p.fill(inp, "abc"); await p.locator(inp).dispatch_event("change"); await p.wait_for_timeout(300)
    chk("Saisie invalide refusée avec message, quantité inchangée", await P(f"()=>cart[{gi}].qty")==4 and "Quantité invalide" in await txt())
    await p.fill(inp, "0"); await p.locator(inp).dispatch_event("change"); await p.wait_for_timeout(300)
    chk("Quantité 0 refusée", await P(f"()=>cart[{gi}].qty")==4)
    await p.fill(inp, "200"); await p.locator(inp).dispatch_event("change"); await p.wait_for_timeout(300)
    chk("Quantité supérieure au stock ramenée au stock (120) avec explication", await P(f"()=>cart[{gi}].qty")==120 and "ajustée au stock disponible (120)" in await txt())
    await p.fill(inp, "4"); await p.locator(inp).press("Enter"); await p.wait_for_timeout(300)
    chk("Saisie valide + Entrée appliquée, sous-total ligne mis à jour", await P(f"()=>cart[{gi}].qty")==4 and "100 000 F" in N(await p.inner_text(f"[data-ckline='{gi}'] .ck-sub")))
    # --- adresse conservée pendant les mises à jour
    await p.fill("#o-zone", "Plateau, rue 10"); await p.fill("#o-note", "Livrer le matin")
    si = await line("Serviettes")
    await p.click(f"[data-ckstep='{si}|1']"); await p.wait_for_timeout(300)
    chk("+ met à jour la quantité sans effacer adresse et note", await P(f"()=>cart[{si}].qty")==3 and await p.input_value("#o-zone")=="Plateau, rue 10" and await p.input_value("#o-note")=="Livrer le matin")
    # --- suppression + annulation
    gn = await line("Gants")
    await p.click(f".ck-del[data-ckdel='{gn}']"); await p.wait_for_timeout(300)
    chk("Suppression d'un article", await P("()=>cart.length")==3)
    await p.click("#toast .ck-undo"); await p.wait_for_timeout(300)
    chk("Annulation de la suppression", await P("()=>cart.length")==4)
    gn = await line("Gants"); await p.click(f".ck-del[data-ckdel='{gn}']"); await p.wait_for_timeout(300)
    chk("Plus aucun article bloquant : validation possible", not await P("()=>document.getElementById('ck-order').disabled"))
    chk("Étape « Validation » atteinte dans l'indicateur", await p.locator(".ck-step-cur").inner_text()=="3Validation" or "Validation" in await p.locator(".ck-step-cur").inner_text())
    # --- persistance par client
    await p.reload(); await p.wait_for_timeout(2200); await P("()=>{ go('client'); setTab('new'); }"); await p.wait_for_timeout(1200)
    chk("Panier conservé après rechargement (3 lignes, mêmes quantités)", await P("()=>JSON.stringify(cart.map(l=>l.qty))")=="[4,3,3]", await P("()=>JSON.stringify(cart)"))
    await p.fill("#o-zone", "Plateau, rue 10"); await p.fill("#o-note", "Livrer le matin")
    # --- le stock change entre-temps : contrôle juste avant l'envoi
    await g.evaluate("""async()=>{ const p=S.products.find(x=>x.name.startsWith('Gobelet')); stockMove(p, -(p.stock-2), 'ajustement','','test'); await save(); await publishPublicCatalog(true); }""")
    await P("()=>submitOrder()"); await p.wait_for_timeout(1500)
    n0 = len(await P(ORDERS))
    chk("Stock réduit entre-temps : détecté avant l'envoi, aucune commande créée", n0==0 and "Stock insuffisant : 2 disponibles" in await txt() and await p.locator("#cm-ok").count()==0)
    gi = await line("Gobelet"); await p.click(f"[data-ckfix='{gi}']"); await p.wait_for_timeout(300)
    # --- 1) échec réel (rien n'est écrit) : message, panier conservé
    await P("""()=>{ window.__realInsert=dbInsert; dbInsert=async(t,r)=>{ throw new Error('réseau interrompu'); }; }""")
    await P("()=>submitOrder()"); await p.wait_for_timeout(1500); await p.click("#cm-ok"); await p.wait_for_timeout(1200)
    T = await txt()
    chk("Échec d'envoi : message clair, panier conservé, aucune commande", "n'a pas pu être envoyée" in T and await P("()=>cart.length")==3 and len(await P(ORDERS))==0)
    chk("Bouton réactivé après l'échec", not await P("()=>document.getElementById('ck-order').disabled"))
    first_id = await P("()=>_ckPending && _ckPending.row.id")
    # --- 2) nouvel essai dont la réponse se perd APRÈS l'écriture : reconnu comme envoyé, sans doublon
    await P("""()=>{ window.__fails=1; dbInsert=async(t,r)=>{ await window.__realInsert(t,r); if(window.__fails-->0) throw new Error('réponse perdue'); }; }""")
    await P("()=>submitOrder()"); await p.wait_for_timeout(1500)
    # double clic sur la confirmation + appels concurrents
    await P("()=>{ const b=document.getElementById('cm-ok'); b.click(); _doSubmitOrder(); _doSubmitOrder(); }"); await p.wait_for_timeout(2000)
    orders = await P(ORDERS)
    chk("Réponse perdue + double soumission : une seule commande, même identifiant que le premier essai", len(orders)==1 and orders[0].get("id")==first_id, str([len(orders), first_id]))
    chk("Réponse perdue : le client voit la confirmation (commande bien reçue)", await P("()=>acctTab")=="orders")
    await P("()=>{ dbInsert=window.__realInsert; }")
    o = orders[0] if orders else {}
    exp_items = [["Gobelet",2,25000],["Boîte kraft",3,32000],["Serviettes",3,18500]]
    ok_items = len(o.get("items",[]))==3 and all(any(it["name"].startswith(n) and it["qty"]==q and it["estPrice"]==pu and it.get("productId") is not None for it in o["items"]) for n,q,pu in exp_items)
    chk("Lignes envoyées : quantités, produit et prix estimé exacts", ok_items, json.dumps(o.get("items"))[:300])
    chk("Total estimé envoyé = 2×25 000 + 3×32 000 + 3×18 500 = 201 500", o.get("estTotal")==201500, str(o.get("estTotal")))
    print("ROW", json.dumps({k:o.get(k) for k in ("status","client_email","zone","note","delivery")}, ensure_ascii=False))
    chk("Commande au statut « new », rattachée au client, adresse et note transmises", o.get("status")=="new" and o.get("client_email")=="awa@test.sn" and o.get("zone")=="Plateau, rue 10" and o.get("note")=="Livrer le matin")
    chk("Après envoi : panier vidé (mémoire et appareil), page Mes commandes", await P("()=>cart.length===0 && acctTab==='orders' && JSON.parse(localStorage.getItem('dv-cart-'+session.id)).lines.length===0"))
    await P("()=>closeModal()")
    # --- devis autorisé même au-delà du stock
    await P("()=>{ const pr=catalogProducts.find(p=>p.name.startsWith('Boîte kraft')); cart=[{name:pr.name,family:pr.family,qty:50}]; cartSave(); setTab('new'); }"); await p.wait_for_timeout(800)
    await P("()=>submitDevis()"); await p.wait_for_timeout(500); await p.click("#cm-ok"); await p.wait_for_timeout(1500)
    dv = await P(DEVIS)
    chk("Demande de devis possible au-delà du stock (50 boîtes)", len(dv)==1 and dv[0]["items"][0]["qty"]==50)
    # --- états de chargement et d'erreur de synchronisation
    await P("()=>{ window.__cat=catalogProducts; catalogProducts=[]; catalogError=false; cart=[{name:window.__cat[0].name,family:'',qty:1}]; setTab('new'); }"); await p.wait_for_timeout(500)
    chk("Chargement : prix en attente, validation désactivée", "Chargement des prix" in await txt() and await P("()=>document.getElementById('ck-order').disabled"))
    await P("()=>{ catalogError=true; ckRefresh(); }"); await p.wait_for_timeout(300)
    chk("Erreur de synchronisation : message et bouton Réessayer", "Synchronisation impossible" in await txt() and await p.locator("[data-ckretry]").count()==1)
    await P("()=>{ catalogProducts=window.__cat; catalogError=false; setTab('new'); }"); await p.wait_for_timeout(500)
    # --- responsive
    await P(FILL); await p.wait_for_timeout(700)
    for w in WIDTHS:
        await p.set_viewport_size({"width": w, "height": 900}); await p.wait_for_timeout(400)
        ov = await P("()=>document.documentElement.scrollWidth - innerWidth")
        bar = await P("()=>getComputedStyle(document.getElementById('ck-bar')).display")
        if ov>0: print("WIDE", await P("()=>[...document.querySelectorAll('body *')].filter(e=>{ if(e.getBoundingClientRect().right<=innerWidth+1) return false; for(let a=e.parentElement;a&&a!==document.body;a=a.parentElement){ const o=getComputedStyle(a).overflowX; if(o!=='visible') return false; } return true; }).slice(0,6).map(e=>e.tagName+'.'+e.className+' '+Math.round(e.getBoundingClientRect().right)).join(' | ')"))
        chk(f"{w} px : aucun débordement horizontal", ov <= 0, str(ov))
        chk(f"{w} px : barre de validation fixe {'présente' if w<=900 else 'absente (récapitulatif latéral)'}", (bar!="none")==(w<=900), bar)
        if w >= 1024:
            chk(f"{w} px : récapitulatif collant pendant le défilement", await P("()=>getComputedStyle(document.querySelector('.ck-aside')).position")=="sticky")
        if w <= 900:
            hit = await P("()=>{ const b=document.querySelector('#ck-bar .ck-cta').getBoundingClientRect(); const e=document.elementFromPoint(b.left+b.width/2,b.top+b.height/2); return !!(e&&e.closest('#ck-bar')); }")
            chk(f"{w} px : bouton de validation fixe cliquable (non masqué)", hit)
        await p.screenshot(path=os.path.join(SHOTS, f"panier-apres-{w}.png"), full_page=True)
    # --- cloisonnement : un autre client sur le même appareil ne voit pas ce panier
    await P("()=>{ cart=[{name:catalogProducts[0].name,family:'',qty:7}]; cartSave(); }")
    await P("()=>logout()"); await p.wait_for_timeout(800)
    chk("Déconnexion : panier retiré de l'écran", await P("()=>cart.length")==0)
    await signup(p, "Binta", "binta@test.sn")
    await P("()=>{ go('client'); setTab('new'); }"); await p.wait_for_timeout(1200)
    chk("Autre client : panier vide, rien du panier d'Awa", await P("()=>cart.length")==0 and "Votre panier est vide" in await txt())
asyncio.run(main())
