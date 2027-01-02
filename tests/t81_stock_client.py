"""Stock du client (Portail) : calculs, comptage, paniers, alertes, agenda, deux appareils, sans réseau, cloisonnement,
langues et largeurs. Les livraisons viennent du dossier publié par Gestion ; rien n'est jamais commandé sans la feuille de vérification."""
import asyncio, sys, os, json, hashlib, re
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from harness import *
R = []
def chk(n, ok, d=""): R.append((n, bool(ok))); print("OK  " if ok else "FAIL", n, "" if ok else str(d)[:700])
N = lambda s: s.replace("\u202f"," ").replace("\xa0"," ")
FS = "JSON.parse(localStorage.getItem('__fakefs__'))"
CLE = hashlib.sha256(b"distrivia-inv-v1:e:fanta@test.sn").hexdigest()[:40]
JEU = (AUD / "jeu_stock_client.js").read_text(encoding="utf-8")
SEED = re.search(r'SEED = r"""(.*?)"""', (AUD / "t60_espace_client.py").read_text(encoding="utf-8"), re.S).group(1)

CALCULS = r"""()=>{ const J=864e5, n=Date.now(), ap=(x,y)=>Math.abs(x-y)<1e-6*Math.max(1,Math.abs(y)), o=[], A=(k,v)=>o.push([k,!!v]), r=Math.random;
 let c=SK.calc({now:n,D:[{at:n-25*J,q:1000},{at:n-5*J,q:1000}]}); A("Calcul : rythme tiré de deux livraisons",ap(c.r,50)&&ap(c.q,750)&&ap(c.jrs,15)&&c.src==="livre");
 c=SK.calc({now:n,D:[{at:n-25*J,q:1000},{at:n-5*J,q:1000}],E:[{id:'a',t:'n',q:1000,at:n-10*J},{id:'b',t:'n',q:1200,at:n}],I:[{at:n+2*J,q:600}]}); A("Calcul : les comptages priment sur les livraisons",ap(c.r,80)&&ap(c.fin,n+15*J)&&ap((c.fin2-n)/J,22.5));
 c=SK.calc({now:n,D:[{at:n-10*J,q:100}],E:[{id:'a',t:'n',q:20,at:n}],I:[{at:n+5*J,q:80}]}); A("Calcul : rupture avant la livraison annoncée",ap((c.trou.a-n)/J,2.5)&&c.et==="bas");
 c=SK.calc({now:n,D:[{at:n-10*J,q:100}]}); A("Calcul : une seule livraison, aucun rythme inventé",c.et==="inconnu"&&c.q===100&&c.fin===null);
 c=SK.calc({now:n,D:[{at:n-10*J,q:10}],E:[{id:'a',t:'n',q:5,at:n-9*J},{id:'b',t:'n',q:60,at:n-4*J},{id:'d',t:'n',q:40,at:n}]}); A("Calcul : un achat ailleurs non noté ne fausse pas le rythme",ap(c.r,5));
 let ok=true; for(let i=0;i<400;i++){ const act={pct:[-50,20,100][r()*3|0],from:n+r()*5*J,until:n+6*J+r()*9*J},q=r()*500+1,k=r()*20+1; if(Math.abs(SK.jours(n,SK.finDe(q,k,n,act),act)*k-q)>1e-3*q) ok=false; } A("Calcul : date de fin exacte avec une période plus chargée (400 cas)",ok);
 ok=true; const d=s=>JSON.stringify(s); for(let i=0;i<150;i++){ const mk=()=>{ const s=SK.vide(), v=new Set(); for(let k=0;k<25;k++) v.add(r()*40|0); v.forEach(k=>s.ev.push({id:'e'+k,k:'p'+k%2,t:'n',q:1,at:k,...(r()<.3?{x:1}:{})})); s.it.p1={j:r()*9|0,at:r()*3|0}; s.bk.b={n:String(r()*9|0),at:r()*3|0}; s.set={j:r()*9|0,at:r()*2|0}; return s; }, x=mk(), y=mk(); if(d(SK.fusion(x,y))!==d(SK.fusion(y,x))||d(SK.fusion(SK.fusion(x,y),y))!==d(SK.fusion(x,y))) ok=false; } A("Fusion de deux appareils : même résultat dans les deux sens (150 cas)",ok);
 const e=SK.echeance({freq:'m',start:'2026-10-31'},+new Date('2027-01-05')); A("Rappel mensuel du 31 : pas de mois sauté",new Date(e).getDate()===31&&new Date(e).getMonth()===0&&new Date(SK.echeance({freq:'m',start:'2026-10-31'},+new Date('2027-02-10'))).getDate()===28); return o; }"""

async def entrer(p, mail="fanta@test.sn"):
    await p.evaluate("()=>{ go('client-auth'); switchAuth('login'); }"); await p.wait_for_timeout(200)
    await p.fill("#a-email", mail); await p.fill("#a-pass","secret12"); await p.evaluate("()=>doLogin('client')"); await p.wait_for_timeout(1300)

async def main():
    serve(); log = Log()
    async with async_playwright() as pw:
        b, ctx = await new_ctx(pw); p = await ctx.new_page(); log.attach(p, "portail"); P = p.evaluate
        await p.goto(url("portail")); await p.wait_for_timeout(500)
        for k, ok in await P(CALCULS): chk(k, ok)
        await P(JEU + "; const o=jeuStock('%s'); for(const k in o) localStorage.setItem(k,o[k]);" % CLE)
        await p.reload(); await p.wait_for_timeout(700); await entrer(p)
        async def vue(v):
            await P(f"()=>SKV.aller('{v}')"); await p.wait_for_timeout(700); return N(await p.inner_text("#acct-body"))
        compte = lambda: P(f"()=>{FS}.portal_clients.demofanta.stock")
        L = lambda: P("()=>Object.fromEntries(SKV._liste().map(m=>[m.k,{q:m.c.q,r:m.c.r,et:m.c.et,src:m.c.src,jrs:m.c.jrs}]))")
        t = N(await p.inner_text("#acct-body")); chk("Accueil : carte du stock", "Mon stock" in t and "Voir le panier prêt" in t, t[:400])
        t = await vue("stock"); l = await L()
        chk("Stock : livraisons reprises seules, 9 produits", len(l)==9 and "Papier A4" in t and "reçu : 6 rames" in t.lower(), l)
        chk("Stock : formats convertis en pièces (cartons de 1000)", 900 < l["p2"]["q"] < 1150 and 190 < l["p2"]["r"] < 205, l["p2"])
        chk("Stock : livraison datée qui arrive à temps, pas d'alerte", l["p6"]["et"]=="ok" and "5 paquets en route" in t, l["p6"])
        chk("Stock : pas de texte cassé", not re.search(r"undefined|NaN|\{[a-z]\}|null", t), t)
        # ---------- Compter
        await p.locator('[data-sk="compte|p4"]').first.click(); await p.wait_for_timeout(200)
        await p.fill("#sk-a","abc"); await p.click('[data-sk="ok"]'); await p.wait_for_timeout(200)
        chk("Comptage : saisie invalide refusée et gardée à l'écran", "Entrez une quantité" in N(await p.inner_text(".sk-m")) and await p.input_value("#sk-a")=="abc")
        await p.fill("#sk-a","1"); await p.fill("#sk-b","60"); await p.click('[data-sk="ok"]'); await p.wait_for_timeout(1100)
        l = await L(); d = await compte(); chk("Comptage : 1 carton et 60 pièces = 360, calculé sur les comptages", abs(l["p4"]["q"]-360)<1 and l["p4"]["src"]=="compte", l["p4"])
        chk("Comptage : plus que possible, l'achat ailleurs est demandé", "acheté ailleurs" in N(await p.inner_text(".sk-m")))
        chk("Comptage : enregistré dans le compte du client", any(e["k"]=="p4" and e["q"]==360 for e in d["ev"]), d["ev"][-2:])
        await p.click('.rn-f [data-sk="ferme"]')
        # ---------- Fiche : ajout, annulation, seuil
        await p.click('[data-sk="fiche|p10"]'); await p.fill("#sk-mvq","2,5"); await p.click('[data-sk="mv"]'); await p.wait_for_timeout(300)
        l2 = await L(); chk("Fiche : acheté ailleurs ajouté au stock", abs(l2["p10"]["q"]-l["p10"]["q"]-2.5)<.01, l2["p10"])
        await p.locator('[data-sk^="ann|"]').first.click(); await p.wait_for_timeout(300); l2 = await L(); chk("Fiche : annulation", abs(l2["p10"]["q"]-l["p10"]["q"])<.01)
        await p.fill("#sk-min","50"); await p.dispatch_event("#sk-min","change"); await p.wait_for_timeout(200); l2 = await L(); chk("Fiche : seuil en quantité", l2["p10"]["et"]=="bas")
        await p.keyboard.press("Escape")
        await p.click('[data-sk="fiche|p18"]'); await p.click('[data-sk="cache|p18"]'); await p.wait_for_timeout(300); t = N(await p.inner_text("#acct-body")); chk("Produit non suivi : retiré, récupérable", "Papier A4" not in t and "1 produit non suivi" in t)
        await p.click('[data-sk="caches"]'); await p.click('[data-sk="remettre|p18"]'); await p.wait_for_timeout(300); chk("Produit suivi de nouveau", "Papier A4" in N(await p.inner_text("#acct-body")))
        # ---------- Période plus chargée
        a = (await L())["p2"]["jrs"]; await p.check('[name="sk-act"][value="100"]', force=True); await p.wait_for_timeout(300); z = (await L())["p2"]["jrs"]; chk("Activité doublée : deux fois moins de jours", abs(z-a/2)<.05, (a,z)); await p.check('[name="sk-act"][value="0"]', force=True)
        # ---------- Autre appareil : chacun garde ce que l'autre a noté
        await p.wait_for_timeout(900)
        await P("()=>{ const f=%s, s=f.portal_clients.demofanta.stock; s.ev.push({id:'autre',k:'p14',t:'n',q:3,at:Date.now()-6e4}); localStorage.setItem('__fakefs__',JSON.stringify(f)); }" % FS)
        await p.locator('[data-sk="compte|p10"]').click(); await p.fill("#sk-a","4"); await p.click('[data-sk="ok"]'); await p.wait_for_timeout(1200); d = await compte()
        chk("Deux appareils : les deux comptages sont gardés", any(e["id"]=="autre" for e in d["ev"]) and any(e["k"]=="p10" and e["t"]=="n" and e["q"]==4 for e in d["ev"])); await p.click('.rn-f [data-sk="ferme"]')
        # ---------- Sans réseau
        await P("()=>__reseau(false)"); await p.locator('[data-sk="compte|p16"]').click(); await p.fill("#sk-a","2"); await p.click('[data-sk="ok"]'); await p.wait_for_timeout(900)
        chk("Sans réseau : comptage affiché, pas encore envoyé", abs((await L())["p16"]["q"]-2)<.1 and not any(e["k"]=="p16" for e in (await compte())["ev"])); await p.click('.rn-f [data-sk="ferme"]')
        await P("()=>__reseau(true)"); await p.wait_for_timeout(1900); chk("Retour du réseau : envoyé tout seul", any(e["k"]=="p16" for e in (await compte())["ev"]))
        # ---------- Paniers
        t = await vue("paniers"); pr = await P("()=>{ const x=SKV._pret(); return { tot:x.tot, L:x.L.map(l=>[l.m.k,l.q,l.v.packId||'',l.court,l.pu]) }; }")
        chk("Panier prêt : stock de DISTRIVIA jamais dépassé", any(x[0]=="p12" and x[1]==3 and x[3] for x in pr["L"]), pr)
        nb = await P(f"()=>Object.keys({FS}.portal_orders||{{}}).length"); chk("Panier prêt : rien n'est commandé tout seul", nb==0)
        await p.click('[data-sk="pret"]'); await p.wait_for_timeout(900); t = N(await p.inner_text("#rn")); chk("Vérification : total du panier et adresse connue", f"{pr['tot']:,}".replace(","," ")+" F" in t and "Point E" in t, t[:500])
        await p.click('#rn-send'); await p.wait_for_timeout(1300); o = await P(f"()=>Object.values({FS}.portal_orders||{{}})"); chk("Commande envoyée une fois, mêmes quantités et formats", len(o)==1 and sorted([i["productId"],i["qty"]] for i in o[0]["items"])==sorted([int(x[0][1:]),x[1]] for x in pr["L"]) and o[0]["estTotal"]==pr["tot"], o)
        await P("()=>closeModal()"); await vue("paniers"); pr2 = await P("()=>SKV._pret().L.map(l=>l.m.k)"); chk("Après la commande : ce qui arrive n'est plus proposé", "p2" not in pr2 and "p4" not in pr2, pr2)
        await p.click('[data-sk="neuf|last"]')
        await p.fill("#sk-k-n","<b>Fête</b>"); await p.select_option("#sk-k-f","1"); await p.wait_for_timeout(200); await p.fill("#sk-k-s", await P("()=>new Date().toISOString().slice(0,10)")); await p.fill("#sk-k-m","1000"); await p.click('[data-sk="bok"]'); await p.wait_for_timeout(900)
        t = N(await p.inner_text("#acct-body")); chk("Panier gardé : nom affiché tel quel, jour et limite signalés", "<b>Fête</b>" in t and "C'est le jour de commander" in t and "Dépasse votre limite de 1 000 F" in t, t[-900:])
        al = await P("()=>SKV.alertes().map(a=>a.title+' | '+a.text)"); chk("Alertes : panier à commander, limite, prix, stock limité", all(any(x in N(a) for a in al) for x in ["Panier à commander : <b>Fête</b>","Limite dépassée","Prix en baisse : Couverts bois","Stock limité chez DISTRIVIA"]), al)
        chk("Alertes : texte du client jamais interprété", await p.locator("#acct-body .sk-bk b b").count()==0)
        # ---------- Alertes
        await vue("alertes"); await p.uncheck('[data-skoff="prix"]'); await p.wait_for_timeout(200); al = await P("()=>SKV.alertes().map(a=>a.title).join()"); chk("Alertes : prix coupés", "Prix en" not in al)
        await p.locator('[data-sk^="alerte|"]').first.click(); await p.wait_for_timeout(300); chk("Alerte ouverte : marquée comme lue", len(await P(f"()=>{FS}.portal_clients.demofanta.notifRead"))==1); await p.keyboard.press("Escape")
        async with p.expect_download() as dl: await p.click('[data-sk="agenda"]')
        ics = open(await (await dl.value).path(), encoding="utf-8", newline="").read(); chk("Agenda : fichier valide, alarmes, lignes courtes, pas de doublon de jour", ics.startswith("BEGIN:VCALENDAR\r\n") and ics.count("BEGIN:VEVENT")==ics.count("BEGIN:VALARM")>=1 and max(len(x.encode()) for x in ics.split("\r\n"))<=75 and len(re.findall(r"DTSTART:(\d+)",ics))==len(set(re.findall(r"DTSTART:(\d+)",ics))), ics[:600])
        await vue("stock")
        async with p.expect_download() as dl: await p.click('[data-sk="feuille"]')
        chk("Feuille de comptage en PDF", open(await (await dl.value).path(),"rb").read(5)==b"%PDF-")
        await p.click('[data-sk="tour"]'); n = (await L()).__len__()
        for i in range(n): await p.click('[data-sk="passe"]'); await p.wait_for_timeout(60)
        chk("Tour complet : chaque produit une fois, puis fermé", await p.locator(".sk-m").count()==0)
        await P("()=>openProduct('2')"); await p.wait_for_timeout(400); chk("Fiche du catalogue : ce que le client a déjà", "Chez vous" in N(await p.inner_text("#pd-root")))
        # ---------- Langues, largeurs, thème
        bad = []; coupe = []
        for w in (360,390,768,1024,1440):
            await p.set_viewport_size({"width":w,"height":844}); await p.wait_for_timeout(450)
            for v in ("stock","paniers","alertes"):
                await vue(v); 
                if await P("()=>document.documentElement.scrollWidth>innerWidth+1"): bad.append((w,v))
            await vue("stock"); await p.click('[data-sk="fiche|p2"]'); await p.wait_for_timeout(150)
            if await P("()=>{ const m=document.querySelector('.sk-m .rn-b'); return m.scrollWidth>m.clientWidth+1; }"): coupe.append(w)
            await p.keyboard.press("Escape")
        chk("Aucun débordement de 360 à 1440 px", not bad and not coupe, (bad,coupe))
        for lg in ("en","zh","es"):
            await P(f"()=>setLang('{lg}')"); ts = "".join([await vue(v) for v in ("stock","paniers","alertes")]); chk(f"Langue {lg} : aucun trou, aucun mot français de l'écran", not re.search(r"undefined|NaN|\{[a-z]\}|jusqu|Votre|Compter|Probablement", ts), re.findall(r".{20}(?:undefined|NaN|jusqu|Votre|Compter|Probablement).{20}", ts))
        await P("()=>setLang('fr')")
        # ---------- Vraies données publiées par Gestion, autre client, client sans livraison
        g = await ctx.new_page(); log.attach(g, "gestion"); await g.goto(url("gestion")); await owner_login(g)
        if await g.locator("#su-name").count():
            await g.fill("#su-name","Ablaye"); await g.fill("#su-login","admin"); await g.fill("#su-pass","test1234"); await g.fill("#su-pass2","test1234"); await g.click("#su-go"); await g.wait_for_timeout(1200)
        await g.evaluate(SEED); await g.close()
        await P("()=>logout()"); await p.wait_for_timeout(400); chk("Déconnexion : plus aucun stock en mémoire", await P("()=>SKV._liste().length===0 && !SKV.bandeau()"))
        for nom, mail in (("Awa Traiteur","awa@test.sn"),("Nouveau","neuf@test.sn")):
            await P("()=>{ go('client-auth'); switchAuth('signup'); }"); await p.wait_for_timeout(250); await p.fill("#a-name", nom); await p.fill("#a-phone","+221771112233"); await p.fill("#a-email", mail); await p.fill("#a-pass","secret12"); await P("()=>doSignup('client')"); await p.wait_for_timeout(1200)
            await P(f"()=>{{ window.__fakeVerify('{mail}'); return recheckVerified(); }}"); await p.wait_for_timeout(700); await P("()=>loadCatalog(true)"); t = await vue("stock")
            if mail[0]=="a":
                l = {m["n"]:m for m in await P("()=>SKV._liste().map(m=>({n:m.name,rec:m.D.reduce((a,d)=>a+d.q,0),att:m.c.enRoute}))")}
                chk("Gestion → stock : 4 cartons puis 2 cartons livrés = 6 000 pièces, 1 carton en route", l["Gobelet carton 25cl"]["rec"]==6000 and l["Gobelet carton 25cl"]["att"]==1000, l); chk("Autre client : rien de Chez Fanta", "Gants" not in t and "Fête" not in await vue("paniers"))
            else:
                chk("Client sans livraison : explication et ajout", "se remplira tout seul" in t, t)
                await p.locator('[data-sk="ajout"]').first.click(); v = await P("()=>[...document.querySelectorAll('#sk-aj option')].find(o=>o.textContent.startsWith('Serviettes')).value"); await p.select_option("#sk-aj", v); await p.wait_for_timeout(300); await p.fill("#sk-a","12"); await p.click('[data-sk="ok"]'); await p.wait_for_timeout(500)
                await P("()=>closeModal()"); t = await vue("stock"); chk("Produit ajouté à la main", "12 paquets" in t or "12 pièces" in t, t)
            await P("()=>logout()"); await p.wait_for_timeout(400)
        err = [i for i in log.items if i[1]=="pageerror" or (i[1]=="console.error" and "ERR_" not in i[2])]; chk("Aucune erreur dans la console", not err, err[:4])
        await b.close()
    ko = [n for n, ok in R if not ok]; print(f"\n{len(R)-len(ko)}/{len(R)}"); sys.exit(1 if ko else 0)
asyncio.run(main())
