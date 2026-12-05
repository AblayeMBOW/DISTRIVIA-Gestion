"""Audit des formats affichés (montants et dates) dans les 3 applications, sur toutes les vues.
Usage : python3 fmtaudit.py [desktop|tablet|mobile] [--json chemin]
Lit le texte réellement affiché (après rendu) et relève :
  date_iso       : date technique AAAA-MM-JJ visible à l'écran (attendu jj/mm/aaaa)
  amt_devise     : montant affiché sans la devise « FCFA »
  amt_coupable   : montant contenant un espace sécable (risque de retour à la ligne)
  amt_coupe      : montant effectivement affiché sur deux lignes
  cell_align     : cellule de tableau contenant uniquement un montant, non alignée à droite
  cell_tabular   : cellule de tableau montant sans chiffres tabulaires
  btn_terracotta : bouton plein terracotta hors parcours d'achat (règle d'identité P1)
Données de démonstration injectées dans une base de test isolée (aucune donnée réelle)."""
import asyncio, sys, os, json, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from harness import *
MODE = next((a for a in sys.argv[1:] if not a.startswith("--") and not a.endswith(".json")), "desktop")
VP = {"desktop":(1440,900), "tablet":(1024,1366), "mobile":(390,844)}[MODE]
OUTJ = sys.argv[sys.argv.index("--json")+1] if "--json" in sys.argv else os.path.join(os.path.dirname(os.path.abspath(__file__)), f"fmtaudit-{MODE}.json")
WS = "home dashboard tasks calendar clients crm deliveries messages team objectives performance wiki expenses leave attendance announcements approvals notifications feed meeting email decisions".split()

SEED = """async()=>{ const D=n=>new Date(Date.now()-n*864e5).toISOString().slice(0,10);
  const names=[['Gobelet carton 8oz','Restauration & take-away',5000,3000,120],['Serviette 2 plis','Restauration & take-away',6500,3900,8],['Gants nitrile M','Médical',8000,4800,45],['Barquette alu 750','Restauration & take-away',9500,6100,60],['Sac poubelle 100L','Hygiène & entretien',7200,4300,0],['Assiette carton 23cm','Événementiel',1250000,980000,200]];
  const P=names.map(([n,f,pr,c,st])=>{ const p={id:nid(),name:n,family:f,price:pr,cost:c,stock:0,alert:10}; S.products.push(p); if(typeof stockMove==='function') stockMove(p,st,'creation','','init'); else p.stock=st; return p; });
  const C=['Restaurant Teranga','Hôtel Savana','Clinique Pasteur','Traiteur Awa Events','Fast-food Le Baobab'].map((n,i)=>{ const c={id:nid(),matricule:nextMatricule(),name:n,email:'c'+i+'@demo.sn',phone:'+221 77 000 00 0'+i,tier:'detail',remise:0,customPrices:{},creditLimit:i%2?5000000:0,payTerms:i%2?30:0}; S.clients.push(c); return c; });
  const sup={id:nid(),name:'Guangzhou Pack Ltd',country:'Chine',phone:'+86 20 0000',leadTime:45}; S.suppliers.push(sup);
  for(let k=0;k<9;k++){ const c=C[k%5], p=P[k%6], q=3+k; const st=['done','unpaid','partial','pending','done','unpaid','done','pending','partial'][k];
    const o={id:nid(),num:'CMD-'+String(S.orderSeq++).padStart(4,'0'),date:D(k*4),clientId:c.id,payMode:k%2?'credit':'comptant',dueDate:D(k*4-30),lines:[{productId:p.id,qty:q,price:p.price},{productId:P[(k+1)%6].id,qty:2,price:P[(k+1)%6].price}],status:st==='pending'?'pending':st,delivered:st!=='pending',deliveredDate:D(k*4),payments:[]};
    const tot=q*p.price+2*P[(k+1)%6].price; if(st==='done') o.payments.push({id:nid(),amount:tot,date:D(k*4),method:'Wave'}); if(st==='partial') o.payments.push({id:nid(),amount:Math.round(tot/2),date:D(k*4),method:'Espèces'});
    S.orders.push(o); }
  S.purchases.push({id:nid(),num:'ACH-'+String(S.poSeq++).padStart(4,'0'),supplierId:sup.id,ref:'PI-77',amount:2450000,status:'Commandé',date:D(3),by:me().name,lines:[],received:false,stockApplied:false});
  S.expenses.push({id:nid(),label:'Carburant livraison',category:'Transport',amount:35000,method:'Espèces',date:D(1),by:me().name,ts:now()});
  S.cashSessions=(S.cashSessions||[]).concat([{id:nid(),openedAt:now(),openedBy:me().name,float:50000}]);
  await save(); return true; }"""

PROBE = r"""(tag)=>{
 const out=[]; const SKIP='script,style,textarea,input,select,option,code,pre,[contenteditable="true"],svg,noscript,template';
 const vis=e=>{ if(!e) return false; const r=e.getBoundingClientRect(); if(!(r.width>0&&r.height>0)) return false; const cs=getComputedStyle(e); return cs.visibility!=='hidden'&&cs.display!=='none'&&+cs.opacity!==0; };
 const ISO=/\b(19|20)\d{2}-(0[1-9]|1[0-2])-(0[1-9]|[12]\d|3[01])\b/g;
 const AMT=/[-−]?\d{1,3}(?:[   ]\d{3})+(?:,\d+)?[   ]?(?:F ?CFA|FCFA|F)(?![A-Za-zÀ-ÿ])|[-−]?\d{1,3}[   ]?(?:F ?CFA|FCFA|F)(?![A-Za-zÀ-ÿ])/g;
 const path=e=>{ const a=[]; for(let x=e;x&&x!==document.body&&a.length<4;x=x.parentElement) a.unshift(x.tagName.toLowerCase()+(x.id?'#'+x.id:'')+(typeof x.className==='string'&&x.className.trim()?'.'+x.className.trim().split(/\s+/)[0]:'')); return a.join('>'); };
 const tw=document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
 let n; while((n=tw.nextNode())){
   const p=n.parentElement; if(!p||p.closest(SKIP)||!vis(p)) continue; const s=n.nodeValue; if(!s||!/\d/.test(s)) continue;
   for(const m of s.matchAll(ISO)) out.push({tag,type:'date_iso',txt:s.trim().slice(0,70),where:path(p),row:(p.closest('tr')||p).outerHTML.slice(0,260)});
   for(const m of s.matchAll(AMT)){
     const a=m[0];
     if(/^[-−]?\d{1,2}[  ]?F$/.test(a) && !/F ?CFA|FCFA/.test(a) && /\d+ ?F\b/.test(a) && a.replace(/\D/g,'').length<2) continue; // « 1 F » isolé improbable
     if(!/FCFA$/.test(a)) out.push({tag,type:'amt_devise',txt:a,ctx:s.trim().slice(0,70),where:path(p)});
     if(/\d \d|\d [FC]|[ ]FCFA/.test(a)) out.push({tag,type:'amt_coupable',txt:a,ctx:s.trim().slice(0,70),where:path(p)});
     try{ const r=document.createRange(); r.setStart(n,m.index); r.setEnd(n,m.index+a.length); const rs=[...r.getClientRects()].filter(x=>x.width>0); const tops=new Set(rs.map(x=>Math.round(x.top/4))); if(tops.size>1) out.push({tag,type:'amt_coupe',txt:a,where:path(p)}); }catch(e){}
   }
 }
 document.querySelectorAll('td').forEach(td=>{
   if(!vis(td)||td.closest(SKIP)) return; const t=(td.innerText||'').trim();
   if(!/^[-−]?\d{1,3}(?:[   ]\d{3})*(?:,\d+)?[   ]?(?:F ?CFA|FCFA|F)$/.test(t)) return;
   const tb=td.closest('table'); if(tb && getComputedStyle(tb).display!=='table' && getComputedStyle(td).display!=='table-cell') return; // tableaux convertis en cartes (mobile)
   const cs=getComputedStyle(td);
   if(!/right|end/.test(cs.textAlign)) out.push({tag,type:'cell_align',txt:t,where:path(td)});
   if(!/tabular-nums/.test(cs.fontVariantNumeric)) out.push({tag,type:'cell_tabular',txt:t,where:path(td)});
 });
 // identité : un bouton plein terracotta n'est admis que pour l'achat (Portail : .buy, ajout au panier)
 document.querySelectorAll('button,.btn,a.btn').forEach(b=>{ if(!vis(b)) return; const bg=getComputedStyle(b).backgroundColor.replace(/\s/g,'');
   if(!/^rgba?\((173,79,29|150,63,18|192,90,37)(,1)?\)$/.test(bg)) return;
   if(b.matches('.buy,.prod-add,.cartfab,[data-buy]')||b.closest('.buy')) return;
   out.push({tag,type:'btn_terracotta',txt:(b.innerText||'').trim().slice(0,30),where:path(b)}); });
 return out;
}"""

async def collect(page, tag, rows):
    try: rows += await page.evaluate(PROBE, tag)
    except Exception as e: print("probe", tag, e)

async def run(mode=MODE, quiet=False):
    vp = {"desktop":(1440,900), "tablet":(1024,1366), "mobile":(390,844)}[mode]
    rows=[]; views=0
    async with async_playwright() as pw:
        b, ctx = await new_ctx(pw, mobile=(mode=="mobile"))
        g = await ctx.new_page(); await g.set_viewport_size({"width":vp[0],"height":vp[1]})
        await g.goto(url("gestion")); await owner_login(g)
        if await g.locator("#su-name").count():
            await g.fill("#su-name","Ablaye Mbow"); await g.fill("#su-login","admin"); await g.fill("#su-pass","test1234"); await g.fill("#su-pass2","test1234"); await g.click("#su-go"); await g.wait_for_timeout(1200)
        await g.evaluate(SEED)
        tabs = await g.evaluate("()=>[...new Set([...document.querySelectorAll('[data-tab]')].map(b=>b.dataset.tab))]")
        for t in tabs:
            await g.evaluate(f"()=>{{ try{{closeModal()}}catch(e){{}}; if(typeof exitRecord==='function') exitRecord(); tab='{t}'; render(); }}"); await g.wait_for_timeout(250)
            await collect(g, "gestion:"+t, rows); views+=1
        for js,tg in (("goRecord('client',S.clients[1].id)","gestion:fiche-client"),("goRecord('product',S.products[0].id)","gestion:fiche-produit"),
                      ("openPayment(S.orders.find(o=>o.status==='unpaid').id)","gestion:encaissement"),("document.getElementById('ord-new')&&document.getElementById('ord-new').click()","gestion:nouvelle-commande")):
            try:
                await g.evaluate(f"()=>{{ try{{closeModal()}}catch(e){{}}; if(typeof exitRecord==='function') exitRecord(); tab='orders'; render(); {js}; }}"); await g.wait_for_timeout(450)
                await collect(g, tg, rows); views+=1
            except Exception as e: print(tg, e)
        p = await ctx.new_page(); await p.set_viewport_size({"width":vp[0],"height":vp[1]})
        await p.goto(url("portail")); await p.wait_for_timeout(1500)
        for v in ("home","catalog","services","contact"):
            await p.evaluate(f"()=>go('{v}')"); await p.wait_for_timeout(400); await collect(p, "portail:"+v, rows); views+=1
        await p.evaluate("()=>{ go('client-auth'); switchAuth('signup'); }"); await p.wait_for_timeout(300)
        await p.fill("#a-name","Hôtel Savana"); await p.fill("#a-phone","+221771112233"); await p.fill("#a-email","c1@demo.sn"); await p.fill("#a-pass","secret12")
        await p.evaluate("()=>doSignup('client')"); await p.wait_for_timeout(1500)
        await p.evaluate("()=>{ window.__fakeVerify('c1@demo.sn'); return recheckVerified(); }"); await p.wait_for_timeout(800)
        await p.evaluate("()=>go('client')"); await p.wait_for_timeout(1000)
        for t in ("home","orders","invoices","new","devis","prices","appointments","claims","profile","notifs"):
            await p.evaluate(f"()=>setTab('{t}')"); await p.wait_for_timeout(900); await collect(p, "portail:client-"+t, rows); views+=1
        for ft in ("payments","avoirs","statement"):
            try:
                await p.evaluate(f"()=>{{ finTab='{ft}'; setTab('invoices'); }}"); await p.wait_for_timeout(700); await collect(p, "portail:finances-"+ft, rows); views+=1
            except Exception as e: print("fin", ft, e)
        w = await ctx.new_page(); await w.set_viewport_size({"width":vp[0],"height":vp[1]})
        await w.goto(url("workspace")); await w.wait_for_timeout(2500)
        if not await w.evaluate("()=>!!session"):
            await w.fill("#lg-login", OWNER); await w.fill("#lg-pass", "proprio123"); await w.click("#lg-go"); await w.wait_for_timeout(1800)
        for v in WS:
            await w.evaluate(f"()=>{{ view='{v}'; render(); }}"); await w.wait_for_timeout(300); await collect(w, "workspace:"+v, rows); views+=1
        await b.close()
    # dédoublonnage (même texte au même endroit dans la même vue)
    seen=set(); uniq=[]
    for r in rows:
        k=(r["tag"],r["type"],r.get("txt"),r.get("where"))
        if k in seen: continue
        seen.add(k); uniq.append(r)
    if not quiet:
        json.dump(uniq, open(OUTJ,"w"), ensure_ascii=False, indent=0)
        c=collections.Counter((r["tag"].split(":")[0], r["type"]) for r in uniq)
        print(f"=== formats affichés — {mode} {vp} — {views} vues — {len(uniq)} écart(s)")
        for (a,t),k in sorted(c.items()): print(f"  {a:10} {t:13} {k}")
        ex=collections.defaultdict(list)
        for r in uniq:
            if len(ex[r["type"]])<6: ex[r["type"]].append(f'{r["tag"]} « {r.get("txt")} » {r.get("where","")}')
        for t,l in ex.items():
            print("  exemples", t); [print("    ", x) for x in l]
    return uniq, views

if __name__ == "__main__":
    serve(); asyncio.run(run())
