"""Assistant intégré, sans IA : administrateur seulement (Gestion et Workspace, ordinateur et mobile), point du jour à la
première visite, chiffres identiques à l'application, relances, aucune requête réseau ni écriture dans la base."""
import asyncio, sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from harness import *
SEED = re.search(r'SEED = r"""(.*?)"""', open(os.path.join(AUD, 't45_droits_workspace.py'), encoding='utf-8').read(), re.S).group(1)
R = []
def chk(n, ok, d=""): R.append((n, bool(ok))); print("OK  " if ok else "FAIL", n, ("" if ok else d))
CAP = os.environ.get("CAPTURES", "/tmp")
# compléments : client inactif, dépenses (habituelles, inhabituelle, doublon, corrigée), stock dormant, achat en route, produit à recommander
PLUS = r"""async()=>{
  const D=n=>{ const d=new Date(); d.setDate(d.getDate()-n); return d.toISOString().slice(0,10); };
  const x={id:nid(),matricule:nextMatricule(),name:"L'Escale <b>Dakar</b>",dial:'',local:'',customPrices:{},created:D(300)}; S.clients.push(x);
  const g={id:nid(),name:'Gobelet carton',family:'Restauration',price:100,cost:60,stock:0,alert:5}, s={id:nid(),name:'Sac dormant',family:'Sacs',price:500,cost:300,stock:0,alert:1}; S.products.push(g,s); stockMove(g,20,'creation','','init'); stockMove(s,40,'creation','','init');
  [100,90,80].forEach(n=>{ const o={id:nid(),num:'CMD-'+String(S.orderSeq++).padStart(4,'0'),date:D(n),clientId:x.id,lines:[{productId:g.id,qty:1,price:100}],status:'pending',delivered:true,payments:[{id:nid(),amount:100,date:D(n),method:'Espèces'}]}; S.orders.push(o); });
  S.orders.push({id:nid(),num:'CMD-HIER',date:D(1),clientId:S.clients[0].id,lines:[{productId:g.id,qty:60,price:100}],status:'pending',delivered:true,payments:[{id:nid(),amount:6000,date:D(1),method:'Espèces'}]});
  S.purchases.push({id:nid(),num:'ACH-1',supplierId:1,amount:600,status:'Commandé',date:D(2),received:false,lines:[{productId:g.id,qty:10,cost:60}]});
  const E=(n,a,l,c)=>{ const e={id:nid(),label:l,category:c||'Transport',amount:a,method:'Espèces',date:D(n),by:'t',ts:D(n)}; S.expenses.push(e); return e; };
  E(40,9000,'Taxi A'); E(30,10000,'Taxi B'); E(20,11000,'Taxi C'); E(2,45000,'Camion loué'); E(1,3000,'Eau','Divers'); E(1,3000,'Eau','Divers');
  const f=E(3,90000,'Erreur de frappe'); S.expenses.push({id:nid(),label:f.label,category:f.category,amount:-90000,date:D(3),motif:'erreur de saisie',correctionOf:f.id});
  await save(); render(); }"""
async def quest(p, k):
    if await p.locator(".da-back").is_visible(): await p.click(".da-back")
    await p.click(f'#da-pan [data-q="{k}"]')
    return (await p.inner_text("#da-pan .da-corps")).replace("\u00a0", " ").replace("\u202f", " ")
async def ws_entrer(w, ident, mdp):
    await w.goto(url("workspace")); await w.wait_for_timeout(1000)
    await w.fill("#lg-login", ident); await w.fill("#lg-pass", mdp); await w.click("#lg-go"); await w.wait_for_timeout(1800)
OUI = "()=>localStorage.setItem('distrivia-assistant-auto','oui')"
VISIBLE = "()=>{ const p=document.getElementById('da-pan'); return !!p && !p.hidden; }"

async def main():
    a, c = [open(os.path.join(ROOT, d, "partage", "distrivia-assistant.js"), encoding="utf-8").read() for d in ("distrivia-gestion", "distrivia-workspace")]
    chk("Copies identiques dans Gestion et Workspace", a == c)
    chk("Aucun moyen d'envoi ni d'écriture dans le module", not re.search(r"\bfetch\(|XMLHttpRequest|sendBeacon|firebase|\bsave\(|innerHTML", a))
    serve(); log = Log()
    async with async_playwright() as pw:
        b, ctx = await new_ctx(pw); g = await ctx.new_page(); log.attach(g, "gestion")
        try: await ctx.grant_permissions(["clipboard-read", "clipboard-write"])
        except Exception: pass
        await g.goto(url("gestion")); await owner_login(g)
        if await g.locator("#su-name").count():
            await g.fill("#su-name", "Ablaye"); await g.fill("#su-login", "ablaye"); await g.fill("#su-pass", "test1234"); await g.fill("#su-pass2", "test1234"); await g.click("#su-go"); await g.wait_for_timeout(1500)
        await g.evaluate("()=>{ tab='users'; render(); }"); await g.wait_for_timeout(300)
        await g.fill("#u-name", "Test comptable"); await g.fill("#u-login", "comptable"); await g.fill("#u-pass", "comptable2026x")
        for k in ["accounting", "control", "cash_view", "monitoring"]: await g.check("#perm-" + k)
        await g.click("#u-save"); await g.wait_for_timeout(1300)
        await g.evaluate(SEED); await g.evaluate(PLUS)
        # ouverture à la première visite du jour
        await g.evaluate(OUI); await g.evaluate("()=>{ tab='orders'; render(); }"); await g.wait_for_timeout(400)
        chk("Pas d'ouverture automatique hors du tableau de bord", not await g.evaluate(VISIBLE))
        await g.evaluate("()=>{ tab='dash'; render(); openModal('<h3>Formulaire</h3>'); render(); }"); await g.wait_for_timeout(400)
        chk("Pas d'ouverture automatique par-dessus un formulaire", not await g.evaluate(VISIBLE))
        await g.evaluate("()=>{ closeModal(); document.getElementById('globalsearch').focus(); assistantSync(); }"); await g.wait_for_timeout(400)
        chk("Point du jour ouvert à la première visite, sans prendre le curseur", await g.evaluate(VISIBLE) and await g.evaluate("()=>document.activeElement.id==='globalsearch'"))
        avant = await g.evaluate("()=>JSON.stringify(S)")
        t = (await g.inner_text("#da-pan")).replace("\u00a0", " ")
        chk("Point du jour : hier, retard, livraison, dépenses", all(x in t for x in ["Hier", "6 000 F", "30 000 F à encaisser en retard", "dépenses inhabituelles cette semaine", "Camion loué, 45 000 F", "à recommander"]), t[:900])
        await g.screenshot(path=CAP + "/integre-gestion.png")
        await g.click(".da-x"); await g.evaluate("()=>render()"); await g.wait_for_timeout(400)
        chk("Fermé : ne se rouvre pas dans la journée", not await g.evaluate(VISIBLE))
        await g.reload(); await g.wait_for_timeout(2200)
        chk("Rechargement : ne se rouvre pas dans la journée", await g.evaluate("()=>!!session") and not await g.evaluate(VISIBLE))
        await g.evaluate("()=>{ Object.keys(localStorage).filter(k=>k.startsWith('distrivia-assistant-jour-')).forEach(k=>localStorage.setItem(k,'2020-01-01')); render(); }"); await g.wait_for_timeout(500)
        chk("Le lendemain : se rouvre", await g.evaluate(VISIBLE))
        await g.uncheck("#da-auto"); await g.click(".da-x"); await g.evaluate("()=>{ Object.keys(localStorage).filter(k=>k.startsWith('distrivia-assistant-jour-')).forEach(k=>localStorage.removeItem(k)); render(); }"); await g.wait_for_timeout(400)
        chk("Ouverture automatique décochée : respectée", not await g.evaluate(VISIBLE))
        avant = await g.evaluate("()=>JSON.stringify(S)"); reseau = []; g.on("request", lambda r: reseau.append(r.url))
        await g.click("[data-assistant]"); chk("Bouton : ouvre", await g.evaluate(VISIBLE))
        ref = await g.evaluate("()=>{ const k=kpis(), f=n=>n.toLocaleString('fr-FR').replace(/\\s/g,' ')+' F'; return { credit:f(k.credit), ca:f(k.caMonth), marge:f(k.margeMonth), cr:k.credit }; }")
        t = await quest(g, "dettes")
        chk("Dettes : même total que « Crédit client en cours »", ref["cr"] > 0 and ref["credit"] in t and "30 000 F en retard" in t and "Boutique Keur Massar" in t, t[:400])
        t = await quest(g, "mois"); chk("Mois : mêmes ventes et même marge que le tableau de bord", ref["ca"] in t and ref["marge"] in t, str(ref) + t[:500])
        await g.screenshot(path=CAP + "/integre-mois.png")
        t = await quest(g, "stock")      # 60 vendus en 30 j → 2/j, stock 20 : besoin 40, dont 10 en route
        dash = await g.evaluate("()=>{ const d=document.createElement('div'); d.innerHTML=restockPanel(); const r=[...d.querySelectorAll('tr')].find(x=>x.textContent.includes('Gobelet carton')); return r.lastElementChild.textContent.trim(); }")
        chk("Stock : règle du tableau de bord, moins l'achat en route", dash == "40" and "+ 30" in t and "10 déjà en commande" in t and "1 800 F" in t, dash + t[:400])
        t = await quest(g, "livrer"); chk("À livrer : commande partielle", "1 commande à livrer" in t and "livrée en partie" in t, t[:300])
        t = await quest(g, "dormants"); chk("Stock dormant", "Sac dormant" in t and "12 000 F" in t and "Gobelet" not in t, t[:300])
        t = await quest(g, "inhabituelles"); chk("Dépenses inhabituelles : écart et doublon, pas la dépense corrigée", "2 dépenses à vérifier" in t and "Camion loué" in t and "environ 10 000 F" in t and "doublon" in t and "Erreur" not in t, t[:500])
        for k in ["clients", "produits", "depenses"]:
            t = await quest(g, k); chk("Question « " + k + " » : réponse chiffrée", " F" in t and "undefined" not in t and "NaN" not in t, t[:300])
        t = await quest(g, "inactifs"); chk("Client inactif, nom affiché sans interpréter le HTML", "L'Escale <b>Dakar</b>" in t and "80 j" in t, t[:300])
        await g.click(".da-rel"); m = await g.input_value("#da-msg")
        chk("Reprise de contact, sans numéro : pas de WhatsApp", "devis" in m and await g.locator(".da-wa").count() == 0 and await g.locator(".da-sanstel").count() == 1, m)
        await g.click(".da-back"); await quest(g, "dettes"); await g.click(".da-rel"); m = await g.input_value("#da-msg")
        chk("Relance : seulement les commandes en retard", "30 000 F" in m and m.count("•") == 1 and "retard" in m, m)
        await g.click(".da-choix >> text=Rappel simple"); m = await g.input_value("#da-msg"); chk("Rappel simple : tout le reste dû livré", m.count("•") == 2 and ref["credit"] in m, m)
        await g.fill("#da-msg", "Texte à moi & co"); h = await g.get_attribute(".da-wa", "href")
        chk("WhatsApp : bon numéro et texte modifié", h == "https://wa.me/221771234567?text=Texte%20%C3%A0%20moi%20%26%20co", h)
        await g.evaluate("()=>render()"); await g.wait_for_timeout(300); chk("Une actualisation n'efface pas le message en cours", await g.input_value("#da-msg") == "Texte à moi & co")
        await g.click(".da-copie"); await g.wait_for_timeout(200); chk("Copier", await g.inner_text(".da-copie") == "Copié" and await g.evaluate("()=>navigator.clipboard.readText()") == "Texte à moi & co")
        await g.screenshot(path=CAP + "/integre-relance.png")
        await g.click(".da-back"); chk("Retour à la question", "Qui me doit" in await g.inner_text("#da-titre"))
        chk("Aucune requête réseau, aucune donnée modifiée", not [u for u in reseau if "partage/distrivia-assistant.js" not in u] and await g.evaluate("()=>JSON.stringify(S)") == avant, str(reseau[:3]))
        await g.click(".da-lien >> text=Boutique Keur Massar"); await g.wait_for_timeout(500); chk("Clic sur un client : sa fiche s'ouvre", "client" in await g.evaluate("()=>location.hash") and await g.evaluate(VISIBLE))
        # chiffres rafraîchis quand la base change
        await quest(g, "dettes"); await g.evaluate("()=>{ const o=S.orders.find(o=>o.invoiceNum==='FAC-T1'); o.payments.push({id:nid(),amount:30000,date:today(),method:'Wave'}); render(); }"); await g.wait_for_timeout(400)
        chk("Paiement reçu : la réponse affichée se met à jour", "Rien n'est en retard" in await g.inner_text("#da-pan"))
        await g.keyboard.press("Escape"); await g.evaluate("()=>{ S.orders.find(o=>o.invoiceNum==='FAC-T1').payments.pop(); exitRecord(); tab='dash'; render(); }")
        await g.wait_for_timeout(1300); await g.click("[data-assistant]"); await g.click(".da-alertes"); chk("Lien vers les alertes de l'application", not await g.evaluate(VISIBLE) and "Alertes intelligentes" in await g.inner_text("#modal")); await g.evaluate("()=>closeModal()")
        # déconnexion puis employé
        await g.evaluate(OUI); await g.evaluate("()=>{ openProfile(); document.getElementById('logout').click(); }"); await g.wait_for_timeout(900)
        chk("Déconnexion : panneau retiré", await g.evaluate("()=>!document.getElementById('da-pan')"))
        await g.fill("#sl-id", "comptable"); await g.fill("#sl-pass", "comptable2026x"); await g.click("#sl-go"); await g.wait_for_timeout(1800)
        chk("Employé : ni bouton, ni ouverture, même forcée", await g.evaluate("async()=>{ const c=me()&&me().login; await openAssistant(); DistriviaAssistant.ouvrir(); return c==='comptable' && !document.querySelector('[data-assistant]') && !document.getElementById('da-pan'); }"))
        await g.evaluate("()=>{ openProfile(); document.getElementById('logout').click(); }"); await g.wait_for_timeout(700)

        # Workspace
        w = await ctx.new_page(); log.attach(w, "workspace"); await ws_entrer(w, "comptable", "comptable2026x")
        chk("Workspace, employé : ni bouton ni module", await w.evaluate("()=>session.login==='comptable' && !document.querySelector('[data-assistant]') && !window.DistriviaAssistant"))
        await w.evaluate("()=>logout()"); await w.wait_for_timeout(500); await ws_entrer(w, OWNER, "proprio123")
        await w.wait_for_timeout(600); chk("Workspace : point du jour à la première visite", await w.evaluate(VISIBLE))
        await w.evaluate("""async()=>{ await wsAdd('ws_tasks',{id:'t1',title:'Préparer CMD-0002',assignee:session.userId,status:'todo',priority:'high',due:'2020-01-01',created:nowISO()});
          await wsAdd('ws_leave',{id:'l1',user:session.userId,from:'2026-12-24',to:'2026-12-26',type:'Maladie',reason:'motif médical',status:'pending',created:nowISO()}); }"""); await w.wait_for_timeout(500)
        t = await w.inner_text("#da-pan"); chk("Workspace : tâche en retard et demande en attente, en direct", "1 tâche en retard" in t and "1 demande attend votre décision" in t, t[:700])
        await w.screenshot(path=CAP + "/integre-workspace.png")
        t = await quest(w, "dettes"); chk("Workspace : même dette que Gestion", ref["credit"] in t, t[:200])
        t = await quest(w, "decisions"); await w.click(".da-lien >> nth=0"); await w.wait_for_timeout(300); chk("Workspace : une demande ouvre son écran", await w.evaluate("()=>view") == "leave" and "médical" not in t)
        await w.evaluate("()=>{ session.role='staff'; render(); }"); chk("Workspace : rôle retiré, panneau effacé", await w.evaluate("()=>!document.getElementById('da-pan') && !document.querySelector('[data-assistant]')"))
        await b.close()

        # mobile, clair et sombre
        b, ctx = await new_ctx(pw, mobile=True); g = await ctx.new_page(); log.attach(g, "mobile")
        await g.goto(url("gestion")); await owner_login(g)
        if await g.locator("#su-name").count():
            await g.fill("#su-name", "Ablaye"); await g.fill("#su-login", "ablaye"); await g.fill("#su-pass", "test1234"); await g.fill("#su-pass2", "test1234"); await g.click("#su-go"); await g.wait_for_timeout(1500)
        await g.evaluate(SEED); await g.evaluate(PLUS); await g.wait_for_timeout(300)
        chk("Mobile : en-tête sans débordement", await g.evaluate("()=>document.documentElement.scrollWidth<=innerWidth"))
        await g.click("[data-assistant]"); await g.screenshot(path=CAP + "/integre-mobile.png"); await quest(g, "dettes")
        geo = await g.evaluate("()=>{ const r=document.getElementById('da-pan').getBoundingClientRect(), c=document.querySelector('.da-corps'); return [r.width, innerWidth, document.documentElement.scrollWidth, c.scrollWidth-c.clientWidth, Math.min(...[...document.querySelectorAll('.da-head button, .da-rel, .da-copie')].map(b=>b.getBoundingClientRect().height))]; }")
        chk("Mobile : plein écran, sans débordement, boutons assez hauts", geo[0] == geo[1] and geo[2] <= geo[1] and geo[3] <= 0 and geo[4] >= 42, str(geo))
        await g.screenshot(path=CAP + "/integre-mobile-dettes.png")
        await g.evaluate("()=>{ localStorage.setItem('distrivia-theme','dark'); applyTheme(); }"); await g.click(".da-rel"); await g.wait_for_timeout(500)
        r = await g.evaluate("()=>['.da-back','.da-phrase','.da-choix','.da-p','.da-wa','#da-msg'].map(q=>{ const e=document.querySelector(q), s=getComputedStyle(e), l=c=>{ const v=c.match(/[\\d.]+/g).slice(0,3).map(x=>{ x/=255; return x<=.03928?x/12.92:((x+.055)/1.055)**2.4; }); return .2126*v[0]+.7152*v[1]+.0722*v[2]; }; let f=e; while(/rgba\\(0, 0, 0, 0\\)|transparent/.test(getComputedStyle(f).backgroundColor)) f=f.parentElement; const a=l(s.color), b=l(getComputedStyle(f).backgroundColor); return [q, (Math.max(a,b)+.05)/(Math.min(a,b)+.05)]; })")
        chk("Thème sombre : contraste AA", all(x[1] >= 4.5 for x in r), str(r)); await g.screenshot(path=CAP + "/integre-mobile-sombre.png")
        await b.close()
    bad = [x for x in log.items if x[1] == "pageerror"]
    chk("Aucune erreur JavaScript", not bad, str(bad[:3]))
    print(f"\n{sum(1 for _,o in R if o)}/{len(R)} réussis")
if __name__ == "__main__": asyncio.run(main())
