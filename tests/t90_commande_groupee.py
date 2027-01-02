"""Commandes groupées de quartier (02/01/2027), Portail et Gestion reliés : créer, partager, rejoindre, modifier, quitter ; paliers, produits hors
remise, prix le plus bas ; clôture par l'équipe, groupe incomplet, changement pendant la lecture, coupure en route, annulation, tournée."""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from harness import *
from t86_devis_suivis import signup
R = []
def chk(n, ok, d=""): R.append((n, bool(ok))); print("OK  " if ok else "FAIL", n, "" if ok else str(d)[:900])
N = lambda s: (s or "").replace("\u202f"," ").replace("\xa0"," ")
SHOTS = os.environ.get("SHOTS")
SEED = r"""async()=>{
 Object.assign(S.settings,{ tvaEnabled:false });
 const mk=(name,price,cost)=>{ const p={id:nid(),name,family:'Emballages',unit:'pièce',price,cost,stock:0,alert:5}; S.products.push(p); stockMove(p,99999,'creation','','init'); return p; };
 const A=mk('Boîte kraft 1000 ml',100,60), B=mk('Sac papier brun',50,30), C=mk('Film étirable',1000,960);
 const cl=(name,email,x)=>{ const c=Object.assign({id:nid(),matricule:nextMatricule(),name,email,dial:'+221',local:'771110000',phone:'+221 771110000',zone:'Mermoz',tier:'detail',remise:0,customPrices:{},points:0,created:today()},x||{}); S.clients.push(c); return c; };
 const a=cl('Awa Traiteur','awa@test.sn'), b=cl('Binta Events','binta@test.sn'); b.customPrices[A.id]=90;
 await save(); render(); return { A:A.id, B:B.id, C:C.id, a:a.id, b:b.id }; }"""

async def main():
    serve(); log = Log()
    async with async_playwright() as pw:
        b, ctx = await new_ctx(pw, un_processus=True)
        g = await ctx.new_page(); log.attach(g, "gestion"); G = g.evaluate; g.set_default_timeout(5000)
        await g.goto(url("gestion")); await owner_login(g)
        if await g.locator("#su-name").count():
            await g.fill("#su-name","Ablaye"); await g.fill("#su-login","admin"); await g.fill("#su-pass","test1234"); await g.fill("#su-pass2","test1234"); await g.click("#su-go"); await g.wait_for_timeout(1200)
        I = await G(SEED)
        async def photo(pg, n):
            if SHOTS: os.makedirs(SHOTS, exist_ok=True); await pg.wait_for_timeout(300); await pg.screenshot(path=f"{SHOTS}/{n}.png", full_page=True)
        base = lambda c: g.evaluate(f"()=>(JSON.parse(localStorage.getItem('__fakefs__'))||{{}})['{c}']||{{}}")
        pub = "async()=>{ await save(); await publishPublicCatalog(true); await _publishPortalInvoicesNow(); }"
        async def ecran():
            await g.bring_to_front(); await G("()=>{ closeModal(); if(route) exitRecord(); tab='orders'; flowTab=''; orderFormOpen=false; editOrder=null; render(); }"); await g.wait_for_timeout(250); return N(await g.inner_text("#gr")) if await g.locator("#gr").count() else ""
        # ---------- réglages
        chk("Jamais réglé : rien de publié, rien à l'écran", await G("()=>GRPG.publier()===undefined") and await ecran()=="")
        await G("()=>{ tab='settings'; render(); }"); await g.wait_for_timeout(300)
        if not await g.locator("#gr-reg").is_visible(): await G("()=>{ const d=el('gr-reg')?.closest('details'); if(d) d.open=true; }")
        t = N(await g.inner_text("#gr-reg")); chk("Réglages : produit vendu sous son coût annoncé", "Film étirable" in t and "prix d'achat" in t, t); await photo(g, "g1-reglages")
        async def regle(**k):
            for i, v in k.items(): await (g.select_option("#gr-"+i, v) if i in ("on","inc") else g.fill("#gr-"+i, str(v)))
            await g.locator('[data-gr="regler"]').click(); await g.wait_for_timeout(1300)
        await regle(m0=50000, m1=40000); chk("Paliers dans le désordre : refusés", await G("()=>!S.settings.groupes"))
        await G("()=>{ window.__q=firebase.firestore; const f=firebase.firestore(); window.__c=f.collection; f.collection=n=>/groupes/.test(n)?{ limit:()=>({ get:async()=>{ throw {code:'permission-denied'}; } }) }:__c(n); }")
        await regle(on="1", m0=20000, m1=40000, m2=80000); chk("Règles Firestore absentes : mise en route refusée", await G("()=>!S.settings.groupes")); await G("()=>{ firebase.firestore().collection=__c; }")
        await regle(on="1"); x = await G("()=>GRPG.publier()"); chk("Option en route : paliers, minimum et produits exclus publiés", x["on"] and x["R"][str(x["v"])]["pal"][0]=={"m":20000,"r":3} and x["non"]==[I["C"]] and "cost" not in json.dumps(x), x); await G(pub)
        # ---------- Portail : créer
        p = await ctx.new_page(); log.attach(p, "portail"); P = p.evaluate; p.set_default_timeout(5000); await p.goto(url("portail")); await p.wait_for_timeout(900); await signup(p, "Awa Traiteur", "awa@test.sn")
        async def panier(**k):
            await p.bring_to_front(); await P("async()=>{ closeModal(); await ckRefreshCatalog(true); await loadMyPricing(); cart=[]; }")
            for i, q in k.items(): await P(f"()=>cartPut(catalogProducts.find(p=>p.id==={I[i]}),{q})")
            await P("()=>{ cartSave(); openCart(); ckRefresh(); }"); await p.wait_for_timeout(350)
        async def qui(nom, mail, neuf=True):
            await p.bring_to_front(); await P("async()=>{ closeModal(); await logout(); }"); await p.wait_for_timeout(500)
            if neuf: await signup(p, nom, mail)
            else:
                await P("()=>{ go('client-auth'); switchAuth('login'); }"); await p.wait_for_timeout(200); await p.fill("#a-email", mail); await p.fill("#a-pass", "secret12"); await P("()=>doLogin('client')"); await p.wait_for_timeout(1200)
        vue = lambda: p.inner_text("#gq-root"); voir = lambda c: P(f"()=>GRP.pop && (history.pushState(null,'','?groupe={c}'), GRP.pop())")
        async def envoyer(**k):
            for i, v in k.items(): await p.fill("#gq-"+i, v)
            await p.wait_for_timeout(1300); await p.locator('.gq-f [data-gq="envoyer"]').click(); await p.wait_for_timeout(700); e = p.locator('.gq-f .dq-e')
            if await e.count(): print('  formulaire encore ouvert :', await e.inner_text())
        await panier(A=150); t = N(await p.inner_text("main") if await p.locator("main").count() else await p.inner_text("body")); chk("Panier : le groupe est proposé", await p.locator('[data-gq="creer"]').count()>0 and "8 %" in t, t[:600]); await photo(p, "p1-panier")
        await p.locator('[data-gq="creer"]').first.click(); await p.wait_for_timeout(500); await p.fill("#gq-l",""); await p.locator('.gq-f [data-gq="envoyer"]').click(); chk("Point de livraison obligatoire", not await base("portal_groupes")); await photo(p, "p2-creer")
        await envoyer(n="Rue 10 <b>Médina</b>", l="Médina, rue 10 x 15", tel="771112233")
        D = await base("portal_groupes"); c = list(D)[0]; d = D[c]; chk("Groupe créé avec la part, panier vidé", len(D)==1 and d["st"]=="ouvert" and GROUPE(c) and len(await base("portal_groupes_parts"))==1 and await P("()=>cart.length")==0, D)
        t = N(await vue()); chk("Page : lieu, total, palier suivant", "rue 10 x 15" in t and "15 000" in t and "5 000" in t and await p.locator("#gq-root h1 b").count()==0, t); await photo(p, "p3-groupe")
        chk("Données publiques : ni téléphone, ni e-mail, ni produits", not any(k in json.dumps(d) for k in ["771112233","awa@test.sn","items"]), d)
        # ---------- rejoindre
        await P("async()=>{ closeModal(); await logout(); }"); await p.goto(url("portail")+"?groupe="+c); await p.wait_for_timeout(1200); t = N(await vue()); chk("Lien ouvert sans compte : groupe visible, invitation à rejoindre", "Awa Traiteur" in t and await p.locator('[data-gq="choisir"]').count()==1, t); await photo(p, "p4-visiteur")
        await qui("Binta Events", "binta@test.sn"); await voir(c); await p.wait_for_timeout(600); await p.locator('[data-gq="choisir"]').click(); await p.wait_for_timeout(400); await panier(A=200)
        t = N(await p.inner_text("body")); chk("Panier visé : bouton « ajouter », commande ordinaire retirée", await p.locator('[data-gq="ajouter"]').count()>0 and "35 000" in t, t[:500]); await photo(p, "p5-panier-groupe")
        await p.locator('[data-gq="ajouter"]:visible').first.click(); await p.wait_for_timeout(500); await envoyer(tel="771110002"); t = N(await vue()); chk("Binta a rejoint : 35 000 F, il manque un participant", "35 000" in t and len((await base("portal_groupes"))[c]["m"])==2, t)
        await qui("Modou Resto", "modou@test.sn"); await voir(c); await p.wait_for_timeout(600); await p.locator('[data-gq="choisir"]').click(); await panier(A=100, C=5); await p.locator('[data-gq="ajouter"]:visible').first.click(); await p.wait_for_timeout(500); await envoyer(tel="771110003")
        t = N(await vue()); chk("Troisième participant : −5 % acquis", "50 000" in t and "−5 %" in t and len((await base("portal_groupes"))[c]["m"])==3, t); chk("Produit hors remise annoncé au client", await p.locator(".gq-m small").count()>=1, t); await photo(p, "p6-acquis")
        # modifier, quitter, revenir
        await p.locator('[data-gq="modifier"]').click(); await p.wait_for_timeout(500); chk("Modifier : ma part revient au panier", await P("()=>cart.length")==2); await panier(A=120, C=5); await p.locator('[data-gq="ajouter"]:visible').first.click(); await p.wait_for_timeout(500); await envoyer(tel="771110003"); chk("Part modifiée, toujours une seule", (await base("portal_groupes"))[c]["m"] and sum(m["v"] for m in (await base("portal_groupes"))[c]["m"].values())==52000, await base("portal_groupes"))
        await p.locator('[data-gq="quitter"]').click(); await p.wait_for_timeout(200); await p.locator("#cf-yes, .modal .btn:not(.outline)").last.click(); await p.wait_for_timeout(700); chk("Quitter : ligne retirée, produits rendus au panier", len((await base("portal_groupes"))[c]["m"])==2 and await P("()=>cart.length")==2, (await base("portal_groupes"))[c])
        await p.locator('[data-gq="mon-panier"]').click(); await p.wait_for_timeout(400); await p.locator('[data-gq="ajouter"]:visible').first.click(); await p.wait_for_timeout(500); await envoyer(tel="771110003"); chk("Revenir dans le groupe", len((await base("portal_groupes"))[c]["m"])==3)
        # ---------- Gestion : suivre
        t = await ecran(); chk("Gestion : groupe, lieu, total, remise", "Médina" in t and "52 000" in t and "−5 % pour tous" in t and "3 participants" in t and await g.locator("#gr .gr-h b b").count()==0, t); await photo(g, "g2-suivi")
        await regle_directe(G, 9); x = await G(f"()=>GRPG.calcule({json.dumps(d)})"); chk("Paliers changés ensuite : le groupe garde ceux du départ", x["r"]==5, x["r"]); await regle_directe(G, 9, 20000, 3)
        # ---------- clôturer, avec un changement entre la lecture et la confirmation
        await ecran(); await g.locator(f'[data-gr="clore:{c}"]').click(); await g.wait_for_timeout(300); t = N(await g.inner_text(".modal")); chk("Fenêtre : avant et après, produit gardé au prix habituel", "Film étirable" in t and "nouveau client" in t and "Créer 3 commandes" in t, t); await photo(g, "g3-cloture")
        await G(f"""()=>{{ const k='__fakefs__', f=JSON.parse(localStorage.getItem(k)), q=Object.values(f.portal_groupes_parts).find(x=>x.client_email==='awa@test.sn'); q.items[0].qty=160; q.updated=new Date().toISOString(); localStorage.setItem(k,JSON.stringify(f)); }}""")
        n0 = await G("()=>S.orders.length"); await g.wait_for_timeout(1250); await g.locator('[data-gr="confirmer"]').click(); await g.wait_for_timeout(800); t = N(await g.inner_text(".modal")); chk("Part changée entre-temps : à relire, rien n'est créé", "a changé" in t and await G("()=>S.orders.length")==n0, t)
        x = (await base("portal_groupes"))[c]["st"]; chk("Groupe verrouillé dès la première confirmation", x=="cloture", x)
        await G("()=>{ window.__u=FB.updateDoc; FB.updateDoc=async()=>false; }"); await g.wait_for_timeout(1250); await g.locator('[data-gr="confirmer"]').click(); await g.wait_for_timeout(1000); n1 = await G("()=>S.orders.length"); chk("Coupure après l'enregistrement : 3 commandes, groupe à terminer", n1==n0+3 and (await base("portal_groupes"))[c]["st"]=="cloture", [n0, n1])
        await G("()=>{ FB.updateDoc=__u; }"); await ecran(); await g.locator(f'[data-gr="clore:{c}"]').click(); await g.wait_for_timeout(1300); await g.locator('[data-gr="confirmer"]').click(); await g.wait_for_timeout(1000)
        O = await G(f"()=>S.orders.filter(o=>o.grp&&o.grp.c==='{c}').map(o=>({{ cli:S.clients.find(k=>k.id===o.clientId).name, t:orderTotal(o), L:o.lines.map(l=>l.price), a:o.deliveryAddr, r:o.grp.r, num:o.num }}))")
        q = {o["cli"]:o for o in O}; chk("Reprise : aucune commande en double", await G("()=>S.orders.length")==n1 and len(O)==3, O)
        chk("−5 % pour Awa ; Binta garde son prix négocié, plus bas ; film non remisé", q["Awa Traiteur"]["L"]==[95] and q["Binta Events"]["L"]==[90] and q["Modou Resto"]["L"]==[95,1000], O); chk("Livraison au point commun", all(o["a"]=="Médina, rue 10 x 15" for o in O), O)
        x = (await base("portal_groupes"))[c]; chk("Groupe clos : remise, total et nombre", [x["st"],x["r"],x["nb"],x["total"]]==["clos",5,3,sum(o["t"] for o in O)], x); y = await base("portal_groupes_parts"); chk("Chaque part porte son numéro de commande", sorted(z["orderNum"] for z in y.values())==sorted(o["num"] for o in O), y)
        await G(pub); await p.bring_to_front(); await p.wait_for_timeout(700); await voir(c); await p.wait_for_timeout(900); t = N(await vue()); chk("Portail : groupe réussi, accès à ma commande", "5 %" in t and await p.locator('[data-gq="commandes"]').count()==1, t); await photo(p, "p7-reussi")
        t = await ecran(); chk("Gestion : rangé dans les groupes terminés", "Groupes terminés (1)" in t, t); await G(f"()=>openOrderDetail(S.orders.find(o=>o.grp).id)"); await g.wait_for_timeout(300); t = N(await g.evaluate("()=>document.body.innerText")); chk("Fiche commande : groupe et remise cités", "Commande groupée" in t and "déjà déduits" in t); await photo(g, "g4-commande")
        # ---------- groupe incomplet : chacun son choix
        async def nouveau(nom, q, inc):
            await panier(A=q); await p.locator('[data-gq="seul"]').first.click() if await p.locator('[data-gq="seul"]:visible').count() else None; await p.wait_for_timeout(200); await p.locator('[data-gq="creer"]:visible').first.click(); await p.wait_for_timeout(500); await p.check(f'[name="gq-inc"][value="{inc}"]'); await envoyer(n=nom, l="Fann", tel="771110003")
            return [k for k, v in (await base("portal_groupes")).items() if v["n"]==nom][0]
        c2 = await nouveau("Fann", 10, "garder"); await qui("", "awa@test.sn", False); await voir(c2); await p.wait_for_timeout(700); await p.locator('[data-gq="choisir"]').click(); await panier(A=20); await p.locator('[data-gq="ajouter"]:visible').first.click(); await p.wait_for_timeout(500); await envoyer(tel="771112233")
        await G(f"()=>{{ const k='__fakefs__', f=JSON.parse(localStorage.getItem(k)); f.portal_groupes['{c2}'].fin=Date.now()-1000; localStorage.setItem(k,JSON.stringify(f)); }}"); await g.reload(); await g.wait_for_timeout(2500)
        if await g.locator("#sl-go").count(): await owner_login(g)
        await until(lambda: G("()=>GRPG.aClore().length===1")); t = await ecran(); x = await G("()=>GRPG.alerte()"); chk("Fin passée : à clôturer, alerte dans Gestion", "À clôturer" in t and x and "Fann" in x[2], [t, x])
        await p.bring_to_front(); await voir(c2); await p.wait_for_timeout(600); chk("Fin passée : plus moyen de rejoindre ni modifier", await p.locator('#gq-root [data-gq="modifier"], #gq-root [data-gq="choisir"]').count()==0)
        n1 = await G("()=>S.orders.length"); await ecran(); await g.locator(f'[data-gr="clore:{c2}"]').click(); await g.wait_for_timeout(1300); t = N(await g.inner_text(".modal")); await photo(g, "g5-incomplet"); await g.locator('[data-gr="confirmer"]').click(); await g.wait_for_timeout(1000)
        x = await G("()=>{ const o=S.orders[S.orders.length-1]; return [S.orders.length, orderTotal(o), o.lines[0].price]; }"); s = sorted(z["status"] for z in (await base("portal_groupes_parts")).values() if z["g"]==c2); chk("Incomplet : part gardée au prix habituel, l'autre annulée", "Part annulée" in t and x==[n1+1,1000,100] and s==["accepted","cancelled"], [t, x, s])
        await p.bring_to_front(); await p.wait_for_timeout(600); t = N(await vue()); chk("Portail : résultat du groupe incomplet", await p.locator(".gq-e").count()==1, t); await photo(p, "p8-incomplet")
        # ---------- annuler
        c3 = await nouveau("Ouakam", 10, "annuler"); await ecran(); await until(lambda: g.locator(f'[data-gr="annuler:{c3}"]').count()); await g.locator(f'[data-gr="annuler:{c3}"]').click(); await g.wait_for_timeout(1300); await g.click("#cf-yes"); await g.wait_for_timeout(900)
        chk("Annulé par l'équipe : aucune commande, client prévenu", (await base("portal_groupes"))[c3]["st"]=="annule" and await G("()=>S.orders.length")==n1+1); await p.bring_to_front(); await p.wait_for_timeout(600); chk("Portail : annulation affichée", await p.locator(".gq-e").count()==1); n = await P("async()=>{ await GRP.charger(true); return GRP.notifs().length; }"); chk("Notifications du client : trois groupes finis", n==3, n)
        # ---------- tournée : un groupe = un arrêt
        x = await G("()=>{ const L=S.orders.filter(o=>o.grp).concat({ id:1, clientId:S.orders.find(o=>o.grp).clientId, deliveryAddr:'Mermoz', lines:[] }); return TOUR.ranger(L).map(o=>o.grp?o.grp.c:''); }") if await G("()=>typeof TOUR.ranger==='function'") else None
        if x is not None: i = [k for k, v in enumerate(x) if v==c]; chk("Tournée : les commandes du groupe se suivent", len(i)==3 and i[-1]-i[0]==2, x)
        # ---------- option arrêtée, droits, téléphone, langues
        c4 = await nouveau("Plateau", 10, "garder"); await G("async()=>{ S.settings.groupes.on=false; await save(); await publishPublicCatalog(true); }"); await panier(A=10); await P("()=>GRP.regler(pubG())".replace("pubG()", json.dumps(await G("()=>GRPG.publier()")))); await P("()=>{ GRP.oublie(); ckRefresh(); }"); chk("Option arrêtée : plus de nouveau groupe proposé", await p.locator('[data-gq="creer"]:visible').count()==0)
        await voir(c4); await p.wait_for_timeout(900); chk("Option arrêtée : le groupe en cours continue", await p.locator('[data-gq="modifier"]').count()==1, await vue())
        for l in ("en","zh","es"): await P(f"()=>{{ lang='{l}'; render(); }}"); await p.wait_for_timeout(250); t = N(await vue()); chk("Langue "+l+" : tout est traduit", not any(k in t for k in ["participant ", "Inviter", "Total du groupe", "Ma part", "undefined"]), t)
        await P("()=>{ lang='fr'; render(); }"); await p.set_viewport_size({"width":360,"height":780}); await p.wait_for_timeout(500); chk("Portail, 360 px : rien ne déborde", await P("()=>document.documentElement.scrollWidth<=361"), await P("()=>document.documentElement.scrollWidth")); await photo(p, "p9-mobile")
        h = await P("()=>[...document.querySelectorAll('#gq-root button, #gq-root a')].filter(b=>b.offsetParent&&b.getBoundingClientRect().height<43.5).map(b=>b.textContent+b.getBoundingClientRect().height)"); chk("Portail, téléphone : boutons de 44 px", not h, h)
        await panier(A=10); await P("()=>GRP.regler("+json.dumps(dict(await G("()=>GRPG.publier()"), on=True))+")"); await P("()=>ckRefresh()"); await p.locator('[data-gq="creer"]:visible').first.click(); await p.wait_for_timeout(400); await photo(p, "p10-mobile-creer"); chk("Fenêtre de création, 360 px", await P("()=>document.documentElement.scrollWidth<=361"))
        await g.set_viewport_size({"width":390,"height":844}); await ecran(); chk("Gestion, 390 px : rien ne déborde", await G("()=>document.documentElement.scrollWidth<=391")); await g.locator("#gr summary").first.click(); await photo(g, "g6-mobile"); await G("()=>{ document.documentElement.dataset.theme='dark'; }"); await photo(g, "g7-sombre")
        err = [i for i in log.items if i[1]=="pageerror" or (i[1]=="console.error" and "ERR_" not in i[2])]; chk("Aucune erreur dans les consoles", not err, err[:5]); await b.close()
    k = sum(1 for _, o in R if not o); print(f"\n{len(R)-k}/{len(R)} réussis"); return k

GROUPE = lambda c: bool(re.fullmatch(r"[A-HJ-NP-Z2-9]{8}", c))
# nouveaux paliers, comme le fait « Enregistrer » dans les réglages : une version de plus, l'ancienne fermée
async def regle_directe(G, r, m=1000, n=1):
    await G(f"async()=>{{ const s=S.settings.groupes; s.R[s.v].fin=new Date().toISOString(); s.v++; s.R[s.v]={{ pal:[{{m:{m},r:{r}}}], min:{n} }}; await save(); await publishPublicCatalog(true); }}")
if __name__ == "__main__": sys.exit(1 if asyncio.run(main()) else 0)
