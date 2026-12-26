"""Chantier 4, étape 4 : demandes du site et tâches de l'équipe. Après une première ouverture, seuls les documents récents ou à traiter
sont relus ; l'écran reçoit toujours la liste entière, égale au serveur après des opérations au hasard. Faux Firebase."""
import asyncio, sys, os, json, random
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from harness import *
R = []; rnd = random.Random(int(os.environ.get("GRAINE", "75")))
def chk(n, ok, d=""): R.append((n, bool(ok))); print("OK  " if ok else "FAIL", n, "" if ok else d, flush=True)
FS = "JSON.parse(localStorage.getItem('__fakefs__'))"
SEED = """()=>{ const J=n=>new Date(Date.now()-n*864e5).toISOString(), f=%s;
  f.portal_orders={}; f.portal_payproofs={}; f.portal_threads={}; f.ws_tasks={}; f.ws_attendance={};
  for(let i=0;i<300;i++) f.portal_orders['w'+i]={ id:'w'+i, ref:'WEB-'+i, client_name:'Client '+i, items:[], status:i%%60===0?'new':'rejected', created:J(400-i*400/300) };
  for(let i=0;i<120;i++) f.portal_payproofs['p'+i]={ id:'p'+i, client_name:'C'+i, orderNum:'CMD-1', amount:100, method:'Wave', status:i===3?'submitted':'validated', created:J(400-i*3), image:'data:,' };
  for(let i=0;i<80;i++) f.portal_threads['t'+i]={ party_name:'P'+i, messages:[], status:'open', updated:J(300-i*3), created:J(300), unreadForAdmin:i===5 };
  for(let i=0;i<200;i++) f.ws_tasks['k'+i]={ id:'k'+i, title:'Tâche '+i, status:i%%50===0?'todo':'done', assignee:1, creator:1, created:J(300-i) };
  for(let i=0;i<150;i++) f.ws_attendance['a'+i]={ id:'a'+i, userId:1, name:'Ablaye', date:J(200-i).slice(0,10), in:J(200-i), out:J(200-i) };
  localStorage.setItem('__fakefs__', JSON.stringify(f)); }""" % FS
LUS = "()=>Object.assign({}, window.__fsLus)"
EG = lambda v, c: "()=>{ const T=l=>JSON.stringify(l.map(x=>{ const c=Object.assign({},x); delete c._id; return [x._id, Object.keys(c).sort().map(k=>[k,c[k]])]; }).sort((a,b)=>a[0]<b[0]?-1:1)); const f=" + FS + "." + c + "; return T(" + v + ")===T(Object.entries(f).map(([id,d])=>Object.assign({_id:id},d))); }"

async def main():
    serve(); log = Log()
    async with async_playwright() as pw:
        b, ctx = await new_ctx(pw, un_processus=True)
        g = await ctx.new_page(); await g.goto(url("gestion")); await owner_login(g); await g.wait_for_selector("#su-name")
        for k, v in (("name", "Ablaye"), ("login", "ablaye"), ("pass", "test1234"), ("pass2", "test1234")): await g.fill("#su-" + k, v)
        await g.click("#su-go"); await until(lambda: g.evaluate("()=>!!(session&&me()&&navCur)")); await g.wait_for_timeout(1500); await g.evaluate(SEED); await g.evaluate("()=>ECOUTE.oublier()"); await g.close()      # demandes antidatées : la copie faite avant elles est retirée
        async def gestion():
            p = await ctx.new_page(); log.attach(p, "gestion"); await p.goto(url("gestion")); await owner_login(p); await until(lambda: p.evaluate("()=>typeof me==='function' && !!me() && webOrders.length>0"), 9000); await p.wait_for_timeout(700); return p
        async def workspace():
            w = await ctx.new_page(); log.attach(w, "workspace"); await w.goto(url("workspace"))
            if await w.locator("#lg-login").count():
                await w.fill("#lg-login", OWNER); await w.fill("#lg-pass", "proprio123"); await w.click("#lg-go")
            await until(lambda: w.evaluate("()=>!!session && wsTasks.length>0"), 9000); await w.wait_for_timeout(700); return w
        G = [("webOrders", "portal_orders"), ("webPayProofs", "portal_payproofs"), ("webThreads", "portal_threads")]; W = [("wsTasks", "ws_tasks"), ("wsAttendance", "ws_attendance"), ("webOrdersW", "portal_orders")]
        async def egaux(p, L, t=6000): return [c for v, c in L if not await until(lambda v=v, c=c: p.evaluate(EG(v, c)), t)]
        p = await gestion(); e = await egaux(p, G); l1 = await p.evaluate(LUS); chk("Gestion, première ouverture : tout est lu, comme avant", not e and l1["portal_orders"] >= 300 and l1["portal_payproofs"] >= 120, (e, l1)); await p.close()
        p = await gestion(); e = await egaux(p, G); l2 = await p.evaluate(LUS)
        chk("Gestion, ouverture suivante : liste entière", not e, e); chk("… avec dix fois moins de lectures", l2["portal_orders"] <= 35 and l2["portal_payproofs"] <= 12 and l2["portal_threads"] <= 12, (l1, l2))
        w = await workspace(); e = await egaux(w, W); k1 = await w.evaluate(LUS); await w.close(); w = await workspace(); e2 = await egaux(w, W); k2 = await w.evaluate(LUS)
        chk("Workspace : liste entière aux deux ouvertures", not e and not e2, (e, e2)); chk("… et beaucoup moins de lectures", k2["ws_tasks"] <= k1["ws_tasks"] / 4 and k2["ws_attendance"] <= k1["ws_attendance"] / 3, (k1, k2))
        # une vieille demande à traiter, traitée par un autre poste pendant que Gestion est fermée puis ouverte
        await p.close(); await w.evaluate("async()=>{ await fdb.collection('portal_orders').doc('w0').update({ status:'rejected', rejectReason:'essai' }); await fdb.collection('portal_orders').doc('w60').delete(); }")
        p = await gestion(); e = await egaux(p, G); vus = await p.evaluate("()=>[(webOrders.find(o=>o._id==='w0')||{}).status, webOrders.some(o=>o._id==='w60')]"); chk("Vieille demande traitée ou supprimée ailleurs, Gestion fermée", not e and vus == ["rejected", False], (e, vus))
        await w.evaluate("async()=>{ await fdb.collection('portal_orders').doc('w120').update({ status:'rejected' }); }"); chk("… et Gestion ouverte", await until(lambda: p.evaluate("()=>(webOrders.find(o=>o._id==='w120')||{}).status==='rejected'"), 4000) and not await egaux(p, G))
        await w.evaluate("async()=>{ await fdb.collection('portal_threads').doc('t2').update({ unreadForAdmin:true, updated:nowISO(), lastText:'Bonjour' }); }"); chk("Ancienne conversation relancée : visible aussitôt", await until(lambda: p.evaluate("()=>webThreads.find(t=>t._id==='t2').unreadForAdmin===true"), 4000))
        # au hasard : créer, traiter, supprimer les récentes ou celles à traiter ; écrans ouverts, fermés, rouverts
        ecarts = []
        for tour in range(24):
            a = rnd.choice(["creer", "traiter", "tache", "finir", "rouvrir", "suppr"]); i = rnd.randrange(10**6)
            await w.evaluate("""async([a,i])=>{ const c=fdb.collection('portal_orders'), k=fdb.collection('ws_tasks'), f=%s, O=Object.values(f.portal_orders).filter(o=>o.status==='new'), T=Object.values(f.ws_tasks).filter(t=>t.status!=='done');
              if(a==='creer') await c.doc('n'+i).set({ id:'n'+i, ref:'WEB-N'+i, items:[], status:'new', created:nowISO() }); if(a==='traiter' && O.length) await c.doc(O[i%%O.length].id).update({ status:'rejected', rejectReason:'r'+i }); if(a==='suppr' && O.length) await c.doc(O[i%%O.length].id).delete();
              if(a==='tache') await k.doc('m'+i).set({ id:'m'+i, title:'T'+i, status:'todo', assignee:1, creator:1, created:nowISO() }); if(a==='finir' && T.length) await k.doc(T[i%%T.length].id).update({ status:'done' }); if(a==='rouvrir') await k.doc('k'+(i%%200)).update({ status:'doing' }); }""" % FS, [a, i])
            if tour % 8 == 5: await p.close(); p = await gestion()
            if tour % 8 == 7: await w.close(); w = await workspace()
            for nom, q, L in (("Gestion", p, G), ("Workspace", w, W)):
                e = await egaux(q, L, 4000)
                if e: ecarts.append((tour, a, nom, e))
        chk("24 opérations au hasard, écrans fermés et rouverts : listes égales au serveur", not ecarts, ecarts[:4])
        # copie d'un autre compte, trop vieille, illisible
        for nom, js in (("d'un autre compte", "c.uid='autre'"), ("de plus de 7 jours", "c.le-=8*864e5"), ("abîmée", "c.docs='x'")):
            await p.evaluate("async()=>new Promise((ok,ko)=>{ const r=indexedDB.open('distrivia-ecoute',1); r.onsuccess=()=>{ const t=r.result.transaction('copies','readwrite'), s=t.objectStore('copies'), q=s.get('portal_orders'); q.onsuccess=()=>{ const c=q.result; " + js + "; s.put(c,'portal_orders'); }; t.oncomplete=()=>{ r.result.close(); ok(); }; t.onerror=ko; }; r.onerror=ko; })")
            await p.close(); p = await gestion(); e = await egaux(p, G); l = await p.evaluate(LUS); chk(f"Copie {nom} : tout est relu", not e and l["portal_orders"] >= 250, (e, l))
        await w.evaluate("()=>logout()"); await w.wait_for_timeout(500); n = await w.evaluate("()=>new Promise(ok=>{ const r=indexedDB.open('distrivia-ecoute',1); r.onsuccess=()=>{ const q=r.result.transaction('copies').objectStore('copies').count(); q.onsuccess=()=>ok(q.result); }; })"); chk("Workspace, déconnexion : copie effacée", n == 0, n)
        await b.close()
    err = [x for x in log.items if x[1] == "pageerror"]; chk("Aucune erreur dans les pages", not err, err[:3])
    ko = [n for n, ok in R if not ok]; print(f"\n{len(R)-len(ko)}/{len(R)}"); sys.exit(1 if ko else 0)
asyncio.run(main())
