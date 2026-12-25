"""Bloc KPI du Contrôle de gestion — lisibilité, hiérarchie, grille, sémantique, calculs inchangés.
Données de DÉMONSTRATION chargées en mémoire dans le simulateur (jamais enregistrées) ; captures à 390, 768, 1024, 1440 px.
Usage : python3 t37_kpi_controle.py [avant]   — « avant » : captures seulement (version d'origine)."""
import asyncio, sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from harness import *
R = []
def chk(n, ok, d=""): R.append((n, bool(ok))); print("OK  " if ok else "FAIL", n, d)
AVANT = len(sys.argv) > 1 and sys.argv[1] == "avant"
SHOTS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "shots")
os.makedirs(SHOTS, exist_ok=True)
LARGEURS = [390, 768, 1024, 1440]

# Données de démonstration (mémoire seulement) : 2 mois, ventes livrées, une annulée, une non livrée,
# dépenses (dont une correction), achats, versements (dont une contrepassation).
SEED = """(scenario)=>{
  S.products = [{id:1,name:'Gobelet 20 cl',family:'Restauration',price:2500,cost:1600,stock:0},{id:2,name:'Gants nitrile',family:'Médical',price:6000,cost:4100,stock:0}];
  S.clients = [{id:10,name:'Teranga Food'},{id:11,name:'Clinique Mame'}];
  const L=(p,q,pr)=>({productId:p,qty:q,price:pr});
  const big = scenario==='perte' ? 1 : 1;
  S.orders = [
    {id:100,num:'CMD-0100',clientId:10,date:'2026-11-05',status:'delivered',delivered:true,lines:[L(1,1800,2500)],payments:[{id:1,amount:4500000,date:'2026-11-06',method:'Wave'}],returns:[]},
    {id:101,num:'CMD-0101',clientId:11,date:'2026-11-20',status:'delivered',delivered:true,lines:[L(2,900,6000)],payments:[{id:2,amount:5400000,date:'2026-11-21',method:'Espèces'}],returns:[]},
    {id:102,num:'CMD-0102',clientId:10,date:'2026-12-03',status:'delivered',delivered:true,lines:[L(1,2400,2500),L(2,1300,6000)],payments:[{id:3,amount:9000000,date:'2026-12-04',method:'Wave'},{id:4,amount:4800000,date:'2026-12-10',method:'Espèces'}],returns:[]},
    {id:103,num:'CMD-0103',clientId:11,date:'2026-12-12',status:'delivered',delivered:true,lines:[L(2,450,6000)],payments:[{id:5,amount:2700000,date:'2026-12-12',method:'Orange Money'},{id:6,amount:-2700000,date:'2026-12-13',method:'Orange Money',reversalOf:5,motif:'Double saisie'},{id:7,amount:2700000,date:'2026-12-13',method:'Wave'}],returns:[]},
    {id:104,num:'CMD-0104',clientId:10,date:'2026-12-14',status:'cancelled',delivered:false,lines:[L(1,500,2500)],payments:[],returns:[]},
    {id:105,num:'CMD-0105',clientId:11,date:'2026-12-15',status:'pending',delivered:false,lines:[L(1,300,2500)],payments:[{id:8,amount:250000,date:'2026-12-15',method:'Wave'}],returns:[]}
  ];
  S.expenses = scenario==='perte'
    ? [{id:50,amount:9000000,date:'2026-12-05',label:'Loyer entrepôt',category:'Loyer'}]
    : [{id:50,amount:850000,date:'2026-11-30',label:'Loyer entrepôt',category:'Loyer'},{id:51,amount:1250000,date:'2026-12-05',label:'Transport',category:'Transport'},{id:52,amount:300000,date:'2026-12-06',label:'Carburant',category:'Transport'},{id:53,amount:-300000,date:'2026-12-07',label:'Carburant',category:'Transport',correctionOf:52,motif:'Erreur de saisie'}];
  S.purchases = [{id:60,amount:6200000,date:'2026-11-10'},{id:61,amount:11880000,date:'2026-12-01'}];
  window.__demoSaves = 0; if(!window.__saveOrig){ window.__saveOrig = save; window.save = async()=>{ window.__demoSaves++; return true; }; }
  tab='control'; render();
}"""

async def capture(g, nom):
    for w in LARGEURS:
        await g.set_viewport_size({"width": w, "height": 900}); await g.wait_for_timeout(350)
        await g.evaluate("()=>render()"); await g.wait_for_timeout(250)
        box = await g.evaluate("""()=>{ const h=[...document.querySelectorAll('main h2')].find(x=>/Contrôle de gestion/.test(x.textContent)); const r=h?h.getBoundingClientRect():{top:0}; return Math.max(0, r.top+scrollY-10); }""")
        await g.evaluate(f"()=>scrollTo(0,{box})"); await g.wait_for_timeout(150)
        await g.screenshot(path=os.path.join(SHOTS, f"kpi-{nom}-{w}.png"))

async def main():
    serve(); log = Log()
    async with async_playwright() as pw:
        b, ctx = await new_ctx(pw)
        g = await ctx.new_page(); log.attach(g, "g")
        await g.goto(url("gestion")); await owner_login(g)
        if await g.locator("#su-name").count():
            await g.fill("#su-name","Ablaye"); await g.fill("#su-login","ablaye"); await g.fill("#su-pass","test1234"); await g.fill("#su-pass2","test1234"); await g.click("#su-go"); await g.wait_for_timeout(1500)
        await g.evaluate(SEED, "normal"); await g.wait_for_timeout(500)
        if AVANT:
            await capture(g, "avant"); print("captures « avant » faites"); await b.close(); return
        await run_checks(g, log)
        await b.close()
    bad = [n for n, ok in R if not ok]
    print(f"\n{len(R)-len(bad)}/{len(R)} réussis"); print("échecs:", len(bad))

# Formules d'ORIGINE (copie de vControl avant la refonte) : référence pour prouver que les calculs sont inchangés ; seule la marge a changé, hors TVA depuis le 25/12/2026
REF = """(p)=>{ const f=p.f, t=p.t; const inR=d=>(!f||d>=f)&&(!t||d<=t);
  const live=S.orders.filter(o=>o.status!=="cancelled" && o.delivered && inR(o.date));
  const ca=live.reduce((a,o)=>a+orderTotal(o),0); const cost=live.reduce((a,o)=>a+orderCost(o),0);
  const ht=live.reduce((a,o)=>a+orderTotal(o)-Math.round(orderTVA(o)),0); const marge=ht-cost; const charges=S.expenses.filter(e=>inR(e.date)).reduce((a,e)=>a+e.amount,0);
  const resultat=marge-charges; const nbCmd=live.length; const panier=nbCmd?ca/nbCmd:0;
  const achats=S.purchases.filter(p=>inR(p.date)).reduce((a,p)=>a+p.amount,0);
  let encaisse=0; S.orders.forEach(o=>(o.payments||[]).forEach(p=>{ if(inR(p.date)) encaisse+=p.amount; }));
  return {ca,marge,encaisse,charges,resultat,panier,achats,nbCmd}; }"""
LIRE = "()=>Object.fromEntries([...document.querySelectorAll('[data-kpi]')].map(c=>[c.dataset.kpi, +c.dataset.value]))"

async def run_checks(g, log):
    E = g.evaluate
    for periode in [{"f": "", "t": ""}, {"f": "2026-12-01", "t": "2026-12-31"}]:
        await E("(p)=>{ ctrlPeriod={from:p.f,to:p.t}; render(); }", periode); await g.wait_for_timeout(300)
        ref = await E(REF, periode); vu = await E(LIRE)
        nom = "toutes données" if not periode["f"] else "décembre 2026"
        chk(f"Calculs inchangés ({nom}) : les 8 valeurs affichées = formules d'origine", vu == {k: v for k, v in ref.items()}, json.dumps([ref, vu])[:300])
    # comparaison : uniquement avec une période complète ; même durée, juste avant
    badges = await E("()=>document.querySelectorAll('.kp-delta').length")
    prev = await E(REF, {"f": "2026-11-01", "t": "2026-11-30"})
    ca_badge = await E("()=>{ const b=document.querySelector('[data-kpi=ca] .kp-delta'); return b?b.textContent:''; }")
    attendu = round((prev and (await E(REF, {"f": "2026-12-01", "t": "2026-12-31"}))["ca"] / prev["ca"] * 100 - 100))
    lib = await E("()=>document.querySelector('.kp-period').textContent")
    chk("Mois civil choisi : comparé au mois civil précédent (01/11/2026 – 30/11/2026)", "01/11/2026 – 30/11/2026" in lib and "1 mois" in lib, lib)
    chk("Variations affichées avec une période choisie (période précédente, mêmes formules)", badges >= 4 and (str(abs(attendu)) in ca_badge), f"{badges} badges, CA {ca_badge!r}, attendu {attendu} %")
    await E("()=>{ ctrlPeriod={from:'',to:''}; render(); }"); await g.wait_for_timeout(200)
    chk("Sans période : aucune variation inventée", await E("()=>document.querySelectorAll('.kp-delta').length") == 0)
    chk("Libellé de période exact (« depuis le début » quand aucune période)", "depuis le début" in (await E("()=>document.querySelector('.kp-period').textContent")).lower())
    # formatage
    txt = await E("()=>document.querySelector('[data-kpi=ca] .kp-amount').textContent")
    chk("Montant : séparateur de milliers insécable, devise FCFA séparée", "\u202f" in txt and txt.strip().endswith("FCFA") and "F " not in txt, repr(txt))
    chk("Formatage centralisé : moneyHTML / moneyText partagés", await E("()=>typeof moneyHTML==='function' && moneyText(19034000)==='19\u202f034\u202f000\u00a0FCFA' && moneyText(-1250)==='−1\u202f250\u00a0FCFA'"))
    # hiérarchie et sémantique
    prim = await E("()=>[...document.querySelectorAll('.kp-card.kp-primary')].map(c=>c.dataset.kpi)")
    chk("Hiérarchie : Chiffre d'affaires et Résultat d'exploitation en indicateurs principaux", prim == ["ca", "resultat"], str(prim))
    res = await E("()=>{ const c=document.querySelector('[data-kpi=resultat]'); return { ton:c.dataset.tone, txt:c.querySelector('.kp-sub').textContent }; }")
    chk("Résultat positif : vert, nature « bénéfice » écrite", res["ton"] == "pos" and "énéfice" in res["txt"], str(res))
    tons = await E("()=>Object.fromEntries([...document.querySelectorAll('[data-kpi]')].map(c=>[c.dataset.kpi,c.dataset.tone]))")
    chk("Sémantique : charges et achats en rouge doux, CA en bleu, volumes en gris structuré", tons["charges"] == "cost" and tons["achats"] == "cost" and tons["ca"] == "brand" and tons["nbCmd"] == "neutral" and tons["panier"] == "neutral", str(tons))
    await E(SEED, "perte"); await E("()=>{ ctrlPeriod={from:'',to:''}; render(); }"); await g.wait_for_timeout(300)
    res = await E("()=>{ const c=document.querySelector('[data-kpi=resultat]'); return { ton:c.dataset.tone, v:+c.dataset.value, txt:c.querySelector('.kp-sub').textContent, montant:c.querySelector('.kp-amount').textContent }; }")
    chk("Résultat négatif : rouge, signe moins, nature « perte » écrite (couleur selon la valeur réelle)", res["v"] < 0 and res["ton"] == "neg" and "erte" in res["txt"] and res["montant"].startswith("−"), str(res))
    await E("()=>{ S.orders=[]; S.expenses=[]; S.purchases=[]; render(); }"); await g.wait_for_timeout(200)
    vide = await E("()=>({ n:document.querySelectorAll('[data-kpi]').length, msg:(document.querySelector('.kp-empty')||{}).textContent||'', res:document.querySelector('[data-kpi=resultat]').dataset.tone })")
    chk("Aucune donnée : 8 cartes conservées, message explicite, résultat neutre (ni vert ni rouge)", vide["n"] == 8 and "Aucune vente livrée" in vide["msg"] and vide["res"] == "zero", str(vide))
    await E(SEED, "normal"); await g.wait_for_timeout(300)
    # responsive
    for w in LARGEURS:
        await g.set_viewport_size({"width": w, "height": 900}); await g.wait_for_timeout(350); await E("()=>render()"); await g.wait_for_timeout(250)
        st = await E("""()=>{ const grid=document.querySelector('.kp-grid'); const cards=[...grid.querySelectorAll('.kp-card')];
          const cols=new Set(cards.map(c=>Math.round(c.getBoundingClientRect().left))).size;
          const trunc=cards.filter(c=>{ const a=c.querySelector('.kp-amount'); return a.scrollWidth>a.clientWidth+1 || a.getBoundingClientRect().right>c.getBoundingClientRect().right+1; }).map(c=>c.dataset.kpi);
          const rows={}; cards.forEach(c=>{ const t=Math.round(c.getBoundingClientRect().top); (rows[t]=rows[t]||[]).push(c.getBoundingClientRect().height); });
          const inegal=Object.values(rows).filter(h=>Math.max(...h)-Math.min(...h)>1).length;
          const largeurs=Object.values(rows).map(h=>h.length);
          return { cols, trunc, inegal, lignes:largeurs, debord: document.documentElement.scrollWidth-innerWidth }; }""")
        attendu = 1 if w < 600 else (2 if w < 1200 else 4)
        chk(f"{w} px : {attendu} colonne(s), aucun montant tronqué, hauteurs égales par ligne, pas de débordement", st["cols"] == attendu and not st["trunc"] and st["inegal"] == 0 and st["debord"] <= 1, str(st))
    await capture(g, "apres")
    await g.set_viewport_size({"width": 1440, "height": 900}); await E("()=>{ ctrlPeriod={from:'2026-12-01',to:'2026-12-31'}; render(); }"); await g.wait_for_timeout(300)
    await E("()=>scrollTo(0, document.querySelector('.kp-wrap').getBoundingClientRect().top+scrollY-120)"); await g.screenshot(path=os.path.join(SHOTS, "kpi-apres-periode-1440.png"))
    await E("()=>{ document.documentElement.setAttribute('data-theme','dark'); render(); }"); await g.wait_for_timeout(300)
    await E("()=>scrollTo(0, document.querySelector('.kp-wrap').getBoundingClientRect().top+scrollY-120)"); await g.screenshot(path=os.path.join(SHOTS, "kpi-apres-sombre-1440.png"))
    await E("()=>{ document.documentElement.removeAttribute('data-theme'); ctrlPeriod={from:'',to:''}; render(); }")
    # filtres et effets de bord
    await g.set_viewport_size({"width": 1440, "height": 900}); await E("()=>{ tab='control'; render(); }"); await g.wait_for_timeout(300)
    await g.fill("#ct-from", "2026-12-01"); await g.fill("#ct-to", "2026-12-31"); await g.click("#ct-apply"); await g.wait_for_timeout(400)
    chk("Filtre de période : appliqué par le bouton, valeurs recalculées", await E(LIRE) == await E(REF, {"f": "2026-12-01", "t": "2026-12-31"}))
    dash = await E("()=>{ tab='dash'; render(); return document.querySelectorAll('.kp-card').length; }")
    chk("Aucun effet de bord : le tableau de bord garde ses propres cartes", dash == 0 and await E("()=>document.querySelectorAll('.cards .card').length") >= 6)
    errs = [x for x in log.items if x[1] == "pageerror"]
    chk("Aucune erreur JavaScript", not errs, str(errs[:3]))

asyncio.run(main())
