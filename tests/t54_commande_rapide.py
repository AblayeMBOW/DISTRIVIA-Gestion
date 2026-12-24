"""Commande rapide du Portail (24/12/2026) : renouveler la dernière commande en une feuille (prix et stock du jour, livraison
reprise, panier intact, aucun doublon), première commande sans rien retaper, email confirmé détecté tout seul, quantité saisie
au catalogue, références uniques, cloisonnement entre comptes, 360 à 1440 px. Faux Firebase : aucune donnée réelle."""
import asyncio, sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from harness import *
R = []
def chk(n, ok, d=""): R.append((n, bool(ok))); print("OK  " if ok else "FAIL", n, "" if ok else d)
N = lambda s: s.replace("\u202f", " ").replace("\xa0", " ")
SHOTS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "shots")
CATALOGUE = """()=>{ const L=[["Gobelet carton 25cl (carton de 1000)","Restauration & take-away",13000,40],["Boites Kraft 1000 ml","Restauration & take-away",12500,3],["Papier hygiénique double (colis de 96)","Hygiène & entretien",16500,60],
 ["Gants nitrile (boîte de 100)","Médical",4800,0],["Couverts bambou (carton de 1000)","Écologique",17000,50],["Sac kraft moyen (paquet de 500)","Restauration & take-away",11500,80]];
 const db=JSON.parse(localStorage.getItem('__fakefs__')||'{}'); db.portal_public={catalog:{products:L.map((x,i)=>({id:i+1,name:x[0],family:x[1],price:x[2],stock:x[3]}))}}; localStorage.setItem('__fakefs__',JSON.stringify(db)); }"""
COMPTE = """async([mail,uid,cmds,fiche])=>{ const a=JSON.parse(localStorage.getItem('__fakeauth__')||'{}'); a[mail]={uid,pass:'secret12',verified:true,name:'Awa'}; localStorage.setItem('__fakeauth__',JSON.stringify(a));
 const db=JSON.parse(localStorage.getItem('__fakefs__')||'{}'); (db.portal_clients=db.portal_clients||{})[uid]=Object.assign({uid,name:'Awa Traiteur',email:mail,phone:'+221 77 111 22 33',details:{zone:'Médina'},kind:'client'},fiche||{});
 db.portal_orders=db.portal_orders||{}; cmds.forEach(c=>{ db.portal_orders[c.id]=Object.assign({client_id:uid,client_name:'Awa Traiteur',client_email:mail,client_phone:'+221 77 111 22 33',note:'',delivery:'delivery',zone:'Plateau, rue 10',status:'delivered'},c); }); localStorage.setItem('__fakefs__',JSON.stringify(db)); }"""
IT = lambda *l: [{"name": n, "family": "", "qty": q, "productId": i, "estPrice": pr} for n, i, q, pr in l]
G, B, H, X = ("Gobelet carton 25cl (carton de 1000)", 1), ("Boites Kraft 1000 ml", 2), ("Papier hygiénique double (colis de 96)", 3), ("Gants nitrile (boîte de 100)", 4)
CMDS = [{"id": "a1", "ref": "WEB-2026-AAAAA", "created": "2026-12-10T09:00:00Z", "items": IT((*H, 9, 16500))},
        {"id": "a2", "ref": "WEB-2026-ZZZZZ", "created": "2026-12-20T08:00:00Z", "items": IT((*H, 1, 16500))},
        {"id": "a3", "ref": "WEB-2026-BBBBB", "created": "2026-12-20T15:00:00Z", "note": "Sonner au portail", "items": IT((*G, 4, 12000), (*B, 5, 12500), (*H, 2, 16500), (*X, 1, 4800), ("Nappe disparue", 99, 1, 900))},
        {"id": "a4", "ref": "WEB-2026-CCCCC", "created": "2026-12-22T15:00:00Z", "status": "cancelled", "items": IT((*H, 7, 16500))}]
ORD = "()=>Object.values((JSON.parse(localStorage.getItem('__fakefs__'))||{}).portal_orders||{}).filter(o=>o.status==='new')"
SET = "(f)=>{ const d=JSON.parse(localStorage.getItem('__fakefs__')); (new Function('d',f))(d); localStorage.setItem('__fakefs__',JSON.stringify(d)); }"

async def ouvrir(pw, mob, log, cmds=CMDS, fiche=None):
    b, ctx = await new_ctx(pw, mobile=mob); p = await ctx.new_page(); log.attach(p, "portail")
    await p.goto(url("portail")); await p.evaluate(CATALOGUE); await p.evaluate(COMPTE, ["awa@test.sn", "uAwa", cmds, fiche]); await p.reload(); await p.wait_for_timeout(600)
    return b, p
async def connexion(p, mail="awa@test.sn"):
    await p.evaluate("()=>go('client-auth')"); await p.evaluate("()=>switchAuth('login')"); await p.fill("#a-email", mail); await p.fill("#a-pass", "secret12"); await p.keyboard.press("Enter")
    await p.wait_for_function("()=>view==='client'"); await p.wait_for_timeout(700)

async def renouveler(pw, mob, log):
    T = "Téléphone : " if mob else "Ordinateur : "; b, p = await ouvrir(pw, mob, log); P = p.evaluate
    chk(T + "sans compte : aucune commande affichée à l'accueil", await p.locator(".rn-card").count() == 0)
    await connexion(p); chk(T + "touche Entrée : connexion", True)
    chk(T + "tableau de bord : la dernière commande est proposée", await p.locator("#acct-body .rn-card").count() == 1)
    await P("()=>go('home')"); await p.wait_for_timeout(200); C = N(await p.inner_text(".rn-card"))
    chk(T + "accueil : la plus récente du jour, annulée ignorée", "20/12/2026" in C and "5 produits" in C, C)
    if mob:
        bx = await p.locator(".rn-card .btn").bounding_box(); chk(T + "bouton visible sans faire défiler", bx["y"] + bx["height"] < 844 - 62, str(bx))
    chk(T + "accueil : produits habituels, sans rupture", await p.locator(".usual .prod-card").count() == 3 and "Gants" not in await p.inner_text(".usual"))
    await p.screenshot(path=f"{SHOTS}/rn-accueil-{'tel' if mob else 'ordi'}.png")
    await P("()=>cartPut(catalogProducts[4],2)")
    await p.click(".rn-card .btn"); await p.wait_for_function("()=>rn&&rn.ready"); await p.wait_for_timeout(300); S = N(await p.inner_text("#rn"))
    await p.screenshot(path=f"{SHOTS}/rn-feuille-{'tel' if mob else 'ordi'}.png")
    chk(T + "stock insuffisant : quantité ramenée et dite", "Vous en aviez 5, il en reste 3." in S and await p.input_value("[data-rnq='1']") == "3", S)
    chk(T + "prix changé : ancien prix écrit", "12 000 F la dernière fois" in S and "12 500 F la dernière fois" not in S)
    chk(T + "rupture et produit retiré : écrits, hors commande", "En rupture : ne sera pas commandé" in S and "Retiré du catalogue" in S and await p.locator("[data-rnq]").count() == 3)
    chk(T + "total du jour exact", "122 500 F" in S, S[-300:])
    chk(T + "livraison et téléphone repris", "Plateau, rue 10" in S and "+221 77 111 22 33" in S)
    await p.click("[data-rn='p|0']"); await p.wait_for_timeout(60); await p.click("[data-rn='p|0']"); await p.wait_for_timeout(60)
    chk(T + "deux appuis rapides sur + : deux de plus", await p.input_value("[data-rnq='0']") == "6")
    chk(T + "+ bloqué au stock", await p.locator("[data-rn='p|1']").is_disabled())
    await p.fill("[data-rnq='0']", "500"); chk(T + "total suivi pendant la frappe, borné au stock", "590 500 F" in N(await p.inner_text("#rn-f")), await p.inner_text("#rn-f"))
    await p.fill("[data-rnq='0']", "10"); await p.click("[data-rn='m|2']"); await p.wait_for_timeout(80); await p.click("[data-rn='m|2']"); await p.wait_for_timeout(80)
    chk(T + "article retiré, bouton « Remettre »", "Retiré de cette commande" in await p.inner_text("#rn") and "167 500 F" in N(await p.inner_text("#rn-f")))
    await p.click("[data-rn='b|2']"); await p.wait_for_timeout(60); chk(T + "« Remettre » rend la quantité d'origine", await p.input_value("[data-rnq='2']") == "2")
    # prix modifié entre l'affichage et l'envoi
    await P(SET, "d.portal_public.catalog.products[0].price=14000"); await p.click("#rn-send"); await p.wait_for_timeout(300)
    chk(T + "prix changé pendant la lecture : rien n'est envoyé, le client est prévenu", len(await P(ORD)) == 0 and "viennent de changer" in await p.inner_text("#rn-f"))
    # panne d'envoi puis nouvel essai : une seule commande
    await P("()=>{ window.__ins=dbInsert; window.__ids=[]; dbInsert=async(t,r)=>{ __ids.push(r.id); if(__ids.length===1) throw new Error('coupure'); return __ins(t,r); }; }")
    await p.click("#rn-send"); await p.wait_for_timeout(300); chk(T + "panne : message clair, feuille conservée", "sans risque de doublon" in await p.inner_text("#rn-f"))
    await p.click("#rn-send"); await p.wait_for_timeout(800); O = await P(ORD)
    chk(T + "nouvel essai : même identifiant, une seule commande", len(O) == 1 and await P("()=>new Set(__ids).size") == 1)
    o = O[0]
    chk(T + "commande complète pour Gestion", [(i["name"], i["qty"], i["productId"], i["estPrice"]) for i in o["items"]] == [(G[0], 10, 1, 14000), (B[0], 3, 2, 12500), (H[0], 2, 3, 16500)] and o["estTotal"] == 210500 and o["zone"] == "Plateau, rue 10" and o["client_phone"] == "+221 77 111 22 33" and o["client_id"] == "uAwa" and o["note"] == "", str(o))
    chk(T + "référence affichée, commande visible dans « Mes commandes »", o["ref"] in await p.inner_text("#modal") and o["ref"] in await p.inner_text("#acct-body"))
    chk(T + "panier en cours intact", await P("()=>cart.length===1&&cart[0].qty===2"))
    # vers le panier, puis largeurs
    await P("()=>{ closeModal(); renewOpen('a3'); }"); await p.wait_for_function("()=>rn&&rn.ready")
    for w in ([360, 390] if mob else [768, 1024, 1440]):
        await p.set_viewport_size({"width": w, "height": 800}); await p.wait_for_timeout(300)
        q = await P("()=>{ const r=el('rn').getBoundingClientRect(), s=el('rn-send').getBoundingClientRect(); return { deb:document.documentElement.scrollWidth>innerWidth+1 || el('rn').scrollWidth>el('rn').clientWidth+1, bas:s.bottom<=innerHeight&&s.top>r.top }; }")
        chk(T + f"feuille à {w} px : aucun débordement, envoi toujours visible", not q["deb"] and q["bas"], str(q))
    await p.click("[data-rn='cart']"); await p.wait_for_timeout(500)
    chk(T + "« Mettre au panier » : articles disponibles ajoutés au panier existant", await P("()=>cart.length===4 && acctTab==='new'"))
    # autre compte sur le même appareil
    await P("()=>logout()"); await P(COMPTE, ["bob@test.sn", "uBob", [], {"phone": "+221 70 000 00 00", "details": {"zone": "Yoff"}}]); await connexion(p, "bob@test.sn"); await P("()=>go('home')"); await p.wait_for_timeout(400)
    chk(T + "autre compte sur l'appareil : aucune commande du précédent", await p.locator(".rn-card").count() == 0 and await P("()=>Object.keys(_ordersCache).length") == 0)
    await P("()=>{ cartPut(catalogProducts[0],1); go('client'); setTab('new'); }"); await p.wait_for_timeout(500)
    chk(T + "adresse et téléphone de l'inscription repris au panier", await p.input_value("#o-zone") == "Yoff" and await p.input_value("#o-phone") == "+221 70 000 00 00")
    await b.close()

async def premiere(pw, mob, log):
    T = "Téléphone, première commande : " if mob else "Ordinateur, première commande : "; b, p = await ouvrir(pw, mob, log, []); P = p.evaluate
    await P("()=>srGo('gobelet')"); await p.wait_for_timeout(200); await p.click("[data-pcb='1'] .prod-add"); await p.wait_for_timeout(100)
    await p.click("[data-pcq='1']"); await p.keyboard.type("25"); await p.click("[data-pcb='1'] [data-pcstep='1']"); await p.wait_for_timeout(400)
    chk(T + "quantité saisie au catalogue, puis + sans appui perdu", await P("()=>cart[0].qty") == 26 and await p.inner_text("[data-pcq='1']") == "26", str(await P("()=>cart")))
    await p.click("[data-pcq='1']"); await p.keyboard.type("999"); await p.keyboard.press("Enter"); await p.wait_for_timeout(350)
    chk(T + "saisie bornée au stock", await P("()=>cart[0].qty") == 40)
    await p.click("[data-pcq='1']"); await p.keyboard.type("0"); await p.keyboard.press("Enter"); await p.wait_for_timeout(350)
    chk(T + "saisie de 0 : retiré, « Ajouter » de retour", await P("()=>cart.length") == 0 and await p.locator("[data-pcb='1'] .prod-add").count() == 1)
    await p.click("[data-pcb='1'] .prod-add"); await p.wait_for_timeout(100)
    await p.click(".m-tabbar button:nth-child(3)" if mob else "#ck-hdr-btn"); await p.wait_for_timeout(200)
    chk(T + "appareil inconnu avec un panier : inscription proposée d'abord", await p.locator("#a-name").count() == 1 and await p.locator("#tab-signup.active").count() == 1)
    await p.fill("#a-name", "Chez Fatou"); await p.fill("#a-phone", "+221 78 222 33 44"); await p.fill("#a-zone", "Ouakam"); await p.fill("#a-email", "fatou@gmial.com"); await p.fill("#a-pass", "secret12")
    await p.screenshot(path=f"{SHOTS}/rn-inscription-{'tel' if mob else 'ordi'}.png", full_page=True)
    await p.click("#a-typo button"); chk(T + "faute dans l'adresse email : correction proposée", await p.input_value("#a-email") == "fatou@gmail.com")
    await p.click(".pw button"); chk(T + "mot de passe affichable", await p.get_attribute("#a-pass", "type") == "text")
    await p.focus("#a-pass"); await p.keyboard.press("Enter"); await p.wait_for_function("()=>view==='client'"); await p.wait_for_timeout(900)
    chk(T + "retour direct au panier, adresse et téléphone déjà remplis", await P("()=>acctTab==='new'") and await p.input_value("#o-zone") == "Ouakam" and await p.input_value("#o-phone") == "+221 78 222 33 44")
    await p.click("[data-ckorder]" if mob else "#ck-order"); await p.wait_for_timeout(300)
    chk(T + "email à confirmer : lien vers la messagerie", await p.get_attribute("#vf-modal a.btn", "href") == "https://mail.google.com/" and len(await P(ORD)) == 0)
    await p.screenshot(path=f"{SHOTS}/rn-email-{'tel' if mob else 'ordi'}.png")
    await P("()=>{ __fakeVerify('fatou@gmail.com'); window.dispatchEvent(new Event('focus')); }"); await p.wait_for_selector("#cm-ok", timeout=6000)
    chk(T + "email confirmé : détecté tout seul, la commande reprend", "26" not in await p.inner_text("#modal") and await p.locator("#vf-banner").count() == 0)
    await p.click("#cm-ok"); await p.wait_for_timeout(700); O = await P(ORD)
    chk(T + "commande envoyée avec les coordonnées de l'inscription", len(O) == 1 and O[0]["zone"] == "Ouakam" and O[0]["client_phone"] == "+221 78 222 33 44" and O[0]["estTotal"] == 13000, str(O))
    # mauvaise adresse
    await P("()=>{ closeModal(); logout(); cartPut(catalogProducts[5],3); openCart(); }"); await p.wait_for_timeout(200)
    chk(T + "appareil connu : connexion proposée d'abord", await p.locator("#tab-login.active").count() == 1 and await p.locator("#a-name").count() == 0)
    await P("()=>switchAuth('signup')"); await p.fill("#a-name", "X"); await p.fill("#a-email", "faux@test.sn"); await p.fill("#a-pass", "secret12"); await p.click("#a-go"); await p.wait_for_function("()=>view==='client'"); await p.wait_for_timeout(700)
    await P("()=>submitOrder()"); await p.wait_for_timeout(200); await p.click("text=Ce n'est pas la bonne adresse"); await p.wait_for_timeout(300)
    chk(T + "mauvaise adresse : nouvelle inscription, panier gardé", await P("()=>!session && cart.length===1 && cart[0].qty===3") and await p.locator("#a-name").count() == 1)
    if not mob:
        r = await P("()=>{ const s=new Set(); for(let i=0;i<500;i++) s.add(refCode()); return [s.size,[...s].every(x=>/^[2-9A-HJ-NP-Z]{5}$/.test(x))]; }")
        chk("Références distinctes même envoyées dans la même minute", r[0] == 500 and r[1], str(r))
        for l in ("en", "es", "zh"):
            await P(f"()=>{{ setLang('{l}'); }}"); chk(f"Inscription traduite ({l})", "Quartier" not in await p.inner_text("#auth-body") and "su_" not in await p.inner_text("#auth-body"))
    await b.close()

async def bords(pw, log):
    b, p = await ouvrir(pw, True, log, CMDS, {"addresses": [{"label": "Boutique", "zone": "Liberté 6", "details": "face pharmacie", "phone": ""}]}); await connexion(p)
    await p.evaluate("()=>{ cartPut(catalogProducts[0],1); setTab('new'); renderAcctBody(); renderAcctBody(); }"); await p.wait_for_timeout(700)
    chk("Adresse enregistrée remplie au panier, même affiché deux fois de suite", await p.input_value("#o-zone") == "Liberté 6, face pharmacie", await p.input_value("#o-zone")); await b.close()
    b, p = await ouvrir(pw, True, log, [{"id": "r1", "ref": "WEB-2026-RETRA", "created": "2026-12-21T09:00:00Z", "delivery": "pickup", "zone": "", "items": IT((*H, 2, 16500), (*H, 3, 16500))}, {"id": "r0", "ref": "WEB-2026-RUPTU", "created": "2026-12-01T09:00:00Z", "zone": "", "items": IT((*X, 2, 4800))}], {"details": {}, "phone": ""}); P = p.evaluate
    await connexion(p); await P("()=>renewOpen('r1')"); await p.wait_for_function("()=>rn&&rn.ready"); S = N(await p.inner_text("#rn"))
    chk("Retrait repris ; même produit sur deux lignes additionné", "Livraison\n" not in S and "82 500 F" in S and await p.locator(".rn-l").count() == 1, S)
    await P("()=>closeModal()"); await P("()=>renewOpen('r0')"); await p.wait_for_function("()=>rn&&rn.ready")
    chk("Tout en rupture : expliqué, envoi bloqué", "n'est disponible aujourd'hui" in await p.inner_text("#rn") and await p.locator("#rn-send").is_disabled())
    await P(SET, "d.portal_public.catalog.products[3].stock=9"); await P("()=>{ closeModal(); return ckRefreshCatalog(true); }"); await P("()=>renewOpen('r0')"); await p.wait_for_function("()=>rn&&rn.ready"); await p.wait_for_timeout(100)
    chk("Adresse inconnue : champ ouvert", await p.locator("#rn-zone").count() == 1); await p.click("#rn-send"); await p.wait_for_timeout(200)
    chk("Sans adresse : rien n'est envoyé", len(await P(ORD)) == 0 and await P("()=>document.activeElement.id==='rn-zone'"))
    await p.screenshot(path=f"{SHOTS}/rn-adresse-tel.png")
    await p.fill("#rn-zone", "Almadies"); await p.context.set_offline(True); await p.click("#rn-send"); await p.wait_for_timeout(200)
    chk("Hors connexion : dit, rien n'est perdu", "hors connexion" in await p.inner_text("#rn-f") and await p.input_value("#rn-zone") == "Almadies"); await p.context.set_offline(False)
    await p.click("#rn-send"); await p.wait_for_timeout(700); O = await P(ORD); chk("Puis envoyée, adresse mémorisée", len(O) == 1 and O[0]["zone"] == "Almadies" and await P("()=>(myAddresses||[]).some(a=>a.zone==='Almadies')"))
    await b.close()

async def main():
    serve(); log = Log(); os.makedirs(SHOTS, exist_ok=True)
    async with async_playwright() as pw:
        await asyncio.gather(renouveler(pw, True, log), renouveler(pw, False, log)); await asyncio.gather(premiere(pw, True, log), premiere(pw, False, log), bords(pw, log))
    bad = [x for x in log.items if x[1] == "pageerror"]
    chk("Aucune erreur JavaScript", not bad, str(bad[:3]))
    print(f"\n{sum(1 for _, o in R if o)}/{len(R)} réussis"); sys.exit(0 if all(o for _, o in R) else 1)
asyncio.run(main())
