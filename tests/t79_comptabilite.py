"""Comptabilité et factures : bilan toujours équilibré, stock, avances, TVA et crédit reporté, règlements des fournisseurs, clôture figée,
écritures ajoutées, factures et avoirs numérotés, facture automatique à la livraison et correction, deux postes, hors réseau, droits, téléphone. DISTRIVIA_SHOTS=dossier pour les captures."""
import asyncio, sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from harness import *
SHOTS = os.environ.get("DISTRIVIA_SHOTS"); R = []
def chk(n, ok, d=""): R.append((n, bool(ok))); print("OK  " if ok else "FAIL", n, ("" if ok else str(d)[:900]), flush=True)
def nb(t): return re.sub(r"[\s\u00a0\u202f]", "", t)

# mois M-2 et M-1 par rapport à aujourd'hui ; une vente payée d'avance le premier mois, livrée le second
SEED = r"""async()=>{
  const mo=n=>{ const t=today(); return new Date(Date.UTC(+t.slice(0,4),+t.slice(5,7)-1-n,1)).toISOString().slice(0,7); }, A=mo(2), B=mo(1);
  S.settings.tvaEnabled=true; S.settings.tvaRate=18; S.settings.ninea='0099887 2V3'; S.settings.company.name='DISTRIVIA GROUP'; S.settings.company.address='Dakar, Sénégal';
  const p={id:nid(),name:'Gobelets 25 cl',family:'Restauration',price:2360,cost:1000,stock:0,alert:1,unit:'paquet'}; S.products.push(p);
  const mv=(q,t,d,x,ref)=>{ stockMove(p,q,t,ref||'',''); const m=S.stockMoves.slice().sort((a,b)=>b.id-a.id)[0]; m.date=d; m.ts=d+' 10:00'; Object.assign(m,x||{}); };
  const c={id:nid(),matricule:nextMatricule(),name:'Resto Teranga',dial:'+221',local:'771112233',phone:'+221 771112233',tier:'detail',remise:0,customPrices:{},zone:'Plateau'}; S.clients.push(c);
  const f={id:nid(),name:'Shenzhen Pack',zone:'Chine'}; S.suppliers.push(f);
  mv(100,'creation',A+'-05');
  const pu={id:nid(),num:'ACH-0001',date:A+'-06',supplierId:f.id,ref:'',amount:59000,status:'Reçu',received:true,stockApplied:true,receivedAt:A+'-10',tvaDeductible:true,lines:[{productId:p.id,qty:50,cost:1180}],by:'t',pays:[{id:nid(),date:A+'-12',ts:A+'-12 10:00',amount:20000,method:'Virement bancaire',by:'t'}]}; S.purchases.push(pu); mv(50,'achat',A+'-10',null,'ACH-0001');
  const o={id:nid(),num:'CMD-0001',date:A+'-14',clientId:c.id,payMode:'comptant',lines:[{productId:p.id,qty:10,price:2360}],status:'paid',delivered:true,deliveredDate:B+'-05',shipments:[{id:nid(),date:B+'-05',ts:B+'-05 09:00',lines:[{productId:p.id,qty:10}]}],payments:[{id:nid(),date:A+'-15',ts:A+'-15 10:00',amount:5000,method:'Wave',by:'t'},{id:nid(),date:B+'-06',ts:B+'-06 10:00',amount:18600,method:'Espèces',by:'t'}]}; S.orders.push(o); S.orderSeq=2; S.poSeq=2; mv(-10,'vente',B+'-05',{orderId:o.id,shipId:o.shipments[0].id},'CMD-0001');
  const d0=new Date(Date.parse(A+'-01T00:00:00Z')-864e5).toISOString().slice(0,10), r=CPT.ajouter({kind:'depart',date:d0,label:'Départ',lines:[{a:'521',d:1000000,c:0},{a:'101',d:0,c:1000000}]});
  await save(); render(); return {A,B,fa:CPT.finMois(A+'-01'),fb:CPT.finMois(B+'-01'),p:p.id,c:c.id,o:o.id,pu:pu.id,d0,ko:r.ko||''}; }"""
# chaque écriture est équilibrée, chaque bilan l'est à toutes les dates, la somme des lignes du bilan vient des écritures
COHERENT = r"""()=>{ const bad=[], E=CPT.ecritures('',''); E.forEach(e=>{ const s=e.lines.reduce((a,l)=>a+l.debit-l.credit,0); if(s || e.lines.some(l=>l.debit<0||l.credit<0||!Number.isInteger(l.debit)||!Number.isInteger(l.credit))) bad.push(e.num+' '+s); });
  const J=[...new Set(E.map(e=>e.date))]; J.filter((d,i)=>i%Math.ceil(J.length/12)===0).concat(today()).forEach(d=>{ const b=CPT.bilan(d); if(b.totalActif!==b.totalPassif) bad.push('bilan '+d+' '+(b.totalActif-b.totalPassif)); const v=CPT.valeurs([d])[0], s=CPT.soldes(d)['311']||0; if(v!==s) bad.push('stock '+d+' '+v+'/'+s); });
  const r=DistriviaCalcul.receivables(S.orders).due, c=CPT.soldes(today())['411']||0; if(r!==c) bad.push('clients '+c+'/'+r); return bad; }"""
HASARD = r"""(graine)=>{ let g=graine; const h=n=>{ g=(g*1103515245+12345)%2147483648; return g%n; }, J=n=>new Date(Date.now()-n*864e5).toISOString().slice(0,10), P=S.products, M=['Espèces','Wave','Orange Money','Virement bancaire','Chèque'];
  for(let i=0;i<160;i++){ const k=h(8), d=J(h(100)), p=P[h(P.length)], ts=d+' '+String(8+h(10)).padStart(2,'0')+':00';
    if(k<3){ const q=1+h(6), pr=[1500,3333.33,2360][h(3)], liv=h(4), n=h(3)===0?2:1, o={id:nid(),num:'H-'+i,date:d,clientId:S.clients[0].id,lines:[{productId:p.id,qty:q*n,price:pr}],payments:[],status:'pending',delivered:liv>0,shipments:[],tvaApplicable:h(5)>0}, T=Math.round(q*n*pr);
      if(liv) for(let x=0;x<n;x++) o.shipments.push({id:nid(),date:d,ts,lines:[{productId:p.id,qty:q}]}); if(h(3)) o.payments.push({id:nid(),date:J(h(100)),ts,amount:h(2)?T:Math.ceil(T/3),method:M[h(5)]});
      if(liv===3){ const a=Math.round(pr); o.returns=[{id:nid(),num:'AVH-'+i,date:today(),ts:now(),lines:[{i:0,qty:1}],amount:a,refund:0,credit:Math.max(0,a-(T-DistriviaCalcul.payEvents(o).reduce((s,x)=>s+x.amount,0)))}]; }
      if(h(9)===0){ o.status='cancelled'; o.delivered=false; o.cancelledAt=now(); const v=o.payments.reduce((a,x)=>a+x.amount,0); if(v) o.cancelSettle={mode:h(2)?'refund':'credit',amount:v,method:'Espèces',date:today(),ts:now()}; } S.orders.push(o); }
    else if(k===3){ const a=(1+h(20))*1000; S.purchases.push({id:nid(),num:'HA-'+i,date:d,supplierId:S.suppliers[0].id,amount:a+500,status:h(2)?'Reçu':'Commandé',receivedAt:d,stockApplied:false,lines:[],tvaDeductible:h(2)>0,fees:[{id:'f'+i,type:'transport',amount:500,tva:h(2)?76:0,date:d}],pays:h(2)?[{id:nid(),date:J(h(100)),ts,amount:Math.round(a/2),method:M[h(5)]}]:[]}); }
    else if(k===4) S.expenses.push({id:nid(),label:'x',category:['Loyer','Marketing','Autre','Transport / carburant'][h(4)],amount:1000+h(9000),method:M[h(5)],date:d,ts});
    else if(k===5) S.cashMoves.push({id:nid(),kind:h(2)?'deposit':'apport',amount:1000+h(5000),method:'Espèces',date:d,ts});
    else if(k===6){ const q=h(2)?h(30):-h(5); stockMove(p,q,['perte','inventaire','achat'][h(3)],'',''); const m=S.stockMoves.slice().sort((a,b)=>b.id-a.id)[0]; m.date=d; m.ts=ts; }
    else if(k===7){ const f=h(20)*1000, t=f+h(2)*500-h(2)*500; S.cashSessions.push({id:nid(),openedAt:ts,closedAt:d+' 23:00',openingFloat:f,openingFloatSnap:f,countedAmount:Math.max(0,t),gap:Math.max(0,t)-f}); } } }"""

SRV = ['invoice_change','invoice_change','paid_edit_motif,invoice_lines','entry_remove','entry_change','supplier_pay']

async def main():
    serve(); log = Log()
    async with async_playwright() as pw:
        br, ctx = await new_ctx(pw, un_processus=True); g = await ctx.new_page(); log.attach(g, "gestion"); E = g.evaluate
        g.on("dialog", lambda d: asyncio.create_task(d.accept()))
        g.set_default_timeout(6000); await g.goto(url("gestion")); await owner_login(g)
        if await g.locator("#su-name").count():
            await g.fill("#su-name","Ablaye"); await g.fill("#su-login","ablaye"); await g.fill("#su-pass","test1234"); await g.fill("#su-pass2","test1234"); await g.click("#su-go"); await g.wait_for_timeout(1500)
        I = await E(SEED); ref = await E("()=>window.__serverRefusal"); chk("Jeu de départ accepté par le serveur", not ref, ref); w = g.wait_for_timeout; txt = lambda s="#root": g.inner_text(s)
        async def shot(n, p=None):
            if SHOTS: await (p or g).wait_for_timeout(1900); await (p or g).screenshot(path=os.path.join(SHOTS, n + ".png"), full_page=True)
        async def vue(v): await E("v=>{ closeModal(); if(route) exitRecord(); acctPeriod={from:'',to:''}; CPTV.etat.vue=v; tab='accounting'; render(); }", v); await w(250)
        so = lambda d: E("d=>CPT.soldes(d)", d); G = lambda s, a: s.get(a, 0)

        # ===== calculs, comparés à la main =====
        chk("Situation de départ acceptée", I["ko"] == "", I["ko"])
        a = await so(I["fa"]); chk("Fin du 1er mois : avance 5 000, rien en vente, fournisseur 39 000, TVA 9 000, stock 150 000", [G(a,k) for k in ("4191","411","701","401","4452","311","5521","521")] == [-5000,0,0,-39000,9000,150000,5000,980000], a)
        b = await so(I["fb"]); chk("Fin du 2e mois : vente 20 000 hors TVA à la livraison, avance soldée, stock 140 000", [G(b,k) for k in ("4191","411","701","4431","311","571")] == [0,0,-20000,-3600,140000,18600], b)
        r = await E("([a,b,c,d])=>[CPT.resultat(a,b),CPT.resultat(c,d)].map(x=>[x.ventes,x.achatsNets,x.net])", [I["A"]+"-01", I["fa"], I["B"]+"-01", I["fb"]]); chk("Résultat : 0 puis 10 000", r == [[0,0,0],[20000,10000,10000]], r)
        t = await E("([a,b,c,d])=>[CPT.tva(a,b),CPT.tva(c,d)].map(x=>[x.collectee,x.deductible,x.report,x.aPayer])", [I["A"]+"-01", I["fa"], I["B"]+"-01", I["fb"]]); chk("TVA : crédit de 9 000 reporté, puis 5 400", t == [[0,9000,0,-9000],[3600,0,9000,-5400]], t)
        bl = await E("d=>CPT.bilan(d)", I["fb"]); chk("Bilan équilibré : 1 149 000", bl["totalActif"] == bl["totalPassif"] == 1149000, bl)
        chk("Cohérence : écritures, bilans, stock, clients", not (x := await E(COHERENT)), x)

        # ===== clôture =====
        chk("Un mois en cours ne se clôt pas", "terminé" in (await E("()=>CPT.clore(CPT.finMois(today())).ko||''")))
        await vue("cloture"); await shot("cloture"); await g.click("[data-cpt^='clore:']"); await w(200); await g.click("#cf-yes"); await w(900)
        chk("Premier mois clos depuis l'écran", (x := await E("()=>CPT.closJusqua()")) == I["fa"], [x, await E("()=>[document.querySelector('#toast')?.innerText, window.__serverRefusal]")]); await E("d=>{ CPT.clore(d); return save(); }", I["fb"])
        c = await so(I["fb"]); chk("TVA passée en crédit à reporter : 5 400", G(c,"4449") == 5400 and G(c,"4431") == G(c,"4452") == 0, c)
        av = await E("([a,b])=>[CPT.bilan(a),CPT.bilan(b)].map(x=>JSON.stringify([x.actif,x.passif]))", [I["fa"], I["fb"]])
        await E("d=>{ S.expenses.push({id:nid(),label:'Oubli',category:'Loyer',amount:2000,method:'Virement bancaire',date:d,ts:d+' 10:00',by:'t'}); S.orders[0].lines[0].price=2950; }", I["A"]+"-20")
        ap = await E("([a,b])=>[CPT.bilan(a),CPT.bilan(b)].map(x=>JSON.stringify([x.actif,x.passif]))", [I["fa"], I["fb"]]); chk("Opérations changées après clôture : bilans des mois clos inchangés", av == ap, [av, ap])
        s = await E("()=>CPT.soldes(today())"); chk("…et reportées au mois ouvert, TVA comprise", G(s,"622") == 2000 and G(s,"701") == -25000 and G(s,"4431") == -900 and len(await E("()=>CPT.ecarts()")) == 2, s)
        chk("Cohérence après changement", not (x := await E(COHERENT)), x); chk("Date dans un mois clos refusée", "clos" in await E("d=>CPT.ajouter({date:d,label:'x',lines:[{a:'521',d:5},{a:'101',c:5}]}).ko", I["A"]+"-20"))
        chk("Rien n'est ajouté aux clôtures enregistrées", await E("()=>S.ecritures.filter(e=>e.kind==='cloture').every(e=>Object.keys(e).sort().join()==='bal,by,id,kind,to,ts,tva')"))
        await E("()=>{ S.expenses.pop(); S.orders[0].lines[0].price=2360; return save(); }")
        await E("()=>{ const g=JSON.stringify(S); window.__g=g; }")
        for n in (7, 42, 2026):
            await E(HASARD, n); x = await E(COHERENT); chk(f"160 opérations au hasard (tirage {n}) : tout reste équilibré", not x, x[:6]); await E("()=>{ S=JSON.parse(window.__g); migrate(); CPT.oublier(); }")

        # ===== règlement d'un fournisseur, écriture ajoutée =====
        await E("()=>{ let c; while((c=CPT.rouvrir('Jeu de test'))); return save(); }"); chk("Mois rouverts par l'administrateur", await E("()=>CPT.closJusqua()===''&&!window.__serverRefusal&&S.ecritures.filter(e=>e.off).length===2"))
        await E("id=>goRecord('purchase',id)", I["pu"]); await w(300); t = nb(await txt()); chk("Fiche achat : reste à régler 39 000, déjà réglé 20 000", "39000F" in t and "20000F" in t and "Règlementdufournisseur" in t, t[:600]); await shot("achat")
        await g.click("[data-cpt^='regler:']"); await w(200); await g.fill("#rg-m", "50000"); await g.click("#rg-ok"); await w(1300); chk("Plus que le reste : refusé", await E("()=>S.purchases[0].pays.length") == 1)
        await g.fill("#rg-m", "9000"); await g.click("[data-pm='Espèces']"); await g.click("#rg-ok"); await w(1300); chk("Espèces sans caisse ouverte : refusé", await E("()=>S.purchases[0].pays.length") == 1 and "caisse" in await g.inner_text("#toast"))
        await E("()=>{ closeModal(); S.cashSessions.push({id:nid(),openedAt:now(),openedBy:'Ablaye',openingFloat:18600}); return save(); }"); await w(300)
        await E("id=>goRecord('purchase',id)", I["pu"]); await w(1300); await g.click("[data-cpt^='regler:']"); await w(200); await g.fill("#rg-m", "9000"); await g.click("[data-pm='Espèces']"); await g.fill("#rg-r", "Reçu 12"); await g.click("#rg-ok"); await w(1200)
        x = await E("()=>{ const s=cashSession(), T=cashTotals(sessionMovements(s.openedAt,null), s.openingFloat), c=CPT.soldes(today()); return [T.cashTheo, T.sorties, c['571'], c['401'], CPT.dette(S.purchases[0]).reste, c['585']||0]; }"); chk("Réglé en espèces : tiroir, caisse et dette d'accord", x == [9600, 9000, 9600, -30000, 30000, 0], x)
        chk("Journal de caisse : le règlement est nommé", any("Fournisseur" in l for l in await E("()=>exportListe('cash','','').lignes.map(l=>l.join('|'))")))
        await g.click("[data-cpt^='regannul:'] >> nth=0"); await w(200); await g.fill("#mt-motif", "Erreur de saisie"); await g.click("#mt-ok"); await w(1200)
        x = await E("()=>{ const s=cashSession(), T=cashTotals(sessionMovements(s.openedAt,null), s.openingFloat); return [T.cashTheo, CPT.dette(S.purchases[0]).reste, S.purchases[0].pays.length]; }"); chk("Règlement annulé : opération inverse, rien d'effacé", x == [18600, 39000, 3], x)
        await g.click("[data-cpt^='echeance:']"); await w(150); await g.fill("#re-d", I["B"]+"-20"); await g.click("#re-ok"); await w(900); await vue("synthese"); t = await txt(); chk("Achat échu signalé dans la synthèse", "échéance passée" in t, t[:500]); await shot("synthese")
        await vue("ecritures"); await g.click("[data-cpt='modeles']"); await w(200); await shot("modeles"); await g.click("[data-cpt='modele:virement']"); await w(150); await g.fill("#co-m", "5000"); await g.fill("#co-fr", "50"); await g.click("#co-save"); await w(1000)
        s = await so(await E("()=>today()")); chk("Transfert de Wave vers la banque, frais à part", G(s,"5521") == 0 and G(s,"521") == 984950 and G(s,"631") == 50, s)
        chk("La caisse ne se touche pas à la main ; une écriture bancale est refusée", await E("()=>[CPT.ajouter({date:today(),label:'x',lines:[{a:'571',d:5},{a:'101',c:5}]}).ko, CPT.ajouter({date:today(),label:'x',lines:[{a:'521',d:5},{a:'101',c:6}]}).ko].every(Boolean)"))
        await shot("ecritures"); await g.click("[data-cpt^='inverser:'] >> nth=0"); await w(200); await g.fill("#mt-motif", "Mauvais montant"); await g.click("#mt-ok"); await w(1000); s = await so(await E("()=>today()")); chk("Écriture annulée par son inverse", G(s,"5521") == 5000 and G(s,"631") == 0, s)
        await vue("etats"); chk("Bilan à l'écran : équilibré", "Équilibré" in await txt("#cpt-bilan")); await shot("bilan"); await vue("tva"); await shot("tva")
        for f in ("month","year"):
            v = await E("async([f,m])=>{ const base=DOC.pdf; let T=[]; DOC.pdf=o=>{ const D=base(o), t=D.doc.text; D.doc.text=function(s){ T.push([].concat(s).join(' ')); return t.apply(this,arguments); }; return D; }; try{ const d=f==='month'?pdfClosing(m+'-01',CPT.finMois(m+'-01'),f,monthLabelFr(m)):pdfClosing(m.slice(0,4)+'-01-01',m.slice(0,4)+'-12-31',f,'Exercice'); return { t:T.join('|'), n:d.internal.getNumberOfPages(), b:d.output('datauristring').split(',')[1] }; } finally{ DOC.pdf=base; } }", [f, I["B"]])
            T = v["t"].split("|"); i = T.index("Total de l'actif") if "Total de l'actif" in T else -1; chk(f"Dossier {f} : bilan équilibré et balance", i > 0 and T[i+1] == T[i+3] and "équilibrée" in v["t"], T[i:i+5])
            if SHOTS: open(os.path.join(SHOTS, f"dossier-{f}.pdf"), "wb").write(__import__("base64").b64decode(v["b"]))

        # ===== factures =====
        await vue("factures"); t = nb(await txt()); chk("À facturer : la commande livrée", "CMD-0001" in t and "23600F" in t, t[:500]); await shot("factures-a-faire")
        await g.click("[data-cpt^='facturer:']"); await w(200); await g.fill("#cf-nom", "Teranga SARL"); await g.fill("#cf-adr", "12 rue Carnot, Dakar"); await g.fill("#cf-nin", "0012345 2G3"); await shot("facturer")
        async with g.expect_download() as dl: await g.click("#cf-ok")
        d = await dl.value; an = (await E("()=>today()"))[:4]; chk("Facture émise et téléchargée", d.suggested_filename == f"Facture FAC-{an}-0001 Teranga SARL.pdf", d.suggested_filename)
        if SHOTS: await d.save_as(os.path.join(SHOTS, "facture.pdf"))
        f = await E("()=>S.orders[0].invoices[0]"); chk("Montants : 20 000 HT, 3 600 de TVA, 23 600 TTC", [f["ht"], f["tva"], f["ttc"], f["client"]["ninea"]] == [20000, 3600, 23600, "0012345 2G3"], f)
        LIRE = "async n=>{ const o=S.orders.find(o=>FACT.liste(o).some(f=>f.num===n)||FACT.suivi(o).avoirs.some(a=>a.num===n)), f=FACT.liste(o).find(f=>f.num===n), base=DOC.pdf; let T=[]; DOC.pdf=x=>{ T.push(x.titre,x.ref); const D=base(x), t=D.doc.text; D.doc.text=function(s){ T.push([].concat(s).join(' ')); return t.apply(this,arguments); }; return D; }; try{ const d=f?FACT.pdf(o,f):FACT.pdfAvoir(o,FACT.suivi(o).avoirs.find(a=>a.num===n)); return [T.join(' | '), d.output('datauristring').split(',')[1]]; } finally{ DOC.pdf=base; } }"
        t, _ = await E(LIRE, f["num"]); chk("Mentions obligatoires sur la facture", all(x in nb(t) for x in map(nb, [f["num"], "DISTRIVIA GROUP", "0099887 2V3", "Teranga SARL", "12 rue Carnot", "0012345 2G3", "TVA 18 %", "Total TTC", "23 600 F", "vingt-trois mille six cents"])), t)
        so1 = await so(await E("()=>today()")); chk("Facturer ne change aucun compte", G(so1,"701") == -20000 and G(so1,"411") == 0, so1)
        chk("Même commande : plus rien à facturer", "Rien" in await E("()=>FACT.emettre(S.orders[0],{nom:'x'}).ko"))
        await E("()=>{ S.clients[0].factNom='Autre nom'; S.products[0].name='Autre produit'; S.settings.company.address='Thiès'; }"); t, _ = await E(LIRE, f["num"]); chk("Une facture émise ne bouge plus", "Teranga SARL" in t and "Gobelets 25 cl" in t and "Thiès" not in t and "Autre" not in t, t)
        await E("()=>{ S.settings.company.address='Dakar, Sénégal'; S.products[0].name='Gobelets 25 cl'; }")
        # retour après facture : facture d'avoir
        await E("()=>openReturn(S.orders[0].id)"); await w(200); await g.fill("[data-rti='0']", "2"); await g.fill("#rt-reason", "Cartons abîmés"); await g.select_option("#rt-refund", "credit"); await w(100); await g.click("#rt-ok"); await w(1200)
        a = await E("()=>FACT.suivi(S.orders[0])"); chk("Retour de 2 : avoir de 4 720 sur la facture", len(a["avoirs"]) == 1 and a["avoirs"][0]["amount"] == 4720 and a["avoirs"][0]["sur"][0]["num"] == f["num"] and a["aFacturer"] == 0, a)
        t, b64 = await E(LIRE, a["avoirs"][0]["num"]); chk("L'avoir cite la facture corrigée", "Facture d'avoir" in t and f["num"] in t and "4720F" in nb(t) and "Cartons abîmés" in t, t)
        if SHOTS: open(os.path.join(SHOTS, "avoir.pdf"), "wb").write(__import__("base64").b64decode(b64))
        s = await so(await E("()=>today()")); chk("Comptes : vente réduite, 4 720 gardés en avoir, stock remonté", G(s,"701") == -16000 and G(s,"4191") == -4720 and G(s,"311") == 142000, s)
        await E("()=>goRecord('order',S.orders[0].id)"); await w(300); chk("Fiche commande : facture et avoir", f["num"] in await txt() and "avoir sur" in await txt()); await shot("commande")
        # livraison en deux fois : deux factures ; annulation : avoir
        r = await E("""async()=>{ const p=S.products[0], o={id:nid(),num:'CMD-0002',date:today(),clientId:S.clients[0].id,payMode:'credit',lines:[{productId:p.id,qty:10,price:2360}],status:'pending',delivered:false,payments:[],shipments:[]}; S.orders.push(o); S.orderSeq=3;
          const env=q=>{ const sh={id:nid(),date:today(),ts:now(),lines:[{productId:p.id,qty:q}]}; stockMove(p,-q,'vente',o.num,'','principal',{orderId:o.id,shipId:sh.id}); o.shipments.push(sh); }, c={nom:'Teranga SARL',adresse:'x',ninea:''};
          env(4); const a=FACT.emettre(o,c).f; await save(); const x=S.orders.find(z=>z.num==='CMD-0002'); const e2=q=>{ const sh={id:nid(),date:today(),ts:now(),lines:[{productId:p.id,qty:q}]}; stockMove(S.products[0],-q,'vente',x.num,'','principal',{orderId:x.id,shipId:sh.id}); x.shipments.push(sh); x.delivered=true; x.deliveredDate=today(); }; e2(6); const b=FACT.emettre(x,c).f; await save(); return { a:[a.num,a.ttc], b:[b.num,b.ttc], reste:FACT.suivi(x).aFacturer, ref:window.__serverRefusal }; }""")
        chk("Livrée en deux fois : 9 440 puis 14 160, numéros qui se suivent", r["a"] == [f"FAC-{an}-0002", 9440] and r["b"] == [f"FAC-{an}-0003", 14160] and r["reste"] == 0 and not r["ref"], r)
        await E("()=>cancelOrderWithReason(S.orders.find(o=>o.num==='CMD-0002').id)"); await w(200); await g.click("#co-ok"); await w(1200)
        x = await E("()=>{ const o=S.orders.find(o=>o.num==='CMD-0002'), s=FACT.suivi(o); return [o.status, FACT.liste(o).length, s.avoirs.map(a=>[a.amount,a.sur.length]), s.aFacturer, CPT.soldes(today())['701']]; }"); chk("Commande annulée : factures gardées, avoir de 23 600, vente reprise", x == ["cancelled", 2, [[23600, 2]], 0, -16000], x)
        chk("Cohérence après factures, retour et annulation", not (x := await E(COHERENT)), x)
        await vue("factures"); await g.click("[data-cpt='flt:e']"); await w(200); await shot("factures"); t = await txt(); chk("Liste des factures émises et avoirs", all(f"FAC-{an}-000{i}" in t for i in (1,2,3)) and t.count("AV-") >= 2)
        x = await E("()=>{ S.settings.tvaEnabled=false; const o=S.orders[0], n=S.settings.ninea; S.settings.ninea=''; const k=FACT.manque(); S.settings.ninea=n; const r=[FACT.taux(o),k]; S.settings.tvaEnabled=true; return r; }"); chk("TVA désactivée : pas de taux ; NINEA manquant signalé", x == [0, ["le NINEA de l'entreprise"]], x)

        # ===== deux postes, hors réseau =====
        x = await E("""()=>{ const C=x=>JSON.parse(JSON.stringify(x)), mk=(E,num,q)=>{ const p=E.products[0], o={id:E.seq++,num,date:today(),clientId:E.clients[0].id,payMode:'comptant',lines:[{productId:p.id,qty:q,price:2360}],status:'pending',delivered:true,deliveredDate:today(),payments:[],shipments:[{id:E.seq++,date:today(),ts:now(),lines:[{productId:p.id,qty:q}]}]}; E.orders.push(o); return o; };
          const garde=JSON.stringify(S), base=C(S); mk(base,'CMD-0010',1); mk(base,'CMD-0011',2); const sur=(E,n)=>{ S=C(E); const o=S.orders.find(o=>o.num===n), f=FACT.emettre(o,{nom:'x'}).f; return [S,f.num]; };
          const [A,na]=sur(base,'CMD-0010'), [B,nb1]=sur(base,'CMD-0011'), m=DistriviaMerge.mergeStates(base,B,A), n=(m.state||m).orders.flatMap(o=>FACT.liste(o).map(f=>o.num+' '+f.num)); const [D]=sur(base,'CMD-0010'), d=DistriviaMerge.mergeStates(base,D,A), rej=d.rejectedPayments.map(r=>r.kind), nd=d.state.orders.find(o=>o.num==='CMD-0010').invoices.length, e=DistriviaMerge.mergeStates(base,A,A).state.orders.find(o=>o.num==='CMD-0010').invoices.length;
          const ret=(E,n)=>{ S=C(E); const o=S.orders.find(o=>o.num===n); o.returns=[{id:nid(),num:'AV-'+String(S.avoirSeq++).padStart(4,'0'),date:today(),ts:now(),lines:[{i:0,qty:1}],amount:2360,refund:0,credit:0}]; return S; }, v=DistriviaMerge.mergeStates(base,ret(base,'CMD-0011'),ret(base,'CMD-0010')).state, avs=v.orders.flatMap(o=>[...(o.returns||[]),o.avoirAnnul].filter(Boolean).map(r=>r.num));
          const pay=(E,a)=>{ S=C(E); S.purchases[0].pays.push({id:nid(),date:today(),ts:now(),amount:a,method:'Wave',by:'t'}); return S; }, w=DistriviaMerge.mergeStates(base,pay(base,1000),pay(base,2000)).state, s2=(E,l)=>{ S=C(E); CPT.oublier(); CPT.ajouter({date:today(),label:l,lines:[{a:'521',d:5},{a:'101',c:5}]}); return S; }, z=DistriviaMerge.mergeStates(base,s2(base,'x'),s2(base,'y')).state;
          S=JSON.parse(garde); CPT.oublier(); return { meme:na===nb1, n, rej, nd, e, avs, pays:w.purchases[0].pays.length-base.purchases[0].pays.length, ecr:z.ecritures.length-base.ecritures.length, seq:m.state.invoiceSeq }; }""")
        chk("Deux factures au même moment : même numéro au départ, deux numéros à la fin", x["meme"] and sorted(l.split()[1] for l in x["n"]) == [f"FAC-{an}-000{i}" for i in range(1,6)] and f"CMD-0010 FAC-{an}-0004" in x["n"] and x["seq"] == 6, x)
        chk("Même commande facturée deux fois : une seule facture, signalée ; rejeu sans effet", x["nd"] == 1 and x["rej"] == ["fact"] and x["e"] == 1, x); chk("Avoirs : aucun numéro en double", len(x["avs"]) == len(set(x["avs"])), x["avs"]); chk("Règlements et écritures des deux postes gardés", x["pays"] == 2 and x["ecr"] == 2, x)
        await E("""async()=>{ const p=S.products[0], o={id:nid(),num:'CMD-0003',date:today(),clientId:S.clients[0].id,payMode:'comptant',lines:[{productId:p.id,qty:1,price:2360}],status:'pending',delivered:true,deliveredDate:today(),payments:[],shipments:[{id:nid(),date:today(),ts:now(),lines:[{productId:p.id,qty:1}]}]}; S.orders.push(o); stockMove(p,-1,'vente',o.num,'','principal',{orderId:o.id,shipId:o.shipments[0].id}); S.orderSeq=4; await save(); }""")
        x = await E("""async()=>{ const c=FB.commit; FB.commit=async()=>{ const e=new Error('hors réseau'); e.code='unavailable'; throw e; }; const o=S.orders.find(o=>o.num==='CMD-0003'), f=FACT.emettre(o,{nom:'x'}).f; await save(); const a=FACT.confirmee(f); FB.commit=c; await save(); return [a, FACT.confirmee(S.orders.find(o=>o.num==='CMD-0003').invoices[0])]; }"""); chk("Hors réseau : numéro pas encore définitif, puis confirmé", x == [False, True], x)
        chk("Aucun refus du serveur", not (x := await E("()=>window.__serverRefusal")), x)
        # ce que le serveur refuserait
        x = await E("""()=>{ const C=x=>JSON.parse(JSON.stringify(x)), adm={admin:true,userId:1}, v=(f,acteur)=>{ const b=C(S); f(b); const d=(s)=>({core:{ecritures:s.ecritures},sections:{orders:s.orders,purchases:s.purchases}}); return DistriviaPolitique.verifier(d(C(S)),d(b),acteur||adm); }; let r; try{ r=[s=>{s.orders[0].invoices[0].ttc=1},s=>{s.orders[0].invoices=[]},s=>{s.orders[0].lines[0].price=1},s=>{s.ecritures.pop()},s=>{s.ecritures[0].lines[0].d=1},s=>{s.purchases[0].pays.pop()}].map(f=>v(f)); }catch(e){ return String(e.stack); } return r.map(x=>x.violations.map(y=>y.code).join()); }""")
        chk("Serveur : facture, écriture, règlement jamais modifiés ni effacés", x == SRV, x)
        x = await E("""()=>{ const u=me(), g=[u.role,u.perms], r=[]; u.role='vendeur'; for(const p of [{accounting:true},{accounting:true,accounting_edit:true},{orders_pay:true}]){ u.perms=p; const o=S.orders.find(o=>o.num==='CMD-0003'), f=o.invoices; o.invoices=[]; CPTV.etat.vue='cloture'; r.push([vAccounting().includes('data-cpt="clore:'), !!CPTV.boutonCommande(o)]); o.invoices=f; } [u.role,u.perms]=g; return r; }"""); chk("Droits : voir ne permet ni de clore ni de facturer ; saisir et clore est un droit à part ; la caisse facture", x == [[False,False],[True,True],[False,True]], x)
        await E("()=>{ closeModal(); goRecord('order',S.orders[0].id); }"); await w(400); chk("Fiche d'une commande livrée et facturée : pas de bouton Modifier", await E("()=>!document.querySelector('[data-md-edit]') && !!document.querySelector('[data-cpt^=\"refaire:\"]')"))
        await E("()=>{ closeModal(); startEditOrder(S.orders[0].id); }"); chk("Commande facturée : plus modifiable", "facturée" in await g.inner_text("#toast"))

        # ===== facture automatique à chaque livraison =====
        await E("()=>{ closeModal(); if(route) exitRecord(); editOrder=null; draft=null; orderFormOpen=false; stockMove(S.products[0],200,'creation','',''); S.clients[0].factNom='Teranga SARL'; }")
        CMD = "([num,q])=>{ const p=S.products[0], o={id:nid(),num,date:today(),clientId:S.clients[0].id,payMode:'comptant',lines:[{productId:p.id,qty:q,price:2360}],status:'pending',delivered:false,payments:[]}; S.orders.push(o); return o.id; }"
        ETAT = "num=>{ const o=S.orders.find(o=>o.num===num), s=FACT.suivi(o); return { f:FACT.liste(o).map(f=>[f.num,f.ttc,f.client.nom,f.auto||0]), av:s.avoirs.map(a=>[a.num,a.amount,a.sur.map(x=>x.num).join()]), reste:s.aFacturer, liv:!!o.delivered, ref:window.__serverRefusal }; }"
        i = await E(CMD, ["CMD-0101", 3]); await E("async i=>{ await save(); await deliverOrder(i); }", i); x = await E(ETAT, "CMD-0101"); msg = await g.inner_text("#toast")
        chk("Livrer crée la facture", len(x["f"]) == 1 and x["f"][0][1:] == [7080, "Teranga SARL", 1] and x["reste"] == 0 and not x["ref"] and "facture créée" in msg, [x, msg])
        i = await E(CMD, ["CMD-0102", 5]); await E("async i=>{ await save(); const o=S.orders.find(o=>o.id===i); recordShipment(o,{[o.lines[0].productId]:2},''); await save(); }", i); x = await E(ETAT, "CMD-0102"); chk("Livraison en partie : facture de la partie livrée", [f[1] for f in x["f"]] == [4720] and not x["liv"] and not x["ref"], x)
        x = await E("""i=>{ const o=S.orders.find(o=>o.id===i), l=o.lines[0], p=l.productId; return [FACT.garder(o,[{productId:p,qty:2,price:2360}]), !!FACT.garder(o,[{productId:p,qty:1,price:2360}]), !!FACT.garder(o,[{productId:p,qty:5,price:2000}]), FACT.garder(o,[{productId:-1,qty:1,price:5},{productId:p,qty:2,price:2360},{productId:p,qty:9,price:2000}])]; }""", i); chk("Le reste d'une commande en partie facturée peut changer, pas ce qui est facturé", x == ["", True, True, ""], x)
        await E("i=>startEditOrder(i)", i); await w(300); await E("()=>{ draft.lines.unshift({productId:S.products[0].id,qty:1,price:2000}); draft.lines[1].qty=4; render(); }"); await w(200); await g.click("#o-save"); await w(900)
        await E("async i=>{ await deliverOrder(i); }", i); x = await E(ETAT, "CMD-0102"); chk("Modifiée puis livrée : la 2e facture porte seulement le reste", [f[1] for f in x["f"]] == [4720, 2*2360+2000] and x["reste"] == 0 and not x["ref"], x)
        # coordonnées fausses : avoir, puis facture neuve
        i = await E("()=>S.orders.find(o=>o.num==='CMD-0101').id"); n1 = (await E(ETAT, "CMD-0101"))["f"][0][0]; s0 = await so(await E("()=>today()")); await E("i=>goRecord('order',i)", i); await w(300); await shot("corriger-fiche"); await g.click("[data-cpt^='refaire:']"); await w(200); await shot("corriger"); await g.click("#cf-ok"); await w(150); m0 = await g.inner_text("#toast")
        await g.fill("#cf-nom", "Mairie de Dakar"); await g.fill("#cf-nin", "77 2G3")
        await w(1300)      # un deuxième appui du même bouton est ignoré pendant 1,2 s
        async with g.expect_download() as dl: await g.click("#cf-ok")
        await dl.value; await w(600); x = await E(ETAT, "CMD-0101"); s1 = await so(await E("()=>today()"))
        chk("Corriger : un avoir annule la facture, une neuve la remplace, aucun compte ne bouge", "Rien n'a changé" in m0 and len(x["f"]) == 2 and x["f"][1][1:] == [7080, "Mairie de Dakar", 0] and [a[1:] for a in x["av"]] == [[7080, n1]] and x["reste"] == 0 and s0 == s1 and not x["ref"], [x, m0])
        t, _ = await E(LIRE, x["av"][0][0]); chk("Avoir de correction : au nom et sur le numéro de la facture fausse", "Teranga SARL" in t and n1 in t and "7080F" in nb(t), t)
        await E("()=>{ exitRecord(); openReturn(S.orders.find(o=>o.num==='CMD-0101').id); }"); await w(200); await g.fill("[data-rti='0']", "1"); await g.fill("#rt-reason", "Abîmé"); await g.click("#rt-ok"); await w(1000); y = await E(ETAT, "CMD-0101"); chk("Retour ensuite : l'avoir corrige la facture neuve", y["av"][-1][1:] == [2360, y["f"][1][0]] and len(y["av"]) == 2 and y["reste"] == 0, y)
        # comptoir, même sans nom de client ; mention manquante ; livreur sans autre droit
        x = await E("""async()=>{ if(!S.cashSessions.some(c=>!c.closedAt)) S.cashSessions.push({id:nid(),openedAt:now(),openingFloat:0,openingFloatSnap:0,by:me().name}); posState={clientId:null,lines:[{productId:S.products[0].id,qty:1}],q:'',fam:'',method:'Wave',paid:null,recv:0,view:'products'}; await posValidate(); const o=S.orders[S.orders.length-1], r=[o.channel,FACT.liste(o).map(f=>f.client.nom),!!document.querySelector(".done-acts [data-cpt^='fpdf:']"),window.__serverRefusal]; closeModal(); return r; }"""); chk("Vente au comptoir : facture aussi, à télécharger depuis l'écran de fin", x == ["comptoir", ["Client comptoir"], True, None] or x[:3] == ["comptoir", ["Client comptoir"], True] and not x[3], x)
        i = await E(CMD, ["CMD-0103", 1]); await E("async i=>{ const n=S.settings.ninea; S.settings.ninea=''; await save(); await deliverOrder(i); S.settings.ninea=n; await save(); }", i); x = await E(ETAT, "CMD-0103"); m0 = await g.inner_text("#toast"); chk("NINEA manquant : la livraison passe, la facture attend", x["liv"] and not x["f"] and x["reste"] == 2360 and "NINEA" in m0, [x, m0])
        x = await E("""()=>{ const C=x=>JSON.parse(JSON.stringify(x)), b0=C(S), p=S.products[0].id, d=s=>({core:{},sections:{orders:s.orders}}), o0={id:990001,num:'CMD-0199',date:today(),clientId:S.clients[0].id,lines:[{productId:p,qty:2,price:2360}],status:'pending',delivered:false,payments:[],shipments:[]}; b0.orders.push(o0);
          const H=DistriviaPolitique, liv={admin:false,userId:9,permissions:['VALIDATE_DELIVERY','livraisons.modifier']}, essai=(f,base)=>{ const b=C(base||b0); f(b.orders[b.orders.length-1]); try{ return H.verifier(d(C(base||b0)),d(b),liv).violations.map(v=>v.code).filter(c=>/invoice/.test(c)).join(); }catch(e){ return String(e); } };
          const F={id:'fz',num:'FAC-X',auto:1,ttc:4720,lines:[{i:0,productId:p,u:2360,qty:2}]}, livre=o=>{ o.shipments=[{id:990002,date:today(),ts:now(),lines:[{productId:p,qty:2}]}]; o.delivered=true; }; const b1=C(b0), z=b1.orders[b1.orders.length-1]; livre(z); z.invoices=[F];
          return [essai(o=>{livre(o);o.invoices=[F];}), essai(o=>{o.invoices=[F];}), essai(o=>{o.avoirsFact=[{id:'a',num:'AV-9',lines:[]}];},b1)]; }"""); chk("Serveur : le livreur crée la facture avec sa livraison, jamais à part", x == ["", "invoice_add", "invoice_add"], x)
        # deux postes
        x = await E("""()=>{ const C=x=>JSON.parse(JSON.stringify(x)), garde=JSON.stringify(S), base=C(S), p=base.products[0].id, mk=(num,q,f)=>{ const o={id:base.seq++,num,date:today(),clientId:base.clients[0].id,payMode:'credit',lines:[{productId:p,qty:q,price:2360}],status:'pending',delivered:false,payments:[],shipments:[]}; base.orders.push(o); }; mk('D-1',4); mk('D-2',4); mk('D-3',4); base.orders.forEach(o=>{});
          const sur=(n,f,b)=>{ S=C(b||base); CPT.oublier(); f(S.orders.find(o=>o.num===n)); return S; }, liv=q=>o=>{ const r=recordShipment(o,{[p]:q},''); if(r.err) throw r.err; }, M=(b,l,r)=>{ const m=DistriviaMerge.mergeStates(b,l,r); return m; }, vu=(m,n)=>{ const o=m.state.orders.find(o=>o.num===n); S=m.state; const s=FACT.suivi(o); return { f:FACT.liste(o).map(f=>f.ttc), nums:new Set(m.state.orders.flatMap(o=>FACT.liste(o).map(f=>f.num))).size===m.state.orders.flatMap(o=>FACT.liste(o)).length, enc:s.encours[0], reste:s.aFacturer, av:s.avoirs.length, ko:m.rejectedPayments.map(r=>r.kind).join(), st:o.status }; };
          const r={};
          r.parts=vu(M(base,sur('D-1',liv(1)),sur('D-1',liv(3))),'D-1'); r.double=vu(M(base,sur('D-1',liv(4)),sur('D-1',liv(4))),'D-1'); r.trop=vu(M(base,sur('D-1',liv(3)),sur('D-1',liv(2))),'D-1');
          const conf=FB.ok; const b2=C(sur('D-2',liv(4))); FB.ok=false; const cor=nom=>o=>{ const k=FACT.corriger(o,{nom},'x'); if(k.ko) throw k.ko; };
          r.cor=vu(M(b2,sur('D-2',cor('A'),b2),sur('D-2',cor('B'),b2)),'D-2');
          const ann=o=>{ FACT.annulee(o,'x'); o.status='cancelled'; o.delivered=false; o.cancelledAt=now(); o.cancelledBy='t'; o.cancelReason='x'; };
          r.annIci=vu(M(base,sur('D-3',ann),sur('D-3',liv(2))),'D-3'); r.annLa=vu(M(base,sur('D-3',liv(2)),sur('D-3',ann)),'D-3'); r.corAnn=vu(M(b2,sur('D-2',ann,b2),sur('D-2',cor('B'),b2)),'D-2');
          FB.ok=conf; S=JSON.parse(garde); CPT.oublier(); return r; }""")
        ok = all(v["nums"] for v in x.values()); chk("Deux postes livrent chacun une part : deux factures gardées, numéros différents", ok and sorted(x["parts"]["f"]) == [2360, 7080] and x["parts"]["reste"] == 0 and x["parts"]["ko"] == "", x["parts"])
        chk("Même livraison sur deux postes : une seule facture, sans fausse alerte de facture", x["double"]["f"] == [9440] and x["double"]["enc"] == 4 and "fact" not in x["double"]["ko"] and x["trop"]["f"] == [4720] and x["trop"]["reste"] == 0, [x["double"], x["trop"]])
        chk("Corrigée sur deux postes : une seule correction", len(x["cor"]["f"]) == 2 and x["cor"]["av"] == 1 and x["cor"]["enc"] == 4, x["cor"])
        chk("Annulée ici, livrée ou corrigée ailleurs : l'avoir couvre tout ; l'inverse : pas de facture", x["annIci"]["st"] == "cancelled" and x["annIci"]["av"] == 1 and x["annLa"]["f"] == [] and x["corAnn"]["av"] == 2, [x["annIci"], x["annLa"], x["corAnn"]])
        chk("Cohérence après les factures automatiques", not (x := await E(COHERENT)), x); await vue("factures"); await E("()=>{ CPTV.etat.f='e'; render(); }"); await shot("factures-auto")

        # ===== téléphone et thème sombre =====
        snap = await E("()=>JSON.stringify(S)")
        for v in ("synthese","factures","ecritures","etats","tva","cloture"):
            await vue(v); await g.set_viewport_size({"width":390,"height":844}); await w(250); x = await E("()=>[document.documentElement.scrollWidth, innerWidth]"); chk(f"Téléphone, {v} : rien ne déborde", x[0] <= x[1]+1, x); await shot("tel-"+v)
        await g.evaluate("()=>document.documentElement.setAttribute('data-theme','dark')"); await vue("synthese"); await shot("tel-sombre"); await g.set_viewport_size({"width":1440,"height":900}); await vue("etats"); await shot("sombre")
        await br.close()
    bad = [n for n, o in R if not o]; errs = [e for e in log.items if e[1] == "pageerror"]
    print(f"\n{len(R)-len(bad)}/{len(R)}"); print(errs[:5]) if errs else None
    return 1 if bad or errs else 0
if __name__ == "__main__": sys.exit(asyncio.run(main()))
