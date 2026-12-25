"""Chantier 4, étape 5 : très longues listes (livraisons effectuées, à encaisser, à livrer). La page n'écrit que les lignes visibles ;
« Afficher de plus », « Tout afficher », le tri et les boutons des lignes suivantes portent sur toute la liste. Faux Firebase."""
import asyncio, sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from harness import *
R = []
def chk(n, ok, d=""): R.append((n, bool(ok))); print("OK  " if ok else "FAIL", n, "" if ok else d, flush=True)
N = 640
SEED = """N=>{ const J=n=>new Date(Date.now()-n*864e5).toISOString().slice(0,10);
  S.products.push({id:nid(),name:'Javel',family:'Entretien',price:1000,cost:600,stock:9,alert:5});
  for(let i=0;i<20;i++) S.clients.push({id:nid(),matricule:nextMatricule(),name:'Client '+i,dial:'+221',local:'7700'+i,zone:'Médina',tier:'detail',remise:0,customPrices:{},points:0,created:J(400)});
  // livrées et non soldées pour moitié, puis non livrées ; montants mélangés pour le tri
  for(let i=0;i<N;i++){ const l=i%8!==0, j=300-Math.floor(i*300/N); S.orders.push({id:nid(),num:'CMD-'+String(S.orderSeq++).padStart(4,'0'),date:J(j),clientId:S.clients[i%20].id,payMode:'credit',dueDate:J(j-30),
    lines:[{productId:S.products[0].id,qty:1+(i*37)%N,price:1000}],status:l?'delivered':'pending',delivered:l,deliveredDate:l?J(j):null,payments:[],createdBy:'Ablaye'}); }
  save=async()=>true; tab='logistics'; render(); }"""
LIGNES = "s=>{ const t=document.querySelector(s); return { page:t.rows.length-1, vues:[...t.rows].slice(1).filter(r=>!r.classList.contains('pg-hidden')).length, texte:(t.closest('.tablewrap').querySelector('.pg-more')||{innerText:''}).innerText.replace(/\\s+/g,' '), nums:[...t.rows].slice(1).filter(r=>!r.classList.contains('pg-hidden')).map(r=>(r.querySelector('[data-odetail]')||{}).textContent) }; }"

async def essai(pw, mobile, log):
    q = " (téléphone)" if mobile else ""
    b, ctx = await new_ctx(pw, mobile); p = await ctx.new_page(); log.attach(p, "tel" if mobile else "pc"); await p.goto(url("gestion")); await owner_login(p); await p.wait_for_selector("#su-name")
    for k, v in (("name", "Ablaye"), ("login", "ablaye"), ("pass", "test1234"), ("pass2", "test1234")): await p.fill("#su-" + k, v)
    await p.click("#su-go"); await until(lambda: p.evaluate("()=>!!(session&&me()&&navCur)")); await p.evaluate(SEED, N)
    T = "#deliv-history table"; L = lambda s=T: p.evaluate(LIGNES, s); liste = await p.evaluate("()=>deliveredList().map(o=>o.num)"); n = len(liste)
    more = p.locator("#deliv-history .pg-more button"); await more.first.wait_for(); e = await L()
    chk("Livraisons : 50 lignes écrites, total annoncé" + q, e["page"] == 50 and f"50 sur {n} lignes" in e["texte"] and e["nums"] == liste[:50], str(e)[:300])
    chk("Le titre et les totaux portent sur toute la liste" + q, f"({n})" in await p.inner_text("#deliv-history h3") and await p.evaluate("()=>{ const t=deliveredList().reduce((a,o)=>a+orderTotal(o),0); return document.querySelector('#deliv-history .ds-summary').innerText.includes(fmt(t)); }"))
    await more.first.click(); e = await L(); chk("« Afficher 50 de plus » : 100 lignes, dans l'ordre" + q, e["page"] == 100 and e["nums"] == liste[:100], str(e)[:300])
    await p.locator(T + " [data-odetail]").nth(77).click(); chk("Lien d'une ligne ajoutée : la bonne commande" + q, await until(lambda: p.evaluate("n=>location.hash.includes('order/'+S.orders.find(o=>o.num===n).id) || document.getElementById('modal').innerText.includes(n)", liste[77]), 3000))
    await p.go_back() if await p.evaluate("()=>!!location.hash") else await p.keyboard.press("Escape"); await p.evaluate("()=>{ tab='logistics'; render(); }"); await more.first.wait_for()
    if not mobile:
        # tri : sur toute la liste, pas seulement sur les lignes visibles
        th = p.locator(T + " th", has_text="Montant"); await th.click(); await th.click(); e = await L()
        att = await p.evaluate("()=>deliveredList().map(o=>orderTotal(o)).sort((a,b)=>b-a).slice(0,50)"); vus = await p.evaluate("ns=>ns.map(n=>orderTotal(S.orders.find(o=>o.num===n)))", e["nums"][:50])
        chk("Tri par montant : les plus gros de toute la liste", vus == att and e["page"] == n, f"{vus[:5]} {att[:5]}")
        await p.evaluate("()=>render()"); await p.wait_for_timeout(200); chk("Écran redessiné par un autre poste : tri gardé", (await L())["nums"][:50] == e["nums"][:50])
    await more.last.click(); e = await L(); chk("« Tout afficher » : toute la liste, une seule fois" + q, sorted(e["nums"]) == sorted(liste) and not e["texte"], (len(e["nums"]), n, e["texte"]))
    await p.fill("#lh-q", "client 7"); await p.wait_for_timeout(700); e = await L(); chk("Recherche : seulement ce client" + q, 0 < len(e["nums"]) < 50 and e["page"] == len(e["nums"]), str(e)[:200])
    if not mobile:
        await p.evaluate("()=>{ tab='dash'; render(); }"); await p.wait_for_timeout(200)
        for titre in ("À encaisser", "À livrer"):
            pan = p.locator(".panel", has=p.locator("h3", has_text=titre + " (")); await pan.locator("table").evaluate("t=>{ t.id='tt'; }"); tot = int((await pan.locator("h3").inner_text()).split("(")[1].split(")")[0]); e = await L("#tt")
            await pan.locator(".pg-more button").first.click(); e2 = await L("#tt"); chk(f"Accueil, {titre} : {tot} commandes, lignes écrites à la demande", tot > 50 and e["page"] == 50 and e2["page"] == min(tot, 100), (tot, e["page"], e2["page"]))
            if titre == "À encaisser":
                num = e2["nums"][70]; await pan.locator("tr", has=p.locator(f"text='{num}'")).locator("[data-gopay]").click()
                chk("Bouton Encaisser d'une ligne ajoutée", await until(lambda: p.evaluate("()=>tab==='cash' && /ouvrir la caisse/i.test(document.getElementById('modal').innerText)"), 3000)); await p.evaluate("()=>{ closeModal && closeModal(); tab='dash'; render(); }"); await p.wait_for_timeout(200)
            else: await p.evaluate("()=>document.getElementById('tt').removeAttribute('id')")
    await b.close()

async def main():
    serve(); log = Log()
    async with async_playwright() as pw:
        await essai(pw, False, log); await essai(pw, True, log)
    err = [x for x in log.items if x[1] == "pageerror"]; chk("Aucune erreur dans les pages", not err, err[:3])
    print(f"\n{sum(o for _, o in R)}/{len(R)}"); return all(o for _, o in R)
if __name__ == "__main__": sys.exit(0 if asyncio.run(main()) else 1)
