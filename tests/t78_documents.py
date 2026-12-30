"""Documents exportés (partage/distrivia-documents.js) : PDF, Excel, impression, dans Gestion et le Portail.
Rien ne sort de la page, aucun nom n'est coupé, titres et pieds sur chaque page, totaux justes, vrais nombres et vraies dates
dans l'Excel, montants en toutes lettres, secours sans polices ou sans le fichier commun."""
import asyncio, sys, os, re, base64, io, zipfile
import xml.etree.ElementTree as ET
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from harness import *
R = []
def chk(n, ok, d=""): R.append((n, bool(ok))); print("OK  " if ok else "FAIL", n, d)
ICI = os.path.dirname(os.path.abspath(__file__)); DEMO = open(os.path.join(ICI, "demo_data.js"), encoding="utf-8").read()
# note chaque texte posé dans un PDF : page, place, largeur ; __faire(f) renvoie ce que f a dessiné
ESPION = r"""()=>{ const base=DOC.pdf; window.__T=[]; DOC.pdf=function(o){ const D=base(o), t=D.doc.text; D.doc.text=function(s,x,y,op){ const L=[].concat(s), w=Math.max(...L.map(l=>D.doc.getTextWidth(l))), al=op&&op.align; const g=al==="right"?x-w:al==="center"?x-w/2:x;
    __T.push({ p:D.doc.internal.getCurrentPageInfo().pageNumber, s:L.join(" "), g, d:g+w, y:y+(L.length-1)*D.doc.getFontSize()*.4, W:D.W, H:D.H }); return t.apply(this,arguments); }; return D; };
  window.__faire=f=>{ __T=[]; const d=f(); return { n:d.internal.getNumberOfPages(), T:__T, o:d.output("arraybuffer").byteLength }; }; }"""
NS = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
def lire(b64):
    z = zipfile.ZipFile(io.BytesIO(base64.b64decode(b64))); assert z.testzip() is None
    for n in z.namelist(): ET.fromstring(z.read(n))
    noms = [s.get("name") for s in ET.fromstring(z.read("xl/workbook.xml")).iter("{%s}sheet" % NS["m"])]; F = {}
    for i, n in enumerate(noms):
        C = {}
        for c in ET.fromstring(z.read(f"xl/worksheets/sheet{i+1}.xml")).iter("{%s}c" % NS["m"]):
            v, t, f = c.find("m:v", NS), c.find(".//m:t", NS), c.find("m:f", NS); C[c.get("r")] = (float(v.text) if v is not None else t.text if t is not None else None, f.text if f is not None else None)
        F[n] = C
    return F
XL = "async f=>{ let b; const t=DOC.telecharger; DOC.telecharger=(n,x)=>{ window.__nom=n; b=x; }; try{ (0,eval)(f)(); }finally{ DOC.telecharger=t; } const u=new Uint8Array(await b.arrayBuffer()); let s=''; for(let i=0;i<u.length;i+=8192) s+=String.fromCharCode(...u.subarray(i,i+8192)); return btoa(s); }"

async def main():
    serve(); log = Log()
    async with async_playwright() as pw:
        b, ctx = await new_ctx(pw); g = await ctx.new_page(); log.attach(g, "g"); E = g.evaluate
        await g.goto(url("gestion")); await owner_login(g)
        if await g.locator("#su-name").count():
            await g.fill("#su-name","Ablaye"); await g.fill("#su-login","admin"); await g.fill("#su-pass","test1234"); await g.fill("#su-pass2","test1234"); await g.click("#su-go"); await g.wait_for_timeout(1200)
        await E(DEMO); await E("()=>__demoSeed()"); await E(ESPION)
        LONG = "Barquette aluminium rectangulaire 1000 ml avec couvercle carton blanc imprimé sur mesure pour traiteurs et restaurants de Dakar"
        await E("""nom=>{ const c=S.clients[0]; c.name="Société <Dem & Frères> d'import-export"; S.products[0].name=nom; S.settings.ninea='001'; S.settings.rccm='SN 1';
          const L=n=>Array.from({length:n},(_,i)=>({ productId:S.products[i%14].id, qty:i+1, price:S.products[i%14].price }));
          const o=(num,n)=>({ id:nid(), num, date:'2026-12-10', clientId:c.id, payMode:'credit', dueDate:'2027-01-09', lines:L(n), status:'delivered', delivered:true, deliveredDate:'2026-12-11', payments:[{ id:7, date:'2026-12-11', ts:'2026-12-11 10:00', amount:1000, method:'Wave', by:'Awa' }], blNum:'BL-1', blDate:'2026-12-11' });
          window.__a=o('CMD-9001',3); window.__z=o('CMD-9002',60); S.orders.push(__a,__z); S.expenses.push({ id:9, label:'=1+1', category:'Autre', amount:1234567, date:'2026-12-12', ts:'2026-12-12 09:30', by:'Awa', method:'Espèces' });
          window.__q={ id:nid(), num:'DEV-9', date:'2026-12-10', clientId:c.id, lines:L(4), status:'envoyé' }; acctPeriod={ from:'2026-12-01', to:'2026-12-31' }; }""", LONG)
        # ---- PDF : rien hors des marges, en-têtes et pieds partout
        P = {"bon de commande":"pdfInvoice(__a)","bon long":"pdfInvoice(__z)","devis":"pdfQuote(__q)","bon de livraison":"pdfDeliveryNote(__z)","reçu":"pdfPaymentReceipt(__a,__a.payments[0])","dépense":"pdfExpenseReceipt(S.expenses[S.expenses.length-1])",
             "TVA":"pdfTVA('2026-12-01','2026-12-31')","clôture mensuelle":"pdfClosing('2026-12-01','2026-12-31','month','décembre 2026')","clôture annuelle":"pdfClosing('2026-01-01','2026-12-31','year','Exercice 2026')"}
        # documents qui se téléchargent tout seuls : on garde le PDF au passage
        S = {"journal":"exportJournalPDF()","balance":"exportBalancePDF()","grand-livre":"exportGrandLivrePDF()","tarifs":"tariffGridPDF()","commandes":"exportData('orders','pdf','2026-11-01','2026-12-31')","clients":"exportData('clients','pdf')","caisse":"exportData('cash','pdf','2026-12-01','2026-12-31')","personnel":"exportData('hr','pdf')"}
        for n, f in S.items(): P[n] = "(()=>{ let r; const F=DOC.pdf; DOC.pdf=o=>{ const D=F(o); r=D.doc; r.save=()=>{}; return D; }; try{ %s; }finally{ DOC.pdf=F; } return r; })()" % f
        V = {}
        for n, f in P.items():
            v = V[n] = await E("()=>__faire(()=>%s)" % f); T = v["T"]
            hors = [t for t in T if t["g"] < 9 or t["d"] > t["W"]-9 or t["y"] > t["H"]-6]
            pied = {t["p"] for t in T if "Édité le" in t["s"]}; debut = 2 if "clôture" in n else 1
            chk(f"PDF {n} : {v['n']} page(s), rien hors des marges, pied sur chaque page", not hors and pied == set(range(debut, v["n"]+1)), str(hors[:2]))
        txt = lambda n, p=None: " ".join(t["s"] for t in V[n]["T"] if p in (None, t["p"]))
        chk("Nom de produit très long écrit en entier", all(m in txt("bon de commande") for m in LONG.split()) and "Dakar" in txt("bon de commande"))
        chk("Bon de 60 lignes : titres du tableau répétés sur chaque page de lignes", sum(t["s"] == "Désignation" for t in V["bon long"]["T"]) >= V["bon long"]["n"]-1 > 0)
        chk("Bon de 60 lignes : « Page 1 sur N »", f"Page 1 sur {V['bon long']['n']}" in txt("bon long"))
        att = await E("()=>[pdfMoney(orderTotal(__a)),DOC.somme(orderTotal(__a)),pdfMoney(orderDue(__a))]")
        chk("Bon de commande : total, reste à payer et somme en toutes lettres", all(a in txt("bon de commande") for a in att), str(att))
        bal = await E("()=>{ const B=acctBalance(buildEntries('2026-12-01','2026-12-31')); return pdfMoney(Object.values(B).reduce((a,x)=>a+x.d,0)); }")
        chk("Balance et journal : total des débits égal aux écritures", bal in txt("balance") and bal in txt("journal"), bal)
        chk("Montants jamais coupés sur deux lignes", not [t for v in V.values() for t in v["T"] if re.fullmatch(r".*\d\d\d  ?F?", t["s"]) and t["s"].endswith(" ")])
        L = await E("()=>[1,71,80,81,100,200,280,1000,80000,200000,2345000,3000000].map(DOC.somme)")
        chk("Montants en toutes lettres", L == ["un franc CFA","soixante et onze francs CFA","quatre-vingts francs CFA","quatre-vingt-un francs CFA","cent francs CFA","deux cents francs CFA","deux cent quatre-vingts francs CFA","mille francs CFA","quatre-vingt mille francs CFA","deux cent mille francs CFA","deux millions trois cent quarante-cinq mille francs CFA","trois millions de francs CFA"], str(L))
        # ---- Excel
        F = lire(await E(XL, "()=>exportData('orders','xlsx','2026-12-01','2026-12-31')")); c = F["Commandes"]; n = max(int(re.sub(r"\D", "", k)) for k in c)
        exp = await E("()=>{ const O=S.orders.filter(o=>o.date>='2026-12-01'&&o.date<='2026-12-31'); return [O.length,O.filter(o=>o.status!=='cancelled').reduce((a,o)=>a+orderTotal(o),0),O.filter(o=>o.status!=='cancelled').reduce((a,o)=>a+orderDue(o),0)]; }")
        chk("Excel commandes : deux feuilles, une ligne par commande", list(F) == ["Commandes","Détail des commandes par produit"[:31]] and n == 6+exp[0], str((list(F), n, exp)))
        chk("Excel commandes : totaux justes et recalculés selon le filtre", c[f"I{n}"][0] == exp[1] and c[f"K{n}"][0] == exp[2] and c[f"I{n}"][1] == f"SUBTOTAL(109,I6:I{n-1})", str((c[f"I{n}"], exp)))
        chk("Excel commandes : vraies dates et nom avec caractères spéciaux", isinstance(c["B6"][0], float) and 46000 < c["B6"][0] < 47000 and any(v[0] == "Société <Dem & Frères> d'import-export" for v in c.values()))
        F = lire(await E(XL, "()=>exportData('cash','xlsx','2026-12-01','2026-12-31')")); c = F["Journal de caisse"]
        chk("Excel caisse : un libellé qui commence par = reste du texte", any(v[0] == "=1+1 (Autre)" and v[1] is None for v in c.values()) and "Résumé par moyen de paiement" in F)
        for k in ("clients","suppliers","purchases","accounting","hr","marketing"): 
            F = lire(await E(XL, f"()=>exportData('{k}','xlsx')")); chk(f"Excel {k} lisible", len(F) == 1 and len(next(iter(F.values()))) > 5)
        F = lire(await E(XL, "()=>{ repFrom='2026-12-01'; repTo='2026-12-31'; repExportXLSX(); }"))
        chk("Excel du rapport : synthèse et tableaux, parts en vrais pourcentages", "Synthèse" in F and len(F) > 5 and isinstance(F["Dépenses par nature"]["C6"][0], float), str(list(F)))
        F = lire(await E(XL, "()=>DOC.excel({ fichier:'x.xlsx', feuilles:[{ nom:'A/B:C', titre:'Vide', cols:[{t:'N'}], lignes:[] },{ nom:'a b c', titre:'T', cols:[{t:'N',type:'montant',total:1}], lignes:[[1.5],[-2]] }] })"))
        chk("Excel : feuille vide, noms interdits ou en double, décimales et négatifs", list(F) == ["A B C","a b c 2"] and F["a b c 2"]["A8"][0] == -.5, str(list(F)))
        # ---- impression
        await E("()=>{ window.print=()=>{ window.__classe=document.body.className; }; printHTML(invoiceHTML(__a)); }"); await g.wait_for_timeout(100); pdf = await g.pdf(prefer_css_page_size=True)
        n = len(re.findall(rb"/Type\s*/Page\b(?!s)", pdf)); chk("Impression du bon de commande : une seule page, aucune page blanche", n == 1, str(n))
        await g.wait_for_timeout(600); chk("Après l'impression, l'écran revient", "impression" in await E("()=>__classe") and not await E("()=>document.body.classList.contains('impression')"))
        h = await E("()=>[orderReceiptHTML(__a),paymentReceiptHTML(__a,__a.payments[0]),expenseReceiptHTML(S.expenses[0]),invoiceHTML(__a)].join('')"); chk("Impressions : nom du client protégé", "<Dem" not in h and "&lt;Dem" in h)
        # ---- secours
        await E("()=>{ window.__pol=DISTRIVIA_POLICES; window.DISTRIVIA_POLICES=undefined; }"); v = await E("()=>__faire(()=>pdfInvoice(__a))"); chk("Polices non reçues : le PDF sort quand même", v["o"] > 3000)
        m = await E("()=>{ const d=DOC; window.DOC=undefined; let r; try{ pdfInvoice(__a); }catch(e){ r=el('toast').innerText; } window.DOC=d; return r; }"); chk("Fichier commun non reçu : message clair", "Rechargez" in (m or ""), str(m))
        # ---- Portail
        p = await ctx.new_page(); log.attach(p, "p"); await p.goto(url("portail")); await p.wait_for_timeout(1500); await p.evaluate(ESPION)
        r = await p.evaluate("""()=>{ const out={}, F=DOC.pdf; let d; DOC.pdf=o=>{ const D=F(o); d=D.doc; d.save=n=>{ window.__nom=n; }; return D; }; const f=(k,g)=>{ window.__nom=''; out[k]={ ...__faire(()=>{ const r=g(); return r&&r.save?r:d; }), nom:window.__nom }; };
          const L=Array.from({length:40},(_,i)=>({ name:'Gobelet carton '+i, qty:i+1, price:1180 })), T=L.reduce((a,l)=>a+l.qty*l.price,0);
          _invoiceCache['CMD-1']={ num:'CMD-1', ref:'CMD-1', date:'2026-12-01', ttc:T, paid:1000, due:T-1000, dueDate:'2027-01-01', lines:L, client:{ name:'Le Lagon' } };
          f('bon',()=>downloadInvoicePDF('CMD-1')); f('devis',()=>pdfDevisPortail({ localQuoteNum:'DEV-1', quoteDate:'2026-12-01', quoteTotal:T, quoteTvaAmt:Math.round(T-T/1.18), quoteLines:L, client_name:'Le Lagon' }));
          _ordersCache['k']={ ref:'CMD-1', date:'2026-12-01', ships:[{ date:'2026-12-02', by:'Awa', sig:1, lines:L.slice(0,5) }], left:L.slice(5,8), planned:'2026-12-20' }; f('livraisons',()=>downloadDeliveryPDF('k'));
          _csCache={ data:{ client:{ name:'Le Lagon', matricule:'C-1' } } }; const S0=statementRows; statementRows=()=>({ opening:1000, closing:41000, rows:Array.from({length:40},(_,i)=>({ date:'2026-12-02', label:'Commande CMD-'+i, debit:1000, credit:0, balance:2000+i*1000 })) }); f('releve',()=>downloadStatement('pdf')); statementRows=S0; return { out, T:DOC.montant(T), ht:DOC.montant(1000), d:DOC.montant(40000), s:DOC.montant(41000) }; }""")
        for k, v in r["out"].items():
            t = " ".join(x["s"] for x in v["T"]); hors = [x for x in v["T"] if x["g"] < 9 or x["d"] > x["W"]-9 or x["y"] > x["H"]-6]
            chk(f"Portail, PDF {k} : {v['nom']}, {v['n']} page(s), rien hors des marges", not hors and "Édité le" in t and (k in ("livraisons", "releve") or r["T"] in t), str(hors[:2]))
        t = " ".join(x["s"] for x in r["out"]["devis"]["T"]); chk("Portail, devis : prix hors taxe et TVA 18 %", r["ht"] in t and "TVA 18 %" in t)
        t = " ".join(x["s"] for x in r["out"]["releve"]["T"]); chk("Portail, relevé : reste à payer et totaux", "Reste à payer" in t and r["d"] in t and r["s"] in t)
        a, c = (open(os.path.join(ROOT, d, "partage", f), encoding="utf-8").read() for f in ("distrivia-documents.js",) for d in ("distrivia-gestion","distrivia-portail")); chk("Même fichier de présentation dans Gestion et le Portail", a == c)
        errs = [x for x in log.items if x[1] == "pageerror"]; chk("Aucune erreur JavaScript", not errs, str(errs[:3]))
        await b.close()
    bad = [n for n, ok in R if not ok]
    print(f"\n{len(R)-len(bad)}/{len(R)} réussis"); print("échecs:", len(bad))
asyncio.run(main())
