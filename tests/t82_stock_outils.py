"""Stock vivant, la suite : regarnir la place de préparation, vraies places pendant la préparation guidée, étiquettes de places et scan,
feuille de comptage (PDF puis saisie), Excel par place, bilan. DISTRIVIA_SHOTS=dossier pour les captures."""
import asyncio, sys, os, zipfile, subprocess
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from harness import *
SHOTS = os.environ.get("DISTRIVIA_SHOTS"); R = []
def chk(n, ok, d=""): R.append((n, bool(ok))); print("OK  " if ok else "FAIL", n, ("" if ok else str(d)[:900]), flush=True)

SEED = r"""async()=>{
  window.D=n=>{ const d=new Date(today()); d.setUTCDate(d.getUTCDate()+n); return d.toISOString().slice(0,10); }; window.P=i=>S.products.find(p=>p.id===i);
  window.il_y_a=(j,h,f)=>{ const n=S.stockMoves.length; f(); S.stockMoves.slice(n).forEach(m=>{ m.date=D(-j); m.ts=D(-j)+' '+h; }); S.stockMoves=S.stockMoves.slice(); };
  S.products=[]; S.stockMoves=[]; S.orders=[]; const A=(name,cost,packs,unit,barcode)=>{ const p={id:nid(),name,family:'Divers',price:cost*2,cost,stock:0,alert:1,unit:unit||'pièce',barcode:barcode||'',...(packs?{packs:packs.map(([n,s,b],i)=>({id:'k'+name+s,name:n,size:s,price:s*cost*2,barcode:b||''}))}:{})}; S.products.push(p); return p.id; };
  const I={ gob:A('Gobelet carton 25 cl',20,[['paquet',50,'6001234567892'],['carton',1000]]), sav:A('Savon liquide 5 L',2000,[['carton',4]],'bidon','6009876543210'), gant:A('Gants nitrile M',3000,null,'boîte'), vase:A('Vase en verre',9000,null,'pièce'), sac:A('Sac kraft',30,[['paquet',100]]) };
  const c={id:nid(),name:'Clinique Baobab',type:'Entreprise',zone:'Plateau',phone:'+221 77 000 00 01',created:today()}; S.clients.push(c); I.c=c.id;
  VIF.dessiner('principal',[{n:'A',c:4,h:1},{n:'B',c:4,h:1}]);
  il_y_a(200,'08:00',()=>{ [[I.gob,8000],[I.sav,40],[I.gant,30],[I.vase,12],[I.sac,900]].forEach(([i,q])=>stockMove(P(i),q,'creation','','init')); const r=(i,pl,q)=>VIF.ranger(P(i),'principal',pl,q); r(I.gob,'B1',1000); r(I.gob,'A3',7000); r(I.sav,'A2',6); r(I.sav,'B3',34); r(I.gant,'A4',30); r(I.vase,'A1',12); r(I.sac,'B2',900); });
  for(let j=1;j<=20;j++) il_y_a(j,'10:00',()=>stockMove(P(I.gob),-45,'vente','V'+j,''));
  window.cmd=async L=>{ const o={id:nid(),num:'CMD-'+String(S.orderSeq++).padStart(4,'0'),date:today(),clientId:I.c,payMode:'comptant',lines:L.map(([p,q])=>({productId:p,qty:q,price:P(p).price})),status:'pending',delivered:false,payments:[],createdBy:'test'}; S.orders.push(o); await save(); return o.id; };
  window.q=(i,pl)=>VIF.unite(i,'principal',pl).q; window.cle=(i,pl)=>VIF.cle(i,'principal',pl);
  window.accord=()=>S.products.filter(p=>VIF.unites(p).reduce((a,u)=>a+u.q,0)!==p.stock).map(p=>p.name);
  await save(); render(); return I; }"""

async def main():
    serve(); log = Log()
    async with async_playwright() as pw:
        br, ctx = await new_ctx(pw, un_processus=True); g = await ctx.new_page(); log.attach(g, "gestion"); g.set_default_timeout(6000); E = g.evaluate
        g.on("pageerror", lambda e: os.environ.get("DISTRIVIA_TRACE") and print("ERREUR", (getattr(e,"stack",None) or str(e))[:500], flush=True))
        await g.goto(url("gestion")); await owner_login(g)
        if await g.locator("#su-name").count():
            await g.fill("#su-name","Ablaye"); await g.fill("#su-login","ablaye"); await g.fill("#su-pass","test1234"); await g.fill("#su-pass2","test1234"); await g.click("#su-go"); await g.wait_for_timeout(1500)
        I = await E(SEED)
        async def w(ms=300): await g.wait_for_timeout(ms)
        txt = lambda s="#root": g.inner_text(s)
        propre = lambda t: t.replace("\u202f", " ").replace("\xa0", " ")
        async def vue(v): await E("v=>{ closeModal(); if(route) exitRecord(); tab='products'; VIFV.etat.note=null; VIFV.etat.D=null; VIFV.etat.F=null; VIFV.ouvrir(v); render(); scrollTo(0,0); }", v); await w(150)
        async def shot(n, full=False):
            if SHOTS: await g.wait_for_timeout(1200); await g.screenshot(path=os.path.join(SHOTS, n + ".png"), full_page=full)
        async def va(a): await g.locator(f"[data-vif='{a}']").first.click()
        async def lire(c): await g.fill("#scan-code", c); await g.press("#scan-code", "Enter"); await w(400)
        accord = lambda: E("()=>accord()")

        # ----- regarnir -----
        # gobelets : 100 en B1, 30 par jour, tient 3 jours : rien à faire. Savon : 6 en A2, aucune vente, aucune commande
        r = await E("i=>[q(i,'B1'),VIF.regarnir('principal').length]", I["gob"]); chk("Place encore assez garnie : rien à apporter", r == [100, 0], r)
        o1 = await E("([s,g])=>cmd([[s,16],[g,80]])", [I["sav"], I["gob"]]); r = await E("()=>VIF.regarnir('principal').map(x=>[x.p.name,x.t,x.a,x.cmd,x.de.map(d=>[d.u.pl,d.q]),x.urgent])")
        chk("Commande plus grosse que la place : urgent, carton entier depuis la réserve", r[0] == ["Savon liquide 5 L", "A2", 6, 16, [["B3", 12]], True], r)
        chk("Commande et ventes habituelles : regarni pour une semaine", r[1] == ["Gobelet carton 25 cl", "B1", 100, 80, [["A3", 1000]], False], r)
        await E("()=>{ tab='products'; VIFV.etat.vue=''; render(); }"); await w(150); chk("Visible dès Produits & Stock", "Places à regarnir" in await txt()); await shot("entree")
        await vue("ranger"); t = propre(await txt("#vif-ga")); chk("L'écran dit quoi apporter, d'où, et pourquoi", "2 places à regarnir" in t and "Apporter 3 cartons depuis B3" in t and "Une place ne suffit pas" in t and "Pour les commandes" in t, t); await shot("regarnir")
        await va(f"garnir:{I['sav']}"); await w(700); r = await E("i=>[q(i,'A2'),q(i,'B3'),P(i).stock,VIF.regarnir('principal').length]", I["sav"]); chk("Apporté : la place est pleine, le stock total ne bouge pas", r == [18, 22, 40, 1], r)
        chk("Journal tenu", await E("()=>S.logs.some(l=>/Place regarnie Savon.*B3 → A2/.test(l.a))")); chk("Places et stock d'accord", await accord() == [])

        # ----- préparation guidée : vraies places, chemin du dépôt -----
        o = await E("([s,g,v,k])=>cmd([[k,100],[g,120],[s,20],[v,1]])", [I["sav"], I["gob"], I["vase"], I["sac"]]); await E("i=>openGuide(i)", o); await w(300)
        r = await E("()=>guideSteps().map(k=>P(+k).name)"); chk("Ordre du chemin depuis la porte : A1, A2, B1, B2", r == ["Vase en verre", "Savon liquide 5 L", "Gobelet carton 25 cl", "Sac kraft"], r)
        await g.click("[data-gd='all']"); await w(700); t = propre(await txt("#scan-body")); chk("Deux places pour un article : combien prendre à chacune", "A2 : 4 cartons + 2 bidons" in t and "B3 : 2 bidons" in t, t[:400]); await shot("preparer")
        for _ in range(3): await w(700); await g.click("[data-gd='all']"); await w(300)
        await w(400); await g.click("[data-sc='ok']"); await w(900); r = await E("i=>{ const L=VIF.prepares(); return [L.get(cle(i,'A2')),L.get(cle(i,'B3')),q(i,'A2')]; }", I["sav"]); chk("Les colis préparés comptent sur les mêmes places", r == [18, 2, 18], r)
        r = await E("s=>VIF.regarnir('principal').filter(x=>x.p.id===s).map(x=>[x.a,x.cmd,x.q])", I["sav"]); chk("Ce qui est préparé n'est plus disponible : la place est à regarnir", r == [[0, 16, 16]], r)

        # ----- étiquettes -----
        r = await E("()=>[VIF.etiquettePlace('principal','A2'),VIF.lirePlace('PL-A2').pl,VIF.lirePlace('b3').pl,VIF.lirePlace('PL-Z9').inconnue,VIF.lirePlace('Savon')]"); chk("Code d'une place : écrit et relu", r == ["PL-A2", "A2", "B3", True, None], r)
        await vue("depot"); await va("etiq"); await w(200); await shot("etiquettes-choix"); await g.select_option("#ve-a", "A"); await g.select_option("#ve-p", "1"); await E("()=>{ window.print=()=>{}; window.__ph=window.printHTML; window.printHTML=h=>{ window.__h=h; }; }")
        h = await E("()=>{ const L=VIFO.etiquettesHTML('principal','a4','A',true); const d=document.createElement('div'); d.innerHTML=L; return [d.querySelectorAll('.lbl').length,d.querySelector('.lbl').textContent]; }"); chk("Quatre étiquettes pour l'allée A, avec le produit", h == [4, "A1Vase en verre"], h)
        # le code imprimé se relit vraiment, avec le lecteur de l'application
        r = await E("""async()=>{ closeModal(); await scanLoadLib(); const d=document.createElement('div'); d.innerHTML=bcSVG('PL-A2'); const s=d.firstChild; s.setAttribute('width',600); s.setAttribute('height',160);
          const im=new Image(); im.src='data:image/svg+xml,'+encodeURIComponent(s.outerHTML); await im.decode(); const c=document.createElement('canvas'); c.width=680; c.height=240; const x=c.getContext('2d'); x.fillStyle='#fff'; x.fillRect(0,0,680,240); x.drawImage(im,40,40,600,160); const z=await ZXingWASM.readBarcodes(x.getImageData(0,0,680,240),{formats:SCAN_FORMATS,tryHarder:true}); return z.map(y=>y.text); }"""); chk("L'étiquette imprimée se lit", r == ["PL-A2"], r)
        if SHOTS: p2 = await ctx.new_page(); await p2.set_content("<body style='margin:0'><div id='printarea'>" + await E("()=>VIFO.etiquettesHTML('principal','a4','',true)") + "</div></body>"); await p2.screenshot(path=os.path.join(SHOTS, "etiquettes.png"), clip={"x":0,"y":0,"width":794,"height":450}); await p2.close()

        # ----- scanner -----
        await vue("depot"); await va("scan"); await w(200); await lire("PL-A4"); t = await txt("#vif-f"); chk("Dépôt : scanner une place ouvre sa fiche", "Place A4" in t and "Gants nitrile" in t, t[:200])
        await w(900); await va("scan"); await w(200); await lire("6009876543210"); t = await txt("#vif-f"); chk("Dépôt : scanner un produit montre où il est", "Savon liquide" in t and await E("()=>VIFV.etat.sel") in ("A2", "B3"), t[:200])
        await vue("compter"); await va("scan"); await w(200); await lire("A4"); t = await txt("#vif-cp"); chk("Compter : scanner une place propose ce qu'elle contient", "Gants nitrile" in t and "A4" in t and "30" not in t, t[:300])
        await w(900); await va("scan"); await w(200); await lire("6001234567892"); t = await txt("#vif-cp"); chk("Un autre produit lu à cette place : compté là", "Gobelet" in t and "A4" in t, t[:300])
        await w(900); await va("scan"); await w(200); await lire("6001234567892"); await w(900); await va("scan"); await w(200); await lire("6001234567892"); chk("Le même code relu compte un paquet de plus", await g.input_value("#vc-50") == "2")
        await E("()=>{ VIFV.etat.C=null; }"); await vue("depot"); await va("scan"); await w(200); await lire("PL-Z9"); chk("Place inconnue : rien ne change", await E("()=>VIFV.etat.sel") != "Z9" and "n'existe pas dans le plan" in await E("()=>document.body.innerText"))
        await E("k=>document.body.insertAdjacentHTML('beforeend','<button id=zz data-vif=\"deplacer:'+k+'\"></button>')", await E("i=>cle(i,'A4')", I["gant"])); await E("()=>{ zz.click(); zz.remove(); }"); await w(200); await va("scanpl:vd-pl"); await w(200); await lire("PL-B4"); chk("Déplacer : la place est choisie en la scannant", await g.input_value("#vd-pl") == "B4"); await E("()=>closeModal()")

        # ----- feuille de comptage -----
        await vue("compter"); chk("Feuille proposée", "Compter avec une feuille" in await txt()); await g.select_option("#vif-fq", "tout"); await shot("compter", True)
        await E("()=>{ const base=DOC.pdf; window.__T=[]; DOC.pdf=o=>{ const D=base(o), t=D.doc.text; D.doc.text=function(s){ __T.push([].concat(s).join(' ')); return t.apply(this,arguments); }; DOC.pdf=base; return D; }; }")
        async with g.expect_download() as dl: await va("ffpdf")
        f = "/tmp/feuille.pdf"; await (await dl.value).save_as(f); t = propre("\n".join(await E("()=>__T")))
        chk("Feuille : toutes les places dans l'ordre, sans aucune quantité attendue", t.find("Vase") < t.find("Savon") < t.find("Gants") < t.find("Sac kraft") and "Allée A" in t and "Allée B" in t and "7000" not in t and "7 000" not in t and t.count("Gobelet") == 2, t[:1500])
        if SHOTS: subprocess.run(["pdftoppm", "-r", "110", "-png", "-f", "1", "-l", "1", f, os.path.join(SHOTS, "feuille")])
        await w(300); await va("ffreprendre"); await w(300); L = await E("()=>VIFV.etat.F.L.map(k=>k)"); ix = lambda i, pl: L.index(f"{i}|principal|{pl}"); chk("Saisie : les mêmes lignes, dans le même ordre", len(L) == 7 and ix(I["vase"], "A1") == 0, L)
        await E("()=>{ VIFV.etat.F.t=D(0)+' 00:00'; }"); await E("async i=>{ il_y_a(0,'00:05',()=>stockMove(P(i),-100,'vente','V99','')); await save(); render(); }", I["sac"]); await w(200)
        fl = lambda i, pl, s: f"[data-vf='{ix(i, pl)}|{s}']"
        chk("Vendu depuis le comptage : à recompter sur place, pas de faux écart", await g.locator(fl(I["sac"], "B2", 100)).count() == 0 and "A bougé depuis" in await txt("#vif-fs"))
        chk("Préparé depuis le comptage : pareil", await g.locator(fl(I["sav"], "A2", 4)).count() == 0)
        await E("()=>{ VIFV.etat.F.t=VIFV.etat.F.t.slice(0,11)+'23:59'; render(); }"); await g.fill(fl(I["gant"], "A4", 1), "30"); await g.fill(fl(I["gob"], "A3", 1000), "6"); await g.fill(fl(I["gob"], "A3", 50), "19"); await g.fill(fl(I["gob"], "A3", 1), "30"); await g.fill(fl(I["vase"], "A1", 1), "10"); await g.fill(fl(I["sac"], "B2", 100), "7"); await shot("saisie")
        await g.reload(); await w(2800); await E("()=>{ tab='products'; VIFV.ouvrir('compter'); render(); }"); await w(200); await E("()=>{ window.D=n=>today(); window.P=i=>S.products.find(p=>p.id===i); window.q=(i,pl)=>VIF.unite(i,'principal',pl).q; window.accord=()=>S.products.filter(p=>VIF.unites(p).reduce((a,u)=>a+u.q,0)!==p.stock).map(p=>p.name); window.cle=(i,pl)=>VIF.cle(i,'principal',pl); }")
        await va("ffreprendre"); await w(200); chk("Page fermée : la saisie est gardée", await g.input_value(fl(I["vase"], "A1", 1)) == "10" and "4 lignes remplies" in await txt("#vif-fs"), await txt("#vif-fs"))
        n0 = await E("()=>S.stockMoves.filter(m=>m.type==='comptage').length"); await va("ffvalider"); await w(700); r = await E("n=>[S.stockMoves.filter(m=>m.type==='comptage').length-n,VIF.ouvertes().length,VIFV.etat.F.L.length]", n0); chk("Les lignes justes sont enregistrées, la douteuse attend", r == [3, 0, 4] and "Pas la quantité attendue" in await txt("#vif-fs"), r); await shot("saisie-doute")
        await w(900); await va("ffvalider"); await w(800); r = await E("i=>[VIF.ouvertes().length,VIFV.etat.vue,VIFV.etat.F,P(i).stock,VIFV.etat.note&&VIFV.etat.note.html]", I["vase"]); chk("Validée une 2e fois : enquête ouverte, stock pas encore corrigé", r[:4] == [1, "enquetes", None, 12] and "3 quantités justes" in r[4] and "1 écart" in r[4], r)
        await vue("compter"); chk("Feuille finie : plus rien en attente", "attend sa saisie" not in await txt())

        # ----- bilan -----
        await E("async()=>{ const e=VIF.enquete(VIF.ouvertes()[0]); VIF.resoudre(e,e.H.find(h=>h.cause==='perte')); await save(); }"); r = await E("()=>{ const b=VIF.bilan(D(0),today()); return [b.n,b.justes,Object.values(b.causes).map(x=>[x.c,x.n,x.v]),b.perdu,b.ouverts]; }"); chk("Bilan : 3 comptages justes sur 4, une perte de 9 000 F", r == [4, 3, [["perte", 1, -9000]], 9000, 0], r)
        r = await E("()=>VIF.dormants(60).map(x=>[x.p.name,x.q])"); chk("Stock qui dort : valeur la plus forte d'abord, sans ce qui se vend", r == [["Vase en verre", 11], ["Gants nitrile M", 30], ["Savon liquide 5 L", 40]] or [x[0] for x in r] == ["Vase en verre", "Gants nitrile M", "Savon liquide 5 L"], r)
        await vue("bilan"); t = propre(await txt("#vif-z")); chk("Écran du bilan", "75 %" in t and "Perte sans trace" in t and "9 000" in t and "Le stock qui dort" in t and "près de la porte" in t, t[:900]); await shot("bilan", True)
        await va("bjours:30"); await w(200); await va("dort:90"); await w(200); chk("Périodes", await E("()=>[VIFV.etat.bjours,VIFV.etat.dort]") == [30, 90])
        t = await E("()=>{ const u=me(), a=u.role, b=u.perms; u.role='employe'; u.perms=['products']; let h=''; try{ h=VIFO.bilan(); }finally{ u.role=a; u.perms=b; } return h; }"); chk("Sans le droit de voir les coûts : aucun montant", "9\u202f000" not in t and "immobilisés" not in t and "de pertes" not in t, t[:500])

        # ----- Excel -----
        await vue("depot")
        async with g.expect_download() as dl: await va("excel")
        f = "/tmp/places.xlsx"; await (await dl.value).save_as(f); z = zipfile.ZipFile(f); t = z.read("xl/worksheets/sheet1.xml").decode(); u = z.read("xl/workbook.xml").decode()
        chk("Excel : une ligne par place, et les places libres", t.count("Gobelet carton") == 2 and "Préparation" in t and "Réserve" in t and "Places libres" in u, [t[:300], u[-500:]]); chk("Places et stock d'accord, à la fin", await accord() == [])

        # ----- droits, téléphone, sombre -----
        r = await E("()=>{ const u=me(), a=u.role, b=u.perms; u.role='employe'; u.perms=['products']; let h='', n=S.stockMoves.length; try{ h=VIFO.garnir('principal'); }finally{ u.role=a; u.perms=b; } return [/data-vif=.garnir/.test(h),/regarnir/.test(h)]; }"); chk("Sans le droit de compter : on voit, on ne valide pas", r == [False, True], r)
        await g.set_viewport_size({"width": 360, "height": 780})
        for v in ("depot", "compter", "ranger", "bilan"):
            await E("()=>{ VIFV.etat.C=null; }"); await vue(v); chk("Téléphone : aucun débordement, " + v, await E("()=>document.documentElement.scrollWidth<=innerWidth"), await E("()=>document.documentElement.scrollWidth")); await shot("tel-" + v, True)
        await vue("compter"); await va("ffsaisir"); await w(200); chk("Téléphone : aucun débordement, saisie", await E("()=>document.documentElement.scrollWidth<=innerWidth")); await shot("tel-saisie")
        if SHOTS:
            await g.set_viewport_size({"width": 1440, "height": 900}); await E("()=>{ document.documentElement.dataset.theme='dark'; }")
            for v in ("ranger", "bilan"): await vue(v); await shot("sombre-" + v)

        # ----- gros volume -----
        r = await E("""()=>{ const s=S; S=JSON.parse(JSON.stringify(S)); S.settings.depot={principal:[...'ABCDEFGHIJ'].map(n=>({n,c:20,h:4}))}; const C=VIF.codes('principal'), B=S.products.length, Z=n=>{ const d=new Date(today()); d.setUTCDate(d.getUTCDate()-n); return d.toISOString().slice(0,10); };
          for(let i=0;i<300;i++) S.products.push({id:nid(),name:'Produit '+i,family:'F',price:100,cost:50,stock:0,unit:'pièce',places:[{wh:'principal',pl:C[i].code},{wh:'principal',pl:C[i+300].code}]});
          for(let i=0;i<300;i++){ const p=S.products[B+i]; [[0,300],[1,2000]].forEach(([k,q])=>{ S.stockMoves.push({id:nid(),date:Z(700),ts:Z(700)+' 09:00',productId:p.id,qty:q,type:'creation',wh:'principal',pl:p.places[k].pl}); p.stock+=q; }); }
          for(let i=0;i<60000;i++){ const p=S.products[B+i%300]; S.stockMoves.push({id:nid(),date:Z(i%700),ts:Z(i%700)+' 10:00',productId:p.id,qty:-1,type:'vente',ref:'C'+i,wh:'principal',pl:p.places[0].pl}); p.stock--; }
          const T={}, t=(n,f)=>{ const a=performance.now(); f(); T[n]=Math.round(performance.now()-a); }; t('index',()=>VIF.index()); t('regarnir',()=>VIF.regarnir('principal')); t('ranger',()=>VIFO.garnir('principal')); t('panneau',()=>VIFV.panneau()); t('bilan',()=>VIFO.bilan()); t('feuille',()=>VIFO.lignes('principal','tout')); S=s; return T; }"""); print("Durées (ms) :", r); chk("60 000 mouvements, 800 places : chaque calcul sous 0,8 s", all(v < 800 for v in r.values()), r)
        await br.close()
    bad = [x for x in log.items if x[1] == "pageerror"]; chk("Aucune erreur JavaScript", not bad, bad[:3])
    ko = [n for n, ok in R if not ok]; print(f"\n{len(R)-len(ko)}/{len(R)} réussis"); print("échecs:", len(ko))
asyncio.run(main())
