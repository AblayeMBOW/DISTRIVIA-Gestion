"""Chantier 4, étape 4 : dossiers clients et suivis publiés pour le Portail. La liste de ce qui est publié est commune à tous les
appareils : un nouvel appareil ne réécrit rien, un document refusé ne bloque pas les autres, un dossier trop gros reste publié."""
import asyncio, sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from harness import *
R = []
def chk(n, ok, d=""): R.append((n, bool(ok))); print("OK  " if ok else "FAIL", n, "" if ok else d, flush=True)
SEED = """async()=>{ const J=n=>new Date(Date.now()-n*864e5).toISOString().slice(0,10);
  S.products.push({id:nid(),name:'Javel',family:'Entretien',price:1000,cost:600,stock:0,__seed:9000,alert:5}); __seedStock();
  for(let i=0;i<30;i++) S.clients.push({id:nid(),matricule:nextMatricule(),name:'Client '+i,email:'c'+i+'@essai.test',dial:'+221',local:'7700'+i,zone:'Médina',tier:'detail',remise:0,customPrices:{},points:0,created:J(400)});
  for(let i=0;i<120;i++){ const j=i<20?J(200):J(i%100); S.orders.push({id:nid(),num:'CMD-'+String(S.orderSeq++).padStart(4,'0'),date:j,clientId:S.clients[i%30].id,payMode:'comptant',lines:[{productId:S.products[0].id,qty:1,price:1000}],status:'pending',delivered:false,payments:[],createdBy:'Ablaye'}); }
  if(!await save()) throw new Error('refusé'); }"""
FS = "JSON.parse(localStorage.getItem('__fakefs__'))"
PUB = "async()=>{ clearTimeout(_invPubTimer); const n=window.__fsWrites.length; await _publishPortalInvoicesNow(); clearTimeout(_invPubTimer); const w=window.__fsWrites.slice(n), c={}; w.forEach(x=>{ c[x[1]]=(c[x[1]]||0)+1; }); return c; }"
ANCIENS = "()=>{ const f=" + FS + "; return Object.values(f.portal_track||{}).filter(t=>t.num).length; }"

async def main():
    serve(); log = Log()
    async with async_playwright() as pw:
        b, ctx = await new_ctx(pw, un_processus=True)
        async def poste(n):
            g = await ctx.new_page(); await g.add_init_script("(()=>{ const o=IDBFactory.prototype.open; IDBFactory.prototype.open=function(n,...x){ return o.call(this, n+'#" + str(n) + "', ...x); }; })()")
            log.attach(g, f"poste {n}"); await g.goto(url("gestion")); await owner_login(g); return g
        a = await poste(1); await a.wait_for_selector("#su-name")
        for k, v in (("name", "Ablaye"), ("login", "ablaye"), ("pass", "test1234"), ("pass2", "test1234")): await a.fill("#su-" + k, v)
        await a.click("#su-go"); await until(lambda: a.evaluate("()=>!!(session&&me()&&navCur)")); await a.evaluate("()=>{ publishPortalInvoices=function(){}; }"); await a.wait_for_timeout(600); await a.evaluate(SEED)
        async def pret(p): await until(lambda: p.evaluate("()=>typeof me==='function' && !!me() && S.orders.length>=120"), 9000); await p.evaluate("()=>{ publishPortalInvoices=function(){}; }"); await p.wait_for_timeout(400)
        async def suit(p, q): await until(lambda: _egal(p, q), 9000)
        async def _egal(p, q): return await p.evaluate("()=>_base.rev") == await q.evaluate("()=>_base.rev")

        c = await a.evaluate(PUB); chk("Première publication : 30 dossiers et les commandes de moins de 180 jours", c.get("portal_track") == 100 and c.get("portal_clientdata") == 60, c)
        await a.evaluate("async()=>{ await save(); }"); c = await a.evaluate(PUB); chk("Rien de changé : aucune écriture", c == {}, c)
        d = await poste(2); await pret(d); c = await d.evaluate(PUB); chk("Nouvel appareil : aucune écriture (160 avant)", c == {}, c)
        lus = await d.evaluate("()=>window.__fsLus && window.__fsLus.distrivia || 0"); chk("Nouvel appareil : au plus 20 lectures pour la liste", lus <= 20, lus)
        # une vente sur le poste 1 : un dossier, un suivi ; le poste 2 ne les réécrit pas
        await a.evaluate("async()=>{ const o=S.orders[100]; o.lines[0].qty=3; await save(); }"); c = await a.evaluate(PUB); chk("Une commande modifiée : son dossier et son suivi seulement", c.get("portal_clientdata") == 1 and c.get("portal_track") == 1, c)
        await suit(a, d); await d.evaluate("async()=>{ S.clients[5].zone='Plateau'; await save(); }"); c = await d.evaluate(PUB); chk("L'autre poste ne réécrit que sa propre modification", c.get("portal_clientdata") == 1 and not c.get("portal_track"), c)
        z = await a.evaluate("async()=>{ const f=" + FS + ", k=await invoiceKey('e','c5@essai.test'); return f.portal_clientdata[k].client.zone; }"); chk("Le dossier publié est à jour", z == "Plateau", z)
        # poste en retard : il ne remet pas une ancienne version par-dessus une plus récente
        await a.evaluate("()=>{ window.__garde=_base.rev; _base.rev-=1; }"); await a.evaluate("async()=>{ S.clients[5].zone='Ancien'; }"); c = await a.evaluate(PUB); chk("Poste en retard : n'écrit rien, repassera", c == {}, c)
        await a.evaluate("()=>{ _base.rev=window.__garde; }"); await a.reload(); await pret(a)
        # commande sortie de la fenêtre : suivi vidé, une fois
        n0 = await a.evaluate(ANCIENS); await a.evaluate("async()=>{ S.orders[60].date='2020-01-01'; await save(); }"); c = await a.evaluate(PUB); chk("Commande de plus de 180 jours : suivi vidé", await a.evaluate(ANCIENS) == n0 - 1, (n0, c)); c = await a.evaluate(PUB); chk("… une seule fois", c == {}, c)
        # un dossier refusé ne bloque pas les autres ; il repart au passage suivant
        r = await a.evaluate("""async()=>{ const k=await invoiceKey('e','c3@essai.test'), v=FB.setDoc; for(const i of [2,3,4]) S.clients[i].zone='Zone '+i; await save(); clearTimeout(_invPubTimer);
          FB.setDoc=function(c,id,d){ return id===k ? Promise.resolve(false) : v.call(FB,c,id,d); }; await _publishPortalInvoicesNow(); FB.setDoc=v; const z=async i=>(%s).portal_clientdata[await invoiceKey('e','c'+i+'@essai.test')].client.zone;
          const avant=[await z(2),await z(3),await z(4)]; await _publishPortalInvoicesNow(); return [avant, await z(3)]; }""" % FS)
        chk("Un dossier refusé ne bloque pas les autres", r[0][0] == "Zone 2" and r[0][1] != "Zone 3" and r[0][2] == "Zone 4", r); chk("… et repart au passage suivant", r[1] == "Zone 3", r)
        # dossier de plus d'un mégaoctet
        r = await a.evaluate("""()=>{ const I=[]; for(let i=0;i<3000;i++) I.push({ num:'CMD-'+(9000-i), date:'2026-01-01', due:i===2999?500:0, ttc:1000, lines:[{ name:'Javel '+'x'.repeat(400), qty:1, price:1000 }] });
          const p={ client:{name:'Gros'}, invoices:I, orders:[], account:{encours:500} }, q=dossierLimite(p), t=new Blob([JSON.stringify(q)]).size; return { t, n:q.invoices.length, premier:q.invoices[0].num, du:q.invoices.some(x=>x.due===500), intact:p.invoices.length }; }""")
        chk("Dossier trop gros : sous 1 Mo, les plus récentes et les impayées gardées", r["t"] <= 900 * 1024 and r["n"] > 1500 and r["premier"] == "CMD-9000" and r["du"] and r["intact"] == 3000, r)
        # bouton « Publier » : tout est republié ; ancienne liste d'un appareil
        c = await a.evaluate("async()=>{ _invPubMap={}; return (" + PUB + ")(); }"); chk("Tout republier à la demande", c.get("portal_clientdata") == 60 and c.get("portal_track") == 99, c)
        await suit(d, a)      # un poste en retard d'une révision laisse volontairement publier l'autre, et n'écrit rien
        r = await d.evaluate("async()=>{ clearTimeout(_invPubTimer); const f=" + FS + "; f.portal_track.abc123={ num:'CMD-0000', items:[] }; localStorage.setItem('__fakefs__', JSON.stringify(f)); await localStore.set(KEY_INVPUB, JSON.stringify({ 't:abc123':'ancien' })); _pub=null; _invPubMap=null; const c=await (" + PUB + ")(); return [(" + FS + ").portal_track.abc123.num, c]; }")
        chk("Ancienne liste de l'appareil : le suivi périmé est vidé, rien d'autre", r[0] == "" and r[1].get("portal_track") == 1 and not r[1].get("portal_clientdata"), r)
        await b.close()
    err = [x for x in log.items if x[1] == "pageerror"]; chk("Aucune erreur dans les pages", not err, err[:3])
    ko = [n for n, ok in R if not ok]; print(f"\n{len(R)-len(ko)}/{len(R)}"); sys.exit(1 if ko else 0)
asyncio.run(main())
