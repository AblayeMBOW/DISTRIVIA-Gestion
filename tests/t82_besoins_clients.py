"""Suite de « Mon stock » : panier dans un budget ou jusqu'à une date, bilan du client, besoins partagés (Portail) et leur écran dans Gestion."""
import asyncio, sys, os, hashlib, re
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from harness import *
R = []
def chk(n, ok, d=""): R.append((n, bool(ok))); print("OK  " if ok else "FAIL", n, "" if ok else str(d)[:900])
N = lambda s: s.replace("\u202f"," ").replace("\xa0"," ")
FS = "JSON.parse(localStorage.getItem('__fakefs__'))"
CLE = hashlib.sha256(b"distrivia-inv-v1:e:fanta@test.sn").hexdigest()[:40]
JEU = (AUD / "jeu_stock_client.js").read_text(encoding="utf-8")
SEED = re.search(r'SEED = r"""(.*?)"""', (AUD / "t60_espace_client.py").read_text(encoding="utf-8"), re.S).group(1)
CALCULS = r"""()=>{ const J=864e5, n=Date.now(), o=[], A=(k,v,d)=>o.push([k,!!v,d]), r=Math.random; let ok=true, pire=0;
 for(let i=0;i<200;i++){ const D=[], E=[]; let t=n-80*J, q=0; for(let k=0;k<4;k++){ D.push({at:t,q:200+r()*300}); q+=D[k].q; t+=15*J; } E.push({id:'a',t:'n',q:q*.4,at:n-30*J},{id:'b',t:'n',q:q*.2,at:n-10*J}); if(r()<.5) E.push({id:'c',t:'-',q:5,at:n-20*J});
  const c=SK.calc({now:n,D,E}), s=SK.conso(c,n-90*J,n), perte=E.filter(e=>e.t==='-').length*5, moit=SK.conso(c,n-90*J,n-40*J)+SK.conso(c,n-40*J,n); pire=Math.max(pire,Math.abs(s+perte+c.q-q)); if(Math.abs(s-moit)>1e-6*q) ok=false; }
 A("Consommé + perdu + restant = livré (200 historiques)",pire<.01,pire); A("Le découpage par mois ne perd rien",ok);
 let b=true; for(let i=0;i<100;i++){ const p=1+r()*50, h=10+r()*100|0, B=r()*3000, x=SK.tenir(h,B,n=>Math.ceil(n*p)); if(x&&Math.ceil(x*p)>B || x<h&&Math.ceil((x+1)*p)<=B) b=false; } A("Budget : la plus longue durée possible, jamais dépassée (100 cas)",b); return o; }"""

async def main():
    serve(); log = Log()
    async with async_playwright() as pw:
        b, ctx = await new_ctx(pw); p = await ctx.new_page(); log.attach(p, "portail"); P = p.evaluate
        await p.goto(url("portail")); await p.wait_for_timeout(500)
        for k, ok, d in await P(CALCULS): chk(k, ok, d)
        await P(JEU + "; const o=jeuStock('%s'); for(const k in o) localStorage.setItem(k,o[k]);" % CLE)
        await p.reload(); await p.wait_for_timeout(700); await P("()=>{ go('client-auth'); switchAuth('login'); }"); await p.wait_for_timeout(200)
        await p.fill("#a-email","fanta@test.sn"); await p.fill("#a-pass","secret12"); await P("()=>doLogin('client')"); await p.wait_for_timeout(1300)
        async def vue(v, a=500): await P(f"()=>SKV.aller('{v}')"); await p.wait_for_timeout(a); return N(await p.inner_text("#acct-body"))
        doc = lambda c="": P(f"()=>{FS}.portal_clients.demofanta{c}")
        tot = lambda: P("()=>{ const x=SKV._pret(); return [x.tot,x.h,!!x.plein,!!x.court,x.plein?x.plein.tot:0]; }")
        async def bud(v): await p.fill("#sk-bud", v); await p.dispatch_event("#sk-bud","change"); await p.wait_for_timeout(150)
        # ---------- Budget et date
        await vue("paniers"); a = await tot(); await bud("200 000"); z = await tot(); t = N(await p.inner_text("#acct-body"))
        chk("Budget : total sous la limite, durée annoncée", 0 < z[0] <= 200000 < a[0] and z[2] and not z[3] and "Dans ce budget, tout tient jusqu'au" in t and "au lieu du" in t, (a, z, t[:500]))
        await bud("500"); z = await tot(); t = N(await p.inner_text("#acct-body")); chk("Budget trop petit : dit clairement, avec le minimum", z[3] and "trop petit" in t, t[:400])
        await bud("abc"); chk("Budget illisible : aucune limite", (await tot())[:2] == a[:2])
        await p.check('[name="sk-h"][value="d"]', force=True); await p.wait_for_timeout(150); d = await P("()=>{ const d=new Date(Date.now()+20*864e5); return d.getFullYear()+'-'+String(d.getMonth()+1).padStart(2,'0')+'-'+String(d.getDate()).padStart(2,'0'); }")
        await p.fill("#sk-til", d); await p.dispatch_event("#sk-til","change"); await p.wait_for_timeout(150); z = await tot(); chk("Date choisie : environ 20 jours, panier plus petit", 19 < z[1] < 21.1 and z[0] < a[0], z)
        await p.check('[name="sk-h"][value="30"]', force=True); await p.wait_for_timeout(150); chk("Retour à un mois", (await tot())[:2] == a[:2] and await p.locator("#sk-til").count() == 0)
        # ---------- Bilan
        t = await vue("bilan"); B = await P("()=>{ const b=SKV._bilan(); return { M:b.M.map(x=>x.v), P:b.P.map(x=>[x.m.k,x.c]), tot:b.tot, fin:b.fin, E:b.E.map(e=>[e.m.k,e.q,e.gain,e.j,e.pu/(e.v.size||1)]) }; }")
        chk("Bilan : mois, produits et total cohérents", len(B["M"]) >= 3 and all(v >= 0 for v in B["M"]) and abs(sum(x[1] for x in B["P"])-B["tot"]) < 1 and B["fin"] >= B["M"][-1] and "Par produit" in t, B)
        chk("Économies : gain réel, 90 jours de stock au plus", len(B["E"]) >= 1 and all(e[2] >= 100 and e[3] <= 90 for e in B["E"]), B["E"]); chk("Bilan : aucun texte cassé", not re.search(r"undefined|NaN|\{[a-z]\}|null|\x01", t), t)
        await p.locator('[data-sk^="eco|"]').first.click(); await p.wait_for_timeout(700); q = await P("()=>rn.lines.map(l=>l.want)"); chk("Économie : ouvre la vérification avec cette quantité, rien d'envoyé", q == [B["E"][0][1]] and await P(f"()=>Object.keys({FS}.portal_orders||{{}}).length") == 0, q); await P("()=>closeModal()")
        async with p.expect_download() as dl: await p.click('[data-sk="bilanpdf"]')
        chk("Bilan en PDF", open(await (await dl.value).path(),"rb").read(5) == b"%PDF-")
        # ---------- Partage : jamais sans accord
        t = await vue("paniers", 1200); chk("Sans accord : rien n'est partagé", not await doc(".besoins") and not await doc(".partage") and "Ce que DISTRIVIA verrait" in t, await doc(".besoins"))
        await p.check("#sk-pt", force=True); await p.wait_for_timeout(1300); s = await doc(".besoins"); chk("Accord : produits, quantités, dates, et rien d'autre", await doc(".partage") is True and len(s["l"]) >= 4 and all(sorted(x) == ["fin","id","n","q"] for x in s["l"]) and sorted(s) == ["at","l","v"], s)
        await p.uncheck("#sk-pt", force=True); await p.wait_for_timeout(1300); chk("Arrêt : les besoins sont effacés", await doc(".besoins") is None and await doc(".partage") is False)
        bad = []
        for w in (360, 768, 1440):
            await p.set_viewport_size({"width":w,"height":844}); await p.wait_for_timeout(400)
            for v in ("paniers","bilan"):
                await vue(v, 250)
                if await P("()=>document.documentElement.scrollWidth>innerWidth+1 || [...document.querySelectorAll('#sk .sk-tb,#sk .sk-mo,#sk .sk-nav')].some(e=>e.scrollWidth>e.clientWidth+1)"): bad.append((w,v))
        chk("Aucun débordement à 360, 768 et 1440 px", not bad, bad)
        for lg in ("en","zh","es"):
            await P(f"()=>setLang('{lg}')"); t = await vue("paniers", 250) + await vue("bilan", 250); chk(f"Langue {lg}", not re.search(r"undefined|NaN|\{[a-z]\}|jusqu|Votre|Budget max|Partager|Utilis", t), t[:600])
        await P("()=>setLang('fr')"); await P("()=>logout()"); await p.wait_for_timeout(300)
        # ---------- Chaîne réelle : Gestion livre, le client compte et partage, Gestion voit et prépare le devis
        g = await ctx.new_page(); log.attach(g, "gestion"); G = g.evaluate; await g.goto(url("gestion")); await owner_login(g)
        if await g.locator("#su-name").count():
            for i, v in (("name","Ablaye"),("login","admin"),("pass","test1234"),("pass2","test1234")): await g.fill("#su-"+i, v)
            await g.click("#su-go"); await g.wait_for_timeout(1200)
        await G(SEED); await g.wait_for_timeout(500); aller = "()=>{ closeModal(); if(route) exitRecord(); tab='clients'; render(); }"; await G(aller)
        chk("Gestion : sans partage, aucun encadré ni alerte", await g.locator(".bes").count() == 0 and await G("()=>BESOINS.alerte()===null"))
        await P("()=>{ go('client-auth'); switchAuth('signup'); }"); await p.wait_for_timeout(250)
        for i, v in (("name","Awa <b>Traiteur</b>"),("phone","+221771112233"),("email","awa@test.sn"),("pass","secret12")): await p.fill("#a-"+i, v)
        await P("()=>doSignup('client')"); await p.wait_for_timeout(1200); await P("()=>{ window.__fakeVerify('awa@test.sn'); return recheckVerified(); }"); await p.wait_for_timeout(700); await P("()=>loadCatalog(true)"); await vue("stock", 900)
        k = await P("()=>SKV._liste().find(m=>m.name.startsWith('Gobelet')).k"); await p.click(f'[data-sk="compte|{k}"]'); await p.fill("#sk-a","0"); await p.fill("#sk-b","300"); await p.click('[data-sk="ok"]'); await p.wait_for_timeout(700); await P("()=>closeModal()")
        await vue("paniers"); await p.check("#sk-pt", force=True); await p.wait_for_timeout(1600)
        L = await G("()=>BESOINS.liste().map(a=>({ c:!!a.c, L:a.L.map(x=>[x.p.name,x.q,x.j]) }))"); u = await P(f"()=>Object.values({FS}.portal_clients).find(c=>c.email==='awa@test.sn').besoins"); await G(aller); t = N(await g.inner_text(".bes")) if await g.locator(".bes").count() else ""
        chk("Gestion : mêmes produits et quantités que chez le client", len(L) == 1 and [x[1] for x in L[0]["L"]] == [x["q"] for x in sorted(u["l"], key=lambda x: x["fin"])] and "Gobelet" in t, (L, u, t)); chk("Gestion : nom du client jamais interprété", await g.locator(".bes-n b b").count() == 0)
        chk("Gestion : une alerte", await G("()=>{ const a=BESOINS.alerte(); return !!a && currentAlerts().some(x=>x.title===a[2]); }"), await G("()=>JSON.stringify([BESOINS.alerte(),currentAlerts().map(x=>x.title)])"))
        await g.locator('[data-bes^="devis:"]').first.click(); await g.wait_for_timeout(500); q = await G("()=>({ n:S.quotes.length, L:(quoteDraft||{lines:[]}).lines.map(l=>[l.productId,l.qty]) })"); chk("Devis préparé : quantités couvertes, 20 % d'arrondi au plus, rien d'enregistré", len(q["L"]) == len(u["l"]) and all(any(a[0] == x["id"] and x["q"] <= a[1] for a in q["L"]) for x in u["l"]), (q, u)); await G("()=>{ vtForget('quote'); quoteDraft=null; quoteFormOpen=false; }")
        await G("()=>{ S.products.forEach(p=>{ p.stock=0; }); }"); await G(aller); chk("Stock libre insuffisant : annoncé", "ne suffira pas" in await g.inner_text(".bes"))
        await G("()=>{ tab='clients'; addOpen.clients=true; render(); document.getElementById('c-name').value='Saisie en cours'; }"); await p.uncheck("#sk-pt", force=True); await p.wait_for_timeout(1500)
        chk("Un client qui change ne coupe pas une saisie dans Gestion", await g.input_value("#c-name") == "Saisie en cours"); await G("()=>{ addOpen.clients=false; }"); await G(aller); chk("Partage arrêté : plus rien dans Gestion", await g.locator(".bes").count() == 0)
        err = [i for i in log.items if i[1]=="pageerror" or (i[1]=="console.error" and "ERR_" not in i[2])]; chk("Aucune erreur dans la console", not err, err[:4]); await b.close()
    ko = [n for n, ok in R if not ok]; print(f"\n{len(R)-len(ko)}/{len(R)}"); sys.exit(1 if ko else 0)
asyncio.run(main())
