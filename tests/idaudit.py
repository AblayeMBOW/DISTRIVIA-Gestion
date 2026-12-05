"""Audit de l'identité visuelle P1 (couleurs, police, barres supérieures, cartes KPI, toasts) dans les 3 applications.
Usage : python3 idaudit.py [desktop|tablet|mobile] [light|dark] [racine] → affiche un résumé JSON et le renvoie.
Mesure les styles CALCULÉS : fond de page, couleur des boutons principaux, police hors logo, barre supérieure,
cartes d'indicateurs (KPI). Données de démonstration dans une base isolée."""
import asyncio, sys, os, json, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from harness import *

PROBE = r"""(tag)=>{
 const vis=e=>{ if(!e) return false; const r=e.getBoundingClientRect(); if(!(r.width>0&&r.height>0)) return false; const cs=getComputedStyle(e); return cs.visibility!=='hidden'&&cs.display!=='none'; };
 const hex=c=>{ const m=String(c).match(/rgba?\(([^)]+)\)/); if(!m) return c; const a=m[1].split(',').map(x=>parseFloat(x)); if(a.length>3&&a[3]===0) return 'transparent'; return '#'+a.slice(0,3).map(x=>Math.round(x).toString(16).padStart(2,'0')).join('').toUpperCase(); };
 const fam=f=>f.split(',')[0].replace(/["']/g,'').trim();
 const o={tag, body:hex(getComputedStyle(document.body).backgroundColor), prim:[], mont:[], top:null, kpi:[], cards:[]};
 // boutons principaux : .btn sans variante secondaire/fantôme/danger
 document.querySelectorAll('.btn, button.primary, .btn-primary').forEach(b=>{
   if(!vis(b)) return; const c=(typeof b.className==='string'?b.className:'');
   if(/\b(ghost|sec|secondary|outline|danger|light|link|sm-ghost|cancel|neutral|soft|terra|buy|accent)\b/.test(c)) return;
   const bg=hex(getComputedStyle(b).backgroundColor); if(bg==='transparent'||bg==='#FFFFFF') return;
   o.prim.push(bg+' '+(b.innerText||'').trim().slice(0,18)); });
 // police Montserrat hors logo
 document.querySelectorAll('body *').forEach(e=>{ if(!vis(e)||!e.childNodes.length) return; const own=[...e.childNodes].some(n=>n.nodeType===3&&n.nodeValue.trim()); if(!own) return;
   if(fam(getComputedStyle(e).fontFamily)==='Montserrat' && !e.closest('.wordmark,.wm,.logo,.brand,.gside-brand,.mg-brand,[class*="logo"],[class*="brand"]')) o.mont.push((e.className||e.tagName)+': '+e.innerText.trim().slice(0,20)); });
 const t=[...document.querySelectorAll('header.topbar, .topbar, .gtop, .mg-top, header')].find(vis);
 if(t){ const cs=getComputedStyle(t), r=t.getBoundingClientRect(); o.top={sel:(t.tagName+'.'+(t.className||'')).slice(0,40), bg:hex(cs.backgroundColor), h:Math.round(r.height), border:hex(cs.borderBottomColor)+' '+cs.borderBottomWidth}; }
 document.querySelectorAll('.ds-kpi, .cards>.card, .stat, .cs-kpi, .rp-kpi').forEach(k=>{ if(!vis(k)) return; const v=k.querySelector(':scope>.ds-kpi-v, :scope>.v, :scope>.rp-kv'); if(!v) return; const cs=getComputedStyle(k), vs=getComputedStyle(v);
   o.kpi.push([(typeof k.className==='string'?k.className.split(' ')[0]:''), hex(cs.backgroundColor), Math.round(parseFloat(cs.borderTopLeftRadius)), vs.fontSize, vs.fontWeight, fam(vs.fontFamily), /tabular/.test(vs.fontVariantNumeric)?'tnum':'prop', vs.whiteSpace].join('|')); });
 return o;
}"""

async def run(mode="desktop", theme="light"):
    vp = {"desktop":(1440,900), "tablet":(1024,1366), "mobile":(390,844)}[mode]
    res=[]
    async with async_playwright() as pw:
        b, ctx = await new_ctx(pw, mobile=(mode=="mobile"))
        await ctx.add_init_script(f"try{{localStorage.setItem('distrivia-theme','{theme}')}}catch(e){{}}")
        g = await ctx.new_page(); await g.set_viewport_size({"width":vp[0],"height":vp[1]})
        await g.goto(url("gestion")); await owner_login(g)
        if await g.locator("#su-name").count():
            await g.fill("#su-name","Ablaye Mbow"); await g.fill("#su-login","admin"); await g.fill("#su-pass","test1234"); await g.fill("#su-pass2","test1234"); await g.click("#su-go"); await g.wait_for_timeout(1200)
        for t in ("dash","orders","clients","cash","reports"):
            await g.evaluate(f"()=>{{ try{{closeModal()}}catch(e){{}}; tab='{t}'; render(); }}"); await g.wait_for_timeout(300); res.append(await g.evaluate(PROBE, "gestion:"+t))
        p = await ctx.new_page(); await p.set_viewport_size({"width":vp[0],"height":vp[1]})
        await p.goto(url("portail")); await p.wait_for_timeout(1500)
        for v in ("home","catalog"):
            await p.evaluate(f"()=>go('{v}')"); await p.wait_for_timeout(400); res.append(await p.evaluate(PROBE, "portail:"+v))
        w = await ctx.new_page(); await w.set_viewport_size({"width":vp[0],"height":vp[1]})
        await w.goto(url("workspace")); await w.wait_for_timeout(2500)
        if not await w.evaluate("()=>!!session"):
            await w.fill("#lg-login", OWNER); await w.fill("#lg-pass", "proprio123"); await w.click("#lg-go"); await w.wait_for_timeout(1800)
        for v in ("home","dashboard","tasks","expenses"):
            await w.evaluate(f"()=>{{ view='{v}'; render(); }}"); await w.wait_for_timeout(300); res.append(await w.evaluate(PROBE, "workspace:"+v))
        await b.close()
    return res

if __name__ == "__main__":
    serve()
    mode = sys.argv[1] if len(sys.argv)>1 else "desktop"; theme = sys.argv[2] if len(sys.argv)>2 else "light"
    r = asyncio.run(run(mode, theme))
    for x in r:
        print(x["tag"], "fond", x["body"], "| top", x["top"])
        print("   boutons principaux:", collections.Counter(v.split(" ")[0] for v in x["prim"]).most_common(4), "| Montserrat hors logo:", len(x["mont"]), x["mont"][:2])
        for k,c in collections.Counter(x["kpi"]).most_common(6): print("   kpi", c, k)
