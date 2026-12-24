"""Audit du Design System : mesure les styles CALCULÉS (police, taille, graisse, hauteur, rayon, padding) des
composants réels dans les 3 applications, sur toutes les vues, et les compare à la norme corporate.
Usage : python3 dsaudit.py [desktop|tablet|mobile]  → écrit dsaudit-<vue>.json et affiche les écarts."""
import asyncio, sys, os, json, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from harness import *
VP = {"desktop":(1440,900), "tablet":(1024,1366), "mobile":(390,844)}[sys.argv[1] if len(sys.argv)>1 else "desktop"]
MODE = sys.argv[1] if len(sys.argv)>1 else "desktop"
WS = "home dashboard tasks calendar clients crm deliveries messages team objectives performance wiki expenses leave attendance announcements approvals notifications feed meeting email decisions".split()
PROBE = r"""(tag)=>{
 const vis=e=>{const r=e.getBoundingClientRect(); const cs=getComputedStyle(e); return r.width>0&&r.height>0&&cs.visibility!=='hidden'&&cs.display!=='none';};
 const fam=f=>f.split(',')[0].replace(/["']/g,'').trim();
 const out=[];
 const add=(kind,e,extra)=>{ if(!vis(e)) return; const cs=getComputedStyle(e), r=e.getBoundingClientRect();
   out.push(Object.assign({tag,kind,font:fam(cs.fontFamily),fs:parseFloat(cs.fontSize),fw:+cs.fontWeight,h:Math.round(r.height),rad:parseFloat(cs.borderTopLeftRadius),px:parseFloat(cs.paddingLeft),tt:cs.textTransform,
     sel:(e.id?'#'+e.id:'')+(e.className&&typeof e.className==='string'?'.'+e.className.trim().split(/\s+/).slice(0,3).join('.'):''), txt:(e.innerText||e.value||'').trim().slice(0,30)},extra||{})); };
 document.querySelectorAll('button, a.btn, .btn').forEach(e=>{ if(e.closest('.gside nav, .sb-nav, nav.bottomnav, .mg-tabs, .tabbar, .seg, .rectabs, .cs-subnav, .tabs, .acct-tabs')) return; add('button',e); });
 document.querySelectorAll('input:not([type=checkbox]):not([type=radio]):not([type=file]):not([type=hidden]):not([type=range]), select, textarea').forEach(e=>add(e.tagName==='TEXTAREA'?'textarea':'input',e));
 document.querySelectorAll('label').forEach(e=>add('label',e));
 document.querySelectorAll('th').forEach(e=>add('th',e));
 document.querySelectorAll('td').forEach(e=>{ if(e.colSpan>1) return; add('td',e,{rowh:Math.round(e.parentElement.getBoundingClientRect().height)}); });
 document.querySelectorAll('h1,h2,h3,h4').forEach(e=>add(e.tagName.toLowerCase(),e));
 document.querySelectorAll('.badge').forEach(e=>add('badge',e));
 document.querySelectorAll('.gside nav button, .sidebar nav button, .sidebar .nav-item, .side nav button, aside nav button, aside .navi').forEach(e=>add('navitem',e));
 document.querySelectorAll('.panel, .card, .kpi, .cs-kpi, .modal').forEach(e=>add('surface',e));
 document.querySelectorAll('header, .topbar, .mg-top, .gmain header').forEach(e=>add('topnav',e));
 const p=document.body; add('body',p);
 return out;
}"""

async def main():
    serve()
    rows=[]
    async with async_playwright() as pw:
        b, ctx = await new_ctx(pw, mobile=(MODE=="mobile"))
        g = await ctx.new_page(); await g.set_viewport_size({"width":VP[0],"height":VP[1]})
        await g.goto(url("gestion")); await owner_login(g)
        if await g.locator("#su-name").count():
            await g.fill("#su-name","Ablaye Mbow"); await g.fill("#su-login","admin"); await g.fill("#su-pass","test1234"); await g.fill("#su-pass2","test1234"); await g.click("#su-go"); await g.wait_for_timeout(1200)
        await g.evaluate("""async()=>{ const p={id:nid(),name:'Gobelet carton 8oz',family:'Restauration & take-away',price:5000,cost:3000,stock:0,__seed:9,alert:1}; S.products.push(p);
          const c={id:nid(),matricule:nextMatricule(),name:'Restaurant Teranga',email:'r@t.sn',tier:'detail',remise:0,customPrices:{}}; S.clients.push(c);
          S.orders.push({id:nid(),num:'CMD-'+String(S.orderSeq++).padStart(4,'0'),date:today(),clientId:c.id,payMode:'comptant',lines:[{productId:p.id,qty:2,price:5000}],status:'done',delivered:true,deliveredDate:today(),payments:[{id:nid(),amount:10000,date:today(),method:'Espèces'}]}); __seedStock(); await save(); }""")
        tabs = await g.evaluate("()=>[...new Set([...document.querySelectorAll('[data-tab]')].map(b=>b.dataset.tab))]")
        # accueil mobile : ses tuiles n'ont pas de data-tab, les écrans sont donc nommés ici
        if len(tabs) < 5: tabs = "dash reports monitoring orders quotes weborders messages clients products suppliers logistics cash accounting control marketing hr users settings backup".split()
        for t in tabs:
            try:
                await g.evaluate(f"()=>{{ closeModal&&closeModal(); tab='{t}'; render(); }}"); await g.wait_for_timeout(250)
                rows += await g.evaluate(PROBE, "gestion:"+t)
            except Exception as e: print("gestion", t, e)
        for fn,tg in (("openNewOrder&&openNewOrder()","gestion:modal-order"),("goRecord('client',S.clients[0].id)","gestion:rec-client"),("goRecord('product',S.products[0].id)","gestion:rec-product")):
            try:
                await g.evaluate(f"()=>{{ closeModal&&closeModal(); {fn}; }}"); await g.wait_for_timeout(400); rows += await g.evaluate(PROBE, tg)
            except Exception as e: print(tg, e)
        p = await ctx.new_page(); await p.set_viewport_size({"width":VP[0],"height":VP[1]})
        await p.goto(url("portail")); await p.wait_for_timeout(1500)
        for v in ("home","catalog","services","contact","client-auth"):
            await p.evaluate(f"()=>go('{v}')"); await p.wait_for_timeout(400); rows += await p.evaluate(PROBE, "portail:"+v)
        await p.evaluate("()=>{ go('client-auth'); switchAuth('signup'); }"); await p.wait_for_timeout(300)
        await p.fill("#a-name","Awa"); await p.fill("#a-phone","+221771112233"); await p.fill("#a-email","r@t.sn"); await p.fill("#a-pass","secret12")
        await p.evaluate("()=>doSignup('client')"); await p.wait_for_timeout(1500)
        await p.evaluate("()=>{ window.__fakeVerify('r@t.sn'); return recheckVerified(); }"); await p.wait_for_timeout(800)
        await p.evaluate("()=>go('client')"); await p.wait_for_timeout(800)
        for t in ("home","orders","invoices","new","devis","prices","appointments","claims","profile","notifs"):
            await p.evaluate(f"()=>setTab('{t}')"); await p.wait_for_timeout(900); rows += await p.evaluate(PROBE, "portail:client-"+t)
        w = await ctx.new_page(); await w.set_viewport_size({"width":VP[0],"height":VP[1]})
        await w.goto(url("workspace")); await w.wait_for_timeout(2500)
        if not await w.evaluate("()=>!!session"):
            await w.fill("#lg-login", OWNER); await w.fill("#lg-pass", "proprio123"); await w.click("#lg-go"); await w.wait_for_timeout(1800)
        for v in WS:
            await w.evaluate(f"()=>{{ view='{v}'; render(); }}"); await w.wait_for_timeout(250); rows += await w.evaluate(PROBE, "workspace:"+v)
        ov = {}
        for name,pg in (("gestion",g),("portail",p),("workspace",w)):
            ov[name] = await pg.evaluate("()=>document.documentElement.scrollWidth>window.innerWidth+1")
        await b.close()
    json.dump(rows, open(os.path.join(os.path.dirname(os.path.abspath(__file__)), f"dsaudit-{MODE}.json"),"w"), ensure_ascii=False)
    # Synthèse
    app=lambda r:r["tag"].split(":")[0]
    def dist(kind, key):
        D=collections.defaultdict(collections.Counter)
        for r in rows:
            if r["kind"]==kind: D[app(r)][r[key]]+=1
        return {a:dict(c.most_common(8)) for a,c in D.items()}
    print("=== VUE", MODE, VP, "débordement horizontal:", ov)
    for kind in ("body","h1","h2","h3","h4","button","input","textarea","label","th","td","badge","navitem","surface","topnav"):
        print(f"\n--- {kind}")
        for key in ("font","fs","fw","h","rad","px","tt") + (("rowh",) if kind=="td" else ()):
            d=dist(kind,key)
            if d: print(f"  {key:5}", json.dumps(d, ensure_ascii=False))
asyncio.run(main())
