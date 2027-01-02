"""Simulateur de lancement — moteur recompté hors du moteur, décisions comparées, vraie Gestion ouverte à la date simulée, isolement, écrans.
DISTRIVIA_SHOTS=dossier pour les captures."""
import asyncio, sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from harness import *
SHOTS = os.environ.get("DISTRIVIA_SHOTS"); R = []
def chk(n, ok, d=""): R.append((n, bool(ok))); print("OK  " if ok else "FAIL", n, ("" if ok else str(d)[:900]), flush=True)
U = f"http://127.0.0.1:{PORT}/distrivia-gestion/simulateur/"
MOTEUR = r"""()=>{ const s=(L,f)=>L.reduce((a,x)=>a+f(x),0), ko=[], out={};
  const cfg=g=>({ depart:['2027-01-11','2026-05-04','2027-06-21','2026-11-23'][g%4], graine:g, capital:(4+g%9*3)*1e6, stock:10+g%8*10, demande:[.7,1,1.3][g%3], retards:[.6,1,1.6][g%3], fetes:[0,1,1.5][g%3] });
  /* décisions au hasard, achats et relances compris */
  const partie=g=>{ const D={choix:{},act:[]}, st=SIM.neuf(cfg(g)); let h=g*7919+1; const r=n=>{ h=(h*16807)%2147483647; return h%n; }; while(!st.fini){ SIM.matin(st); if(st.attente){ const id=st.attente.id, O=st.attente.ch; D.choix[id]=SIM.choisir(st,O[r(O.length)].id); }
      if(r(6)===0){ const a=[{t:'lev',k:'credit',v:[0,15,30,45][r(4)]},{t:'lev',k:'prix',v:[-5,0,5][r(3)]},{t:'lev',k:'reassort',v:['local','mixte','main'][r(3)]},{t:'rel'},{t:'ach',voie:r(2)?'local':'import',L:[[r(12),1+r(30)],[r(12),1+r(9)]]}][r(5)]; a.j=st.j; D.act.push(a); SIM.agir(st,a); } SIM.jouer(st); } return {D,st}; };
  let caisses=0, evs=new Set();
  for(let g=1;g<=60;g++){ const {D,st}=partie(g), t=SIM.derouler(cfg(g),D); if(JSON.stringify(t.courbe)!==JSON.stringify(st.courbe)) ko.push(g+' rejouée différente');
    const argent=st.cfg.capital+s(st.app,a=>a.m)+s(st.cmd,o=>s(o.pays,p=>p[1]))-s(st.ach,a=>s(a.pays,p=>p[1]))-s(st.dep,x=>x.m); if(argent!==st.cash) ko.push(g+' caisse '+argent+' '+st.cash);
    st.P.forEach(p=>{ const q=s(st.ach,a=>a.recu?s(a.L,l=>l[0]===p.i?l[1]:0):0)-s(st.cmd,o=>o.livre!=null?s(o.L,l=>l[0]===p.i?l[1]:0):0)+s(st.mvt,m=>m.i===p.i?m.q:0); if(q!==st.stock[p.i]) ko.push(g+' stock '+p.n+q+'/'+st.stock[p.i]); if(st.stock[p.i]<0) ko.push(g+' stock négatif'); if(SIM.libre(st,p.i)<0) ko.push(g+' réservé en trop'); });
    st.cmd.forEach(o=>{ if(o.livre==null && o.pays.length) ko.push('payée avant livraison'); if(s(o.pays,p=>p[1])>o.m) ko.push('trop payée'); o.pays.forEach(p=>{ if(p[1]<=0) ko.push('paiement nul'); }); });
    const b=SIM.bilan(st); if(b.resultat!==b.marge-b.dep-b.casse-b.jamais) ko.push('résultat'); if(b.ca!==s(st.cmd,o=>o.livre!=null?o.m:0)) ko.push('ca'); if(st.app.length) caisses++; Object.keys(st.vus).forEach(k=>evs.add(k.split('-')[0]));
    const k=30+g%40, m=SIM.reprendre(cfg(g),D,k), n=SIM.derouler(cfg(g),D,k); if(m.j!==k || JSON.stringify(m.courbe)!==JSON.stringify(n.courbe)) ko.push('reprise'); }
  out.ko=ko; out.caisses=caisses; out.evs=[...evs].sort();
  /* une seule décision changée : avant elle, rien ne bouge ; les clients et imprévus restent les mêmes */
  const c=cfg(4), D={choix:{},act:[]}, a=SIM.derouler(c,D), id='camion', b=SIM.derouler(c,D,90,{camion:'attendre'}), j=a.vus.camion.j; out.avant=JSON.stringify(a.courbe.slice(0,j+1))===JSON.stringify(b.courbe.slice(0,j+1)) && a.vus.camion.c!=='attendre' && b.vus.camion.c==='attendre'; out.apres=JSON.stringify(a.courbe)!==JSON.stringify(b.courbe); out.noms=a.C.slice(0,110).every((x,i)=>x.n===b.C[i].n);
  out.autre=SIM.autrement(c,D,a).filter(x=>x.id==='camion'&&x.o==='attendre')[0].res===SIM.bilan(b).resultat-SIM.bilan(a).resultat;
  const e=SIM.epreuve({depart:'2027-01-11'},[4e6,12e6,24e6],40)(999).R; out.tient=e.map(x=>x.ok);
  /* usines fermées : une commande passée juste avant le Nouvel An chinois arrive plus tard ; fêtes aux dates de « Prévoir » */
  const n=SIM.neuf({depart:'2027-01-11'}); n.j=10; out.delai=[SIM.arrivee(n,'Chine','import',10)-10,SIM.arrivee(n,'Turquie','import',10)-10]; out.korite=n.E.find(x=>x.id==='korite').date;
  /* rupture : ventes perdues et clients qui partent */ const v=SIM.derouler({depart:'2027-01-11',graine:9,stock:10},{act:[{j:0,t:'lev',k:'reassort',v:'main'}],choix:{}}), w=SIM.derouler({depart:'2027-01-11',graine:9},{}); out.rupture=[SIM.bilan(v).serv,SIM.bilan(w).serv,SIM.bilan(v).partis,SIM.bilan(w).partis];
  return out; }"""
async def saute(g, cible):
    """avance vite jusqu'au jour voulu, première option à chaque décision"""
    await g.evaluate("""async j=>{ const q=s=>document.querySelector(s), w=ms=>new Promise(r=>setTimeout(r,ms)); for(let i=0;i<900;i++){ const s=SIMU.G.st; if(s.fini||s.j>=j&&!s.attente) break; const o=q('.op:not(:disabled)'); if(o){ o.click(); const p=q('[data-s=pause]'); if(p) p.click(); } else { const b=q('[data-s=un]'); if(b&&b.disabled) q('[data-s=pause]').click(); q('[data-s=un]').click(); } if(i%10===0) await w(0); } const p=q('[data-s=pause]'); if(p) p.click(); }""", cible)
async def main():
    serve(); log = Log(); req = []
    async with async_playwright() as pw:
        b, c = await new_ctx(pw); c.on("request", lambda r: req.append(r.url)); g = await c.new_page(); log.attach(g, "simulateur"); E = g.evaluate
        async def shot(n, p=None):
            if SHOTS: await (p or g).wait_for_timeout(350); await (p or g).screenshot(path=os.path.join(SHOTS, n+".png"), full_page=True)
        await g.goto(U); await g.wait_for_selector("h1"); await shot("depart")
        r = await E(MOTEUR)
        chk("60 parties au hasard : rejouées à l'identique, argent et stock recomptés au franc et au carton près, reprise exacte", not r["ko"], r["ko"][:6]); chk("Tous les imprévus arrivent", len(r["evs"]) == 12 and r["caisses"] > 3, [r["evs"], r["caisses"]])
        chk("Changer une décision : rien ne bouge avant elle, mêmes clients, effet après, même chiffre dans le bilan", r["avant"] and r["apres"] and r["noms"] and r["autre"], r)
        chk("Plus d'argent au départ : la caisse tient plus souvent", r["tient"][0] < r["tient"][1] <= r["tient"][2], r["tient"]); chk("Usines chinoises fermées comptées dans le délai, Korité à sa date", r["delai"][0] > 50 and r["delai"][1] == 22 and r["korite"] == "2027-03-10", [r["delai"], r["korite"]])
        chk("Sans réassort : plus de ventes perdues et plus de clients partis", r["rupture"][0] < r["rupture"][1] and r["rupture"][2] > r["rupture"][3], r["rupture"])
        # ----- écran -----
        await E("()=>{ localStorage.setItem('temoin','intact'); Math.random=()=>.00003; }"); await g.fill("#c-depart", "2027-01-11"); await g.click("button[type=submit]"); await g.click("[data-s=saut]"); await g.wait_for_selector(".carte")
        chk("La partie s'arrête seule et pose la question, le titre prend la main", await E("()=>!SIMU.G.va && !!SIMU.G.st.attente && document.activeElement.id==='ch-t'")); await shot("decision")
        await g.keyboard.press("Shift+Tab"); chk("Clavier gardé dans la fenêtre", await E("()=>!!document.activeElement.closest('.carte')"))
        await saute(g, 20); j = await E("SIMU.G.st.j"); await g.click("[data-s='voie:local']"); await g.fill("[data-q='0']", "12"); q0 = await E("SIM.enRoute(SIMU.G.st,0)"); await g.click("#b-ach"); chk("Commande saisie : 12 cartons de plus en route", await E("SIM.enRoute(SIMU.G.st,0)") == q0+12)
        await g.click("[data-s='lev:credit:30']"); chk("Réglage pris en compte", await E("SIMU.G.st.lev.credit===30 && document.activeElement.dataset.s==='lev:credit:30'"))
        await g.fill("[data-q='3']", "7"); await g.click("[data-s='voie:import']"); await g.click("[data-s=conseil]"); chk("Import : acompte annoncé", "aujourd'hui" in await g.inner_text("#tot"), await g.inner_text("#tot")); await g.click("[data-s='vue:clients']"); chk("Clients affichés", await g.locator("#ges tbody tr").count() > 2)
        x = await E("JSON.stringify(SIMU.G.st.courbe)+SIM.enRoute(SIMU.G.st,0)"); await g.reload(); await g.click("[data-s=reprendre]"); chk("Page fermée puis rouverte : même partie, même jour", await E("JSON.stringify(SIMU.G.st.courbe)+SIM.enRoute(SIMU.G.st,0)") == x and await E("SIMU.G.st.j") == j)
        await saute(g, 55); await shot("partie"); await g.click("[data-s='vue:clients']"); await g.click("[data-s='vue:stock']")
        # ----- vraie Gestion -----
        async def gestion():
            await g.click("[data-s=gestion]"); await g.wait_for_function("()=>document.querySelector('.ges') && (!document.querySelector('.ges .sm-att') || /pas pu/.test(document.querySelector('.ges .sm-att').textContent))", timeout=45000)
            f = g.frames[-1]; v = await f.evaluate("""()=>{ let ca=0; ventesProduits('2000-01-01',today(),e=>ca+=e.amount); const B=CPT.bilan(today()), D=PIL.lire(); return { jour:today(), caisse:PIL.treso(), stock:S.products.map(p=>p.stock), du:S.orders.reduce((a,o)=>a+DistriviaCalcul.orderReceivable(o),0), ca, cmd:S.orders.length, dep:S.expenses.reduce((a,e)=>a+e.amount,0), reserve:S.products.map(p=>availableQty(p)), pilote:D.solde, bilan:JSON.stringify(B).slice(0,900), origine:self.origin, refus:(window.__fnCalls||[]).filter(x=>!x.ok && /Opération refusée/.test(x.message||'')).length, simu:!!document.querySelector('[data-pil="simuler:"]') }; }""")
            m = await E("()=>{ const s=SIMU.G.st; return { jour:SIM.date(s,s.j), caisse:s.cash, stock:s.stock, du:SIM.creances(s), ca:SIM.bilan(s).ca, cmd:s.cmd.length, dep:SIM.bilan(s).dep, reserve:s.P.map(p=>SIM.libre(s,p.i)), pilote:s.cash }; }"); return f, v, m
        f, v, m = await gestion(); d = [k for k in m if m[k] != v[k]]
        chk("Gestion ouverte à la date simulée : caisse, stock, réservé, créances, ventes, dépenses égaux au franc près", not d, {k: [v[k], m[k]] for k in d}); chk("Aucune écriture refusée par les contrôles du serveur", v["refus"] == 0, v["refus"])
        bil = await f.evaluate("()=>{ tab='accounting'; render(); const t=document.body.innerText; tab='pilotage'; render(); return [t.length, document.body.innerText.length, !!document.querySelector('[data-pil=\"simuler:\"]')]; }"); chk("Comptabilité et Pilotage s'ouvrent, sans bouton vers un autre simulateur", bil[0] > 500 and bil[1] > 500 and not bil[2], bil)
        if SHOTS: await g.wait_for_timeout(600); await g.screenshot(path=os.path.join(SHOTS, "gestion-pilotage.png"))
        iso = await f.evaluate("""async()=>{ const o={}; try{ o.ls=parent.localStorage.length; }catch(e){ o.ls='refusé'; } try{ await fetch('https://firestore.googleapis.com/v1/x'); o.net='passé'; }catch(e){ o.net='refusé'; } o.cle=/AIza/.test(document.documentElement.innerHTML); o.vrai=!!(firebase.SDK_VERSION); S.products[0].name='MODIFIÉ'; await save(); return o; }""")
        chk("Cadre isolé : origine séparée, mémoire de l'appareil et réseau refusés, aucune clé de base dans la page", v["origine"] == "null" and iso == {"ls": "refusé", "net": "refusé", "cle": False, "vrai": False}, [v["origine"], iso])
        await g.click("[data-s=fermer]"); chk("Fermer Gestion : la partie n'a pas changé", await E("SIMU.G.st.P[0].n") == "Gobelet carton 25 cl" and await g.locator(".ges").count() == 0)
        cles = await E("Object.keys(localStorage).sort()"); chk("Sur l'appareil : seulement la partie, rien de Gestion touché", set(cles) <= {"temoin", "distrivia-simulateur", "distrivia-simulateur-parties", "distrivia-assistant-auto", "reelle:distrivia-assistant-auto"} and await E("localStorage.temoin") == "intact", cles)
        chk("Aucune requête vers Firebase ni Google API", not [u for u in req if re.search(r"firebase(?!js)|firestore|identitytoolkit|gstatic\.com/firebasejs", u) and "fakefb" not in u and "x" != u[-1]], [u for u in req if "fire" in u][:4])
        # ----- bilan -----
        await saute(g, 90); await g.wait_for_selector("#ba-t"); await g.wait_for_function("!/Calcul|joués/.test(document.querySelector('#ba-t').textContent)", timeout=60000); t = await g.inner_text("main"); await shot("bilan")
        chk("Bilan : résultat, autres décisions et argent nécessaire", "D'où vient le résultat" in t and "sur 60" in t and await g.locator("#sin li b").count() > 1 and "NaN" not in t and "undefined" not in t, t[:400])
        f, v, m = await gestion(); d = [k for k in m if m[k] != v[k]]; chk("Dernier jour : Gestion donne encore les mêmes chiffres", not d and v["refus"] == 0, {k: [v[k], m[k]] for k in d}); await g.click("[data-s=fermer]")
        await g.click("[data-s=encore]"); chk("Refaire la même partie : mêmes clients", await E("SIMU.G.st.j===0 && SIMU.G.cfg.graine===3"), await E("SIMU.G.cfg.graine"))
        # ----- depuis Gestion, avec ses produits -----
        p = await c.new_page(); log.attach(p, "gestion"); await p.goto(url("gestion")); await owner_login(p)
        if await p.locator("#su-name").count():
            for s, x in [("#su-name", "Ablaye"), ("#su-login", "ablaye"), ("#su-pass", "test1234"), ("#su-pass2", "test1234")]: await p.fill(s, x)
            await p.click("#su-go"); await p.wait_for_timeout(1500)
        await p.evaluate("()=>{ [['Gobelet test','Gobelets',95,60],['Papier test','Bureautique',17000,0],['Savon test','Hygiène & entretien',13000,8000]].forEach(([name,family,price,cost])=>S.products.push({id:nid(),name,family,price,cost,stock:0,alert:0,unit:'pièce',phone:'secret'})); tab='pilotage'; render(); }"); await p.click("[data-pil='simuler:']"); await p.wait_for_selector("#c-prod")
        t = await p.inner_text("form"); k = await p.evaluate("Object.keys(sessionStorage).filter(k=>/simulateur-produits/.test(k)).map(k=>Object.keys(JSON.parse(sessionStorage[k])[0]).join())"); chk("Ouvert depuis Pilotage : ses produits proposés, noms, prix et coûts seulement", "Mes 3 produits de Gestion" in t and "1 coût supposé" in t.replace("\u00a0", " ") and k == ["n,f,p,c"], [t, k])
        await p.select_option("#c-prod", "1"); await p.click("button[type=submit]"); await p.click("[data-s=pause]"); t = await p.inner_text("#ges"); chk("Un produit vendu à la pièce passe en lots", "Gobelet test (lot de 100)" in t, t[:300]); chk("Partie avec les vrais coûts : gardée par l'onglet, pas par l'appareil", await p.evaluate("()=>!/Gobelet test/.test(JSON.stringify(localStorage['distrivia-simulateur']||'')) && /Gobelet test/.test(sessionStorage['distrivia-simulateur'])"))
        # ----- largeurs et thème sombre -----
        large = []
        for w, h in [(360, 740), (768, 1000), (1440, 900)]:
            n = await c.new_page(); log.attach(n, str(w)); await n.set_viewport_size({"width": w, "height": h}); await n.goto(U)
            if w == 768: await n.evaluate("document.documentElement.setAttribute('data-theme','dark')")
            async def deb(): return await n.evaluate("()=>document.documentElement.scrollWidth>innerWidth+1 || [...document.querySelectorAll('main *,.carte *')].some(e=>{ const r=e.getBoundingClientRect(); return r.width && r.right>innerWidth+1 && !e.closest('.ciel svg,.cam,.ob,.tw,.sc-decor') && getComputedStyle(e).position!=='absolute'; })")
            z = [await deb()]; await shot(f"depart-{w}", n); await n.evaluate("()=>{ Math.random=()=>.00003; }"); await n.click("button[type=submit]"); await n.click("[data-s=saut]"); await n.wait_for_selector(".carte"); z.append(await deb())
            if SHOTS: await n.screenshot(path=os.path.join(SHOTS, f"decision-{w}.png"))
            await saute(n, 40); z.append(await deb()); await shot(f"partie-{w}", n); await saute(n, 90); await n.wait_for_selector("#ba-t"); await n.wait_for_timeout(300); z.append(await deb()); await shot(f"bilan-{w}", n); large.append((w, z))
            if w == 360: petits = await n.evaluate("()=>[...document.querySelectorAll('button,a,summary')].filter(e=>{ const r=e.getBoundingClientRect(); return r.width && r.height<40 && e.tagName!=='SUMMARY'; }).map(e=>e.textContent)")
            await n.close()
        chk("Aucun débordement à 360, 768 et 1440 px", not any(any(z) for _, z in large), large); chk("Boutons assez grands sur téléphone", not petits, petits)
        err = [x for x in log.items if x[1] == "pageerror" or "error" in x[1] and "Failed to load resource" not in x[2] and "Content Security Policy" not in x[2]]; chk("Aucune erreur JavaScript", not err, err[:3]); await b.close()
    ko = [n for n, ok in R if not ok]; print(f"\n{len(R)-len(ko)}/{len(R)} contrôles réussis"); sys.exit(1 if ko else 0)
asyncio.run(main())
