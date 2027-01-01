"""Stock vivant : places du dépôt, confiance, tournée de comptage à l'aveugle, enquête sur les écarts et preuve par une autre place, rangement,
préparation guidée avec une question, retour dans le temps, deux postes, comptabilité inchangée, téléphone, opérations au hasard, gros volume.
DISTRIVIA_SHOTS=dossier pour les captures."""
import asyncio, sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from harness import *
SHOTS = os.environ.get("DISTRIVIA_SHOTS"); R = []
def chk(n, ok, d=""): R.append((n, bool(ok))); print("OK  " if ok else "FAIL", n, ("" if ok else str(d)[:900]), flush=True)

SEED = r"""async()=>{
  window.D=n=>{ const d=new Date(today()); d.setUTCDate(d.getUTCDate()+n); return d.toISOString().slice(0,10); }; window.P=i=>S.products.find(p=>p.id===i); window.O=i=>S.orders.find(o=>o.id===i);
  // date un mouvement dans le passé (n jours, heure)
  window.il_y_a=(j,h,f)=>{ const n=S.stockMoves.length; f(); S.stockMoves.slice(n).forEach(m=>{ m.date=D(-j); m.ts=D(-j)+' '+h; }); VIF.etat.length; };
  const K=(...l)=>l.map(([name,size],i)=>({id:'k'+name+size,name,size,price:size*100,barcode:''}));
  S.products=[]; S.stockMoves=[];
  const A=(name,family,cost,price,packs,unit)=>{ const p={id:nid(),name,family,price,cost,stock:0,alert:1,unit:unit||'pièce',...(packs?{packs:K(...packs)}:{})}; S.products.push(p); return p.id; };
  const I={ gob:A('Gobelet carton 25 cl','Restauration',20,40,[['paquet',50],['carton',1000]]), cou:A('Couvercle gobelet','Restauration',10,20,[['paquet',100],['carton',1000]]), rose:A('Savon liquide rose 5 L','Hygiène',2000,3500,[['carton',4]],'bidon'), vert:A('Savon liquide vert 5 L','Hygiène',2100,3600,[['carton',4]],'bidon'), sac:A('Sac poubelle 100 L','Hygiène',60,120,[['rouleau',20]]), gant:A('Gants nitrile M','Médical',2000,3500,null,'boîte'), pap:A('Papier toilette','Hygiène',100,200,[['balle',48]],'rouleau') };
  const C=(name,phone)=>{ const c={id:nid(),name,type:'Entreprise',zone:'Plateau',phone,created:today()}; S.clients.push(c); return c.id; }; I.c1=C('Clinique Baobab','+221 77 000 00 01'); I.c2=C('Restaurant Le Quai','+221 77 000 00 02');
  S.suppliers.push({id:I.f=nid(),name:'Shenzhen Pack',zone:'Chine',contact:'',cat:'',delay:30,terms:''});
  il_y_a(60,'08:00',()=>{ [[I.gob,20000],[I.cou,9000],[I.rose,80],[I.vert,60],[I.sac,600],[I.gant,50]].forEach(([i,q])=>stockMove(P(i),q,'creation','','init')); });
  // une commande livrée d'un coup, par le vrai circuit de sortie de stock
  window.livrer=(c,L,j,h)=>{ const o={id:nid(),num:'CMD-'+String(S.orderSeq++).padStart(4,'0'),date:D(-j),clientId:c,payMode:'comptant',lines:L.map(([p,q,k])=>({productId:p,qty:q,price:P(p).price,...(k?{pack:P(p).packs.find(x=>x.name===k)}:{})})),status:'delivered',delivered:true,deliveredAt:D(-j),payments:[],createdBy:'test'}; S.orders.push(o); il_y_a(j,h||'10:00',()=>o.lines.forEach(l=>stockOut(P(l.productId),l.qty,'vente',o.num,'',{orderId:o.id}))); return o; };
  window.cmd=async(c,L)=>{ const o={id:nid(),num:'CMD-'+String(S.orderSeq++).padStart(4,'0'),date:today(),clientId:c,payMode:'comptant',lines:L.map(([p,q])=>({productId:p,qty:q,price:P(p).price})),status:'pending',delivered:false,payments:[],createdBy:'test'}; S.orders.push(o); await save(); render(); return o.id; };
  // ce qui doit toujours être vrai : la somme des places fait le stock du produit, et le stock de chaque entrepôt
  window.accord=()=>S.products.filter(p=>{ const U=VIF.unites(p), w=stockByWh(p), t={}; U.forEach(u=>t[u.wh]=(t[u.wh]||0)+u.q); return U.reduce((a,u)=>a+u.q,0)!==p.stock || Object.keys(w).some(k=>(t[k]||0)!==w[k]); }).map(p=>p.name);
  window.q=(i,pl)=>VIF.unite(i,'principal',pl).q; window.cle=(i,pl)=>VIF.cle(i,'principal',pl); window.E=()=>VIF.ouvertes().map(VIF.enquete);
  await save(); render(); return I; }"""

async def main():
    serve(); log = Log()
    async with async_playwright() as pw:
        br, ctx = await new_ctx(pw, un_processus=True); g = await ctx.new_page(); log.attach(g, "gestion"); g.set_default_timeout(6000); E = g.evaluate
        g.on("pageerror", lambda e: os.environ.get("DISTRIVIA_TRACE") and print("ERREUR", (getattr(e,"stack",None) or str(e))[:500], flush=True))
        g.on("dialog", lambda d: asyncio.create_task(d.accept()))
        await g.goto(url("gestion")); await owner_login(g)
        if await g.locator("#su-name").count():
            await g.fill("#su-name","Ablaye"); await g.fill("#su-login","ablaye"); await g.fill("#su-pass","test1234"); await g.fill("#su-pass2","test1234"); await g.click("#su-go"); await g.wait_for_timeout(1500)
        I = await E(SEED)
        async def w(ms=300): await g.wait_for_timeout(ms)
        async def fini(ms=250): await until(lambda: E("()=>!document.querySelector('#modal .modalbg')"), 4000, 60); await w(ms)
        txt = lambda s="#root": g.inner_text(s)
        async def vue(v): await E("v=>{ closeModal(); if(route) exitRecord(); tab='products'; VIFV.etat.note=null; VIFV.etat.D=null; VIFV.ouvrir(v); render(); }", v); await w(150)
        async def shot(n, full=False):
            if SHOTS: await g.wait_for_timeout(1500); await g.screenshot(path=os.path.join(SHOTS, n + ".png"), full_page=full)
        async def va(a): await g.locator(f"[data-vif='{a}']").first.click()
        # compte une case par l'écran : v = {taille: quantité} ; recompte une fois si l'écran le demande
        async def compte(k, v):
            await E("k=>{ VIFV.etat.C={L:[k],i:0,res:{},v:{},doute:false,retour:false,auto:false}; }", k); await vue("compter")
            for s, n in v.items(): await g.fill(f"#vc-{s}", str(n))
            await va("valider"); await w(300)
            if await g.locator("[data-vif='valider']").count(): await w(1000); await va("valider"); await w(500)
        async def accord(n): a = await E("()=>accord()"); chk(n + " : places, entrepôts et stock d'accord", a == [], a)

        # ----- catalogue neuf, tout à zéro : premier inventaire -----
        r = await E("""()=>{ window.__s=S; window.__save=save; save=async()=>{}; S=JSON.parse(JSON.stringify(S)); S.stockMoves=[]; S.products.forEach(p=>{ p.stock=0; }); return VIFV.panneau(); }"""); chk("Stock à zéro : l'entrée est visible", "7 produits sans quantité" in r and "Premier inventaire" in r, r[:300])
        await E("()=>{ tab='products'; render(); }"); await w(150); await va("premier"); await w(200); n0 = await txt("#vif-cp .gd-name"); await g.fill("#vif-cp [data-vc]", "3"); await va("valider"); await w(600)
        r = await E("n=>{ const p=S.products.find(p=>p.name===n), k=Math.max(1,...(p.packs||[]).map(x=>x.size)); return [p.stock===3*k,S.stockMoves.filter(m=>m.qty).map(m=>m.type),VIF.ouvertes().length,VIF.etat(VIF.unites(p)[0]).c>.99,accord()]; }", n0); chk("Premier inventaire : stock de départ, prouvé, sans enquête", r == [True, ["creation"], 0, True, []], r); await shot("premier-inventaire")
        await w(1000); await va("rien"); await w(600); chk("Un produit absent est noté à zéro, et n'est plus demandé", await E("()=>[VIFV.etat.C.L.length,S.stockMoves.filter(m=>m.type==='comptage').length,VIFV.etat.C.i]") == [7, 2, 2])
        await E("async()=>{ S=window.__s; save=window.__save; VIFV.etat.C=null; VIFV.etat.vue=''; await save(); render(); }"); await w(300)

        # ----- sans plan : rien ne change, l'entrée est proposée -----
        await E("()=>{ tab='products'; render(); }"); await w(200); t = await txt(); chk("Entrée dans Produits & Stock", "Stock vivant" in t and "Compter 5 minutes" in t, t[:300])
        chk("Sans place : mouvements écrits comme avant", await E("()=>S.stockMoves.every(m=>m.pl===undefined)")); await accord("Départ")
        await vue("depot"); t = await txt(); chk("Sans plan : liste du stock et invitation à dessiner", "n'est pas encore dessiné" in t and "Gobelet carton" in t and "jamais compté" in t, t[:600]); await shot("sans-plan")

        # ----- dessiner -----
        await va("plan"); await w(); await g.fill("#va-c0", "4"); await g.fill("#va-h0", "1"); await va("alplus"); await w(150)
        chk("Allée suivante préparée", [await g.input_value("#va-n1"), await g.input_value("#va-c1")] == ["B", "4"]); await g.fill("#va-n1", "A"); await va("planok"); await w(200)
        chk("Deux allées du même nom : refusé", await E("()=>!S.settings.depot")); await g.fill("#va-n1", "B"); await shot("plan"); await w(1000); await va("planok"); await w(600)
        chk("Plan enregistré, puis places proposées", await E("()=>VIF.codes('principal').map(x=>x.code).join()") == "A1,A2,A3,A4,B1,B2,B3,B4" and "7 produits sans place" in await txt(), (await txt())[:400])
        pr = await E("()=>VIF.planifier('principal').map(x=>[x.p.name,x.code])"); d = dict(pr)
        chk("Proposition : une place chacun, savons séparés", len(set(d.values())) == 7 and not await E("([a,b])=>VIF.voisines('principal',a,b)", [d["Savon liquide rose 5 L"], d["Savon liquide vert 5 L"]]), pr); await shot("places")
        # le client choisit ses places réelles
        for k, c in (("gob", "A1"), ("cou", "A2"), ("rose", "B1"), ("vert", "B2"), ("sac", "A4"), ("gant", "B4"), ("pap", "")): await g.select_option(f"#vp-{I[k]}", c)
        await va("toutranger"); await w(700); chk("Places données, stock posé", await E("i=>[q(i,'A1'),q(i,''),P(i).stock,P(i).place]", I["gob"]) == [20000, 0, 20000, "A1"]); await accord("Places données")
        chk("Produits à surveiller ou sûrs, jamais sans preuve à 95 %", await E("()=>VIF.presentes().every(u=>VIF.etat(u).c<.95)"))

        # ----- le plan change -----
        r = await E("()=>[VIF.dessiner('principal',[{n:'A',c:4,h:1}]).ko, VIF.plan('principal').length]"); chk("Une place qui sert ne peut pas disparaître", "B1 sert encore" in (r[0] or "") and r[1] == 2, r)
        r = await E("()=>{ VIF.dessiner('principal',[{n:'A',c:4,h:2},{n:'B',c:4,h:1}]); return [q(%d,'A1-1'),P(%d).place,accord().length]; }" % (I["gob"], I["gob"])); chk("Un niveau de plus : A1 devient A1-1, le stock suit", r == [20000, "A1-1", 0], r)
        r = await E("()=>{ VIF.dessiner('principal',[{n:'A',c:4,h:1},{n:'B',c:4,h:1}]); return q(%d,'A1'); }" % I["gob"]); chk("Et l'inverse", r == 20000, r)

        # ----- compter : juste, puis faux -----
        await compte(await E("i=>cle(i,'B4')", I["gant"]), {1: 50}); r = await E("i=>{ const e=VIF.etat(VIF.unite(i,'principal','B4')); return [e.c>.99,!!e.e,P(i).stock]; }", I["gant"]); chk("Comptage juste : prouvé, stock inchangé", r == [True, True, 50], r)
        await E("()=>{ VIFV.etat.C=null; }"); await vue("compter"); t = await txt("#vif-v"); chk("La tournée ne montre jamais la quantité attendue", "20 000" not in t.replace("\u202f", " ") and "Gobelet" in t, t[:600]); await shot("compter")
        chk("Le produit prouvé n'est pas redemandé", await E("i=>!VIF.tournee(6000).L.some(x=>x.u.pid===i)", I["gant"]))
        # on prouve tout, puis des ventes, puis chaque erreur
        await E("async()=>{ VIF.presentes().forEach(u=>{ il_y_a(40,'09:00',()=>VIF.compter(u,u.q,'')); }); S.stockMoves=S.stockMoves.slice(); await save(); }")

        # 1. paquet noté, carton parti
        o1 = await E("([c,g])=>livrer(c,[[g,150,'paquet']],6).num", [I["c1"], I["gob"]]); await E("([c,g])=>{ livrer(c,[[g,1000,'carton']],5); livrer(c,[[g,200,'paquet']],4); }", [I["c2"], I["gob"]])
        k = await E("i=>cle(i,'A1')", I["gob"]); await compte(k, {1000: 15, 50: 16}); r = await E("()=>E().map(e=>[e.d,e.H[0].cause,e.H[0].m.ref,e.H[0].n,e.H[0].f,e.H[0].g])")
        chk("3 paquets notés, 3 cartons partis : geste retrouvé", r == [[-2850, "format", o1, 3, 50, 1000]], r)
        chk("Rien n'est corrigé tant qu'on n'a pas choisi", await E("i=>P(i).stock", I["gob"]) == 18650)
        await vue("enquetes"); await shot("enquete-format"); await va("corriger:%s" % (await g.locator("[data-vif^='corriger:']").first.get_attribute("data-vif"))[9:]); await w(700)
        r = await E("i=>[P(i).stock,q(i,'A1'),VIF.ouvertes().length,VIF.etat(VIF.unite(i,'principal','A1')).c>.99]", I["gob"]); chk("Corrigé, prouvé, enquête fermée", r == [15800, 15800, 0, True], r)
        t = await txt(); chk("La suite est dite : facture et client", "a reçu 3 cartons au lieu de 3 paquets" in t and "Écarts expliqués" in t, t[:700]); await accord("Format")
        chk("Le mouvement fautif n'est pas modifié", await E("n=>S.stockMoves.find(m=>m.ref===n&&m.type==='vente').qty", o1) == -150)
        chk("L'erreur trouvée augmente le risque de ce geste", await E("()=>VIF.taux().vente>VIF.taux().retour*.6&&VIF.taux().vente>.012"), await E("()=>VIF.taux()"))

        # 2. savon rose noté, savon vert parti : prouvé par l'autre place
        o2 = await E("([c,r,v])=>{ const o=livrer(c,[[r,8]],6); livrer(c,[[v,4]],5); return o.num; }", [I["c1"], I["rose"], I["vert"]])
        await compte(await E("i=>cle(i,'B1')", I["rose"]), {4: 20}); r = await E("()=>{ const h=E()[0].H[0]; return [E()[0].d,h.cause,h.m.ref,h.autre.pl,!!h.verifie,h.pc]; }"); chk("Produit confondu : piste vers le savon vert", r[:5] == [8, "produit", o2, "B2", False], r)
        await vue("enquetes"); t = await txt(); chk("La piste dit ce que l'autre comptage doit trouver", "8 bidons" in t or "2 cartons" in t, t[:700]); await shot("enquete-produit"); await g.locator("[data-vif^='tester:']").first.click(); await w()
        await g.fill("#vc-4", "12"); await va("valider"); await w(1300); await va("valider"); await w(700); r = await E("()=>E().map(e=>[e.p.name,e.H[0].cause,!!e.H[0].verifie,e.H[0].pc>.9])"); chk("L'autre place confirme : prouvé", len(r) == 2 and all(x[1:] == ["produit", True, True] for x in r), r)
        chk("Retour aux enquêtes", "Prouvé par" in await txt(), (await txt())[:400]); await shot("enquete-prouvee"); await g.locator("[data-vif^='corriger:']").first.click(); await w(700)
        r = await E("([a,b])=>[P(a).stock,P(b).stock,VIF.ouvertes().length]", [I["rose"], I["vert"]]); chk("Une correction ferme les deux côtés", r == [80, 48, 0], r); await accord("Produit confondu")

        # 3. même produit à deux places, pris à l'autre
        await E("async i=>{ il_y_a(38,'09:00',()=>{ VIF.ranger(P(i),'principal','A3',0); VIF.deplacer(P(i),'principal','A2','A3',4000); }); S.stockMoves=S.stockMoves.slice(); await save(); }", I["cou"])
        r = await E("i=>[q(i,'A2'),q(i,'A3'),P(i).stock]", I["cou"]); chk("Deux places pour un produit", r == [5000, 4000, 9000], r)
        await E("([c,i])=>livrer(c,[[i,2000,'carton']],3)", [I["c2"], I["cou"]]); chk("La vente part de la place de préparation", await E("i=>q(i,'A2')", I["cou"]) == 3000)
        await compte(await E("i=>cle(i,'A2')", I["cou"]), {1000: 5}); r = await E("()=>E()[0].H.map(h=>[h.cause,h.autre&&h.autre.pl])"); chk("Pris à l'autre place : proposé en premier", r[0] == ["place", "A3"], r)
        await vue("enquetes"); s = await g.locator("[data-vif^='corriger:']").first.get_attribute("data-vif"); await va(s); await w(700); r = await E("i=>[q(i,'A2'),q(i,'A3'),P(i).stock]", I["cou"]); chk("Correction entre places : le stock total ne bouge pas", r == [5000, 2000, 7000], r); await accord("Mauvaise place")
        # une vente plus grosse que la place de préparation déborde sur la réserve
        await E("([c,i])=>livrer(c,[[i,6000,'carton']],2)", [I["c2"], I["cou"]]); r = await E("i=>[q(i,'A2'),q(i,'A3'),S.stockMoves.slice(-2).map(m=>m.qty)]", I["cou"]); chk("Grosse vente : place puis réserve, une ligne par place", r == [0, 1000, [-5000, -1000]], r); await accord("Débordement")

        # 4. commande partie sans remise
        o4 = await E("([c,s])=>cmd(c,[[s,60]])", [I["c1"], I["sac"]]); await compte(await E("i=>cle(i,'A4')", I["sac"]), {20: 27}); r = await E("()=>{ const h=E()[0].H[0]; return [h.cause,h.o&&h.o.id]; }"); chk("Commande partie sans être remise", r == ["oubli", o4], r)
        await vue("enquetes"); await g.locator("[data-vif^='corriger:']").first.click(); await w(700); t = await txt(); chk("Le stock attend la remise, et l'écran le dit", await E("i=>P(i).stock", I["sac"]) == 600 and "validez sa remise" in t and "À remettre" in t, t[:600])
        await E("o=>{ const x=O(o); x.lines.forEach(l=>stockOut(P(l.productId),l.qty,'vente',x.num,'',{orderId:x.id})); x.delivered=true; x.status='delivered'; }", o4); chk("Après la remise, la place tombe juste", await E("i=>q(i,'A4')", I["sac"]) == 540)

        # 5. perte et alerte
        await compte(await E("i=>cle(i,'B4')", I["gant"]), {1: 47}); a = await E("()=>{ _alertsCache.at=0; return currentAlerts().filter(a=>a.go&&a.go.vif).map(a=>a.title+' '+a.detail); }"); chk("Alerte : un écart à expliquer, avec le produit", len(a) == 1 and "1 écart" in a[0] and "Gants" in a[0], a)
        await vue("enquetes"); i = await g.locator("[data-vif^='corriger:']").evaluate_all("L=>L.findIndex(b=>b.textContent==='Noter la perte')"); await g.locator("[data-vif^='corriger:']").nth(i).click(); await w(700); r = await E("i=>[P(i).stock,S.stockMoves.filter(m=>m.type==='perte').map(m=>m.qty)]", I["gant"]); chk("Perte notée comme une perte", r == [47, [-3]], r); await accord("Perte")

        # 6. réception tapée deux fois ; vente comptoir en double ; livraison incomplète
        r = await E("""i=>{ const u=()=>VIF.unite(i,'principal',''); il_y_a(3,'09:00',()=>stockMove(P(i),480,'reception','BL-7','')); il_y_a(3,'09:12',()=>stockMove(P(i),480,'reception','BL-7','')); VIF.compter(u(),480,''); const a=E()[0].H[0], x=[a.cause,a.m.ref]; VIF.resoudre(E()[0],a); return x.concat(P(i).stock,VIF.ouvertes().length); }""", I["pap"]); chk("Réception enregistrée deux fois", r == ["double", "BL-7", 480, 0], r)
        r = await E("""([i,f])=>{ S.purchases.push({id:nid(),num:'ACH-0900',supplierId:f,date:D(-2),status:'Reçu',lines:[{k:'a',productId:i,qty:96,cost:100,pack:P(i).packs[0]}],fees:[],amount:9600,stockApplied:true}); il_y_a(2,'09:00',()=>stockMove(P(i),96,'achat','ACH-0900','')); VIF.compter(VIF.unite(i,'principal',''),480+48,''); const e=E()[0]; return [e.d,e.H.map(h=>h.cause)]; }""", [I["pap"], I["f"]]); chk("Livraison fournisseur incomplète parmi les pistes", r[0] == -48 and "manquant" in r[1], r)
        await E("()=>{ const e=E()[0]; VIF.resoudre(e,e.H.find(h=>h.cause==='manquant')); }"); await accord("Achat incomplet")

        # ----- ranger l'arrivage -----
        await E("async i=>{ stockMove(P(i),8,'reception','BL-9',''); await save(); }", I["rose"]); chk("Un arrivage attend d'être rangé, même si le produit a une place", await E("i=>[q(i,''),q(i,'B1')]", I["rose"]) == [8, 80])
        await vue("ranger"); t = await txt(); chk("Conseil : même place, et pourquoi", "Savon liquide rose" in t and "Le même produit y est déjà" in t, t[:600]); await shot("ranger"); await va(f"ranger:{I['rose']}"); await w(700); chk("Rangé", await E("i=>[q(i,''),q(i,'B1')]", I["rose"]) == [0, 88])
        await g.select_option(f"#vp-{I['pap']}", "B3"); await va("toutranger"); await w(700); chk("Dernier produit placé", await E("i=>q(i,'B3')", I["pap"]) == 528); await accord("Rangement")
        r = await E("""([c,g])=>{ for(let n=0;n<12;n++) livrer(c,[[g,1]],n%9); const X=VIF.echanges('principal'); return X.map(x=>[x.a.p.id,x.b.p.id,x.a.l.code,x.b.l.code]); }""", [I["c1"], I["gant"]]); chk("Échange utile : les gants du fond vers la porte", r and r[0][0] == I["gant"], r)
        if r: a, b, pa, pb = r[0]; q0 = await E("([a,b,pa,pb])=>[q(a,pa),q(b,pb)]", r[0]); await vue("ranger"); await g.locator("[data-vif^='echanger:']").first.click(); await w(700); chk("Échange fait, quantités conservées", await E("([a,b,pa,pb])=>[q(a,pb),q(b,pa)]", r[0]) == q0 and await E("([a,,,pb])=>P(a).place===pb", r[0])); await accord("Échange")

        # ----- déplacer, chercher, temps -----
        await vue("depot"); pl = await E("i=>P(i).place", I["rose"]); await va("place:" + pl); await w(200); t = await txt("#vif-f"); chk("Fiche de la place", "Savon liquide rose" in t and "Confiance" in t and "22 cartons" in t, t); await shot("depot")
        await va("deplacer:" + await E("([i,p])=>cle(i,p)", [I["rose"], pl])); await w(200); await g.fill("#vd-q", "8"); await g.select_option("#vd-pl", "A3"); await va("deplok:" + await E("([i,p])=>cle(i,p)", [I["rose"], pl])); await w(700); chk("Déplacé en partie", await E("([i,p])=>[q(i,p),q(i,'A3'),P(i).place===p]", [I["rose"], pl]) == [80, 8, True]); await accord("Déplacement")
        await g.fill("#vif-q", "savon"); await w(150); chk("Recherche : les places du savon ressortent", await g.locator(".vif-b.oui").count() == 3, await g.locator(".vif-b.oui").count()); await g.fill("#vif-q", "")
        await E("()=>{ const r=el('vif-j'); r.value=-30; r.dispatchEvent(new Event('input',{bubbles:true})); }"); await w(200); t = await txt("#vif-r"); chk("Il y a 30 jours : 4 000 couvercles en A3, avant les ventes", "4 000" in t.replace("\u202f", " ").replace("\xa0", " "), t[:300]); await shot("temps")
        r = await E("()=>S.products.every(p=>{ let s=0; VIF.aDate(today()).forEach((q,k)=>{ if(k.startsWith(p.id+'|')) s+=q; }); return s===p.stock; })"); chk("Aujourd'hui dans le temps = stock réel", r)

        # ----- mouvements -----
        r = await E("()=>S.products.every(p=>{ const f=VIF.flux(p.id,D(-29),today()); return Math.abs(f.avant+f.entre-f.vendu+f.rendu-f.perdu+f.ecart-f.apres)<1e-6 && f.apres===p.stock; })"); chk("Entrées et sorties : le compte tombe juste pour chaque produit", r)
        await E("()=>{ VIFV.etat.lim=500; }"); await vue("mouvements"); t = await txt("#vif-v"); chk("Mouvements en valeur et journal", "Il y avait" in t and "Écart expliqué" in t and "Journal" in t, [t[500:900], await E("()=>[VIFV.etat.lim,S.stockMoves.filter(m=>m.type==='enquete').map(m=>[m.date,m.cause])]")]); await shot("mouvements"); await g.select_option("#vif-mp", str(I["gob"])); await w(200); await shot("mouvements-produit")

        # ----- préparation guidée : une question -----
        await E("async i=>{ il_y_a(2,'08:00',()=>VIF.unites(i).filter(u=>u.q).forEach(u=>VIF.compter(u,u.q,''))); const u=VIF.unites(i).find(u=>u.q>0); il_y_a(1,'09:00',()=>stockMove(P(i),-(P(i).stock-6),'vente','X','')); S.stockMoves=S.stockMoves.slice(); await save(); }", I["gant"])
        gp = await E("i=>P(i).place", I["gant"]); o = await E("([c,g,s])=>cmd(c,[[g,4],[s,20]])", [I["c1"], I["gant"], I["sac"]]); await E("i=>openGuide(i)", o); await w(300)
        for _ in range(2):
            n = await txt("#scan-body .gd-name"); await g.click("[data-gd='all']"); await w(650)
            if "Gants" in n: t = await txt("#scan-body"); chk("Question après le prélèvement, sans donner la réponse", "combien en reste-t-il" in t and gp in t, t[:300]); await shot("question"); await va("reste:2"); await w(200)
        await g.click("[data-sc='ok']"); await w(900); r = await E("i=>{ const m=S.stockMoves.filter(m=>m.type==='comptage'&&m.productId===i).pop(); return [m.q,m.th,m.how,P(i).stock]; }", I["gant"]); chk("Réponse juste : la place est prouvée, colis préparés déduits", r == [2, 2, "préparation", 6], r)
        await compte(await E("([i,p])=>cle(i,p)", [I["gant"], gp]), {1: 2}); chk("Compter pendant que le colis attend : aucun faux écart", await E("()=>VIF.ouvertes().length") == 0, await E("()=>E().map(e=>[e.p.name,e.d])"))

        # ----- inventaire classique, transfert, deux entrepôts -----
        await E("i=>openInventory(i)", I["sac"]); await w(200); await g.fill("#inv-qty", "530"); await g.click("#inv-ok"); await w(800); r = await E("i=>[P(i).stock,VIF.etat(VIF.unites(i).find(u=>u.q)).c>.99]", I["sac"]); chk("L'inventaire habituel vaut aussi une preuve", r == [530, True], r); await accord("Inventaire")
        await E("async i=>{ S.settings.warehouses.push({id:'w2',name:'Dépôt Pikine'}); stockMove(P(i),-100,'transfert','TR-1','','principal'); stockMove(P(i),100,'transfert','TR-1','','w2'); await save(); }", I["sac"]); r = await E("i=>VIF.unites(i).filter(u=>u.q).map(u=>[u.wh,u.q])", I["sac"]); chk("Transfert : sorti de la place, arrivé dans l'autre entrepôt", sorted(r) == [["principal", 430], ["w2", 100]], r); await accord("Transfert")
        await vue("depot"); chk("Choix de l'entrepôt", await g.locator("#vif-wh").count() == 1)

        # ----- produit suivi par lot avec une place -----
        r = await E("""i=>{ const p=P(i); p.track='date'; LOT.entrer(p,20,[{lot:'S1',exp:D(300),qty:20}],'reception','','','principal'); VIF.ranger(p,'principal','A4',0); stockOut(p,30,'vente','X','',{}); const u=VIF.unites(i).filter(u=>u.q>0)[0]; VIF.compter(u,u.q-2,''); const e=E()[0], h=e.H.find(h=>h.cause==='perte'); VIF.resoudre(e,h); const L=LOT.etat(p); return [accord(), L.sansTotal+L.lots.reduce((a,l)=>a+l.q,0)===p.stock, L.faux]; }""", I["vert"] ); chk("Produit suivi par lot : lots et places restent d'accord", r == [[], True, False] or r[:2] == [[], True], r)

        # ----- deux postes -----
        r = await E("""i=>{ const u=VIF.unites(i).find(u=>u.q>0), q0=P(i).stock; VIF.compter(u,u.q-5,''); const c=VIF.ouvertes().slice(-1)[0], J=x=>JSON.parse(JSON.stringify(x)), b=J(S), l=J(S), r=J(S), s=S; const sur=x=>{ S=x; const e=VIF.enquete(c); VIF.resoudre(e,e.H.find(h=>h.cause==='perte')); };
          sur(l); r.seq+=7; sur(r); S=s; const m=DistriviaMerge.mergeStates(b,l,r); S=m.state; const x=[q0-P(i).stock,accord(),S.stockMoves.filter(m=>m.type==='enquete'&&m.enq===c).length,VIF.ouvertes().length,S.logs.some(l=>/déjà expliqué sur un autre poste/.test(l.a)),S.logs.slice(0,4)]; S=s; return x; }""", I["pap"]); chk("Même écart expliqué sur deux postes : corrigé une seule fois", r[:5] == [5, [], 1, 0, True], r)
        await E("()=>{ const e=E()[0]; if(e) VIF.resoudre(e,e.H.find(h=>h.cause==='perte')); }")
        r = await E("""([i,j])=>{ const J=x=>JSON.parse(JSON.stringify(x)), b=J(S), l=J(S), r=J(S), s=S; const f=(x,i,n)=>{ S=x; const u=VIF.unites(i).find(u=>u.q>0); stockMove(P(i),-n,'vente','Z',''); VIF.compter(VIF.unite(i,u.wh,u.pl),VIF.unite(i,u.wh,u.pl).q,''); }; f(l,i,3); f(r,i,4); S=s; S=DistriviaMerge.mergeStates(b,l,r).state; const x=[accord(),P(i).stock]; S=s; return x.concat(P(i).stock); }""", [I["pap"], I["gob"]]); chk("Deux postes vendent et comptent : tout est gardé", r[0] == [] and r[2] - r[1] == 7, r)

        # ----- changement d'unité sur place -----
        r = await E("""()=>{ const p={id:nid(),name:'Éponge',family:'Hygiène',price:1000,cost:500,stock:0,unit:'lot',alert:1}; S.products.push(p); stockMove(p,30,'creation','',''); VIF.ranger(p,'principal','A3',20); VIF.ranger(p,'principal','B4',10); splitUnit(p.id,{size:10,unit:'pièce',name:'lot de 10',title:'Éponge',price:100}); return [p.stock,q(p.id,'A3'),q(p.id,'B4'),accord()]; }"""); chk("Unité changée : chaque place garde sa part", r == [300, 200, 100, []], r)

        # ----- comptabilité : un geste sans quantité ne compte pas -----
        r = await E("""()=>{ const avant=JSON.stringify(CPT.bilan(today())); const u=VIF.presentes().find(u=>u.q>0); VIF.compter(u,u.q,''); VIF.ranger(P(u.pid),u.wh,'B3',0); VIF.deplacer(P(u.pid),u.wh,u.pl,'B3',1); return avant===JSON.stringify(CPT.bilan(today())); }"""); chk("Comptage et rangement : le bilan ne bouge pas", r)

        # ----- opérations au hasard -----
        r = await E("""()=>{ let g=7; const al=n=>{ g=(g*1103515245+12345)%2147483648; return g%n; }, C=['','A1','A2','A3','A4','B1','B2','B3','B4'], ko=[]; for(let n=0;n<600;n++){ const p=S.products[al(S.products.length)], U=VIF.unites(p).filter(u=>u.q>0), u=U[al(U.length||1)], t=al(9);
            if(t<3) stockOut(p,1+al(Math.max(1,Math.min(200,p.stock))),'vente','R'+n,'',{}); else if(t===3) stockMove(p,1+al(300),'reception','B'+n,'',al(3)?'principal':'w2'); else if(t===4) stockMove(p,1+al(5),'retour','A'+n,''); else if(t===5&&u&&u.wh==='principal') VIF.ranger(p,'principal',C[1+al(8)],0), VIF.deplacer(p,'principal',u.pl,C[1+al(8)],1+al(u.q)); else if(t===6&&u) VIF.compter(u,al(4)?VIF.attendu(u):al(u.q+50),''); else if(t===7){ const c=VIF.ouvertes()[0], e=c&&VIF.enquete(c); if(e) VIF.resoudre(e,e.H[al(e.H.length)]); } else if(t===8&&VIF.placesDe(p,'principal').length>3) VIF.oter(p,'principal',VIF.placesDe(p,'principal')[0]);
            const a=accord(); if(a.length||VIF.presentes().some(u=>u.q<0)||S.products.some(p=>p.stock<0)){ ko.push([n,t,a]); break; } } return [ko,S.stockMoves.length]; }"""); chk("600 opérations au hasard : places, entrepôts et stock toujours d'accord", r[0] == [], r)
        r = await E("()=>{ const a=[...VIF.index().U.values()].map(u=>[u.k,u.q]).sort(), b=(S.stockMoves=S.stockMoves.slice(),[...VIF.index().U.values()].map(u=>[u.k,u.q]).sort()); return JSON.stringify(a)===JSON.stringify(b); }"); chk("Calcul au fil de l'eau = calcul complet", r)
        await E("async()=>{ await save(); }"); await w(900); q0 = await E("()=>JSON.stringify(S.products.map(p=>[p.id,p.stock,p.places]))"); await g.reload(); await w(2800); chk("Page rechargée : places et quantités gardées", await E("()=>JSON.stringify(S.products.map(p=>[p.id,p.stock,p.places]))") == q0)

        # ----- droits, téléphone -----
        r = await E("()=>{ const c=window.can; const sans=['products_manage','stock_receive']; VIFV.ouvrir('compter'); tab='products'; const u=me(), r0=u.role, p0=u.perms; u.role='employe'; u.perms=['products']; let t=''; try{ t=VIFV.vue(); }catch(e){ t='ERR '+e.message; } u.role=r0; u.perms=p0; return t; }"); chk("Sans le droit de compter : rien à valider, aucun coût", "ne permet pas de compter" in r and "data-vif=\"valider\"" not in r, r[:500])
        await g.set_viewport_size({"width": 360, "height": 780})
        for v in ("depot", "compter", "enquetes", "ranger", "mouvements"):
            await E("v=>{ VIFV.etat.C=null; VIFV.etat.jours=0; VIFV.etat.q=''; closeModal(); tab='products'; VIFV.ouvrir(v); render(); scrollTo(0,0); }", v); await w(200); chk("Téléphone : aucun débordement, " + v, await E("()=>document.documentElement.scrollWidth<=innerWidth"), await E("()=>document.documentElement.scrollWidth")); await shot("tel-" + v)

        if SHOTS:
            await g.set_viewport_size({"width": 1440, "height": 900}); await E("()=>{ document.documentElement.dataset.theme='dark'; }")
            for v in ("depot", "enquetes", "mouvements"): await E("v=>{ VIFV.ouvrir(v); render(); scrollTo(0,0); }", v); await shot("sombre-" + v)
        # ----- gros volume : 60 000 mouvements -----
        r = await E("""()=>{ const D=n=>{ const d=new Date(today()); d.setUTCDate(d.getUTCDate()+n); return d.toISOString().slice(0,10); }, s=S; S=JSON.parse(JSON.stringify(S)); const B=S.products.length; for(let i=0;i<300;i++){ const p={id:nid(),name:'Produit '+i,family:'F'+i%9,price:100,cost:50,stock:0,unit:'pièce'}; S.products.push(p); stockMove(p,100000,'creation','',''); }
          for(let i=0;i<60000;i++){ const p=S.products[B+i%300]; S.stockMoves.push({id:nid(),date:D(-(i%700)),ts:D(-(i%700))+' 10:00',productId:p.id,qty:-1,type:'vente',ref:'C'+i,note:'',wh:'principal',by:''}); p.stock--; }
          const T={}, t=(n,f)=>{ const a=performance.now(); f(); T[n]=Math.round(performance.now()-a); }; t('index',()=>VIF.index()); t('panneau',()=>VIFV.panneau()); VIFV.etat.C=null; for(const v of ['depot','compter','ranger','mouvements']) t(v,()=>{ VIFV.ouvrir(v); VIFV.vue(); }); t('vente',()=>stockMove(S.products[B],-1,'vente','','')); S=s; VIFV.etat.vue=''; return T; }"""); print("   temps (ms)", r); chk("60 000 mouvements : chaque écran en moins de 1,5 s", max(r.values()) < 1500, r)
        await br.close()
    bad = [x for x in log.items if x[1] == "pageerror"]; chk("Aucune erreur JavaScript", not bad, bad[:3])
    ko = [n for n, ok in R if not ok]; print(f"\n{len(R)-len(ko)}/{len(R)} réussis"); print("échecs:", len(ko))
asyncio.run(main())
