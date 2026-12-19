"""Tableaux : tri, filtre et pagination — avec de VRAIES vérifications (avant : la campagne n'affichait que des valeurs).
Contrôle le tableau Clients réel (120 lignes, filtrable) et la pagination sur un tableau non filtrable."""
import asyncio, sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from harness import *
R = []
def chk(n, ok, d=""): R.append((n, bool(ok))); print("OK  " if ok else "FAIL", n, d)
VISIBLE = "(t)=>[...t.rows].slice(1).filter(r=>r.getClientRects().length>0).length"

async def main():
    serve(); log = Log()
    async with async_playwright() as pw:
        b, ctx = await new_ctx(pw); g = await ctx.new_page(); log.attach(g, "g")
        await g.goto(url("gestion")); await owner_login(g)
        await g.fill("#su-name","Admin"); await g.fill("#su-login","admin"); await g.fill("#su-pass","test1234"); await g.fill("#su-pass2","test1234"); await g.click("#su-go"); await g.wait_for_timeout(1200)
        await g.evaluate("async()=>{ for(let i=0;i<120;i++) S.clients.push({id:nid(),matricule:nextMatricule(),name:'Client '+String(i).padStart(3,'0'),zone:'Z',tier:'detail',remise:0,customPrices:{},points:(i*37)%101,created:'2026-0'+(1+i%9)+'-01'}); await save(); tab='clients'; render(); }")
        await g.wait_for_timeout(800)
        info = await g.evaluate("""()=>{ const t=[...document.querySelectorAll('main table')].find(t=>t.rows.length>100); if(!t) return null; window.__T=t;
          return { lignes:t.rows.length-1, triables:t.querySelectorAll('th.sortable').length, filtre:!!(t.id&&document.querySelector('[data-tblfilter="'+t.id+'"]')), id:t.id }; }""")
        chk("Clients : tableau de 120 lignes présent", info and info["lignes"] == 120, str(info))
        if not info:
            await b.close(); print("échecs:", 1); return
        chk("Clients : au moins 5 colonnes triables", info["triables"] >= 5, str(info["triables"]))
        chk("Clients : tableau filtrable (champ de recherche associé)", info["filtre"])
        chk("Clients : toutes les lignes visibles (un tableau filtrable n'est pas paginé)", await g.evaluate(f"()=>({VISIBLE})(window.__T)") == 120)
        # filtre
        await g.fill(f"[data-tblfilter='{info['id']}']", "Client 01"); await g.wait_for_timeout(250)
        vis = await g.evaluate(f"()=>({VISIBLE})(window.__T)")
        names = await g.evaluate("()=>[...window.__T.rows].slice(1).filter(r=>r.getClientRects().length>0).map(r=>r.innerText)")
        chk("Filtre « Client 01 » : exactement les 10 clients 010 à 019", vis == 10 and all("Client 01" in x for x in names), f"{vis} lignes")
        await g.fill(f"[data-tblfilter='{info['id']}']", ""); await g.wait_for_timeout(250)
        chk("Filtre vidé : les 120 lignes reviennent", await g.evaluate(f"()=>({VISIBLE})(window.__T)") == 120)
        # tri texte (colonne Nom) et tri numérique (colonne Points)
        col = await g.evaluate("""()=>{ const h=[...window.__T.rows[0].cells]; const f=re=>h.findIndex(c=>re.test(c.innerText)); return { nom:f(/^Nom|^Client/i), mat:f(/Matricule/i) }; }""")
        def column(i): return g.evaluate("(i)=>[...window.__T.rows].slice(1).map(r=>r.cells[i].innerText.trim())", i)
        if col["nom"] >= 0:
            await g.evaluate("(i)=>window.__T.rows[0].cells[i].click()", col["nom"]); v = await column(col["nom"])
            chk("Tri par nom croissant", v == sorted(v, key=lambda s: s.lower()) and v[0].startswith("Client 000"), v[:2])
            await g.evaluate("(i)=>window.__T.rows[0].cells[i].click()", col["nom"]); v = await column(col["nom"])
            chk("Tri par nom décroissant (second clic)", v[0].startswith("Client 119") and v == sorted(v, key=lambda s: s.lower(), reverse=True), v[:2])
        else: chk("Colonne Nom trouvée", False)
        if col["mat"] >= 0:
            await g.evaluate("(i)=>{ const th=window.__T.rows[0].cells[i]; th.focus(); th.dispatchEvent(new KeyboardEvent('keydown',{key:'Enter',bubbles:true})); }", col["mat"])
            v = await column(col["mat"])
            chk("Tri au clavier (Entrée) sur le matricule : ordre croissant", v == sorted(v) and len(v) == 120, f"{v[:2]} … {v[-1:]}")
        else: chk("Colonne Matricule trouvée", False)
        # pagination sur un tableau non filtrable : fonctions réelles enhanceTable / paginate
        pg = await g.evaluate(f"""()=>{{ const m=document.querySelector('main'); const w=document.createElement('div'); w.className='tablewrap';
          const t=document.createElement('table'); t.innerHTML='<tr><th>Réf</th><th>Montant</th></tr>'+Array.from({{length:130}},(_, i)=>'<tr><td>R'+String(i).padStart(2,'0')+'</td><td>'+((i*7)%130)+'</td></tr>').join('');
          w.appendChild(t); m.appendChild(w); enhanceTable(t); window.__P=t; return {{ size: PAGE_SIZE, vis:({VISIBLE})(t), bar: (w.querySelector('.pg-more')||{{}}).innerText||'' }}; }}""")
        size = pg["size"]
        chk("Pagination : " + str(size) + " lignes visibles sur 130, barre « sur 130 lignes »", pg["vis"] == min(size, 130) and "130" in pg["bar"], str(pg))
        await g.evaluate("()=>window.__P.closest('.tablewrap').querySelector('.pg-more button').click()")
        v2 = await g.evaluate(f"()=>({VISIBLE})(window.__P)")
        chk("Pagination : « Afficher plus » ajoute une page", v2 == min(130, 2 * size), str(v2))
        await g.evaluate("()=>window.__P.rows[0].cells[1].click()")
        vals = await g.evaluate("()=>[...window.__P.rows].slice(1).filter(r=>r.getClientRects().length>0).map(r=>+r.cells[1].innerText)")
        chk("Tri numérique d'un tableau paginé : 2 avant 10, la page visible commence par les plus petits montants", len(vals) == v2 and vals == sorted(vals) and vals[0] == 0 and vals.index(2) < vals.index(10), str(vals[:12]))
        await g.evaluate("()=>[...window.__P.closest('.tablewrap').querySelectorAll('.pg-more button')].at(-1).click()")
        chk("Pagination : « Tout afficher » montre les 130 lignes, plus de barre", await g.evaluate(f"()=>({VISIBLE})(window.__P)") == 130 and await g.evaluate("()=>!window.__P.closest('.tablewrap').querySelector('.pg-more')"))
        # tableau à sections : laissé intact
        sec = await g.evaluate("""()=>{ const t=document.createElement('table'); t.innerHTML='<tr><th>A</th><th>B</th></tr><tr><th colspan=2>Section</th></tr><tr><td>1</td><td>2</td></tr><tr><td>3</td><td>4</td></tr>';
          document.querySelector('main').appendChild(t); enhanceTable(t); return { enh: !!t.dataset.enh, triables: t.querySelectorAll('th.sortable').length }; }""")
        chk("Tableau à sections : ni tri ni pagination (laissé intact)", not sec["enh"] and sec["triables"] == 0, str(sec))
        errs = [x for x in log.items if x[1] == "pageerror"]
        chk("Aucune erreur JavaScript", not errs, str(errs[:2]))
        await b.close()
    bad = [n for n, ok in R if not ok]
    print(f"\n{len(R)-len(bad)}/{len(R)} réussis")
    print("échecs:", len(bad))
asyncio.run(main())
