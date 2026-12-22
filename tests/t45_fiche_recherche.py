"""P1-5 : fiche produit et recherche du Portail. Publication depuis Gestion (sans donnée interne), 30 recherches
types (fautes, accents, pluriels, références, synonymes), fiche (prix, stock, quantités, lien partageable, retour),
panier commencé sans compte, tarif client, rendu 390 / 768 / 1024 / 1440 px. Faux Firebase : aucune donnée réelle.
Captures : python3 t45_fiche_recherche.py shots"""
import asyncio, sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from harness import *
R = []
def chk(n, ok, d=""): R.append((n, bool(ok))); print("OK  " if ok else "FAIL", n, ("" if ok else d))
N = lambda s: s.replace("\u202f", " ").replace("\xa0", " ")
SHOTS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "shots")
SHOOT = len(sys.argv) > 1 and sys.argv[1] == "shots"

SEED = r"""async()=>{
  const img=(c,t)=>'data:image/svg+xml;utf8,'+encodeURIComponent(`<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 120 120"><rect width="120" height="120" fill="#F6F4EF"/><rect x="30" y="22" width="60" height="78" rx="8" fill="${c}"/><text x="60" y="68" font-size="16" fill="#fff" text-anchor="middle">${t}</text></svg>`);
  const F=FAMILIES;
  const P=(name,f,price,stock,x)=>{ const p=Object.assign({id:nid(),name,family:F[f],price,cost:Math.round(price*0.6)+7,stock:0,alert:5,img:null},x||{}); S.products.push(p); if(stock>0) stockMove(p,stock,'creation','','init'); return p; };
  P('Gobelet carton 20 cl',0,25000,120,{sku:'GOB-20CL-1000',unit:'carton de 1000',brand:'Teranga Pack',barcode:'6041234567890',description:'Gobelet en carton double paroi pour boissons chaudes.\nCompatible couvercle 80 mm. <b>x</b>',img:img('#AD4F1D','20cl')});
  P('Gobelet carton 33 cl',0,31000,60,{sku:'GOB-33CL-1000',unit:'carton de 1000',brand:'Teranga Pack',img:img('#AD4F1D','33cl')});
  P('Couvercle gobelet 80 mm',0,12000,80,{sku:'COU-80-1000',unit:'carton de 1000'});
  P('Boîte kraft repas 750 ml (carton de 300)',0,32000,3,{sku:'BOI-750',img:img('#7F5F18','750')});
  P('Barquette aluminium 1 L',0,18000,40,{sku:'BAR-ALU-1L'});
  P("Sac kraft à poignées L'Élégant",0,15000,40,{sku:'SAC-KR'});
  P('Papier hygiénique double épaisseur (x48)',1,15000,30,{sku:'PH-48'});
  P('Essuie-tout industriel',1,9500,22,{sku:'ESS-IND'});
  P('Sac poubelle 100 L (x50)',1,6500,70,{sku:'POU-100'});
  P('Lingettes désinfectantes',1,4200,18,{sku:'LIN-01'});
  P('Gants nitrile M (boîte de 100)',2,6500,0,{sku:'GAN-NIT-M',brand:'MediPlus'});
  P('Gants latex L (boîte de 100)',2,5200,45,{sku:'GAN-LAT-L',brand:'MediPlus'});
  P('Masques chirurgicaux 3 plis (x50)',2,4500,90,{sku:'MAS-3P'});
  P('Seringues 5 ml (x100)',2,12000,15,{sku:'SER-5'});
  P('Nappe jetable 1,2 m',3,8500,25,{sku:'NAP-120'});
  P('Serviettes papier 2 plis (carton de 2400)',3,18500,60,{sku:'SRV-2P'});
  P('Assiettes bagasse 23 cm (carton de 500)',4,41000,40,{sku:'ASS-BAG-23',description:'Fibre de canne à sucre.'});
  P('Couverts bois (x100)',4,3500,200,{sku:'CVB-100'});
  P('Paille papier (x500)',4,5500,150,{sku:'PAI-500'});
  P('Toner laser noir',5,32000,12,{sku:'TON-NR',brand:'HP'});
  P('Ramette papier A4 80 g',6,3800,300,{sku:'RAM-A4'});
  P('Chaise de bureau ergonomique',7,65000,6,{sku:'CHA-ERG'});
  S.promos=(S.promos||[]).concat([{id:nid(),target:'prod:'+S.products.find(p=>p.sku==='GOB-33CL-1000').id,pct:10,label:'Test',active:true}]);
  S.clients.push({id:nid(),matricule:nextMatricule(),name:'Awa Traiteur',email:'awa@test.sn',dial:'+221',local:'771112233',phone:'+221 771112233',tier:'gros',remise:20,customPrices:{},created:today()});
  await save(); await publishPublicCatalog(true); await _publishPortalInvoicesNow(); return S.products.length; }"""

# (recherche tapée, début du nom attendu en tête)
QUERIES = [("gobelet","Gobelet carton"),("gobelets","Gobelet carton"),("goblet","Gobelet carton"),("gobelé carton","Gobelet carton"),("GOBELET 33","Gobelet carton 33"),
  ("gobelet 20cl","Gobelet carton 20"),("verre carton","Gobelet carton"),("couvercle","Couvercle"),("boite repas","Boîte kraft"),("boîte kraft","Boîte kraft"),
  ("barquete alu","Barquette"),("sac poubele","Sac poubelle"),("sac poubelle 100","Sac poubelle"),("papier toilette","Papier hygiénique"),("PQ","Papier hygiénique"),
  ("papier igienique","Papier hygiénique"),("sopalin","Essuie-tout"),("gant nitrile","Gants nitrile"),("gants latex","Gants latex"),("masque","Masques"),
  ("seringue 5ml","Seringues"),("asiette","Assiettes"),("assiete canne","Assiettes"),("fourchette","Couverts"),("servietes","Serviettes"),
  ("encre hp","Toner"),("papier a4","Ramette"),("cha-erg","Chaise"),("gob33cl1000","Gobelet carton 33"),("6041234567890","Gobelet carton 20")]

async def signup(p, name, email):
    await p.fill("#a-name", name); await p.fill("#a-phone", "+221771112233"); await p.fill("#a-email", email); await p.fill("#a-pass", "secret12")
    await p.evaluate("()=>doSignup('client')"); await p.wait_for_timeout(1500)
    await p.evaluate(f"()=>{{ window.__fakeVerify('{email}'); return recheckVerified(); }}"); await p.wait_for_timeout(800)

async def main():
    serve(); log = Log()
    async with async_playwright() as pw:
        b, ctx = await new_ctx(pw)
        g = await ctx.new_page(); log.attach(g, "gestion")
        await g.goto(url("gestion")); await owner_login(g)
        if await g.locator("#su-name").count():
            await g.fill("#su-name", "Ablaye"); await g.fill("#su-login", "admin"); await g.fill("#su-pass", "test1234"); await g.fill("#su-pass2", "test1234"); await g.click("#su-go"); await g.wait_for_timeout(1200)
        await g.evaluate(SEED)
        cat = await g.evaluate("()=>JSON.parse(localStorage.getItem('__fakefs__')).portal_public.catalog.products")
        gob = next(x for x in cat if x.get("sku") == "GOB-20CL-1000")
        chk("Gestion publie référence, conditionnement, marque, code-barres, description", gob["unit"] == "carton de 1000" and gob["brand"] == "Teranga Pack" and gob["barcode"] == "6041234567890" and "double paroi" in gob["desc"])
        permis = {"id","name","family","price","img","stock","promoPct","promoPrice","sku","unit","brand","barcode","desc"}
        chk("Aucune donnée interne publiée (coût, seuil, notes)", all(set(x) <= permis for x in cat), str(set().union(*map(set, cat)) - permis))
        chk("Champ vide non publié", "brand" not in next(x for x in cat if x.get("sku") == "SAC-KR"))
        pid = {x["sku"]: str(x["id"]) for x in cat if x.get("sku")}
        await g.close()

        p = await ctx.new_page(); log.attach(p, "portail"); P = p.evaluate
        await p.goto(url("portail")); await p.wait_for_timeout(1500)
        async def txt(): return N(await p.inner_text("#pd-root"))
        # --- moteur
        bad = []
        for q, want in QUERIES:
            r = await P("q=>srSearch(q).items.slice(0,3).map(p=>p.name)", q)
            if not r or not r[0].startswith(want): bad.append((q, want, r))
        chk(f"30 recherches types : bon produit en tête ({len(QUERIES)-len(bad)}/30)", len(QUERIES) == 30 and not bad, str(bad))
        chk("Recherche sans rapport : aucun résultat inventé", await P("()=>srSearch('tracteur').items.length") == 0)
        chk("Une orthographe juste ne ramène pas d'à-peu-près", await P("()=>srSearch('gants').items.every(p=>/^Gants/.test(p.name))"))
        chk("Mots en partie absents : résultats proches, annoncés comme tels", await P("()=>{ const r=srSearch('gobelet violet'); return r.approx && r.items[0].name.startsWith('Gobelet'); }"))
        # --- suggestions depuis l'accueil
        await p.fill("#sr-q", "gobelt"); await p.wait_for_timeout(200)
        chk("Accueil : suggestions avec photo, référence et prix", await p.locator("#sr-pop .sr-opt[data-pd]").count() >= 2 and "GOB-20CL-1000" in await p.inner_text("#sr-pop") and "25 000 F" in N(await p.inner_text("#sr-pop")))
        await p.keyboard.press("Escape"); chk("Échap ferme les suggestions", await p.locator("#sr-pop").is_hidden())
        await p.fill("#sr-q", "<img src=x onerror=window.__xss=1>"); await p.wait_for_timeout(200)
        chk("Texte recherché jamais interprété comme du code", not await P("()=>window.__xss") and await p.locator("#sr-pop img[src='x']").count() == 0)
        await p.fill("#sr-q", "gobelet carton 20"); await p.keyboard.press("ArrowDown"); await p.keyboard.press("Enter"); await p.wait_for_timeout(500)
        chk("Clavier (flèche puis Entrée) : ouvre la fiche", await P("()=>view") == "product" and "Gobelet carton 20 cl" in await txt())
        # --- fiche
        T = await txt()
        chk("Fiche : référence, marque, conditionnement, famille, code-barres, description", all(x in T for x in ["GOB-20CL-1000", "Teranga Pack", "carton de 1000", "Restauration", "6041234567890", "double paroi"]))
        chk("Fiche : prix, prix à la pièce, disponibilité", "25 000 F" in T and "25 F la pièce" in T and "En stock" in T, T[:400])
        chk("Description affichée en texte (jamais en HTML)", "<b>x</b>" in T and await p.locator(".pd-desc b").count() == 0)
        chk("Titre de l'onglet et adresse au nom du produit", "Gobelet carton 20 cl" in await p.title() and ("?produit=" + pid["GOB-20CL-1000"]) in p.url)
        rel = await P("()=>[...document.querySelectorAll('.pd-rel .prod-nm')].map(e=>e.textContent)")
        chk("Même famille : 4 produits, le plus proche d'abord, sans lui-même", len(rel) == 4 and rel[0].startswith("Gobelet carton 33") and not any(x.startswith("Gobelet carton 20") for x in rel), str(rel))
        await p.click("[data-pdstep='1']"); await p.click("[data-pdstep='1']")
        chk("Quantité 3 : total 75 000 F", "75 000 F" in N(await p.inner_text(".pd-buy")))
        await p.fill("#pd-qty", "abc"); await p.keyboard.press("Enter"); await p.wait_for_timeout(100)
        chk("Quantité invalide refusée", "Quantité invalide" in await txt() and await P("()=>pdQty") == 3)
        await p.fill("#pd-qty", "500"); await p.keyboard.press("Enter"); await p.wait_for_timeout(100)
        chk("Quantité limitée au stock (120)", await P("()=>pdQty") == 120 and "(120)" in await txt())
        # --- retour arrière
        await p.click(".pd-rel .prod-nm a"); await p.wait_for_timeout(300)
        chk("Produit de la même famille : sa fiche, quantité remise à 1", "Gobelet carton 33 cl" in await txt() and await P("()=>pdQty") == 1)
        chk("Promotion : prix remisé et ancien prix", "27 900 F" in await txt() and "31 000 F" in await txt())
        await p.go_back(); await p.wait_for_timeout(300); chk("Retour : fiche précédente", "Gobelet carton 20 cl" in await txt())
        await p.go_back(); await p.wait_for_timeout(300); chk("Retour : accueil", await P("()=>view") == "home" and "produit=" not in p.url)
        # --- lien direct, rupture, produit retiré
        await p.goto(url("portail") + "?produit=" + pid["GAN-NIT-M"]); await p.wait_for_timeout(1500); T = await txt()
        chk("Lien direct : rupture annoncée, ajout impossible, WhatsApp proposé", "Indisponible actuellement" in T and await p.locator("[data-pdadd]").count() == 0 and "wa.me/" in (await p.get_attribute(".pd-buy a", "href") or ""))
        await p.goto(url("portail") + "?produit=999999"); await p.wait_for_timeout(1500)
        chk("Produit retiré : message clair, pas de page vide", "n'est plus au catalogue" in await txt())
        await p.click("#pd-root button"); await p.wait_for_timeout(300)
        chk("Sortie de la fiche : adresse nettoyée", await P("()=>view") == "catalog" and "produit=" not in p.url)
        # --- catalogue
        await p.click("#cat-search"); await p.keyboard.type("asiete", delay=30); await p.wait_for_timeout(150)
        chk("Catalogue : résultats pendant la frappe, champ toujours actif", await P("()=>document.activeElement.id==='cat-search' && document.querySelectorAll('#cat-live .prod-card').length===1"))
        await p.fill("#cat-search", "gobelet"); await p.click("[data-catf='Médical']", timeout=2000) if await p.locator("[data-catf='Médical']").count() else None
        chk("Pendant une recherche : seules les familles concernées, avec leur nombre", await p.locator("[data-catf='Médical']").count() == 0 and "(3)" in await p.inner_text("[data-catf='Restauration & take-away']"))
        await P("()=>{ catFilter='Médical'; rerenderCatalog(); }")
        chk("Rien dans la famille choisie : résultats ailleurs signalés", "dans tout le catalogue" in await p.inner_text("#cat-live"))
        await p.click(".cat-info button"); chk("« Tout afficher » les montre", await p.locator("#cat-live .prod-card").count() == 3)
        await p.fill("#cat-search", "tracteur"); chk("Aucun résultat : demande WhatsApp proposée", await p.locator("#cat-live a[href*='wa.me']").count() == 1)
        await p.fill("#cat-search", ""); await p.wait_for_timeout(100)
        chk("Recherche effacée : catalogue complet par famille", await p.locator("#cat-live .prod-card").count() == len(cat) and await p.locator("#cat-live .cat-group").count() > 3)
        await p.click("text=L'Élégant"); await p.wait_for_timeout(300); chk("Nom avec apostrophe et accents : fiche ouverte", "L'Élégant" in await txt())
        # --- panier sans compte, repris à la connexion
        await p.goto(url("portail") + "?produit=" + pid["BOI-750"]); await p.wait_for_timeout(1500)
        chk("Stock faible annoncé", "Plus que 3 en stock" in await txt())
        await p.fill("#pd-qty", "2"); await p.click(".pd-buy [data-pdadd]"); await p.wait_for_timeout(200)
        chk("Ajout sans compte : confirmation et quantité au panier", "2 ajouté(s) au panier" in await txt() and await P("()=>cart[0].qty") == 2)
        await p.fill("#pd-qty", "5"); await p.click(".pd-buy [data-pdadd]"); await p.wait_for_timeout(200)
        chk("Le panier compte dans le stock restant (1)", "(1)" in await txt() and await P("()=>cart[0].qty") == 2)
        await p.click(".pd-buy [data-pdadd]"); await p.wait_for_timeout(200)
        chk("Tout le stock au panier : bouton bloqué", await P("()=>cart[0].qty") == 3 and await p.locator(".pd-buy [data-pdadd]").is_disabled())
        await p.reload(); await p.wait_for_timeout(1500)
        chk("Panier sans compte conservé après rechargement", await P("()=>cart.length===1&&cart[0].qty===3"))
        await p.click("[data-pdcart]"); await p.wait_for_timeout(300); await P("()=>switchAuth('signup')"); await signup(p, "Awa", "awa@test.sn")
        chk("Après connexion : panier ouvert avec l'article choisi", await P("()=>view==='client'&&acctTab==='new'&&cart.length===1&&cart[0].qty===3"))
        chk("Panier : recherche tolérante (« gobelt »)", await P("()=>{ const q=document.getElementById('ck-q'); q.value='gobelt'; ckFilter(); return [...document.querySelectorAll('.ck-pill')].filter(x=>!x.hidden).length; }") == 3)
        # --- tarif client
        await P("()=>loadMyPricing()"); await p.click(".ck-name a"); await p.wait_for_timeout(500); T = await txt()
        chk("Tarif du client connecté (−20 %) et prix public barré", "25 600 F" in T and "32 000 F" in T and "−20 %" in T, T[:300])
        chk("Son panier n'est pas modifié par la consultation", await P("()=>cart.length===1&&cart[0].qty===3"))
        await P("()=>setLang('en')"); chk("Fiche en anglais", "Add to cart" in await txt() or "All stock is in your cart" in await txt()); await P("()=>setLang('fr')")
        # --- rendu
        await P(f"()=>{{ cart=[]; cartSave(); openProduct('{pid['GOB-20CL-1000']}'); }}")
        for w in [390, 768, 1024, 1440]:
            await p.set_viewport_size({"width": w, "height": 900}); await p.wait_for_timeout(450)
            chk(f"{w} px : aucun débordement horizontal", await P("()=>document.documentElement.scrollWidth<=innerWidth+1"))
            if w == 390:
                chk("390 px : barre d'achat visible au-dessus du menu", await P("()=>{ const a=document.querySelector('.pd-bar').getBoundingClientRect(), m=document.querySelector('.m-tabbar').getBoundingClientRect(); return a.height>40 && a.bottom<=m.top+1; }"))
                chk("390 px : boutons d'au moins 44 px", await P("()=>[...document.querySelectorAll('.pd-bar button,.pd-qty button,.pd-btn,.pd-foot button,.pd-media .prod-fav')].filter(e=>e.offsetParent||getComputedStyle(e).position==='fixed').every(e=>e.getBoundingClientRect().height>=43.5)"))
            if SHOOT: await p.screenshot(path=os.path.join(SHOTS, f"fiche-{w}.png"), full_page=(w != 390))
        if SHOOT:
            await P("()=>{ localStorage.setItem('distrivia-theme','dark'); applyTheme(); }"); await p.wait_for_timeout(500); await p.screenshot(path=os.path.join(SHOTS, "fiche-sombre.png"))
            await P("()=>{ go('home'); }"); await p.fill("#sr-q", "gobelt"); await p.wait_for_timeout(300); await p.screenshot(path=os.path.join(SHOTS, "accueil-sombre.png"))
            await P("()=>{ localStorage.setItem('distrivia-theme','light'); applyTheme(); }"); await p.wait_for_timeout(500); await p.screenshot(path=os.path.join(SHOTS, "accueil-1440.png"))
            await p.set_viewport_size({"width": 390, "height": 844}); await p.wait_for_timeout(450); await P("()=>go('home')"); await p.fill("#sr-q", "gobelt"); await p.wait_for_timeout(300); await p.screenshot(path=os.path.join(SHOTS, "accueil-390.png"))
        await p.set_viewport_size({"width": 390, "height": 844}); await p.wait_for_timeout(450)
        await P("()=>go('catalog')"); await p.fill("#cat-search", "gobelt"); await p.wait_for_timeout(200)
        chk("Téléphone : la recherche garde l'affichage mobile", await p.locator(".mp-top").count() == 1 and await p.locator("#cat-live .prod-card").count() == 3)
        if SHOOT: await p.screenshot(path=os.path.join(SHOTS, "catalogue-390.png"), full_page=True)
        await p.click("#cat-live .prod-nm a"); await p.wait_for_timeout(300); await p.click(".mp-back"); await p.wait_for_timeout(300)
        chk("Téléphone : la flèche ramène au catalogue, recherche conservée", await P("()=>view==='catalog'") and await p.input_value("#cat-search") == "gobelt")
        await b.close()
        # --- téléphone couché
        b2, c2 = await new_ctx(pw, mobile=True); m = await c2.new_page(); log.attach(m, "portail-mobile")
        await m.set_viewport_size({"width": 844, "height": 390}); await m.goto(url("portail")); await m.wait_for_timeout(1200)
        chk("Téléphone couché : page visible", await m.evaluate("()=>{ const e=document.querySelector('#sr-q'); return !!e && e.getBoundingClientRect().width>200; }"))
        await b2.close()
    bad = [x for x in log.items if x[1] == "pageerror"]
    chk("Aucune erreur JavaScript", not bad, str(bad[:3]))
    print(f"\n{sum(1 for _,o in R if o)}/{len(R)} réussis")
    sys.exit(0 if all(o for _, o in R) else 1)
asyncio.run(main())
