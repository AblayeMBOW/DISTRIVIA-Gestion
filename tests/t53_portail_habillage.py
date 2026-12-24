"""Habillage du Portail (24/12/2026) : illustrations par type de produit, conditionnement lu sans rien inventer, ajout au
panier sur place, panier visible partout, rappel du panier à la connexion, contact qui part vraiment, suivi sans numéro,
aucune note commerciale interne à l'écran, 390 à 1440 px. Faux Firebase : aucune donnée réelle."""
import asyncio, sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from harness import *
from urllib.parse import unquote
R = []
def chk(n, ok, d=""): R.append((n, bool(ok))); print("OK  " if ok else "FAIL", n, "" if ok else d)
N = lambda s: s.replace("\u202f", " ").replace("\xa0", " ")
PRODUITS = """()=>{ const L=[["Boites Kraft 1000 ml","Restauration & take-away",12500,40,"boite"],["Barguettes","Restauration & take-away",7500,40,"barquette"],["Gobelet carton 25cl (carton de 1000)","Restauration & take-away",13000,3,"gobelet"],
 ["Couvercle gobelet (carton de 1000)","Restauration & take-away",6500,9,"couvercle"],["Sac kraft à poignée moyen (paquet de 500)","Restauration & take-away",11500,9,"sac"],["Sac poubelle 50L (rouleau x10, carton de 20)","Hygiène & entretien",8500,9,"poubelle"],
 ["Papier hygiénique double (colis de 96)","Hygiène & entretien",16500,30,"papierwc"],["Gants nitrile (boîte de 100)","Médical",4800,0,"gant"],["Masque FFP2 (boîte de 20)","Médical",4800,9,"ffp2"],["Serviette cocktail colorée (paquet de 100, x40)","Événementiel",10000,9,"serviette"],
 ["Couverts bambou (fourchette/couteau, x1000)","Écologique",17000,9,"couvertsbois"],["Toner laser compatible (unité)","Consommables informatiques",18000,9,"toner"],["Chaise de bureau standard (unité)","Mobilier de bureau",38000,9,"chaise"],["Produit inconnu","Divers",1000,9,"carton"]];
 catalogProducts=L.map((x,i)=>({id:i+1,name:x[0],family:x[1],price:x[2],stock:x[3]})); catalogLoaded=true; window.__L=L; go('home'); }"""

async def main():
    serve(); log = Log()
    async with async_playwright() as pw:
        for mob in (False, True):
            b, ctx = await new_ctx(pw, mobile=mob); p = await ctx.new_page(); log.attach(p, "portail"); P = p.evaluate; T = "Téléphone : " if mob else "Ordinateur : "
            await p.goto(url("portail")); await p.wait_for_timeout(1000); await P(PRODUITS); await p.wait_for_timeout(200)
            async def txt(): return N(await p.inner_text("#app"))
            if not mob:
                bad = await P("()=>__L.filter(x=>ART.kind(x[0])!==x[4]).map(x=>[x[0],ART.kind(x[0])])")
                chk("Chaque nom de produit reçoit le bon dessin, un carton s'il est inconnu", not bad, str(bad))
                units = await P("()=>Object.fromEntries(catalogProducts.map(p=>[p.name.split(' ')[0]+p.id, [perUnit(p), pdPack(p), shortName(p)]]))")
                chk("Unité de prix lue dans le nom", units["Gobelet3"][0] == " / carton" and units["Papier7"][0] == " / colis" and units["Toner12"][0] == " / unité", str(units))
                chk("Conditionnement absent ou ambigu : ni unité ni prix à la pièce inventés", units["Boites1"][0] == "" and units["Serviette10"][0] == "" and units["Sac6"][1] is None and units["Serviette10"][1] is None, str(units))
                chk("Panier : pas d'unité inventée quand le conditionnement est inconnu", await P("()=>{ const g=n=>ckLineHTML({name:n,family:'',qty:1}, 0); return !/unité/.test(g('Boites Kraft 1000 ml')) && /carton/.test(g('Gobelet carton 25cl (carton de 1000)')); }"))
                chk("Nom affiché sans le conditionnement, nom enregistré inchangé", units["Gobelet3"][2] == "Gobelet carton 25cl" and await P("()=>catalogProducts[2].name.endsWith('(carton de 1000)')"))
            A = await txt()
            chk(T + "aucune note commerciale interne à l'écran", not any(x in A for x in ("Forte marge", "demande structurelle", "rotation quotidienne", "Pics Gamou")))
            chk(T + "familles du catalogue avec leur nombre de produits", await p.locator("button.fam").count() == 8 and "5 produits" in A)
            await p.click("button.fam >> nth=1"); await p.wait_for_timeout(200)
            chk(T + "une famille ouvre le catalogue filtré", await P("()=>view==='catalog'") and await p.locator(".prod-card").count() == 2)
            await P("()=>srGo('')"); await p.wait_for_timeout(200)
            await p.click("[data-pcb='3'] .prod-add"); await p.wait_for_timeout(150)
            chk(T + "« Ajouter » : on reste au catalogue, quantité 1", await P("()=>view==='catalog'&&cart.length===1&&cart[0].qty===1") and await p.inner_text("[data-pcb='3'] b") == "1")
            for _ in range(2): await p.click("[data-pcb='3'] [data-pcstep='1']"); await p.wait_for_timeout(60)
            chk(T + "deux clics rapides sur + : quantité 3, puis bloquée au stock", await P("()=>cart[0].qty") == 3 and await p.locator("[data-pcb='3'] [data-pcstep='1']").is_disabled())
            chk(T + "produit en rupture : ajout impossible", await p.locator("[data-pcb='8'] button").is_disabled())
            chk(T + "nombre d'articles visible hors du panier", "3" in await p.inner_text(".m-tabbar em" if mob else "#ck-hdr-btn"))
            await p.click(".m-tabbar button:nth-child(3)" if mob else "#ck-hdr-btn"); await p.wait_for_timeout(300); A = await txt()
            chk(T + "panier sans compte : son contenu est rappelé à la connexion", "Gobelet carton 25cl" in A and "39 000 F" in A and await p.locator("#a-email").count() == 1, A[:300])
            await P("()=>srGo('')"); await p.wait_for_timeout(200)
            for _ in range(3): await p.click("[data-pcb='3'] [data-pcstep='-1']"); await p.wait_for_timeout(60)
            chk(T + "retour à zéro : article retiré, bouton « Ajouter » de retour", await P("()=>cart.length") == 0 and await p.locator("[data-pcb='3'] .prod-add").count() == 1)
            if not mob:   # pointeur posé au bord bas d'un bouton : le bouton ne doit pas trembler
                q = await P("()=>{ const e=document.querySelector(\"[data-pcb='3'] .prod-add\"); e.scrollIntoView({block:'center'}); const r=e.getBoundingClientRect(); return [r.x+r.width/2, r.bottom-0.5]; }")
                await p.mouse.move(*q)
                n = await P("()=>new Promise(r=>{ const v=new Set(); let i=0; const f=()=>{ v.add(document.querySelector(\"[data-pcb='3'] .prod-add\").getBoundingClientRect().y); ++i<40?requestAnimationFrame(f):r(v.size); }; f(); })")
                chk("Bouton immobile sous le pointeur", n == 1, str(n))
            # contact : le message part, avec le texte saisi
            await P("()=>{ window.__open=[]; window.open=(u)=>{ __open.push(u); return null; }; go('contact'); }"); await p.wait_for_timeout(150)
            await p.click("text=Envoyer sur WhatsApp"); chk(T + "contact vide : refusé", await P("()=>__open.length") == 0 and "remplir" in await txt())
            await p.fill("#ct-name", "Awa & fils"); await p.fill("#ct-msg", "10 cartons ?"); await p.wait_for_timeout(1300); await p.click("text=Envoyer sur WhatsApp")
            u = unquote((await P("()=>__open[0]")) or "")
            chk(T + "contact : WhatsApp s'ouvre avec le message et le nom", "wa.me/221" in u and "10 cartons ?" in u and "Awa & fils" in u, u)
            await P("()=>go('track')"); chk(T + "suivi sans numéro : mode d'emploi, pas « introuvable »", "QR code" in await txt() and "introuvable" not in await txt())
            for l in ("en", "es", "zh"):
                await P(f"()=>{{ setLang('{l}'); go('home'); }}"); chk(T + f"accueil traduit ({l})", "Nos familles" not in await txt() and "hero_" not in await txt())
            await P("()=>setLang('fr')")
            for w in ([360, 390] if mob else [768, 1024, 1440]):
                await p.set_viewport_size({"width": w, "height": 900}); await p.wait_for_timeout(350); large = []
                for v in ("home", "catalog", "services", "contact", "track", "client-auth", "supplier-auth"):
                    await P(f"()=>go('{v}')"); await p.wait_for_timeout(60)
                    if await P("()=>document.documentElement.scrollWidth>innerWidth+1"): large.append(v)
                chk(T + f"{w} px : aucun débordement", not large, str(large))
            await b.close()
    bad = [x for x in log.items if x[1] == "pageerror"]
    chk("Aucune erreur JavaScript", not bad, str(bad[:3]))
    print(f"\n{sum(1 for _, o in R if o)}/{len(R)} réussis"); sys.exit(0 if all(o for _, o in R) else 1)
asyncio.run(main())
