"""P1 — Harmonisation corporate : formats financiers et dates, identité visuelle, cartes KPI, messages de confirmation.
Vérifie dans un vrai navigateur, sur les 3 applications :
  1. les fonctions communes de formatage (montants FCFA insécables, dates jj/mm/aaaa sans décalage de fuseau) ;
  2. que l'affichage ne modifie aucune donnée stockée ;
  3. le texte réellement affiché sur toutes les vues en 1440, 1024 et 390 px (fmtaudit : 0 écart attendu) ;
  4. l'identité visuelle (fond, barres supérieures, boutons, police, KPI) en thème clair ET sombre ;
  5. qu'aucun message de confirmation ne masque un bouton, un onglet ou une action (390 et 1440 px).
Données de démonstration dans une base de test isolée (Firebase simulé)."""
import asyncio, sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from harness import *
import fmtaudit, idaudit
R = []
def chk(n, ok, d=""): R.append((n, bool(ok))); print("OK  " if ok else "FAIL", n, d)

UNIT = r"""()=>{
  const out = {};
  const M = [[0,"0 FCFA"],[71400,"71 400 FCFA"],[-1250000,"-1 250 000 FCFA"],[999.6,"1 000 FCFA"],[null,"0 FCFA"],[NaN,"0 FCFA"],["5000","5 000 FCFA"],[196973200,"196 973 200 FCFA"],[12,"12 FCFA"]];
  out.money = M.map(([v,e])=>{ const g=dsMoney(v); return [String(v), g.replace(/ /g," "), e, g.replace(/ /g," ")===e && !/[  ]/.test(g)]; });
  const D = [["2026-12-05","05/12/2026"],["2026-01-31","31/01/2026"],["2026-12-05T23:30:00Z","05/12/2026"],["2026-12-05T23:30:00+01:00","05/12/2026"],
             ["2026-12-31T23:59:59-05:00","01/01/2027"],["2026-12-05 10:00","05/12/2026"],["",""],[null,""],["abc","abc"],["2026-03-01T00:30:00.000Z","01/03/2026"]];
  out.date = D.map(([v,e])=>{ const g=dsDate(v); return [String(v), g, e, g===e]; });
  const T = [["2026-12-05 10:00","05/12/2026 à 10:00"],["2026-12-05T08:15:00Z","05/12/2026 à 08:15"],["2026-12-05","05/12/2026"]];
  out.dt = T.map(([v,e])=>{ const g=dsDateTime(v); return [String(v), g, e, g===e]; });
  out.html = dsMoneyHTML(42000) === '42 000<span class="ds-cur"> FCFA</span>';
  return out;
}"""

TOAST = r"""(msg)=>{
  toast(msg); const t=document.getElementById('toast');
  return new Promise(res=>requestAnimationFrame(()=>requestAnimationFrame(()=>{
    const r=t.getBoundingClientRect(), H=innerHeight, W=innerWidth, hits=[];
    document.querySelectorAll('button,a[href],[role=tab],.btn,input:not([type=hidden]),select,textarea,[data-tab],[data-bnav],[data-mggo]').forEach(e=>{
      if(t.contains(e)) return; const b=e.getBoundingClientRect(); if(b.width<2||b.height<2||b.bottom<0||b.top>H) return;
      const x=Math.min(W-1,Math.max(0,b.left+b.width/2)), y=Math.min(H-1,Math.max(0,b.top+b.height/2)), top=document.elementFromPoint(x,y);
      if(!(top&&(top===e||e.contains(top)||top.contains(e)))) return;
      if(r.left<b.right&&r.right>b.left&&r.top<b.bottom&&r.bottom>b.top) hits.push((e.innerText||e.getAttribute('aria-label')||e.tagName).trim().slice(0,25));
    });
    res({hits, visible:t.style.display!=='none', pe:getComputedStyle(t).pointerEvents, top:Math.round(r.top), h:Math.round(r.height), inView:r.top>=0&&r.bottom<=H});
  })));
}"""

KPI = r"""()=>{ const bad=[]; let n=0;
  document.querySelectorAll('.ds-kpi-v,.cards>.card>.v,.stat>.v,.cs-kpi>.v,.rp-kv').forEach(v=>{ if(!v.offsetParent) return; n++;
    const cs=getComputedStyle(v), box=v.parentElement, bc=getComputedStyle(box), avail=box.clientWidth-parseFloat(bc.paddingLeft)-parseFloat(bc.paddingRight);
    const lines=Math.round(v.getBoundingClientRect().height/parseFloat(cs.lineHeight||cs.fontSize));
    if(v.scrollWidth>avail+1) bad.push('déborde:'+v.innerText); if(lines>1) bad.push('2 lignes:'+v.innerText);
    if(!/tabular/.test(cs.fontVariantNumeric)) bad.push('non tabulaire:'+v.innerText); });
  return {n, bad}; }"""

async def gestion_page(ctx, vp):
    g = await ctx.new_page(); await g.set_viewport_size(vp)
    await g.goto(url("gestion")); await owner_login(g)
    if await g.locator("#su-name").count():
        await g.fill("#su-name","Ablaye Mbow"); await g.fill("#su-login","admin"); await g.fill("#su-pass","test1234"); await g.fill("#su-pass2","test1234"); await g.click("#su-go"); await g.wait_for_timeout(1200)
    return g

async def main():
    serve()
    async with async_playwright() as pw:
        # ---------- 1. Fonctions communes, identiques et sans décalage dans 3 fuseaux ----------
        for tz in ("Africa/Dakar", "America/New_York", "Asia/Tokyo"):
            exe = os.environ.get("CHROME_PATH") or ("/usr/bin/google-chrome" if os.path.exists("/usr/bin/google-chrome") else None)
            b = await pw.chromium.launch(**({"executable_path": exe} if exe else {}), args=["--no-sandbox"])
            ctx = await b.new_context(timezone_id=tz); await ctx.route("**/*", route)
            for app in ("gestion", "portail", "workspace"):
                p = await ctx.new_page(); await p.goto(url(app)); await p.wait_for_timeout(600)
                u = await p.evaluate(UNIT)
                bad = [x for k in ("money","date","dt") for x in u[k] if not x[3]]
                chk(f"Formats communs ({app}, fuseau {tz}) : montants, dates, date-heure", not bad and u["html"], json.dumps(bad, ensure_ascii=False))
                await p.close()
            await b.close()
        # même code commun dans les 3 applications
        srcs = []
        for app in ("gestion","portail","workspace"):
            s = open(os.path.join(ROOT, f"distrivia-{app}", "index.html"), encoding="utf-8").read()
            i = s.find('<script id="ds-common">'); srcs.append(s[i:s.find("</script>", i)] if i >= 0 else None)
        chk("Code commun (formats, KPI, messages) identique dans les 3 applications", srcs[0] and srcs[0] == srcs[1] == srcs[2])

        # ---------- 2. L'affichage ne modifie aucune donnée ----------
        b, ctx = await new_ctx(pw)
        g = await gestion_page(ctx, {"width":1440, "height":900})
        await g.evaluate(fmtaudit.SEED); await g.wait_for_timeout(800)
        tabs = await g.evaluate("()=>[...new Set([...document.querySelectorAll('[data-tab]')].map(b=>b.dataset.tab))]")
        # initialisations différées existantes (hors P1) : entrepôt par défaut (Produits), jetons de suivi publiés (Monitoring)
        for t in tabs:
            await g.evaluate(f"()=>{{ try{{closeModal()}}catch(e){{}}; tab='{t}'; render(); }}"); await g.wait_for_timeout(120)
        await g.wait_for_timeout(2500)
        before = await g.evaluate("()=>({s:JSON.stringify(S), fs:localStorage.getItem('__fakefs__')})")
        for t in tabs:
            await g.evaluate(f"()=>{{ try{{closeModal()}}catch(e){{}}; tab='{t}'; render(); }}"); await g.wait_for_timeout(120)
        await g.evaluate("()=>{ goRecord('client',S.clients[1].id); }"); await g.wait_for_timeout(300)
        after = await g.evaluate("()=>({s:JSON.stringify(S), fs:localStorage.getItem('__fakefs__')})")
        chk("Intégrité : afficher toutes les vues (montants, dates) ne modifie ni l'état ni la base", before["s"] == after["s"] and before["fs"] == after["fs"], f"{len(tabs)} onglets")
        types = await g.evaluate("()=>({amount:typeof S.orders[0].payments.concat([{amount:0}])[0].amount, date:/^\\d{4}-\\d{2}-\\d{2}$/.test(S.orders[0].date), price:typeof S.products[0].price})")
        chk("Intégrité : valeurs stockées inchangées (montants numériques, dates AAAA-MM-JJ)", types["amount"]=="number" and types["date"] and types["price"]=="number", json.dumps(types))
        await b.close()

        # ---------- 3. Texte affiché : 3 résolutions ----------
        for mode in ("desktop", "tablet", "mobile"):
            rows, views = await fmtaudit.run(mode, quiet=True)
            by = {}
            for r in rows: by.setdefault(r["type"], []).append(f'{r["tag"]} « {r.get("txt")} »')
            chk(f"Formats affichés ({mode}) : dates jj/mm/aaaa, montants FCFA insécables, alignés à droite, tabulaires, terracotta réservé à l'achat — {views} vues",
                not rows, json.dumps({k:(len(v), v[:3]) for k,v in by.items()}, ensure_ascii=False))

        # ---------- 4. Identité visuelle et KPI : clair et sombre ----------
        for theme in ("light", "dark"):
            res = await idaudit.run("desktop", theme)
            bg = {"light":"#F6F4EF", "dark":"#0E1217"}[theme]
            chk(f"Identité ({theme}) : fond de page {bg} dans les 3 applications", all(x["body"] == bg for x in res), str(sorted({x["body"] for x in res})))
            tops = {x["tag"].split(":")[0]: x["top"] for x in res if x["top"]}
            nav = {"light":"#0F2A4A", "dark":"#0B1522"}[theme]
            ws = [x["top"] for x in res if x["tag"].startswith("workspace:")]
            chk(f"Identité ({theme}) : barre supérieure Workspace bleu nuit {nav}, 60 px, filet terracotta", ws and all(t["bg"] == nav and t["h"] == 60 and t["border"].startswith("#AD4F1D 3") for t in ws), json.dumps(ws[:1]))
            prim = [v for x in res for v in x["prim"]]
            okc = {"light":("#0F2A4A",), "dark":("#3E6FA6",)}[theme]
            chk(f"Identité ({theme}) : boutons principaux en bleu nuit (hors achat)", prim and all(v.split(" ")[0] in okc for v in prim), str(sorted({v.split(' ')[0] for v in prim})))
            chk(f"Identité ({theme}) : Montserrat réservé au logo", not any(x["mont"] for x in res), str([x["mont"][:2] for x in res if x["mont"]][:2]))
            k = [v for x in res for v in x["kpi"]]
            parts = [v.split("|") for v in k]
            chk(f"KPI ({theme}) : composant commun — Inter, chiffres tabulaires, sur une ligne", k and all(p[5] == "Inter" and p[6] == "tnum" and p[7] == "nowrap" for p in parts), str(sorted({"|".join(p[3:]) for p in parts})[:4]))

        # ---------- 5. KPI sans débordement + messages de confirmation (390 et 1440 px) ----------
        for vp, mob in (({"width":390, "height":844}, True), ({"width":1024, "height":1366}, False), ({"width":1440, "height":900}, False)):
            tagv = f'{vp["width"]} px'
            b, ctx = await new_ctx(pw, mobile=mob)
            g = await gestion_page(ctx, vp); await g.evaluate(fmtaudit.SEED); await g.wait_for_timeout(600)
            kb = []; kn = 0
            for t in ("dash", "orders", "cash", "accounting", "reports", "control"):
                await g.evaluate(f"()=>{{ try{{closeModal()}}catch(e){{}}; tab='{t}'; render(); }}"); await g.wait_for_timeout(350)
                r = await g.evaluate(KPI); kn += r["n"]; kb += [t + ":" + x for x in r["bad"]]
            if vp["width"] != 1024:
                for t, js in (("dash", ""), ("orders", ""), ("cash", ""), ("orders+modale", "document.getElementById('ord-new')&&document.getElementById('ord-new').click()")):
                    await g.evaluate(f"()=>{{ try{{closeModal()}}catch(e){{}}; tab='{t.split('+')[0]}'; render(); {js} }}"); await g.wait_for_timeout(400)
                    r = await g.evaluate(TOAST, "Commande enregistrée ✓")
                    chk(f"Message ({tagv}, Gestion {t}) : ne masque aucun bouton, onglet ni action ; ne capte pas les clics", r["visible"] and r["inView"] and not r["hits"] and r["pe"] == "none", json.dumps(r, ensure_ascii=False))
            p = await ctx.new_page(); await p.set_viewport_size(vp); await p.goto(url("portail")); await p.wait_for_timeout(1500)
            await p.evaluate("()=>{ go('client-auth'); switchAuth('signup'); }"); await p.wait_for_timeout(300)
            await p.fill("#a-name","Hôtel Savana"); await p.fill("#a-phone","+221771112233"); await p.fill("#a-email","c1@demo.sn"); await p.fill("#a-pass","secret12")
            await p.evaluate("()=>doSignup('client')"); await p.wait_for_timeout(1500)
            await p.evaluate("()=>{ window.__fakeVerify('c1@demo.sn'); return recheckVerified(); }"); await p.wait_for_timeout(800)
            await p.evaluate("()=>go('client')"); await p.wait_for_timeout(1200)
            for t in ("home", "invoices"):
                await p.evaluate(f"()=>setTab('{t}')"); await p.wait_for_timeout(1300)
                r = await p.evaluate(KPI); kn += r["n"]; kb += ["portail-" + t + ":" + x for x in r["bad"]]
            if vp["width"] != 1024:
                for t in ("home", "new"):
                    await p.evaluate(f"()=>setTab('{t}')"); await p.wait_for_timeout(1000)
                    r = await p.evaluate(TOAST, "Ajouté au panier")
                    chk(f"Message ({tagv}, Portail {t}) : ne masque aucun bouton, onglet ni action ; ne capte pas les clics", r["visible"] and r["inView"] and not r["hits"] and r["pe"] == "none", json.dumps(r, ensure_ascii=False))
            w = await ctx.new_page(); await w.set_viewport_size(vp); await w.goto(url("workspace")); await w.wait_for_timeout(2500)
            if not await w.evaluate("()=>!!session"):
                await w.fill("#lg-login", OWNER); await w.fill("#lg-pass", "proprio123"); await w.click("#lg-go"); await w.wait_for_timeout(1800)
            for v in ("dashboard", "expenses"):
                await w.evaluate(f"()=>{{ view='{v}'; render(); }}"); await w.wait_for_timeout(500)
                r = await w.evaluate(KPI); kn += r["n"]; kb += ["workspace-" + v + ":" + x for x in r["bad"]]
            if vp["width"] != 1024:
                for v in ("home", "tasks", "messages"):
                    await w.evaluate(f"()=>{{ view='{v}'; render(); }}"); await w.wait_for_timeout(500)
                    r = await w.evaluate(TOAST, "Tâche créée")
                    chk(f"Message ({tagv}, Workspace {v}) : ne masque aucun bouton, onglet ni action ; ne capte pas les clics", r["visible"] and r["inView"] and not r["hits"] and r["pe"] == "none", json.dumps(r, ensure_ascii=False))
            chk(f"KPI ({tagv}) : {kn} valeurs — aucune ne déborde ni ne passe à la ligne", kn > 10 and not kb, str(kb[:4]))
            await b.close()
    print(f"\n{sum(ok for _,ok in R)}/{len(R)} réussis")
    sys.exit(0 if all(ok for _,ok in R) else 1)

asyncio.run(main())
