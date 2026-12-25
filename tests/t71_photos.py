"""Chantier 4, étape 2 : photos des produits rangées à part. Une fiche ne porte qu'un repère ; l'image est un document public
lu une seule fois par appareil. Anciennes photos sorties de la base, ajout avec et sans réseau, envoi repris, refus du
serveur, Portail, fichier du catalogue vers la vraie base. Faux Firebase : aucune donnée réelle."""
import asyncio, sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from harness import *
R = []
def chk(n, ok, d=""): R.append((n, bool(ok))); print("OK  " if ok else "FAIL", n, ("" if ok else d))
FS = "()=>JSON.parse(localStorage.getItem('__fakefs__'))"
# vraie image JPEG d'environ 40 Ko (du bruit, donc peu compressible)
JPEG = """n=>{ const c=document.createElement('canvas'); c.width=c.height=220; const x=c.getContext('2d'), d=x.createImageData(220,220); let s=n*7919+1;
  for(let i=0;i<d.data.length;i++){ s=(s*1103515245+12345)&0x7fffffff; d.data[i]=i%4===3?255:s>>16&255; } x.putImageData(d,0,0); return c.toDataURL('image/jpeg',.72); }"""
VISIBLE = "sel=>{ const i=document.querySelector(sel); return !!i && i.complete && i.naturalWidth>1; }"

def photos(fs): return {k: v for k, v in fs.get("portal_public", {}).items() if k.startswith("photo-")}
def fiches(fs): return [p for k, v in fs["erp_shards"].items() if k.startswith("products.") for p in json.loads(v["items"])]

async def main():
    serve(); log = Log()
    async with async_playwright() as pw:
        b, ctx = await new_ctx(pw)
        async def gestion():
            g = await ctx.new_page(); log.attach(g, "gestion"); await g.goto(url("gestion")); return g
        g = await gestion(); await owner_login(g)
        await g.fill("#su-name", "Ablaye"); await g.fill("#su-login", "ablaye"); await g.fill("#su-pass", "test1234"); await g.fill("#su-pass2", "test1234"); await g.click("#su-go")
        await g.wait_for_selector('[data-tab="orders"]')
        # ---------- anciennes photos : 40, écrites dans les fiches ----------
        await g.evaluate("""async()=>{ const J=%s; for(let i=0;i<41;i++) S.products.push({id:nid(),name:'Article '+i,family:'Restauration & take-away',price:1000+i,cost:600,stock:0,alert:1,img:i<40?J(i):'https://exemple.test/x.jpg'}); await save(); }""" % JPEG)
        avant = await g.evaluate(FS); poids = len(json.dumps(avant["erp_shards"]))
        # le serveur refuse les photos : rien ne doit sortir des fiches
        await g.evaluate("async()=>{ window.__sd=FB.setDoc; FB.setDoc=async(c,i,d)=>i.startsWith('photo-')?false:__sd.call(FB,c,i,d); await photosAPart(); }")
        chk("Envoi refusé : la photo reste dans la fiche", await g.evaluate("()=>S.products.filter(p=>/^data:/.test(p.img)).length") == 40)
        await g.evaluate("async()=>{ FB.setDoc=window.__sd; await photosAPart(); await publishPublicCatalog(true); }")
        fs = await g.evaluate(FS); P = fiches(fs)
        chk("Anciennes photos sorties des fiches", sum(p["img"].startswith("photo:") for p in P) == 40 and len(photos(fs)) == 40, len(photos(fs)))
        chk("Chaque repère a son image, identique à l'original", all(photos(fs)["photo-" + p["img"][6:]]["image"] == next(q["img"] for q in fiches(avant) if q["id"] == p["id"]) for p in P if p["img"].startswith("photo:")))
        chk("Un lien vers une image reste un lien", [p["img"] for p in P if p["name"] == "Article 40"] == ["https://exemple.test/x.jpg"])
        apres, cat = len(json.dumps(fs["erp_shards"])), len(json.dumps(fs["portal_public"]["catalog"]))
        chk(f"Base et catalogue légers ({poids//1024} Ko → {apres//1024} Ko ; catalogue {cat//1024} Ko)", apres < poids / 10 and cat < 40000)
        n = await g.evaluate("async()=>{ const r=_base.rev; await photosAPart(); return _base.rev-r; }"); chk("Une seule fois : rien à refaire ensuite", n == 0, n)
        # ---------- affichage dans Gestion ----------
        await g.evaluate("()=>{ tab='products'; render(); }"); await g.wait_for_timeout(500)
        chk("Gestion : la liste montre la photo", await g.evaluate(VISIBLE, "[data-pdetail] , td img"))
        # ---------- nouvelle photo choisie par l'employé, sans réseau ----------
        octets = await g.evaluate("()=>{ const u=(%s)(99); return [...atob(u.split(',')[1])].map(c=>c.charCodeAt(0)); }" % JPEG)
        await g.evaluate("()=>__reseau(false)")
        async with g.expect_file_chooser() as fc: await g.locator("[data-pimg]").first.click()
        await (await fc.value).set_files({"name": "a.jpg", "mimeType": "image/jpeg", "buffer": bytes(octets)}); await g.wait_for_timeout(1500)
        ref = await g.evaluate("()=>{ const id=+document.querySelector('[data-pimg]').dataset.pimg; return S.products.find(p=>p.id===id).img; }")
        fs = await g.evaluate(FS)
        chk("Sans réseau : la photo est gardée sur l'appareil et déjà affichée", ref.startswith("photo:") and "photo-" + ref[6:] not in photos(fs) and await g.evaluate("r=>/^data:image/.test(PHOTOS.src(r))", ref))
        await g.close(); g = await gestion(); await g.wait_for_timeout(1500)
        await g.evaluate("()=>__reseau(true)")
        chk("Appareil rouvert, réseau revenu : elle part toute seule", await until(lambda: g.evaluate("r=>!!JSON.parse(localStorage.getItem('__fakefs__')).portal_public['photo-'+r.slice(6)]", ref), 8000))
        chk("… et la file d'envoi se vide", await until(lambda: g.evaluate("()=>PHOTOS.envoyer().then(n=>n===0)"), 5000))
        # ---------- appareil sans mémoire : la photo doit arriver au serveur, sinon refus ----------
        r = await g.evaluate("""async()=>{ const J=%s, o=IDBDatabase.prototype.transaction, sd=FB.setDoc; IDBDatabase.prototype.transaction=function(){ throw new Error('plein'); }; const out=[];
          try{ out.push(await PHOTOS.ranger(J(200))); }catch(e){ out.push('refus'); }
          FB.setDoc=async()=>false; try{ out.push(await PHOTOS.ranger(J(201))); }catch(e){ out.push('refus'); }
          FB.setDoc=sd; IDBDatabase.prototype.transaction=o; return out; }""" % JPEG)
        chk("Appareil sans mémoire : envoyée tout de suite, ou refusée ; jamais un repère vide", r[0].startswith("photo:") and r[1] == "refus", r)
        # ---------- catalogue public refusé : on réessaie ----------
        n = await g.evaluate("""async()=>{ const sd=FB.setDoc; let n=0; FB.setDoc=async(c,i)=>{ if(i==='catalog') n++; return false; }; S.products[0].name='Renommé'; await publishPublicCatalog(); await publishPublicCatalog(); FB.setDoc=sd; await publishPublicCatalog(); return [n, JSON.parse(localStorage.getItem('__fakefs__')).portal_public.catalog.products[0].name]; }""")
        chk("Catalogue refusé par le serveur : réessayé, plus d'échec silencieux", n == [2, "Renommé"], n)
        # ---------- fichier du catalogue : il emporte les images, ou rien ----------
        r = await g.evaluate("""async()=>{ const o=URL.createObjectURL, n=DISTRIVIA_BASE.nom, t=window.toast; let blob=null, dit=[]; URL.createObjectURL=b=>{ blob=b; return o.call(URL,b); };
          const boite=document.createElement('div'); DISTRIVIA_BASE.nom='essais'; boite.innerHTML=CATB.panneau(); document.body.append(boite); CATB.brancher();
          const s=PHOTOS.donnees; PHOTOS.donnees=async()=>{ throw new Error('réseau'); }; await el('cb-sortir').onclick(); const rien=blob===null; PHOTOS.donnees=s;
          await el('cb-sortir').onclick(); DISTRIVIA_BASE.nom=n; boite.remove(); URL.createObjectURL=o; return [rien, JSON.parse(await blob.text())]; }""")
        chk("Fichier pour la vraie base : images comprises, aucun repère ; rien si une photo est illisible", r[0] and sum((p.get("img") or "").startswith("data:image/jpeg") for p in r[1]["produits"]) == 40 and "photo:" not in json.dumps(r[1]))
        # ---------- Portail ----------
        p = await ctx.new_page(); log.attach(p, "portail"); await p.goto(url("portail")); await p.evaluate("()=>new Promise(k=>{ const r=indexedDB.deleteDatabase('distrivia-photos'); r.onsuccess=r.onerror=r.onblocked=()=>k(); })")
        await g.close(); await p.close(); p = await ctx.new_page(); log.attach(p, "portail"); await p.goto(url("portail"))
        await until(lambda: p.evaluate("()=>typeof catalogProducts!=='undefined' && catalogProducts.length>0"))
        await p.evaluate("()=>{ window.__fsLus={}; go('catalog'); }"); await p.wait_for_timeout(1200)
        chk("Portail : photo affichée", await p.evaluate("()=>[...document.querySelectorAll('.prod-photo img')].some(i=>/^data:image.jpeg/.test(i.src)&&i.naturalWidth>1)"))
        cartes = await p.evaluate("()=>document.querySelectorAll('.prod-photo img').length")
        vues = await p.evaluate("()=>[...document.querySelectorAll('.prod-photo img')].filter(i=>/^data:image.jpeg/.test(i.src)).length")
        chk(f"Portail : seules les photos proches de l'écran sont lues ({vues} sur {cartes})", 0 < vues < cartes)
        await p.evaluate("()=>window.scrollTo(0, document.body.scrollHeight)"); await p.wait_for_timeout(900)
        chk("Portail : les autres arrivent en descendant", await p.evaluate("()=>[...document.querySelectorAll('.prod-photo img')].filter(i=>/^data:image.jpeg/.test(i.src)).length") > vues)
        await p.evaluate("()=>{ window.scrollTo(0,0); }"); await p.close()
        p = await ctx.new_page(); log.attach(p, "portail"); await p.goto(url("portail")); await until(lambda: p.evaluate("()=>catalogProducts.length>0"))
        await p.evaluate("()=>{ const c=fdb.collection.bind(fdb); window.__n=0; fdb.collection=n=>{ const q=c(n); if(n==='portal_public'){ const o=q.doc.bind(q); q.doc=i=>{ if(i.startsWith('photo-')) window.__n++; return o(i); }; } return q; }; go('catalog'); }"); await p.wait_for_timeout(1000)
        chk("Portail rouvert : photos de l'appareil, aucune relue", await p.evaluate("()=>window.__n") == 0 and await p.evaluate("()=>[...document.querySelectorAll('.prod-photo img')].some(i=>/^data:image.jpeg/.test(i.src))"))
        # contenu douteux : jamais injecté
        x = await p.evaluate("""async()=>{ const h='ab'.repeat(20); const f=JSON.parse(localStorage.getItem('__fakefs__')); f.portal_public['photo-'+h]={image:'javascript:alert(1)'}; localStorage.setItem('__fakefs__',JSON.stringify(f)); return [await PHOTOS.donnees('photo:'+h), PHOTOS.src('photo:'+h).slice(0,14), PHOTOS.estRepere('photo:x" onerror="')]; }""")
        chk("Contenu qui n'est pas une image : ignoré", x == [None, "data:image/gif", False], x)
        await b.close()
    err = [x for x in log.items if x[1] == "pageerror"]; chk("Aucune erreur dans les pages", not err, err[:3])
    ko = [n for n, ok in R if not ok]; print(f"\n{len(R)-len(ko)}/{len(R)}"); sys.exit(1 if ko else 0)
asyncio.run(main())
