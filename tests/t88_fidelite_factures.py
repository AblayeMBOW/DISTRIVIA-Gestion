"""Fidélité et factures (02/01/2027), Gestion et Portail reliés : points gagnés à la livraison, utilisés comme remise, rendus par un retour
ou une annulation, demandés depuis le Portail ou au comptoir ; factures et avoirs définitifs téléchargés par le client, mêmes documents que Gestion."""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from harness import *
from t86_devis_suivis import signup
R = []
def chk(n, ok, d=""): R.append((n, bool(ok))); print("OK  " if ok else "FAIL", n, "" if ok else str(d)[:900])
N = lambda s: (s or "").replace("\u202f"," ").replace("\xa0"," ")
FS = "JSON.parse(localStorage.getItem('__fakefs__'))"
SHOTS = os.environ.get("SHOTS")
SEED = r"""async()=>{
 Object.assign(S.settings,{ ninea:'0012345 2A2', rccm:'SN-DKR-2027-B-1', tvaEnabled:true, tvaRate:18, loyaltyEnabled:true, loyaltyRate:1, loyaltyPer:1000 }); S.settings.company=Object.assign({},S.settings.company,{ name:'DISTRIVIA GROUP', address:'Médina rue 22x35, Dakar' });
 const mk=(name,price)=>{ const p={id:nid(),name,family:'Emballages',unit:'pièce',price,cost:Math.round(price*.6),stock:0,alert:5}; S.products.push(p); stockMove(p,99999,'creation','','init'); return p; };
 const A=mk('Boîte kraft 1000 ml',95), B=mk('Sac papier brun',61);
 const cl=(name,email,n)=>{ const c={id:nid(),matricule:nextMatricule(),name,email,dial:'+221',local:'77111'+n,phone:'+221 77111'+n,zone:'Mermoz',tier:'detail',remise:0,customPrices:{},points:0,created:today()}; S.clients.push(c); return c; };
 const c=cl('Awa Traiteur','awa@test.sn','2233'), c2=cl('Binta Events','binta@test.sn','2244');
 window.__cmd=(cid,L)=>{ const o={id:nid(),num:'CMD-'+String(S.orderSeq++).padStart(4,'0'),date:today(),clientId:cid,payMode:'comptant',dueDate:null,lines:L.map(([p,n])=>({productId:p,qty:n,price:S.products.find(x=>x.id===p).price})),status:'pending',delivered:false,payments:[],createdBy:'Ablaye',deliveryMode:'delivery'}; S.orders.push(o); return o; };
 window.__livre=async o=>{ await deliverOrder(o.id); return S.orders.find(x=>x.id===o.id); };
 const o=__cmd(c.id,[[A.id,2000],[B.id,1000]]); __cmd(c2.id,[[A.id,1000]]);
 await save(); render(); return { A:A.id, B:B.id, c:c.id, c2:c2.id, o:o.id }; }"""

async def main():
    serve(); log = Log()
    async with async_playwright() as pw:
        b, ctx = await new_ctx(pw)
        g = await ctx.new_page(); log.attach(g, "gestion"); G = g.evaluate; g.set_default_timeout(5000)
        await g.goto(url("gestion")); await owner_login(g)
        if await g.locator("#su-name").count():
            await g.fill("#su-name","Ablaye"); await g.fill("#su-login","admin"); await g.fill("#su-pass","test1234"); await g.fill("#su-pass2","test1234"); await g.click("#su-go"); await g.wait_for_timeout(1200)
        I = await G(SEED); A, B, c, c2 = I["A"], I["B"], I["c"], I["c2"]
        O = lambda i: G(f"()=>S.orders.find(o=>o.id==={i})"); solde = lambda x=c: G(f"()=>FID.solde({x})"); tot = lambda i: G(f"()=>orderTotal(S.orders.find(o=>o.id==={i}))")
        async def photo(pg, n):
            if SHOTS: os.makedirs(SHOTS, exist_ok=True); await pg.wait_for_timeout(300); await pg.screenshot(path=f"{SHOTS}/{n}.png", full_page=True)
        pub = "async()=>{ await save(); await _publishPortalInvoicesNow(); }"
        # ---------- gagner
        await G(f"()=>__livre(S.orders.find(o=>o.id==={I['o']}))"); await g.wait_for_timeout(300)
        chk("Livraison de 251 000 F : 251 points", await solde()==251 and (await O(I["o"]))["delivered"], [await solde(), await O(I["o"])])
        # ---------- utiliser dans Gestion
        o2 = await G(f"()=>__cmd({c},[[{A},333],[{B},77]]).id"); t0 = await tot(o2); await G(pub)
        m = await G(f"()=>FID.maxi(S.orders.find(o=>o.id==={o2}))"); chk("Plafond : moitié de la commande au plus", m==min(251, int(t0*.5/10)), [m, t0])
        await G(f"()=>openOrderDetail({o2})"); await g.wait_for_timeout(300); await g.locator(f'[data-fd="ouvrir:{o2}"]').click(); await g.fill("#fd-n","99999"); await g.locator('[data-fd="ok"]').click(); chk("Trop de points : refusé", not (await O(o2)).get("fid"))
        await g.fill("#fd-n","103"); chk("Aperçu : remise et nouveau total", "1 030 F" in N(await g.inner_text("#fd-r")), await g.inner_text("#fd-r")); await photo(g, "f1-utiliser"); await g.wait_for_timeout(1250); await g.locator('[data-fd="ok"]').click(); await g.wait_for_timeout(500)
        x = await O(o2); chk("Remise au franc près, même avec des prix impairs", await tot(o2)==t0-1030 and x["fid"]["pts"]==103, [await tot(o2), t0]); chk("Points retirés du solde tout de suite", await solde()==148, await solde())
        chk("Rien n'entre en caisse", x["payments"]==[] and await G(f"()=>orderDue(S.orders.find(o=>o.id==={o2}))")==t0-1030)
        # ---------- modifier : la remise est reposée sur la nouvelle version, prix d'origine retrouvés
        await G(f"()=>{{ if(route) exitRecord(); startEditOrder({o2}); }}"); await g.wait_for_timeout(300); d = await G("()=>draft.lines.map(l=>[l.price,l.fidP])"); chk("Modifier : vrais prix dans le brouillon", [z[0] for z in d]==[95,61], d)
        await G("()=>{ draft.lines[0].qty=400; }"); await g.locator("#o-save").first.click(); await g.wait_for_timeout(700); x = await O(o2)
        chk("Modifiée : remise reposée, 103 points", x["fid"]["pts"]==103 and await tot(o2)==400*95+77*61-1030, [x.get("fid"), await tot(o2)])
        await G(f"()=>{{ if(route) exitRecord(); startEditOrder({o2}); }}"); await G("()=>{ draft.lines.splice(0,1); draft.lines[0].qty=10; }"); await g.wait_for_timeout(1250); await G("()=>el('o-save').onclick()"); await g.wait_for_timeout(700)
        chk("Commande devenue trop petite : points rendus", not (await O(o2)).get("fid") and await tot(o2)==610 and await solde()==251, [await O(o2), await solde()])
        # ---------- retirer, annuler
        o3 = await G(f"async()=>{{ const o=__cmd({c},[[{A},500]]); FID.appliquer(o,200); await save(); return o.id; }}"); chk("200 points utilisés", await solde()==51)
        await G(f"()=>openOrderDetail({o3})"); await g.wait_for_timeout(300); await g.locator(f'[data-fd="retirer:{o3}"]').click(); await g.click("#cf-yes"); await g.wait_for_timeout(500); chk("Retirer la remise : prix et points reviennent", await tot(o3)==47500 and await solde()==251)
        await G(f"async()=>{{ const o=S.orders.find(o=>o.id==={o3}); FID.appliquer(o,200); o.status='cancelled'; await save(); }}"); chk("Annulée : points rendus seuls", await solde()==251, await solde())
        # ---------- livrer, facturer, retour
        o4 = await G(f"async()=>{{ const o=__cmd({c},[[{A},1000]]); FID.appliquer(o,250); await save(); await __livre(o); return o.id; }}"); x = await O(o4); f = x["invoices"][0]
        chk("Facture : TVA et total sur le prix remisé, remise citée", f["ttc"]==92500 and f["fid"]==2500 and f["ht"]+f["tva"]==92500, f); chk("Points gagnés sur le montant payé seulement", x["pointsAwarded"]==92 and await solde()==93, [x["pointsAwarded"], await solde()])
        chk("Commande livrée : la remise ne bouge plus", await G(f"()=>FID.retirer(S.orders.find(o=>o.id==={o4}))")==False)
        await G(f"async()=>{{ const o=S.orders.find(o=>o.id==={o4}); o.returns=[{{ id:uidNeuf(), num:'AV-'+String(S.avoirSeq=(S.avoirSeq||1)).padStart(4,'0'), date:today(), ts:now(), by:'Ablaye', reason:'Cartons mouillés', lines:[{{i:0,qty:500}}], amount:46250, refund:0 }}]; S.avoirSeq++; await save(); }}")
        chk("Retour de la moitié : gagnés et utilisés suivent", await solde()==251-125+46, await solde())
        # ---------- geste, fiche, réglages
        await G(f"()=>{{ closeModal(); openClientDetail({c}); }}"); await g.wait_for_timeout(400); t = N(await g.evaluate("()=>document.body.innerText")); chk("Fiche client : solde, valeur, historique", "Programme de fidélité" in t and "172 points" in t and "1 720 F" in t, t[:1200]); await photo(g, "f2-fiche")
        await g.locator(f'[data-fd="geste:{c}"]').click(); await g.fill("#fd-g","30"); await g.locator('[data-fd="gesteok"]').click(); chk("Geste : motif obligatoire", await solde()==172)
        await g.fill("#fd-m","Retard de <b>livraison</b>"); await g.wait_for_timeout(1250); await g.locator('[data-fd="gesteok"]').click(); await g.wait_for_timeout(500); chk("Geste commercial : +30", await solde()==202 and await g.locator(".fd-h b b").count()==0, await solde())
        await G("()=>{ if(route) exitRecord(); tab='settings'; render(); }"); await g.wait_for_timeout(300)
        r = await G("()=>{ const h=document.createElement('div'); h.innerHTML=FID.reglages(); return h.innerText; }"); chk("Réglages : coût et points en circulation", "1 %" in N(r) and "202" in N(r), r)
        # ---------- comptoir
        await G(f"()=>{{ closeModal(); S.cashSessions=(S.cashSessions||[]).concat([{{id:nid(),openedAt:now(),openedBy:me().name,float:0}}]); openPOS(); posState.clientId={c}; posState.lines=[{{productId:{B},qty:100}}]; posRender(); }}"); await g.wait_for_timeout(300)
        await g.locator("#pos-fid").check(); await g.wait_for_timeout(200); t = N(await g.inner_text("#pos-root")); chk("Comptoir : total après 202 points", "Utiliser 202 points" in t and "4 080 F" in t, t[-700:]); await photo(g, "f3-comptoir")
        await g.wait_for_timeout(300); await g.click("#pos-go"); await g.wait_for_timeout(900); x = await G("()=>S.orders[S.orders.length-1]"); chk("Vente comptoir : payée, facturée et remisée", x["fid"]["pts"]==202 and x["payments"][0]["amount"]==4080 and x["invoices"][0]["ttc"]==4080 and await solde()==4, [x, await solde()])
        # ---------- Portail
        await G(f"async()=>{{ closeModal(); S.clients.find(c=>c.id==={c}).fidAj.push({{id:'z',pts:296,motif:'essai automatique',d:today(),by:'Ablaye'}}); }}"); await G(pub)
        p = await ctx.new_page(); log.attach(p, "portail"); P = p.evaluate; p.set_default_timeout(5000)
        await p.goto(url("portail")); await p.wait_for_timeout(1000); await signup(p, "Awa Traiteur", "awa@test.sn")
        async def onglet(k):
            await p.bring_to_front(); await P(f"()=>{{ closeModal(); _csCache=null; go('client'); setTab('{k}'); }}"); await p.wait_for_timeout(800); return N(await p.inner_text("#acct-body"))
        t = await onglet("home"); chk("Portail, accueil : 300 points, 3 000 F", "300 points" in t and "3 000 F" in t, t); await photo(p, "f4-accueil")
        await p.locator('[data-fp="voir"]').click(); t = N(await p.inner_text(".fp-m")); chk("Détail : règle, gains et utilisations, sans motif interne", "Chaque point vaut 10 F" in t and "− 202" in t and "livraison" not in t, t); await photo(p, "f5-detail")
        await P("()=>{ closeModal(); finTab='factures'; }"); t = await onglet("invoices"); nums = await G(f"()=>S.orders.filter(o=>o.clientId==={c}).flatMap(o=>(o.invoices||[]).map(f=>f.num))")
        chk("Factures et avoir du client, et seulement les siens", len(nums)==3 and all(n in t for n in nums) and "AV-0001" in t and "Corrigée par AV-0001" in t and await p.locator("article.fa").count()==4, [nums, t]); await photo(p, "f6-factures")
        if SHOTS:
            async with p.expect_download() as dl: await p.locator(f'[data-fa="{f["num"]}"]').first.click()
            await (await dl.value).save_as(f"{SHOTS}/facture.pdf")
            async with p.expect_download() as dl: await p.locator('[data-fa="AV-0001"]').first.click()
            await (await dl.value).save_as(f"{SHOTS}/avoir.pdf")
            async with p.expect_download() as dl: await p.click("[data-fa-mois]")
            await (await dl.value).save_as(f"{SHOTS}/mois.pdf"); await p.wait_for_timeout(1300)
        # même PDF des deux côtés
        cap = "()=>{ window.__d=[]; const o=DOC.pdf; DOC.pdf=function(a){ const D=o.apply(this,arguments), L=[a.titre,a.ref]; ['parties','tableau','totaux','note','signatures'].forEach(k=>{ const f=D[k]; D[k]=function(...x){ L.push(JSON.stringify(x)); return f.apply(D,x); }; }); window.__d.push(L); const fin=D.fin; D.fin=function(...x){ const d=fin.apply(D,x); d.save=n=>L.push(n); return d; }; return D; }; }"
        await P(cap); await G(cap); n4 = f["num"]
        await p.locator(f'[data-fa="{n4}"]').first.click(); await p.locator('[data-fa="AV-0001"]').first.click(); dp = await P("()=>__d")
        dg = await G(f"()=>{{ const o=S.orders.find(o=>o.id==={o4}); FACT.pdf(o,o.invoices[0]); FACT.pdfAvoir(o,FACT.suivi(o).avoirs[0]); return __d; }}")
        chk("Facture et avoir : même contenu que dans Gestion, au mot près", len(dp)==2 and [x[:-1] for x in dp]==dg, [dp, dg]); s = N(json.dumps(dp, ensure_ascii=False)); chk("Mentions : NINEA, TVA, remise, motif de l'avoir", all(k in s for k in ["DISTRIVIA GROUP", "TVA 18 %", "Remise fidélité de 2 500 F", "Cartons mouillés"]), s)
        await P("()=>{ __d.length=0; window.__n=0; }"); await p.click("[data-fa-mois]"); m = await P("()=>__d.map(x=>x[0]+' '+x[1])"); tt = N(json.dumps(await P("()=>__d[0]"), ensure_ascii=False))
        chk("Mois complet : liste avec totaux, puis les 4 documents", len(m)==5 and m[0].startswith("Factures du mois") and m[-1]=="Facture d'avoir AV-0001" and "301 330 F" in tt, [m, tt])
        await P(f"()=>{{ setTab('orders'); showOrder(Object.keys(_ordersCache).find(k=>_ordersCache[k].ref==='{(await O(o4))['num']}')); }}"); await p.wait_for_timeout(600); t = N(await p.inner_text("#acct-body")); chk("Fiche commande : facture, avoir, remise", n4 in t and "AV-0001" in t and "Remise fidélité déjà déduite (250 points)" in t, t); await photo(p, "f7-commande")
        t = await onglet("notifs"); chk("Notification de facture", "Facture disponible" in t, t[:600])
        # commande avec points
        await onglet("new"); await P("()=>{ cart=[]; cartPut(catalogProducts.find(p=>p.name.startsWith('Boîte')),200); ckForm={zone:'Mermoz',delivery:'delivery'}; ckRefresh(); }"); await p.wait_for_timeout(300)
        await p.locator('[data-fpc="ck"]').check(); await p.wait_for_timeout(200); t = N(await p.inner_text(".fp-t")); chk("Panier : 300 points, total 16 000 F", "16 000 F" in t, t); await photo(p, "f8-panier")
        await P("()=>_doSubmitOrder()"); await p.wait_for_timeout(700); w = await P(f"()=>Object.values({FS}.portal_orders||{{}})[0]"); chk("Demande envoyée avec 300 points", w["fidPts"]==300 and w["estTotal"]==19000, w)
        chk("Points déjà demandés : plus proposés", await P("()=>FIP.max(100000)")==0); t = await onglet("home"); chk("Accueil : points en attente dits", "déjà demandés" in t, t[:800])
        await g.bring_to_front(); await until(lambda: G("()=>webOrders.length>0")); await G("()=>{ closeModal(); if(route) exitRecord(); tab='orders'; flowTab=''; orderFormOpen=false; editOrder=null; ordStage='validate'; render(); }"); await g.wait_for_timeout(400); await G("()=>{ const b=document.querySelector('[data-webaccept]'); if(b) b.onclick(); }"); await g.wait_for_timeout(300)
        t = N(await g.inner_text("#web-fid")) if await g.locator("#web-fid").count() else ""; chk("Gestion : la demande de points est annoncée", "300 points" in t and "16 000 F" in t, t); await photo(g, "f9-acceptation")
        await g.click("#cf-yes"); await g.wait_for_timeout(1000); x = await G("()=>S.orders[S.orders.length-1]"); chk("Acceptée : remise posée, solde à zéro", (x.get("fid") or {}).get("pts")==300 and await tot(x["id"])==16000 and await solde()==0, [x, await solde()])
        # anglais, mobile, triche
        await P("()=>{ lang='en'; }"); t = await onglet("home"); chk("Anglais : carte traduite", "My points" in t, t[:500]); await P("()=>{ finTab='factures'; }"); t = await onglet("invoices"); chk("Anglais : factures traduites", "Invoice FAC-" in t and "Credit note AV-" in t, t[:500]); await P("()=>{ lang='fr'; }")
        await p.set_viewport_size({"width":375,"height":800}); await onglet("invoices"); chk("Téléphone : rien ne déborde", await P("()=>document.documentElement.scrollWidth<=376")); await photo(p, "f10-mobile")
        o9 = await G(f"()=>{{ const wo={{fidPts:5000}}, c=S.clients.find(c=>c.id==={c2}); return FID.webTxt(wo,c,50000); }}"); chk("Points demandés sans les avoir : aucune remise", "ne le permet plus" in o9, o9)
        y = await G(f"()=>{{ const q=clientInvoicesPayload(S.clients.find(c=>c.id==={c2})); return [q.factures||[], q.fid.solde]; }}"); chk("L'autre client ne reçoit rien de tout cela", y==[[],0], y)
        await G("()=>{ S.settings.loyaltyEnabled=false; }"); chk("Programme arrêté : rien de publié, rien d'utilisable", await G(f"()=>clientInvoicesPayload(S.clients.find(c=>c.id==={c})).fid===undefined"))
        err = [i for i in log.items if i[1]=="pageerror" or (i[1]=="console.error" and "ERR_" not in i[2])]; chk("Aucune erreur dans les consoles", not err, err[:5]); await b.close()
    k = sum(1 for _, o in R if not o); print(f"\n{len(R)-k}/{len(R)} réussis"); return k
if __name__ == "__main__": sys.exit(1 if asyncio.run(main()) else 0)
