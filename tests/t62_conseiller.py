"""Conseiller du Portail (25/12/2026) : l'activité et le nombre de personnes donnent une commande chiffrée. Calculs, contenu jamais inventé,
vaisselle plastique jetable jamais proposée, formats et prix par quantité, stock partagé, panier complété sans doublon, lien partagé,
retour du navigateur, rappel d'après les livraisons, 4 langues, 360 à 1440 px. Faux Firebase : aucune donnée réelle."""
import asyncio, sys, os, json, datetime
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from harness import *
R = []
def chk(n, ok, d=""): R.append((n, bool(ok))); print("OK  " if ok else "FAIL", n, "" if ok else d)
N = lambda s: s.replace("\u202f", " ").replace("\xa0", " ")
SHOTS = os.environ.get("DISTRIVIA_SHOTS")
L = [("Boîte take-away kraft 1000ml (carton de 300)","R",16500,9),("Barquette plastique 750ml (carton de 500)","R",1000,9),("Sac kraft à poignée moyen (paquet de 500)","R",11500,1),("Couverts plastique (fourchette/couteau, x1000)","R",900,9),
     ("Couverts bambou (fourchette/couteau, x1000)","E",17000,9),("Serviette de table 2 plis (colis de 2400)","V",12500,9),("Gobelet plastique 30cl (carton de 1000)","R",100,9),("Gobelet PLA 25cl (carton de 1000)","E",100,9),
     ("Gobelet carton 18cl café (carton de 1000)","R",11000,9),("Couvercle gobelet (carton de 1000)","R",6500,9),("Assiette plastique 22cm (carton de 1000)","R",100,9),("Assiette carton 22cm (carton de 1000)","R",15000,9),("Assiette canne à sucre 22cm (carton de 500)","E",19500,9),
     ("Kit vaisselle jetable 6 pers. (carton de 50 kits)","V",21000,9),("Paille papier (carton de 2000)","R",7500,0),("Sac poubelle 100L (rouleau x10, carton de 20)","H",11000,9),("Papier hygiénique double (colis de 96)","H",16500,9),
     ("Savon liquide mains 5L (bidon)","H",5500,9),("Mouchoirs en boîte (colis de 40)","H",10000,9),("Verre plastique réception (carton de 1000)","V",100,9),("Sac poubelle 50L (carton de 200)","H",8500,9)]
CAT = [dict(id=i+1,name=n,family={"R":"Restauration & take-away","E":"Écologique","V":"Événementiel","H":"Hygiène & entretien"}[f],price=p,stock=s) for i,(n,f,p,s) in enumerate(L)]
CAT.append(dict(id=50,name="Gobelet carton 25cl",family="Restauration & take-away",price=13000,stock=3,stockU=3450,unit="carton de 1000",defPack="ct",packs=[dict(id="",name="pièce",size=1,price=20),dict(id="pq",name="paquet de 50",size=50,price=900),dict(id="ct",name="carton de 1000",size=1000,price=13000)],tiers=[dict(u="ct",min=3,price=12500)]))
INIT = """([c,o])=>{ localStorage.setItem('__fakeauth__',JSON.stringify({'awa@test.sn':{uid:'uAwa',pass:'secret12',verified:true,name:'Awa'}}));
 localStorage.setItem('__fakefs__',JSON.stringify({portal_public:{catalog:{products:c,company:{whatsapp:'221770000000'}}},portal_clients:{uAwa:{uid:'uAwa',name:'Awa',email:'awa@test.sn',kind:'client'}},portal_orders:o})); }"""
LG = "()=>Object.fromEntries(cvLines().map(l=>[l.id,{nom:l.v&&l.v.name,f:l.v&&l.v.packId,q:l.q,total:l.total,c:l.c,amt:l.amt,on:l.on,short:!!l.short,out:!!l.out,sem:l.cover&&cvCal(l.cover)}]))"

async def campagne(pw, mob, log):
    T = "Téléphone : " if mob else "Ordinateur : "
    b, ctx = await new_ctx(pw, mobile=mob); p = await ctx.new_page(); log.attach(p, "portail"); P = p.evaluate
    jour = lambda n: (datetime.date.today() + datetime.timedelta(days=n)).isoformat()
    await p.goto(url("portail")); await P(INIT, [CAT, {"o1": dict(id="o1",ref="WEB-1",client_id="uAwa",created=jour(-28)+"T10:00:00Z",status="delivered",stage="delivered",deliveredAt=jour(-27),items=[dict(name=CAT[0]["name"],productId=1,qty=2,estPrice=16500)])}])
    async def ouvrir(q=""): await p.goto(url("portail") + q); await p.wait_for_function("()=>catalogLoaded"); await p.wait_for_timeout(350)
    async def shot(n):
        if SHOTS: await p.wait_for_timeout(250); await p.screenshot(path=os.path.join(SHOTS, ("tel-" if mob else "ordi-") + n + ".png"), full_page=True)
    await ouvrir()
    chk(T+"accueil : huit activités", await p.locator(".cv-ch [data-cv]").count() == 8)
    await p.click('.cv-ch [data-cv="resto"]'); await p.wait_for_timeout(250); l = await P(LG)
    chk(T+"restaurant : 20 commandes, 26 jours, 520 boîtes, 2 cartons", l["boite"]["total"] == 520 and l["boite"]["q"] == 2 and l["boite"]["amt"] == 33000, str(l["boite"]))
    chk(T+"serviettes comptées pour tous les clients : 2 080", l["serviette"]["total"] == 2080 and l["serviette"]["q"] == 1)
    chk(T+"stock insuffisant : borné et dit", l["sac"]["q"] == 1 and l["sac"]["short"] and "Il en reste 1" in N(await p.inner_text("[data-cvl=sac]")))
    chk(T+"contenu du colis inconnu : ni calcul ni durée", l["poubelle"]["c"] is None and l["poubelle"]["sem"] is None and l["poubelle"]["q"] == 1, str(l["poubelle"]))
    chk(T+"savon au bidon de 5 L compté à l'unité", l["savon"]["c"] == 1, str(l["savon"]))
    chk(T+"exemple annoncé, rien de gardé", await p.locator("#cv-ex").is_visible() and await P("()=>localStorage.getItem('dv-conseil-anon')") is None)
    noms = await P("()=>Object.keys(CV_P).flatMap(k=>['prix','vert'].flatMap(m=>{ cv=cvNew(k,{m}); return cvLines().flatMap(l=>(l.alts||[]).map(x=>x.v.name).concat(l.p?[l.p.name]:[])); }))")
    chk(T+"jamais de vaisselle plastique, PLA, couvercle ni kit, même moins chers", noms and not [n for n in noms if any(x in n.lower() for x in ("plasti","pla ","couvercle","kit "))], str(set(noms)))
    await P("()=>{ cv=cvNew('resto'); render(); }")

    # ----- les réponses -----
    await p.fill("#cv-b", "40"); await p.wait_for_timeout(100); l = await P(LG)
    chk(T+"la saisie recalcule sans quitter le champ", l["boite"]["total"] == 1040 and l["boite"]["q"] == 4 and await P("()=>document.activeElement.id") == "cv-b", str(l["boite"]))
    chk(T+"adresse et réponses gardées", "b=40" in p.url and await P("()=>JSON.parse(localStorage.getItem('dv-conseil-anon')).b") == 40 and not await p.locator("#cv-ex").is_visible())
    await p.check("input[name=cv-s][value='7']", force=True); await p.wait_for_timeout(80); l = await P(LG)
    chk(T+"une semaine : 6 jours d'ouverture", l["boite"]["total"] == 240 and l["boite"]["q"] == 1)
    for _ in range(2): await p.click("[data-cvn='b|1']"); await p.wait_for_timeout(50)
    chk(T+"deux appuis rapides sur + comptent", await p.input_value("#cv-b") == "50", await p.input_value("#cv-b"))
    await p.fill("#cv-a", ""); await p.fill("#cv-b", "0"); await p.wait_for_timeout(80); chk(T+"zéro personne : demande de remplir", "au moins une personne" in await p.inner_text("#cv-l"))
    await P("()=>{ cv=cvNew('cafe',{a:115,b:0}); render(); }"); await p.wait_for_timeout(100); l = await P(LG)
    chk(T+"boissons froides à zéro : ni gobelets froids ni pailles", "froid" not in l and "paille" not in l)
    await P("()=>{ cv=cvNew('cafe',{a:0,b:115}); render(); }"); l = await P(LG)
    chk(T+"formats : 2 990 gobelets, 3 cartons au prix dès 3", l["froid"]["nom"] == "Gobelet carton 25cl" and l["froid"]["f"] == "ct" and l["froid"]["q"] == 3 and l["froid"]["amt"] == 37500, str(l["froid"]))
    chk(T+"produit en rupture : signalé, non coché", l["paille"]["out"] and not l["paille"]["on"])
    await P("()=>{ cv=cvNew('cafe',{a:0,b:15,s:7}); render(); }"); l = await P(LG)
    chk(T+"petit besoin : 2 paquets plutôt qu'un carton", l["froid"]["f"] == "pq" and l["froid"]["q"] == 2, str(l["froid"]))
    await P("()=>{ cv=cvNew('event'); render(); }"); l = await P(LG)
    chk(T+"cérémonie : 150 invités, 10 % de marge, moins cher d'abord", l["assiette"]["total"] == 330 and "carton 22cm" in l["assiette"]["nom"], str(l["assiette"]))
    await p.check("input[name=cv-m][value=vert]", force=True); l = await P(LG); chk(T+"préférence kraft, bambou, canne", "canne" in l["assiette"]["nom"]); await shot("event")

    # ----- ajuster une ligne -----
    await P("()=>{ cv=cvNew('resto'); render(); }"); await p.click("[data-cvop=couvert]"); await p.wait_for_timeout(60); await p.click("[data-cvr='couvert|-1']"); await p.wait_for_timeout(60); l = await P(LG)
    chk(T+"consommation ajustée : 1 par commande", l["couvert"]["total"] == 520 and "1 par commande" in N(await p.inner_text("[data-cvl=couvert]"))); await p.click("[data-cvr='couvert|-1']"); await p.wait_for_timeout(60)
    chk(T+"moins d'un par commande : 1 pour 2", "1 pour 2 commandes" in N(await p.inner_text("[data-cvl=couvert]")))
    await p.fill("[data-cvqty=boite]", "5"); await p.keyboard.press("Enter"); await p.wait_for_timeout(400); l = await P(LG)
    chk(T+"quantité saisie : montant et durée suivent", l["boite"]["q"] == 5 and l["boite"]["amt"] == 82500 and 86 < l["boite"]["sem"] < 89, str(l["boite"]))
    await p.fill("[data-cvqty=boite]", "500"); await p.keyboard.press("Enter"); await p.wait_for_timeout(400); chk(T+"quantité bornée au stock", await p.input_value("[data-cvqty=boite]") == "9")
    await p.uncheck("[data-cvon=boite]"); await p.uncheck("[data-cvon=sac]"); await p.uncheck("[data-cvon=couvert]"); S = N(await p.inner_text("#cv-side"))
    chk(T+"total et coût par client : serviettes seules", "12 500 F" in S and "5,2 F" in S, S)

    # ----- panier -----
    await P("()=>{ cart=[]; cartSave(); cartPut(pdFind(1),1); cv=cvNew('resto'); render(); }"); await p.wait_for_timeout(100)
    chk(T+"déjà au panier : dit sur la ligne", "Déjà 1 dans votre panier" in await p.inner_text("[data-cvl=boite]"))
    await p.locator("[data-cvput]:visible").first.click(); await p.wait_for_timeout(200)
    c = await P("()=>Object.fromEntries(cart.map(l=>[l.name,l.qty]))"); chk(T+"le panier est complété, pas doublé", c.get(CAT[0]["name"]) == 2 and len(c) == 4, str(c))
    chk(T+"ensuite, le bouton mène au panier", await p.locator("[data-pdcart]:visible").count() >= 1 and await p.locator("[data-cvput]:visible").count() == 0)
    await P("()=>{ cart=[]; cartSave(); CV_P.cafe.n[0][4]=1; cv=cvNew('cafe',{a:77,b:77,m:'vert'}); cv.pick.chaud='50'; cv.pick.froid='50'; render(); }"); await P("()=>cvPut()")
    chk(T+"un produit pour deux besoins : jamais plus que le stock", await P("()=>cart.filter(l=>l.name==='Gobelet carton 25cl').reduce((a,l)=>a+l.qty*lineV(l).size,0)") <= 3450)

    # ----- adresses et retour -----
    await ouvrir("?conseil=fast&a=30&s=14&j=7&m=vert"); l = await P(LG); chk(T+"lien partagé : mêmes réponses", await P("()=>[cv.p,cv.a,cv.s,cv.o,cv.m].join()") == "fast,30,14,7,vert" and l["boite"]["total"] == 420, str(l["boite"]))
    await ouvrir("?conseil=__proto__&a=-5"); chk(T+"adresse invalide : choix de l'activité", await p.locator(".cv-tiles [data-cv]").count() == 8)
    await ouvrir(); await p.click('.cv-ch [data-cv="hotel"]'); await p.wait_for_timeout(150); await p.click("[data-cvl=wc] .ck-th"); await p.wait_for_timeout(200); a = await P("()=>view")
    await p.go_back(); await p.wait_for_timeout(250); b1 = await P("()=>view+(cv&&cv.p)"); await p.go_back(); await p.wait_for_timeout(250)
    chk(T+"retour : fiche, conseiller, accueil", [a, b1, await P("()=>view")] == ["product","advisorhotel","home"], str([a, b1, await P("()=>view")]))
    chk(T+"adresse nettoyée en quittant", "conseil" not in p.url, p.url)

    # ----- rappel -----
    await ouvrir("?conseil=resto"); await p.fill("#cv-b", "20"); await P("()=>go('client-auth')"); await P("()=>switchAuth('login')"); await p.fill("#a-email","awa@test.sn"); await p.fill("#a-pass","secret12"); await p.keyboard.press("Enter"); await p.wait_for_function("()=>view==='client'")
    await P("()=>go('home')"); await p.wait_for_function("()=>document.querySelector('.cv-band.soon')", timeout=6000); S = N(await p.inner_text(".cv-band"))
    chk(T+"600 boîtes livrées il y a 27 jours, 20 par jour : fin annoncée", "Boîtes et barquettes : fin prévue vers le" in S, S); await shot("rappel")
    await p.click(".cv-band [data-cv]"); await p.wait_for_timeout(150); chk(T+"le rappel ouvre la commande de l'activité", await P("()=>view+cv.p+cv.b") == "advisorresto20")

    # ----- écrans et langues -----
    bad = []
    for w in ([360, 390] if mob else [768, 950, 1024, 1440]):
        await p.set_viewport_size({"width": w, "height": 844 if mob else 900}); await p.wait_for_timeout(350)
        for lg in ("fr","en","es","zh"):
            for v in ("cv=cvNew('cafe');view='advisor';cv.open='chaud'", "cv=null;view='advisor'", "view='home'"):
                x = await P(f"()=>{{ lang='{lg}'; {v}; render(); const m=document.body.innerText.match(/\\{{\\w+\\}}|undefined|NaN/); return [document.documentElement.scrollWidth-innerWidth, m&&m[0]]; }}")
                if x[0] > 1 or x[1]: bad.append([w, lg, v, x])
    chk(T+"aucun débordement ni texte manquant, 4 langues", not bad, str(bad[:4]))
    if not mob:
        await P("()=>{ lang='fr'; cv=cvNew('cafe'); view='advisor'; render(); }"); q = await p.locator(".ck-cta:visible").count(); await p.set_viewport_size({"width": 950, "height": 900}); await p.wait_for_timeout(300)
        chk("Une seule action visible, à 1440 et à 950 px", q == 1 and await p.locator(".cv .ck-cta:visible").count() == 1)
    await b.close()

async def main():
    serve(); log = Log()
    async with async_playwright() as pw: await campagne(pw, False, log); await campagne(pw, True, log)
    err = [x for x in log.items if x[1] == "pageerror"]; chk("Aucune erreur JavaScript", not err, str(err[:3]))
    ko = [n for n, ok in R if not ok]; print(f"\n{len(R)-len(ko)}/{len(R)} réussis"); sys.exit(1 if ko else 0)
asyncio.run(main())
