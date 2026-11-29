import asyncio, sys
sys.path.insert(0, __import__("os").path.dirname(__import__("os").path.abspath(__file__)))
from harness import *
async def main():
    serve(); log=Log()
    async with async_playwright() as pw:
        b, ctx = await new_ctx(pw); g = await ctx.new_page(); log.attach(g,"g")
        await g.goto(url("gestion")); await owner_login(g)
        await g.fill("#su-name","Admin"); await g.fill("#su-login","admin"); await g.fill("#su-pass","test1234"); await g.fill("#su-pass2","test1234"); await g.click("#su-go"); await g.wait_for_timeout(1200)
        await g.evaluate("async()=>{ for(let i=0;i<120;i++) S.clients.push({id:nid(),matricule:nextMatricule(),name:'Client '+String(i).padStart(3,'0'),zone:'Z',tier:'detail',remise:0,customPrices:{},points:i*7%50,created:'2026-0'+(1+i%9)+'-01'}); await save(); tab='clients'; render(); }")
        await g.wait_for_timeout(800)
        r = await g.evaluate("()=>{ const t=[...document.querySelectorAll('main table')].find(t=>t.rows.length>100); if(!t) return 'pas de grand tableau'; const vis=[...t.rows].slice(1).filter(r=>!r.classList.contains('pg-hidden')).length; return {lignes:t.rows.length-1, visibles:vis, pager:!!t.closest('.tablewrap,div').querySelector('.pg-more')||!!document.querySelector('.pg-more'), triables:t.querySelectorAll('th.sortable').length, filtre:!!(t.id&&document.querySelector('[data-tblfilter=\"'+t.id+'\"]'))}; }")
        print("tableau clients :", r)
        await g.screenshot(path=__import__("os").path.join(__import__("os").path.dirname(__import__("os").path.abspath(__file__)),"shots","gestion-clients.png"))
        r2 = await g.evaluate("()=>{ const t=[...document.querySelectorAll('main table')].find(t=>t.querySelector('th.sortable')); if(!t) return 'aucun tableau triable'; const th=t.querySelector('th.sortable'); const first=()=>t.rows[1].cells[[...t.rows[0].cells].indexOf(th)].innerText; const a=first(); th.click(); const b=first(); th.click(); const c=first(); return {colonne:th.innerText, avant:a, asc:b, desc:c}; }")
        print("tri :", r2)
        await b.close()
    for x in log.items:
        if "404" not in x[2] and "Auth" not in x[2]: print(x[:3])
asyncio.run(main())
