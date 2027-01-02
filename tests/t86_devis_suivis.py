"""Devis suivis jusqu'à la vente (02/01/2027), Gestion et Portail reliés : demande du client, devis chiffré, ajustement demandé,
devis corrigé, devis expiré remis à jour, devis refusé avec son motif, commande ; relances, contacts, bilan, réglages.
Un client ne peut pas agir sur le devis d'un autre."""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from harness import *
R = []
def chk(n, ok, d=""): R.append((n, bool(ok))); print("OK  " if ok else "FAIL", n, "" if ok else str(d)[:900])
N = lambda s: s.replace("\u202f"," ").replace("\xa0"," ")
FS = "JSON.parse(localStorage.getItem('__fakefs__'))"
SHOTS = os.environ.get("SHOTS")
SEED = r"""async()=>{
 const D=n=>new Date(Date.now()-n*864e5).toISOString().slice(0,10);
 const mk=(name,family,price,packs)=>{ const p={id:nid(),name,family,unit:'pièce',price,cost:Math.round(price*.6),stock:0,alert:5}; if(packs) p.packs=packs; S.products.push(p); stockMove(p,99999,'creation','','init'); return p; };
 const A=mk('Gobelet carton 25cl','Restauration & take-away',35,[{id:'c',name:'carton',size:1000,price:32000}]), B=mk('Boîte kraft 1000 ml','Restauration & take-away',95), C=mk('Sac papier brun','Emballages',60);
 const cl=(name,email,n)=>{ const c={id:nid(),matricule:nextMatricule(),name,email,dial:'+221',local:'77111'+n,phone:'+221 77111'+n,zone:'Mermoz',tier:'detail',remise:0,customPrices:{},creditLimit:900000,payTerms:30,created:D(200)}; S.clients.push(c); return c; };
 const c=cl('Awa Traiteur','awa@test.sn','2233'), c2=cl('Binta Events','binta@test.sn','2244');
 const Q=(c,d,v,L,o)=>{ const q=Object.assign({id:nid(),num:'DEV-T'+(S.quotes.length+1),clientId:c.id,date:D(d),validity:D(v),status:'en attente',tvaApplicable:true,createdBy:'Ablaye',lines:L.map(([p,n,pr])=>({productId:p.id,qty:n,price:pr||p.price}))},o); S.quotes.push(q); return q.id; };
 const q={ recent:Q(c2,1,-29,[[B,100]]), silence:Q(c2,8,-22,[[B,1000]]), bientot:Q(c2,28,-2,[[C,500]]), expire:Q(c2,40,10,[[C,1000]]), vieux:Q(c2,100,70,[[C,10]]), accepte:Q(c2,6,-24,[[B,200]],{status:'accepté'}), gagne:Q(c2,20,-10,[[B,300]],{status:'converti',orderNum:'CMD-X'}) };
 await save(); await _publishPortalInvoicesNow(); await publishPublicCatalog(); render(); return { q, A:A.id, B:B.id }; }"""

async def signup(p, name, email):
    await p.evaluate("()=>{ go('client-auth'); switchAuth('signup'); }"); await p.wait_for_timeout(300)
    await p.fill("#a-name", name); await p.fill("#a-phone","+221771112233"); await p.fill("#a-email", email); await p.fill("#a-pass","secret12")
    await p.evaluate("()=>doSignup('client')"); await p.wait_for_timeout(1300)
    await p.evaluate(f"()=>{{ window.__fakeVerify('{email}'); return recheckVerified(); }}"); await p.wait_for_timeout(800)

async def main():
    serve(); log = Log()
    async with async_playwright() as pw:
        b, ctx = await new_ctx(pw)
        g = await ctx.new_page(); log.attach(g, "gestion"); G = g.evaluate; g.set_default_timeout(5000)
        await g.goto(url("gestion")); await owner_login(g)
        if await g.locator("#su-name").count():
            await g.fill("#su-name","Ablaye"); await g.fill("#su-login","admin"); await g.fill("#su-pass","test1234"); await g.fill("#su-pass2","test1234"); await g.click("#su-go"); await g.wait_for_timeout(1200)
        I = await G(SEED); Q = I["q"]
        async def ecran():
            await g.bring_to_front(); await G("()=>{ closeModal(); if(route) exitRecord(); quoteFormOpen=false; tab='quotes'; render(); }"); await g.wait_for_timeout(300); return N(await G("()=>(document.querySelector('main')||document.body).innerText"))
        async def prendre():      # « Créer le devis » depuis la demande du Portail, puis envoi
            await g.bring_to_front(); await until(lambda: G("()=>webDevis.some(d=>d.status==='new'&&d.kind!=='revision')")); await ecran(); await g.locator("[data-webdevis]").first.click(); await g.click("#cf-yes"); await g.wait_for_timeout(600); await G("()=>vtSaveQuote()"); await g.wait_for_timeout(900)
        async def photo(pg, n):
            if SHOTS: os.makedirs(SHOTS, exist_ok=True); await pg.wait_for_timeout(300); await pg.screenshot(path=f"{SHOTS}/{n}.png", full_page=True)
        clic = lambda pg, s: pg.locator(f'[data-dv="{s}"]').first.click()
        q = lambda k: G(f"()=>S.quotes.find(q=>q.id==={Q[k] if k in Q else k})")
        # ---------- relances
        L = await G("()=>DEVI.aRelancer().map(x=>[x.q.id,x.r.o])"); ids = [x[0] for x in L]
        chk("À relancer : accepté, puis bientôt expiré, puis expiré, puis sans nouvelles", ids==[Q["accepte"],Q["bientot"],Q["expire"],Q["silence"]], L)
        t = await ecran(); chk("Écran : panneau À relancer, raisons lisibles", "À relancer (4)" in t and "Expire dans 2 jours" in t and "Sans nouvelles depuis 8 jours" in t and "Expiré depuis 10 jours" in t, t[:900]); await photo(g, "g1-relances")
        await clic(g, f"noter:{Q['silence']}"); await clic(g, "valider"); chk("Contact vide : refusé", await g.locator("#dv-note").count()==1)
        await g.fill("#dv-note","Il compare <b>ailleurs</b>"); await clic(g, "puce:3"); chk("Choisir un rappel garde la note écrite", await g.input_value("#dv-note")=="Il compare <b>ailleurs</b>"); await photo(g, "g2-contact")
        await g.wait_for_timeout(1250); await clic(g, "valider"); await g.wait_for_timeout(400); s = (await q("silence"))["suivi"]
        chk("Contact enregistré avec son rappel, le devis quitte la liste", len(s)==1 and s[0]["rappel"] and Q["silence"] not in await G("()=>DEVI.aRelancer().map(x=>x.q.id)"), s)
        await G(f"()=>{{ S.quotes.find(q=>q.id==={Q['silence']}).suivi[0].rappel=today(); }}"); chk("Le jour du rappel, il revient en premier", (await G("()=>DEVI.aRelancer()[0].q.id"))==Q["silence"])
        await ecran(); href = await g.locator(f'[data-dv="relancer:{Q["bientot"]}"]').count(); await G("()=>{ window.__u=[]; window.open=u=>{ __u.push(u); }; }"); await clic(g, f"relancer:{Q['bientot']}"); await g.wait_for_timeout(300)
        u = await G("()=>decodeURIComponent(__u[0]||'')"); chk("WhatsApp : message prêt, avec total et validité", href and "wa.me/221771112244" in u and "DEV-T3" in u and "garantis" in u, u)
        await ecran(); await clic(g, f"perdu:{Q['silence']}"); await clic(g, "valider"); chk("Perdu : motif obligatoire", await g.locator("#dv-note").count()==1)
        await clic(g, "puce:Prix trop élevé"); await g.wait_for_timeout(1250); await clic(g, "valider"); await g.wait_for_timeout(400); x = await q("silence")
        chk("Perdu : motif gardé", x["status"]=="refusé" and x["perte"]["motif"]=="Prix trop élevé", x)
        # ---------- devis expiré
        await G(f"()=>convertQuoteToOrder({Q['expire']})"); await g.wait_for_timeout(300)
        chk("Devis expiré : on demande avant d'en faire une commande", await g.locator(f'[data-dv="quand-meme:{Q["expire"]}"]').count()==1 and (await q("expire"))["status"]=="en attente"); await photo(g, "g3-expire")
        await clic(g, f"quand-meme:{Q['expire']}"); await g.click("#cf-yes"); await g.wait_for_timeout(900); chk("Commander à ces prix : la commande est créée", await G(f"()=>quoteAlreadyConverted(S.quotes.find(q=>q.id==={Q['expire']}))"))
        await G("()=>{ closeModal(); }"); B = await G("()=>DEVI.bilan(vtPlus(-90), today())"); chk("Bilan : gagnés, perdus, part gagnée, produit trop cher", B["gagnes"]["n"]==2 and B["perdus"]["n"]==1 and B["taux"]==67 and B["prix"][0]["k"].startswith("Boîte kraft"), B)
        # ---------- chaîne réelle : demande, devis, ajustement
        p = await ctx.new_page(); log.attach(p, "portail"); P = p.evaluate; p.set_default_timeout(5000)
        await p.goto(url("portail")); await p.wait_for_timeout(1000); await signup(p, "Awa Traiteur", "awa@test.sn")
        async def devis():
            await p.bring_to_front(); await P("()=>{ closeModal(); go('client'); setTab('devis'); }"); await p.wait_for_timeout(700); return N(await p.inner_text("#acct-body"))
        dv = lambda: P(f"()=>Object.values({FS}.portal_devis||{{}})")
        await P(f"()=>{{ cart=[]; cartPut(fv(pdFind('{I['A']}')||catalogProducts[0],'c'),3); cartPut(catalogProducts.find(p=>p.name.startsWith('Boîte')),200); ckForm={{zone:'Mermoz'}}; return _doSubmitDevis(); }}"); await p.wait_for_timeout(600)
        t = await devis(); chk("Portail : demande envoyée, sans bouton Commander", "Demande envoyée" in t and await p.locator('[data-dq^="commander"]').count()==0, t)
        doc = (await dv())[0]; await prendre(); qa = await G("()=>S.quotes.find(q=>q.clientId===S.clients[S.clients.length-2].id)")
        chk("Gestion : devis chiffré et transmis", bool(qa) and (await dv())[0]["status"]=="processed", await dv())
        t = await devis(); chk("Portail : devis prêt, validité et total 115 000", "Devis prêt" in t and "Prix garantis encore 30 jours" in t and "115 000" in t, t); await photo(p, "p1-devis")
        await p.locator('[data-dq^="ajuster"]').click(); await p.locator('[data-dq="envoyer"]').click(); chk("Ajuster sans rien changer : message, rien envoyé", N(await p.inner_text(".dq-e"))!="" and len(await dv())==1)
        await p.locator('[data-dq^="mais|0"]').click(); await p.fill('[data-dqq="1"]',"0"); chk("Ajuster : total recalculé (4 cartons, 128 000)", "128 000" in N(await p.inner_text("#dq-s")), await p.inner_text("#dq-s"))
        await p.fill("#dq-wish","500 000"); await p.wait_for_timeout(1250); await p.locator('[data-dq="envoyer"]').click(); chk("Total souhaité au-dessus du devis : refusé", len(await dv())==1)
        await p.fill("#dq-wish","120 000"); await p.fill("#dq-note","Je paie <i>comptant</i>"); await photo(p, "p2-ajuster"); await p.wait_for_timeout(1250); await p.locator('[data-dq="envoyer"]').click(); await p.wait_for_timeout(900)
        r = [d for d in await dv() if d.get("kind")=="revision"]; chk("Demande d'ajustement envoyée, devis d'origine inchangé", len(r)==1 and r[0]["wish"]==120000 and [i["qty"] for i in r[0]["items"]]==[4,0] and [l["qty"] for l in next(d for d in await dv() if d["ref"]==doc["ref"])["quoteLines"]]==[3,200], r)
        t = await devis(); chk("Portail : demande en attente, pas de second ajustement", "devis corrigé" in t and await p.locator('[data-dq^="ajuster"]').count()==0, t)
        await g.bring_to_front(); await until(lambda: G("()=>DEVI.revisions().length>0")); t = await ecran()
        chk("Gestion : réponse du client, lignes changées, total souhaité", "Réponses des clients (1)" in t and "retiré" in t and "128 000" in t and "120 000" in t and "6,3 % de moins" in t, t[:1200]); await photo(g, "g4-reponse")
        chk("Une réponse n'est pas comptée comme une nouvelle demande", await G("()=>vtQuoteWeb(S.quotes.find(q=>q.id==="+str(qa["id"])+"))&&webDevisPanel().indexOf('REV-')<0"))
        chk("Alerte du tableau de bord", await G("()=>currentAlerts().some(a=>JSON.stringify(a).includes('réponse de client'))"))
        await clic(g, "reprendre:"+r[0]["id"]); await g.wait_for_timeout(500); d = await G("()=>quoteDraft.lines.map(l=>[l.qty,l.price])")
        chk("Reprendre : quantités du client, prix du devis", d==[[4000,32]], d); await photo(g, "g5-reprise")
        await G("()=>vtSaveQuote()"); await g.wait_for_timeout(1000); D = await dv(); o = next(x for x in D if x["ref"]==doc["ref"])
        chk("Devis corrigé renvoyé, demande réglée", o["rev"]==2 and o["quoteLines"][0]["qty"]==4 and next(x for x in D if x.get("kind")=="revision")["status"]=="traitee", D)
        t = await devis(); chk("Portail : devis mis à jour, commandable", "Devis mis à jour" in t and "128 000" in t and await p.locator('[data-dq^="commander"]').count()==1, t)
        # ---------- refus « tel quel », avec réponse
        await p.locator('[data-dq^="ajuster"]').click(); await p.fill("#dq-note","Livraison gratuite ?"); await p.wait_for_timeout(1250); await p.locator('[data-dq="envoyer"]').click(); await p.wait_for_timeout(900)
        await g.bring_to_front(); await until(lambda: G("()=>DEVI.revisions().length>0")); await ecran(); rid = await G("()=>DEVI.revisions()[0].r._id")
        await clic(g, "garder:"+rid); await g.fill("#dv-note","Oui, dès 5 cartons."); await g.wait_for_timeout(300); await clic(g, "valider"); await g.wait_for_timeout(700)
        t = await devis(); chk("Garder tel quel : la réponse arrive sur la carte du devis", "Réponse de DISTRIVIA" in t and "dès 5 cartons" in t and "Devis mis à jour" in t, t); await photo(p, "p3-reponse")
        # ---------- expiration, mise à jour
        await g.bring_to_front(); await G(f"()=>{{ const q=S.quotes.find(q=>q.id==={qa['id']}); q.validity=vtPlus(-2); return FB.updateDoc('portal_devis',vtQuoteWeb(q)._id,{{quoteValidity:q.validity}}); }}"); await g.wait_for_timeout(500)
        t = await devis(); chk("Portail : devis expiré, plus de bouton Commander", "Expiré" in t and await p.locator('[data-dq^="commander"]').count()==0, t); await photo(p, "p4-expire")
        await p.locator('[data-dq^="prix"]').click(); await p.wait_for_timeout(900); await g.bring_to_front(); await until(lambda: G("()=>DEVI.revisions().length>0")); await ecran()
        await clic(g, "reprendre:"+await G("()=>DEVI.revisions()[0].r._id")); chk("Mise à jour : validité prolongée de 30 jours", await G("()=>quoteDraft.validity===vtPlus(30)")); await G("()=>vtSaveQuote()"); await g.wait_for_timeout(1000)
        t = await devis(); chk("Portail : de nouveau commandable", await p.locator('[data-dq^="commander"]').count()==1, t)
        # ---------- un autre client ne peut pas agir sur ce devis
        await P(f"async()=>{{ const d=Object.values({FS}.portal_devis).find(d=>d.ref==='{doc['ref']}'); await fdb.collection('portal_devis').doc('pirate').set({{ id:'pirate', kind:'revision', of:d.id, ofNum:d.localQuoteNum, act:'refus', motif:'x', client_id:'autre', client_name:'Intrus', items:[], status:'new', created:new Date().toISOString() }}); }}"); await g.bring_to_front(); await g.wait_for_timeout(700)
        x = await G("()=>{ const x=DEVI.revisions().find(x=>x.r._id==='pirate'); return x&&{ q:!!x.q }; }"); chk("Réponse d'un autre compte : jamais reliée au devis", x=={"q":False}, x)
        t = await ecran(); chk("… et sans bouton pour le classer perdu", await g.locator('[data-dv="classer:pirate"]').count()==0); await G("()=>FB.updateDoc('portal_devis','pirate',{status:'cancelled'})")
        # ---------- commande, une seule fois
        await devis(); await p.locator('[data-dq^="commander"]').click(); await p.wait_for_timeout(300); await p.click("#cm-ok"); await p.wait_for_timeout(1000)
        t = await devis(); chk("Commande passée depuis le devis", "Commandé" in t and await p.locator('[data-dq^="commander"]').count()==0 and await P(f"()=>Object.values({FS}.portal_orders).length")==1, t)
        # ---------- non retenu
        await P("()=>{ cart=[]; cartPut(catalogProducts.find(p=>p.name.startsWith('Sac')),100); ckForm={zone:'Mermoz'}; return _doSubmitDevis(); }"); await p.wait_for_timeout(600)
        await prendre()
        await devis(); await p.locator('[data-dq^="refus"]').click(); await p.wait_for_timeout(1250); await p.locator('[data-dq="envoyer"]').click(); chk("Ne pas retenir : raison demandée", N(await p.inner_text(".dq-e"))!="")
        await p.check('[name="dq-motif"][value="2"]'); await photo(p, "p5-refus"); await p.wait_for_timeout(1250); await p.locator('[data-dq="envoyer"]').click(); await p.wait_for_timeout(900)
        await g.bring_to_front(); await until(lambda: G("()=>DEVI.revisions().length>0")); await ecran(); await clic(g, "classer:"+await G("()=>DEVI.revisions()[0].r._id")); await g.wait_for_timeout(1250); await clic(g, "valider"); await g.wait_for_timeout(900)
        x = await G("()=>S.quotes.find(q=>(q.perte||{}).motif==='Acheté ailleurs')"); D = await dv(); chk("Classé perdu avec le motif du client, clos sur le Portail", bool(x) and next(d for d in D if d.get("localQuoteNum")==x["num"])["status"]=="cancelled", [x, D[-2:]])
        t = await devis(); chk("Portail : devis clos", "Clos" in t, t)
        for l in ("en","zh","es"): await P(f"()=>{{ lang='{l}'; }}"); t = await devis(); chk(f"Langue {l} : aucune clé manquante", "undefined" not in t and "{" not in t, t)
        await P("()=>{ lang='fr'; }")
        # ---------- réglages, fiche, téléphone
        await g.bring_to_front(); await G("()=>{ DEVI.ouvert=true; }"); await ecran(); await g.fill("#dv-garantie","15"); await clic(g, "regler"); await g.wait_for_timeout(400); chk("Réglage : prix garantis 15 jours pour les nouveaux devis", await G("()=>vtFresh('quote').validity===vtPlus(15)")); await photo(g, "g6-bilan")
        await G(f"()=>goRecord('quote',{Q['bientot']})"); await g.wait_for_timeout(500); t = N(await g.inner_text("main")); chk("Fiche du devis : suivi et actions", "Relance WhatsApp ouverte" in t and "Noter un contact" in t, t[:900]); await photo(g, "g7-fiche")
        for pg, nom, ouvre in ((g,"Gestion",ecran),(p,"Portail",devis)):
            await pg.bring_to_front(); await pg.set_viewport_size({"width":390,"height":844}); await ouvre(); await pg.wait_for_timeout(400)
            chk(f"{nom} : pas de débordement à 390 px", await pg.evaluate("()=>document.documentElement.scrollWidth<=innerWidth+1"), await pg.evaluate("()=>document.documentElement.scrollWidth")); await photo(pg, "m-"+nom.lower())
        chk("Téléphone : numéro et état lisibles sur chaque carte du Portail", await P("()=>[...document.querySelectorAll('.dq')].every(c=>c.querySelector('h3').offsetHeight>0&&c.querySelector('.badge').offsetHeight>0)"))
        await ecran(); chk("Gestion : état d'une demande close lisible", await G("()=>{ const b=[...document.querySelectorAll('.badge')].find(b=>b.textContent==='Devis clos'); return !!b && getComputedStyle(b).color!=='rgb(255, 255, 255)'; }"))
        err = [i for i in log.items if i[1]=="pageerror" or (i[1]=="console.error" and "ERR_" not in i[2])]; chk("Aucune erreur dans les consoles", not err, err[:5]); await b.close()
    k = sum(1 for _, o in R if not o); print(f"\n{len(R)-k}/{len(R)} réussis"); return k
if __name__ == "__main__": sys.exit(1 if asyncio.run(main()) else 0)
