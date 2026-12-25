"""Chantier 4, étape 1 — ne lire que les nouveautés :
- Gestion et Workspace ne demandent que les blocs écrits depuis leur dernière lecture, et affichent la même base qu'une lecture entière ;
- cas pièges : fusion entre deux postes, bloc supprimé, copie ancienne, incomplète, d'un autre compte ou de plus de 7 jours, réseau coupé ;
- suite d'opérations au hasard sur deux postes et le Workspace, avec fermetures : toujours identique au serveur.
Base isolée (faux Firebase) ; les lectures sont comptées comme Firestore les facture."""
import asyncio, sys, os, json, random
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from harness import *
R = []
def chk(n, ok, d=""): R.append((n, bool(ok))); print("OK  " if ok else "FAIL", n, d if not ok or isinstance(d, str) and d.startswith("(") else "")
SECT = "['orders','clients','products','suppliers','purchases','expenses','quotes','cashMoves','stockMoves']"
SEED = """async()=>{ for(let i=0;i<60;i++) S.products.push({id:nid(),name:'Produit '+i,family:'Hygiène',price:1000,cost:600,stock:0,__seed:500,alert:5});
  for(let i=0;i<120;i++) S.clients.push({id:nid(),matricule:nextMatricule(),name:'Client '+i,dial:'+221',local:'7700'+i,zone:'Médina',tier:'detail',remise:0,customPrices:{},points:0,created:today()});
  for(let i=0;i<900;i++) S.orders.push({id:nid(),num:'CMD-'+String(S.orderSeq++).padStart(4,'0'),date:'2026-11-01',clientId:S.clients[i%120].id,payMode:'credit',lines:[{productId:S.products[i%60].id,qty:1,price:1000}],status:'pending',delivered:false,payments:[],createdBy:'Essai'});
  __seedStock(); S.settings.stockMovesInit=today(); if(!await save()) throw new Error('jeu refusé : '+JSON.stringify(window.__serverRefusal||window.__saveFail));
  // base qui a déjà vécu : révision 500, blocs écrits à des moments différents
  const f=JSON.parse(localStorage.getItem('__fakefs__')); let n=0; Object.values(f.erp_shards).forEach(b=>{ b.rev=1+(n++*7)%450; }); f.erp.meta.rev=500; localStorage.setItem('__fakefs__',JSON.stringify(f)); return Object.keys(f.erp_shards).length; }"""
# ce que contient réellement le serveur, et ce que montre un écran
VRAI = "()=>{ const f=JSON.parse(localStorage.getItem('__fakefs__')), o={}; " + SECT + ".forEach(s=>o[s]=[]); Object.entries(f.erp_shards).forEach(([k,b])=>{ const s=k.split('.')[0]; if(o[s]) o[s].push(...JSON.parse(b.items)); }); Object.values(o).forEach(l=>l.sort((a,b)=>a.id-b.id)); return JSON.stringify(o); }"
VU = lambda v: "()=>{ const o={}; " + SECT + ".forEach(s=>o[s]=(" + v + "[s]||[]).slice().sort((a,b)=>a.id-b.id)); return JSON.stringify(o); }"
LUS = "()=>window.__fsLus.erp_shards||0"
CACHE = "async()=>JSON.parse(await localStore.get(KEY_CACHE))"

async def egal(p, v="S", t=9000):
    async def f(): return (await p.evaluate(VU(v))) == (await p.evaluate(VRAI))
    return await until(f, t)

async def main():
    serve(); log = Log()
    async with async_playwright() as pw:
        b, ctx = await new_ctx(pw, un_processus=True)
        await ctx.add_init_script("window.__calme=()=>{ publishPortalInvoices=function(){}; publishPublicCatalog=async function(){}; syncWebOrderStatuses=function(){}; };")
        async def gestion(poste="1"):
            # chaque poste garde sa propre copie locale, comme deux appareils (le serveur simulé, lui, est commun)
            g = await ctx.new_page(); await g.add_init_script("(()=>{ const o=IDBFactory.prototype.open; IDBFactory.prototype.open=function(n,...x){ return o.call(this, n+'#" + poste + "', ...x); }; })()")
            log.attach(g, "gestion"); await g.goto(url("gestion")); await owner_login(g)
            await until(lambda: g.evaluate("()=>typeof me==='function' && !!me()"), 9000); await g.evaluate("()=>__calme()"); await g.wait_for_timeout(700); return g
        g = await ctx.new_page(); log.attach(g, "gestion"); await g.goto(url("gestion")); await owner_login(g)
        await g.fill("#su-name", "Ablaye"); await g.fill("#su-login", "ablaye"); await g.fill("#su-pass", "test1234"); await g.fill("#su-pass2", "test1234"); await g.click("#su-go"); await g.wait_for_timeout(1500)
        await g.evaluate("()=>__calme()"); total = await g.evaluate(SEED); await g.close()

        # ---------- Gestion : ouvertures ----------
        # la copie de cet appareil s'arrête avant la révision 500 : elle se met à jour, puis les ouvertures suivantes ne lisent presque rien
        g = await gestion()
        chk("Ouverture : base identique au serveur", await egal(g)); await g.wait_for_timeout(500); await g.close()
        g = await gestion(); n = await g.evaluate(LUS)
        chk("Nouvelle ouverture sans nouveauté : aucun bloc relu", n <= 2 and await egal(g), f"({n} document(s) lus pour {total} blocs)")
        a = await gestion("2")
        await a.evaluate("async()=>{ S.clients[3].zone='Almadies'; await save(); }")
        n0 = await g.evaluate(LUS); chk("Poste ouvert : la modification d'un autre poste arrive", await until(lambda: g.evaluate("()=>S.clients[3].zone==='Almadies'"), 5000) and await egal(g))
        await g.wait_for_timeout(500); await g.close(); g = await gestion(); n = await g.evaluate(LUS)
        chk("Ouverture après une modification ailleurs : seuls les blocs récents sont lus", n <= 6 and await egal(g), f"({n} document(s))")

        # ---------- piège : la fusion porte la nouvelle révision sans contenir ce que l'autre poste a écrit dans un autre bloc ----------
        await g.evaluate("()=>StoreV2.listen(()=>{}, ()=>_base)")                      # plus de mise à jour en direct sur ce poste
        await a.evaluate("async()=>{ S.clients[100].zone='Ngor'; await save(); }")
        await g.evaluate("async()=>{ S.orders[10].note='vu ici'; await save(); }")
        c = await g.evaluate("()=>({rev:_base.rev, sur:_base.sur, zone:S.clients[100].zone})")
        chk("Fusion : la copie se déclare incomplète au lieu de prétendre être à jour", c["zone"] != "Ngor" and c["sur"] < c["rev"], json.dumps(c))
        for i in range(25): await a.evaluate("async(i)=>{ S.orders[500+i].note='n'+i; await save(); }", i)   # au-delà de la marge
        await g.evaluate("async()=>{ S.orders[11].note='vu ici aussi'; await save(); }")
        await g.wait_for_timeout(600); await g.close(); g = await gestion()
        chk("Fusion puis réouverture : la modification de l'autre poste n'est pas perdue de vue", await g.evaluate("()=>S.clients[100].zone")=="Ngor" and await egal(g))
        chk("Copie de nouveau complète après mise à jour", await until(lambda: g.evaluate("()=>_base.sur===_base.rev"), 4000))

        # ---------- formulaire ouvert pendant une mise à jour, puis enregistrement ----------
        await g.evaluate("()=>openModal('<h3>Saisie</h3><input id=zz>')")
        await a.evaluate("async()=>{ S.clients[60].zone='Yoff'; await save(); }"); await g.wait_for_timeout(900)
        await g.evaluate("async()=>{ S.orders[12].note='pendant la saisie'; await save(); }")
        await g.wait_for_timeout(500); await g.close(); g = await gestion(); chk("Saisie en cours pendant une mise à jour : rien ne manque à la réouverture", await egal(g))

        # ---------- bloc supprimé pendant que le poste est fermé ----------
        await g.wait_for_timeout(500); await g.close()
        k = await a.evaluate("async()=>{ const x=S.orders[S.orders.length-1], b=Math.floor(x.id/50); S.orders=S.orders.filter(o=>Math.floor(o.id/50)!==b); await save(); return 'orders.'+b; }")
        g = await gestion()
        chk("Bloc supprimé ailleurs : il disparaît aussi de la copie", k not in await g.evaluate("()=>Object.keys(JSON.parse(localStorage.getItem('__fakefs__')).erp_shards)") and await egal(g), k)
        k2 = await a.evaluate("async()=>{ const x=S.orders[S.orders.length-1], b=Math.floor(x.id/50); S.orders=S.orders.filter(o=>Math.floor(o.id/50)!==b); await save(); return b; }")
        chk("Bloc supprimé pendant que le poste est ouvert", await egal(g))

        # ---------- copies à ne pas croire ----------
        async def abime(js):
            nonlocal g
            await g.wait_for_timeout(400); await g.close(); x = await gestion(); await x.evaluate("()=>{ StoreV2.listen(()=>{}, ()=>_base); setBase=function(){}; }"); await x.wait_for_timeout(400)
            await x.evaluate("async()=>{ const c=JSON.parse(await localStore.get(KEY_CACHE)); (" + js + ")(c); await localStore.set(KEY_CACHE, JSON.stringify(c)); }"); await x.close()
            g = await gestion(); return await g.evaluate(LUS), await egal(g)
        reel = len(json.loads(await a.evaluate("()=>JSON.stringify(Object.keys(JSON.parse(localStorage.getItem('__fakefs__')).erp_shards))")))
        for nom, js in [("Copie de l'ancienne version de l'application", "c=>{ delete c.sur; delete c.complet; }"), ("Copie de plus de 7 jours", "c=>{ c.complet-=8*864e5; }"),
                        ("Bloc absent de la copie", "c=>{ const s=JSON.parse(c.blob); s.clients=s.clients.slice(80); c.blob=JSON.stringify(s); }"),
                        ("Copie d'une autre entreprise", "c=>{ c.ent='autre'; }"), ("Copie en avance sur le serveur", "c=>{ c.sur+=1000; c.rev+=1000; }")]:
            n, ok = await abime(js); chk(nom + " : toute la base est relue", n >= reel and ok, f"({n} documents lus)")

        # ---------- ouverture sans réseau, puis retour du réseau ----------
        await g.wait_for_timeout(400); await g.evaluate("()=>__reseau(false)"); await a.evaluate("async()=>{ S.clients[61].zone='Ouakam'; await save(); }")
        await g.evaluate("()=>{ S.orders[13].note='sans réseau'; save(); }"); await g.wait_for_timeout(500)
        await g.evaluate("()=>__reseau(true)")
        chk("Retour du réseau : saisie envoyée, nouveautés reçues", await until(lambda: g.evaluate("()=>S.clients[61].zone==='Ouakam'"), 9000) and await egal(g) and await egal(a))

        # ---------- mise à jour reçue pendant l'envoi, ou formulaire ouvert : même révision que notre fusion ----------
        for nom, zone, js in [("pendant l'envoi", "Yoff", "const o=FB.commit; FB.commit=async(...x)=>{ const r=await o(...x), f=await StoreV2.getFull(); _remoteDuringSave={blob:f.blob,rev:f.rev}; FB.commit=o; return r; }; S.orders[2].note='envoi'; await save();"),
                              ("formulaire ouvert", "Ouakam", "S.orders[2].note='formulaire'; await save(); const f=await StoreV2.getFull(); openModal('<p>Formulaire</p>'); pendingRemoteBlob={blob:f.blob,rev:f.rev}; closeModal();")]:
            x = await gestion(); await x.evaluate("()=>StoreV2.listen(()=>{}, ()=>_base)"); await x.wait_for_timeout(400)
            await a.evaluate("async z=>{ S.clients[7].zone=z; await save(); }", zone)
            await x.evaluate("async()=>{ " + js + " }"); v = await x.evaluate("()=>S.clients[7].zone")
            chk("Autre poste, " + nom + " : sa modification s'affiche sans attendre la suivante", v == zone and await egal(x), v); await x.close()

        # ---------- remplacement complet (restauration) ----------
        await g.evaluate("async()=>{ S.orders=S.orders.slice(0,400); await saveForce(); }")
        chk("Restauration : les autres postes suivent", await egal(a) and await egal(g)); await g.wait_for_timeout(400); await g.close(); g = await gestion(); chk("Restauration puis réouverture", await egal(g))

        # ---------- Workspace ----------
        async def ws():
            w = await ctx.new_page(); log.attach(w, "workspace"); await w.goto(url("workspace")); await w.wait_for_timeout(1200)
            if await w.locator("#lg-login").count(): await w.fill("#lg-login", OWNER); await w.fill("#lg-pass", "proprio123"); await w.click("#lg-go")
            await until(lambda: w.evaluate("()=>!!(session && gestionState)"), 9000); await w.wait_for_timeout(600); return w
        blocs = await a.evaluate("()=>Object.keys(JSON.parse(localStorage.getItem('__fakefs__')).erp_shards).length")
        w = await ws(); n = await w.evaluate(LUS)
        chk("Workspace, première ouverture : base lue une seule fois", blocs <= n <= blocs + 3 and await egal(w, "gestionState"), f"({n} documents pour {blocs} blocs)")
        n0 = await w.evaluate(LUS); await a.evaluate("async()=>{ S.clients[5].zone='Fann'; await save(); }")
        ok = await until(lambda: w.evaluate("()=>gestionState.clients[5].zone==='Fann'"), 9000); n = await w.evaluate(LUS) - n0
        chk("Workspace : un enregistrement dans Gestion ne relit que le bloc modifié", ok and n <= 2 and await egal(w, "gestionState"), f"({n} document(s) au lieu de {blocs})")
        await w.close(); w = await ws(); n = await w.evaluate(LUS)
        chk("Workspace, ouverture suivante : la copie de l'appareil suffit", n <= 3 and await egal(w, "gestionState"), f"({n} document(s))")
        await a.evaluate("async()=>{ const x=S.orders[S.orders.length-1], b=Math.floor(x.id/50); S.orders=S.orders.filter(o=>Math.floor(o.id/50)!==b); await save(); }")
        chk("Workspace : un bloc supprimé disparaît", await egal(w, "gestionState"))
        await w.close(); w = await ws(); chk("Workspace : il ne revient pas à la réouverture", await egal(w, "gestionState"))
        TETE = "async()=>{ const d=await new Promise(r=>{ const q=indexedDB.open('distrivia-workspace-base'); q.onsuccess=()=>r(q.result); }); const lire=(s,f)=>new Promise(r=>{ const q=d.transaction(s).objectStore(s)[f](); q.onsuccess=()=>r(q.result); }); const o={blocs:await lire('blocs','count'), tete:(await lire('tete','getAll'))[0]||null}; d.close(); return o; }"
        c = await w.evaluate(TETE); chk("Workspace : la copie porte le compte et la révision", c["blocs"] > 0 and c["tete"]["rev"] == await w.evaluate("()=>gestionRev"), json.dumps(c))
        EDIT = "async(js)=>{ const d=await new Promise(r=>{ const q=indexedDB.open('distrivia-workspace-base'); q.onsuccess=()=>r(q.result); }); await new Promise(r=>{ const t=d.transaction(['tete','blocs'],'readwrite'); t.oncomplete=r; const s=t.objectStore('tete'), q=s.get('tete'); q.onsuccess=()=>{ const x=q.result; if(js==='compte') x.uid='autre'; if(js==='age') x.complet-=8*864e5; if(js==='trou') t.objectStore('blocs').delete('clients.1'); s.put(x,'tete'); }; }); d.close(); }"
        for nom, js in [("d'un autre compte", "compte"), ("de plus de 7 jours", "age"), ("où manque un bloc", "trou")]:
            await w.evaluate(EDIT, js); await w.close(); w = await ws(); n = await w.evaluate(LUS)
            chk("Workspace : copie " + nom + " refusée, base relue", n >= blocs - 12 and await egal(w, "gestionState"), f"({n} documents)")
        await w.evaluate("()=>__reseau(false)"); avant = await w.evaluate(VU("gestionState")); await w.evaluate("()=>loadGestion()")
        chk("Workspace : réseau coupé, les données affichées restent", avant == await w.evaluate(VU("gestionState"))); await w.evaluate("()=>__reseau(true)")

        # ---------- au hasard, avec fermetures ----------
        rnd = random.Random(int(os.environ.get("GRAINE", "20261225"))); P = [g, a]; ecarts = []
        OPS = ["i=>{ S.orders[i%S.orders.length].note='h'+i; }", "i=>{ S.clients[i%S.clients.length].zone='z'+i; }", "i=>{ S.orders.push({id:nid(),uid:uidNeuf(),num:'CMD-'+String(S.orderSeq++).padStart(4,'0'),date:today(),clientId:S.clients[i%S.clients.length].id,payMode:'comptant',lines:[{productId:S.products[0].id,qty:1,price:900}],status:'pending',delivered:false,payments:[]}); }",
               "i=>{ stockMove(S.products[i%S.products.length], -1, 'inventaire', 'x'+i, ''); }", "i=>{ const x=S.orders[i%S.orders.length], b=Math.floor(x.id/50); if(S.orders.length>150) S.orders=S.orders.filter(o=>Math.floor(o.id/50)!==b); }"]
        for tour in range(8):
            for _ in range(6):
                p = rnd.choice(P); await p.evaluate("([f,i])=>{ eval('('+f+')')(i); save(); }", [rnd.choice(OPS), rnd.randrange(10000)])
                if rnd.random() < .5: await p.wait_for_timeout(rnd.randrange(300))
            if tour % 2: 
                i = rnd.randrange(2); await P[i].evaluate("()=>_saveChain"); await P[i].wait_for_timeout(rnd.choice([0, 500])); await P[i].close(); P[i] = await gestion(str(i+1))
            else:
                await w.close(); w = await ws()
            await asyncio.gather(*[p.evaluate("()=>_saveChain") for p in P])
            for nom, p, v in [("poste 1", P[0], "S"), ("poste 2", P[1], "S"), ("Workspace", w, "gestionState")]:
                if not await egal(p, v): ecarts.append((tour, nom))
        chk("48 opérations au hasard, 8 fermetures : les trois écrans restent identiques au serveur", not ecarts, str(ecarts))

        # ---------- déconnexion ----------
        await w.evaluate("()=>logout()"); await w.wait_for_timeout(900); c = await w.evaluate(TETE)
        chk("Workspace : la copie est effacée à la déconnexion", c["blocs"] == 0 and c["tete"] is None, json.dumps(c))
        errs = [x for x in log.items if x[1] == "pageerror" or "blocs manquants" in x[2]]
        chk("Aucune erreur dans les pages", not errs, str(errs[:3])); await b.close()
    print("échecs:", len([1 for _, ok in R if not ok]))
    sys.exit(1 if any(not ok for _, ok in R) else 0)
asyncio.run(main())
