"""Terrain (25/12/2026) : prendre une commande chez le client avec un téléphone, avec ou sans réseau.
Ouverture sans réseau avec les droits gardés sur l'appareil, vente, client et visite hors connexion, application fermée puis rouverte,
envoi au retour du réseau sans perte ni doublon (réponse perdue comprise), stock pris par un autre vendeur, accès retiré entre-temps.
Base de test isolée (faux Firebase, politique serveur réelle) ; deux personnes dans deux onglets, chacune avec son réseau."""
import asyncio, sys, os, json
os.environ.setdefault("PW_EXPERIMENTAL_SERVICE_WORKER_NETWORK_EVENTS", "1")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from harness import *
R = []
def chk(n, ok, d=""): R.append((n, bool(ok))); print("OK  " if ok else "FAIL", n, ("" if ok else d), flush=True)
SHOTS = os.environ.get("DISTRIVIA_SHOTS")

SEED = r"""async()=>{
  const P=(name,stock,price,cost,x)=>{ const p=Object.assign({id:nid(),name,family:'Restauration & take-away',price,cost,stock:0,alert:1,unit:'pièce'},x||{}); S.products.push(p); if(stock) stockMove(p,stock,'creation','','init'); return p.id; };
  const a=P('Gobelet carton 25 cl',12000,20,9.5,{packs:[{id:'k1',name:'paquet de 50',size:50,price:900},{id:'k2',name:'carton de 1000',size:1000,price:13000}],defPack:'k2',tiers:[{u:'k2',min:3,price:12500}]});
  const z=P('Serviettes blanches',100,1500,900), f=P('Film étirable',5,8500,6100,{family:'Hygiène & entretien'}), v=P('Barquette aluminium',0,120,80);
  for(let i=1;i<=6;i++) P('Assiette ronde '+(16+i*2)+' cm',400,60+i*10,40);
  const C=(name,local,x)=>{ const c=Object.assign({id:nid(),matricule:nextMatricule(),name,type:'Autre',dial:'+221',local,phone:'+221 '+local,tier:'detail',remise:0,customPrices:{},created:today(),zone:'Plateau'},x||{}); S.clients.push(c); return c.id; };
  const t=C('Restaurant Teranga','771112233'), s=C('Grossiste Sandaga','771112244',{remise:10,zone:'Médina'}), m=C('Boulangerie <Médina>','775558899',{creditLimit:10000,zone:'Médina'});
  const il=n=>new Date(Date.now()-n*864e5).toISOString().slice(0,10);
  [45,30,16].forEach(n=>S.orders.push({id:nid(),num:'CMD-'+String(S.orderSeq++).padStart(4,'0'),date:il(n),clientId:t,payMode:'comptant',dueDate:'',status:'paid',delivered:true,payments:[],createdBy:'bureau',tvaApplicable:false,lines:[{productId:z,qty:10,price:1500}]}));
  S.orders.forEach(o=>o.payments.push({id:nid(),date:o.date,amount:15000,method:'Espèces',by:'bureau'}));
  await save(); render(); return {a,z,f,v,t,s,m};
}"""

async def serveur(p):
    """état réellement enregistré sur le serveur"""
    return await p.evaluate("async()=>{ const D=JSON.parse(localStorage.getItem('__fakefs__')); return Object.keys(D.erp_shards).reduce((r,k)=>{ const s=k.split('.')[0]; r[s]=(r[s]||[]).concat(JSON.parse(D.erp_shards[k].items)); return r; },{}); }")

async def entrer(p, login, pw):
    await p.fill("#sl-id", login); await p.fill("#sl-pass", pw); await p.click("#sl-go"); await until(lambda: p.evaluate("()=>!!(session&&me()&&document.querySelector('.mg-app,.gshell'))"))

async def equipe(pw, log, sw="block"):
    """administrateur au bureau + vendeur Moussa sur son téléphone : deux contextes ne partagent rien, la base passe par un relais"""
    b, ctx = await new_ctx(pw, True, sw); g = await ctx.new_page(); log.attach(g, "bureau"); g.on("dialog", lambda d: asyncio.create_task(d.accept()))
    await g.goto(url("gestion")); await owner_login(g)
    await g.fill("#su-name","Ablaye"); await g.fill("#su-login","ablaye"); await g.fill("#su-pass","test1234"); await g.fill("#su-pass2","test1234"); await g.click("#su-go"); await g.wait_for_timeout(1500)
    I = await g.evaluate(SEED)
    await g.evaluate("()=>{ tab='users'; render(); }"); await g.fill("#u-name","Moussa"); await g.fill("#u-login","moussa"); await g.fill("#u-pass","moussa2026x")
    await g.evaluate("()=>{ const c=document.querySelector('[data-perm=orders_create],#p-orders_create,input[value=orders_create]'); if(c && !c.checked) c.click(); }")
    await g.click("#u-save"); await g.wait_for_timeout(1300)
    droits = await g.evaluate("()=>S.users.find(u=>u.login==='moussa').perms")
    if not droits.get("orders_create"):
        await g.evaluate("async()=>{ const u=S.users.find(u=>u.login==='moussa'); u.perms={orders_create:true}; await syncStaffDoc(u); await save(); }")
    await g.evaluate("async()=>{ closeModal(); await save(); }")
    return b, ctx, g, I

async def aller(p): await p.evaluate("()=>{ closeModal(); exitRecord(); tab='terrain'; render(); }"); await p.wait_for_selector("#tr-zone")
async def bouton(p, a, x=""): await p.click(f"#tr-zone [data-tr='{a}']{x}"); await p.wait_for_timeout(60)
async def photo(p, n):
    if SHOTS: await p.wait_for_timeout(250); await p.screenshot(path=os.path.join(SHOTS, n+".png"))
async def vendre(p, cid, art, n=1):
    await bouton(p, "client", f"[data-id='{cid}']"); await bouton(p, "vendre")
    for _ in range(n): await p.click(f"[data-tr='plusun'][data-k='{art}']")
    await bouton(p, "verif"); await bouton(p, "ok"); await p.wait_for_selector(".tr-fini")

async def principal(pw, log):
    b, ctx, g, I = await equipe(pw, log); await g.evaluate("()=>firebase.auth().signOut()"); await g.wait_for_selector("#sl-go")
    m = g; await entrer(m, "moussa", "moussa2026x"); E = m.evaluate
    chk("Vendeur : Terrain à la place de la Caisse dans la barre du bas", await E("()=>[...document.querySelectorAll('[data-mgtab]')].map(b=>b.dataset.mgtab).join()") == "dash,orders,terrain,clients,__more", await E("()=>JSON.stringify(me().perms)"))
    await m.click("[data-mgtab='terrain']"); await m.wait_for_selector("#tr-zone"); t = await m.inner_text("#tr-zone")
    chk("En ligne : dit que tout est envoyé", "tout est envoyé" in t, t[:200])
    chk("Client au rythme dépassé en premier, raison donnée", "À voir en priorité" in t and "Commande d'habitude tous les 15 jours" in t and "dernière commande il y a 16 j" in t, t[:600])
    chk("Nom du client affiché tel quel, sans balise", "Boulangerie <Médina>" in t)
    await photo(m, "1-clients"); await m.fill("#tr-q", "77 111 22 44"); chk("Client retrouvé par téléphone, curseur gardé", await m.locator(".tr-cl").count() == 1 and await E("()=>document.activeElement.id") == "tr-q")
    await m.fill("#tr-q", ""); await bouton(m, "zone", "[data-v='Médina']"); chk("Filtre par quartier", await m.locator(".tr-cl").count() == 2); await bouton(m, "zone", "[data-v='']")

    # ---- le réseau tombe, l'application est fermée puis rouverte ----
    await E("()=>__reseau(false)"); await m.wait_for_timeout(100); t = await m.inner_text("#tr-net")
    chk("Coupure : dite dans l'écran, avec l'heure des prix et du stock", "Sans réseau" in t and "Prix et stock reçus" in t, t)
    await m.reload(); t0 = asyncio.get_event_loop().time(); ok = await until(lambda: E("()=>!!(typeof session!=='undefined'&&session&&me()&&document.querySelector('.mg-app'))"), 9000)
    chk("Sans réseau : le vendeur rouvre Gestion, sur l'écran Terrain, avec ses données", ok and await E("()=>_accesCopie && S.clients.length>=3 && tab==='terrain'"), str(asyncio.get_event_loop().time()-t0))

    # ---- vente hors connexion ----
    await bouton(m, "client", f"[data-id='{I['t']}']"); await photo(m, "2-chez-le-client"); await bouton(m, "vendre")
    chk("Ses habitudes d'abord", await m.locator(".tr-art").count() == 1 and "Serviettes" in await m.inner_text("#tr-liste"))
    for _ in range(4): await m.click(f"[data-tr='plusun'][data-k='{I['z']}|']")
    await bouton(m, "fam", "[data-v='']"); chk("Rupture dite et placée en dernier", "Rupture" in await m.inner_text(".tr-art:last-of-type"))
    for _ in range(3): await m.click(f"[data-tr='plusun'][data-k='{I['a']}|k2']")
    r = await E("()=>[document.querySelector('#tr-tot b').textContent, fmt(4*1500+3*12500)]"); 
    chk("Appuis rapides tous comptés, prix par quantité, total juste", await m.input_value(f"[data-trq='{I['a']}|k2']") == "3" and await E("()=>document.querySelector('#tr-tot b').textContent.replace(/\\D/g,'')") == "43500", str(r))
    await photo(m, "3-articles")
    mes = await E("""()=>{ const W=innerWidth, h=[...document.querySelectorAll('.tr *')].filter(x=>!x.closest('.tr-ps')).filter(x=>{ const b=x.getBoundingClientRect(); return b.width && (b.right>W+1||b.left<-1); }).length;
      const q=document.querySelector('.tr .vt-qty button').getBoundingClientRect(), g=document.getElementById('tr-go').getBoundingClientRect(), n=document.querySelector('.mg-tabs').getBoundingClientRect(); return [document.documentElement.scrollWidth<=W, h, q.height, q.width, g.bottom<=n.top, parseFloat(getComputedStyle(document.getElementById('tr-q')).fontSize)]; }""")
    chk("Téléphone : rien ne déborde, boutons de 44 px, total visible, pas de zoom à la saisie", mes[0] and mes[1] == 0 and mes[2] >= 43.5 and mes[3] >= 44 and mes[4] and mes[5] >= 16, json.dumps(mes))
    await m.fill(f"[data-trq='{I['f']}|']", "9"); chk("Quantité au-delà du stock signalée pendant la frappe", "Seulement 5" in await m.inner_text(f"[data-p='{I['f']}'] .tr-st"))
    await bouton(m, "verif"); await bouton(m, "ok"); chk("Vente au-delà du stock refusée, comme au bureau", await E("()=>S.orders.length") == 3 and "disponible" in await m.inner_text("#toast"))
    await m.click("[data-tr='ajuster']"); chk("« Mettre 5 » corrige", await m.input_value(f"[data-trq='{I['f']}|']") == "5")
    await m.fill("[data-trp='0']", "1400"); chk("Prix saisi à la main : signalé, coût d'achat jamais montré au vendeur", "saisi à la main" in await m.inner_text(".tr-li[data-i='0']") and "coût" not in await m.inner_text("#tr-lignes"))
    await m.fill("#tr-note", "Livrer avant 10 h"); await photo(m, "4-verifier")
    await m.reload(); await until(lambda: E("()=>!!(typeof session!=='undefined'&&session&&me()&&document.querySelector('#tr-zone'))"), 9000)
    chk("Application fermée en pleine saisie : la commande est proposée", "Commande en cours : Restaurant Teranga" in await m.inner_text("#tr-zone")); await bouton(m, "reprendre")
    chk("Reprise identique : lignes, prix, consigne", await m.input_value("[data-trp='0']") == "1400" and await m.input_value("#tr-note") == "Livrer avant 10 h" and await m.locator(".tr-li").count() == 3)
    await m.wait_for_timeout(1300); await bouton(m, "ok"); await m.wait_for_selector(".tr-fini"); t = await m.inner_text(".tr-fini")
    lien = await m.get_attribute(".tr-fini a[href*='wa.me']", "href")
    chk("Gardée sur le téléphone, sans numéro inventé, à l'écran comme dans le message au client", "gardée sur ce téléphone" in t and "CMD-" not in t and "CMD-" not in lien and "votre%20commande%20du" in lien.lower(), t)
    await photo(m, "5-gardee"); await bouton(m, "suivant")

    # ---- client créé et visite hors connexion ----
    await bouton(m, "neuf"); await m.fill("#tn-name", "Chez Awa"); await m.fill("#tn-local", "771112233"); chk("Numéro déjà connu signalé sans réseau", "Restaurant Teranga" in await m.inner_text("#tn-dup"))
    await m.fill("#tn-local", "701234567"); await m.fill("#tn-zone", "Pikine"); await bouton(m, "neuf-ok"); await m.wait_for_selector("[data-tr='vendre']")
    await bouton(m, "vendre"); await m.click(f"[data-tr='plusun'][data-k='{I['a']}|k1']"); await bouton(m, "verif"); await bouton(m, "ok"); await m.wait_for_selector(".tr-fini"); await bouton(m, "suivant")
    await bouton(m, "client", f"[data-id='{I['s']}']"); await bouton(m, "visite"); await bouton(m, "motif", "[data-v='A encore du stock']"); await m.fill("#tr-vnote", "veut des gobelets 33 cl"); await bouton(m, "dans", "[data-v='7']")
    chk("La note survit au choix de la date", await m.input_value("#tr-vnote") == "veut des gobelets 33 cl"); await bouton(m, "visite-ok"); await m.wait_for_selector("#tr-liste")
    t = await m.inner_text("#tr-net"); chk("Ce qui attend est compté", "2 commandes, 1 nouveau client, 1 visite" in t, t); await photo(m, "6-sans-reseau")
    chk("Rien n'est encore sur le serveur", len((await serveur(m))["orders"]) == 3)

    # ---- pendant ce temps, le bureau vend : mêmes identifiants, même stock ----
    g2 = await ctx.new_page(); log.attach(g2, "bureau2"); await g2.goto(url("gestion")); await until(lambda: g2.evaluate("()=>!!(typeof session!=='undefined'&&session&&me())"))
    await g2.evaluate(f"""async()=>{{ S.clients.push({{id:nid(),uid:uidNeuf(),matricule:nextMatricule(),name:'Client du bureau',dial:'+221',local:'339998877',phone:'+221 339998877',customPrices:{{}},created:today(),tier:'detail',remise:0}});
      const c=S.clients.find(c=>c.name==='Client du bureau'); venteCreer({{date:today(),clientId:c.id,payMode:'comptant',lines:[{{productId:{I['f']},qty:3,price:8500}}],tvaApplicable:true}}, null); await save(); }}""")
    # ---- un nouvel article est en cours de saisie quand le réseau revient ----
    neuf = await E("()=>S.clients.find(c=>c.name==='Chez Awa').id"); await bouton(m, "client", f"[data-id='{neuf}']"); await bouton(m, "vendre"); await bouton(m, "fam", "[data-v='']"); await m.click("#tr-q"); await m.keyboard.type("servi")
    await E("()=>__reseau(true)"); ok = await until(lambda: E("()=>TR.aEnvoyer().n===0 && _netState==='ok'"), 15000); await m.wait_for_timeout(400)
    chk("Retour du réseau : tout part tout seul", ok, await E("()=>JSON.stringify([TR.aEnvoyer(), _netState, _accesCopie])"))
    chk("La saisie en cours garde son texte et son curseur", await m.input_value("#tr-q") == "servi" and await E("()=>document.activeElement.id") == "tr-q", await E("()=>document.activeElement.id"))
    await m.keyboard.type("ettes"); chk("La frappe continue au bon endroit", await m.input_value("#tr-q") == "serviettes", await m.input_value("#tr-q")); await m.click(f"[data-tr='plusun'][data-k='{I['z']}|']"); await bouton(m, "verif"); await bouton(m, "ok"); await m.wait_for_selector(".tr-fini.ok", timeout=8000)
    s = await serveur(m); O = s["orders"]; nums = [o["num"] for o in O]; awa = next(c for c in s["clients"] if c["name"] == "Chez Awa"); noms = {c["id"]: c["name"] for c in s["clients"]}
    chk("Sur le serveur : 1 vente du bureau + 3 du terrain, numéros tous différents", len(O) == 7 and len(set(nums)) == 7 and len({o["id"] for o in O}) == 7, str(nums))
    chk("Chaque commande est restée chez son client, même saisie avant l'envoi", sorted(noms[o["clientId"]] for o in O if o.get("terrain")) == ["Chez Awa", "Chez Awa", "Restaurant Teranga"], str([noms.get(o["clientId"]) for o in O]))
    chk("Identifiants des clients tous différents, matricules aussi", len(noms) == len(s["clients"]) == 5, str(noms)); chk("Matricules distincts", len({c["matricule"] for c in s["clients"]}) == len(s["clients"]))
    o = next(o for o in O if noms[o["clientId"]] == "Restaurant Teranga" and o.get("terrain"))
    chk("Montants et consigne intacts", sum(round(l["qty"]*l["price"]) for l in o["lines"]) == 4*1400+3*12500+5*8500 and o["note"] == "Livrer avant 10 h" and o["createdBy"] == "Moussa" and o["terrain"]["hors"] is True, json.dumps(o))
    v = next(c for c in s["clients"] if c["id"] == I["s"])["visites"]; chk("Visite enregistrée une fois, avec la date de retour", len(v) == 1 and v[0]["motif"] == "A encore du stock" and v[0]["repasser"] == await E("()=>vtPlus(7)"))
    await bouton(m, "suivant"); t = await m.inner_text("#tr-zone"); chk("Stock pris entre-temps par le bureau : dit au vendeur", "À vérifier : Film étirable (il manque 3 pièces)" in t, t[-700:]); await photo(m, "7-envoye")
    await g2.wait_for_timeout(600); await g2.evaluate(f"()=>goRecord('client',{I['s']})"); await g2.wait_for_timeout(200); chk("Le bureau voit la visite sur la fiche du client", "A encore du stock" in await g2.inner_text("#root")); await g2.evaluate(f"()=>goRecord('order',{o['id']})"); await g2.wait_for_timeout(200)
    chk("Le bureau voit la consigne de livraison", "Livrer avant 10 h" in await g2.inner_text("#root"))

    # ---- navigation ----
    await aller(m); await bouton(m, "client", f"[data-id='{I['m']}']"); await bouton(m, "vendre"); await bouton(m, "fam", "[data-v='']"); await m.click(f"[data-tr='plusun'][data-k='{I['a']}|k2']"); await bouton(m, "verif")
    await bouton(m, "pay", "[data-v='credit']"); chk("Limite de crédit dépassée : dit avant d'enregistrer", "Limite de crédit dépassée" in await m.inner_text("#tr-bloc")); n = await E("()=>S.orders.length"); await bouton(m, "ok"); chk("Vendeur : crédit au-delà de la limite refusé", await E("()=>S.orders.length") == n)
    await m.go_back(); await m.wait_for_timeout(250); a = await m.locator("#tr-fams").count(); await m.go_back(); await m.wait_for_timeout(250); c = await m.locator("[data-tr='vendre']").count(); await m.click("#mg-back"); await m.wait_for_timeout(250)
    chk("Bouton Retour du téléphone et de l'application : un écran à la fois, la saisie est gardée", a == 1 and c == 1 and "Commande en cours" in await m.inner_text("#tr-zone") and await E("()=>tab") == "terrain", str([a, c]))

    # ---- accès retiré pendant que le vendeur est hors connexion ----
    await E("()=>__reseau(false)"); await m.reload(); await until(lambda: E("()=>!!(typeof session!=='undefined'&&session&&me()&&document.querySelector('#tr-zone'))"), 9000)
    await E("()=>localStorage.removeItem(Object.keys(localStorage).map(k=>k.replace('reelle:','')).find(k=>k.startsWith('distrivia-terrain-')))"); await aller(m); await vendre(m, I["t"], f"{I['z']}|"); avant = len((await serveur(m))["orders"])
    await E("()=>{ const D=JSON.parse(localStorage.getItem('__fakefs__')), u=staffAuth.user.uid; D.staff[u].active=false; localStorage.setItem('__fakefs__', JSON.stringify(D)); __reseau(true); }"); ok = await until(lambda: m.locator("#sl-go").count(), 9000)
    await m.wait_for_timeout(800); chk("Accès retiré : écran de connexion dès le retour du réseau, rien n'est envoyé", ok and "désactivé" in await m.inner_text("#root") and len((await serveur(m))["orders"]) == avant and await E("()=>!Object.keys(localStorage).some(k=>k.startsWith('distrivia-gestion-acces-'))"))
    await b.close()

async def reponse_perdue(pw, log):
    """Le serveur enregistre, la réponse se perd : l'appareil renvoie. Jamais deux ventes."""
    b, ctx, g, I = await equipe(pw, log); E = g.evaluate; await aller(g)
    n0 = len((await serveur(g))["orders"])
    await E("()=>__reponsePerdue()"); await vendre(g, I["t"], f"{I['z']}|", 2); await until(lambda: E("()=>_netState==='offline'"), 5000)
    chk("Réponse perdue : la vente est sur le serveur, l'appareil la croit en attente", len((await serveur(g))["orders"]) == n0+1 and await E("()=>TR.aEnvoyer().n") == 1)
    # avant le renvoi : corrigée ici, préparée au bureau, et une deuxième vente s'ajoute
    await E("()=>{ const o=S.orders[S.orders.length-1]; o.note='corrigée sur le terrain'; }")
    await E("""()=>{ const D=JSON.parse(localStorage.getItem('__fakefs__')); Object.keys(D.erp_shards).forEach(k=>{ if(!k.startsWith('orders.')) return; const L=JSON.parse(D.erp_shards[k].items); L.forEach(o=>{ if(o.terrain) o.blNum='BL-0001'; }); D.erp_shards[k].items=JSON.stringify(L); }); D.erp.meta.rev++; localStorage.setItem('__fakefs__', JSON.stringify(D)); }""")
    await bouton(g, "suivant"); await vendre(g, I["s"], f"{I['z']}|")
    await E("()=>{ sessionStorage.setItem('__fakefs_coupe__','0'); return save(); }"); await until(lambda: E("()=>_netState==='ok'"), 8000); await g.wait_for_timeout(700)
    O = [o for o in (await serveur(g))["orders"] if o.get("terrain")]
    chk("Renvoi dans la même session : 2 ventes, pas 3 ; correction d'ici et préparation du bureau gardées", len(O) == 2 and O[0].get("note") == "corrigée sur le terrain" and O[0].get("blNum") == "BL-0001" and O[0]["num"] != O[1]["num"], json.dumps([[o["id"], o["num"], o.get("note"), o.get("blNum")] for o in O]))
    chk("L'appareil montre la même chose que le serveur", await E("()=>S.orders.filter(o=>o.terrain).length") == 2)
    # même panne, puis l'application est fermée avant le renvoi
    await bouton(g, "suivant"); await bouton(g, "neuf"); await g.fill("#tn-name", "Dibi Haoussa"); await g.fill("#tn-local", "765554433"); await E("()=>__reponsePerdue()"); await bouton(g, "neuf-ok"); await until(lambda: E("()=>_netState==='offline'"), 5000)
    await bouton(g, "vendre"); await bouton(g, "fam", "[data-v='']"); await g.click(f"[data-tr='plusun'][data-k='{I['z']}|']"); await bouton(g, "verif"); await bouton(g, "ok"); await g.wait_for_selector(".tr-fini")
    await E("()=>sessionStorage.setItem('__fakefs_coupe__','0')"); await g.reload(); await until(lambda: E("()=>!!(typeof session!=='undefined'&&session&&me()&&_netState==='ok'&&TR.aEnvoyer().n===0)"), 9000); await g.wait_for_timeout(700)
    s = await serveur(g); C = [c for c in s["clients"] if c["name"] == "Dibi Haoussa"]; O = [o for o in s["orders"] if o.get("terrain")]
    chk("Client reçu mais réponse perdue, puis application fermée : un seul client, sa commande chez lui", len(C) == 1 and len(O) == 3 and O[-1]["clientId"] == C[0]["id"], json.dumps([len(C), [[o["num"], o["clientId"]] for o in O]]))
    # le numéro avait changé à l'envoi perdu (le bureau avait vendu entre-temps)
    await aller(g); await E("()=>__reseau(false)"); await vendre(g, I["t"], f"{I['z']}|")
    await E("""()=>{ const D=JSON.parse(localStorage.getItem('__fakefs__')), c=JSON.parse(D.erp.meta.core), id=c.seq++, k='orders.'+Math.floor(id/50), L=D.erp_shards[k]?JSON.parse(D.erp_shards[k].items):[]; L.push({id,num:'CMD-'+String(c.orderSeq++).padStart(4,'0'),date:today(),clientId:S.clients[0].id,lines:[],payments:[],status:'pending',delivered:false,payMode:'comptant'});
      D.erp_shards[k]={items:JSON.stringify(L),rev:D.erp.meta.rev+1,updated:1}; D.erp.meta.shards[k]=true; D.erp.meta.rev++; D.erp.meta.core=JSON.stringify(c); localStorage.setItem('__fakefs__', JSON.stringify(D)); sessionStorage.setItem('__fakefs_coupe__','0'); __reponsePerdue(); return save(); }""")
    await until(lambda: E("()=>_netState==='offline'"), 5000); await E("()=>{ sessionStorage.setItem('__fakefs_coupe__','0'); return save(); }"); await until(lambda: E("()=>_netState==='ok'"), 8000); await g.wait_for_timeout(700)
    O = (await serveur(g))["orders"]; T = [o for o in O if o.get("terrain")]
    chk("Numéro déjà changé par l'envoi perdu : toujours une seule vente", len(T) == 4 and len({o["num"] for o in O}) == len(O) and len({o["uid"] for o in T}) == 4, json.dumps([[o["id"], o["num"]] for o in O]))
    loc = await E("()=>S.orders.map(o=>o.num).sort().join()"); chk("Même liste sur l'appareil", loc == ",".join(sorted(o["num"] for o in O)), loc)
    # copie des droits trop ancienne
    await E("()=>{ const k=Object.keys(localStorage).map(k=>k.replace('reelle:','')).find(k=>k.startsWith('distrivia-gestion-acces-')), x=JSON.parse(localStorage.getItem(k)); x.at-=8*864e5; localStorage.setItem(k, JSON.stringify(x)); }")
    chk("Droits gardés depuis plus de 7 jours : ne servent plus", await E("()=>accesLire(staffAuth.user.uid)") is None)
    await b.close()

async def vraie_coupure(pw, log):
    """Service worker réel et navigateur réellement hors connexion : la page elle-même s'ouvre."""
    b, ctx = await new_ctx(pw, True, "allow"); en = {"ligne": True}
    async def r(rt):
        u = rt.request.url
        if not en["ligne"]: return await rt.abort()
        if u.endswith("sw.js"): return await rt.continue_()
        if "firebase-app-compat" in u: return await rt.fulfill(path=str(AUD / "fakefb.js"), content_type="application/javascript", headers={"access-control-allow-origin": "*"})
        if "firebase-" in u and "gstatic" in u: return await rt.fulfill(body="", content_type="application/javascript", headers={"access-control-allow-origin": "*"})
        for k, v in LIBS.items():
            if u.endswith(k): return await rt.fulfill(path=str(AUD / v), content_type="application/javascript", headers={"access-control-allow-origin": "*"})
        return await route(rt)
    await ctx.route("**/*", r); p = await ctx.new_page(); log.attach(p, "sw"); await p.goto(url("gestion")); await owner_login(p)
    await p.fill("#su-name","Ablaye"); await p.fill("#su-login","ablaye"); await p.fill("#su-pass","test1234"); await p.fill("#su-pass2","test1234"); await p.click("#su-go"); await p.wait_for_timeout(1500); I = await p.evaluate(SEED)
    await until(lambda: p.evaluate("()=>!!navigator.serviceWorker.controller")); await p.reload(); await until(lambda: p.evaluate("()=>!!(typeof session!=='undefined'&&session&&me())")); await aller(p)
    await until(lambda: p.evaluate("()=>/sans réseau/.test(document.getElementById('tr-pret').textContent)"), 8000)
    chk("« Ce téléphone peut vendre sans réseau » n'est dit qu'une fois tout gardé", "peut s'ouvrir et vendre sans réseau" in await p.inner_text("#tr-pret"), await p.inner_text("#tr-pret"))
    await p.evaluate("()=>__reseau(false)"); en["ligne"] = False; await ctx.set_offline(True); await p.reload()
    chk("Navigateur hors connexion : Gestion s'ouvre", await until(lambda: p.evaluate("()=>!!(typeof session!=='undefined'&&session&&me()&&document.querySelector('#tr-zone'))"), 9000))
    await vendre(p, I["t"], f"{I['z']}|"); chk("Vente enregistrée navigateur hors connexion", "gardée sur ce téléphone" in await p.inner_text(".tr-fini"))
    await b.close()

async def ordinateur(pw, log):
    b, ctx = await new_ctx(pw); g = await ctx.new_page(); log.attach(g, "ordinateur"); await g.goto(url("gestion")); await owner_login(g)
    await g.fill("#su-name","Ablaye"); await g.fill("#su-login","ablaye"); await g.fill("#su-pass","test1234"); await g.fill("#su-pass2","test1234"); await g.click("#su-go"); await g.wait_for_timeout(1500); I = await g.evaluate(SEED)
    await g.click("[data-tab='terrain']"); await vendre(g, I["t"], f"{I['z']}|"); ok = await until(lambda: g.locator(".tr-fini.ok").count(), 5000)
    chk("Ordinateur : même écran depuis le menu, envoi immédiat avec son numéro", ok and "CMD-0004" in await g.inner_text(".tr-fini"))
    await g.click(".nav-back"); await g.wait_for_timeout(150); chk("Ordinateur : Retour revient à la liste", await g.locator("#tr-liste .tr-cl").count() == 3)
    await g.evaluate("()=>{ me().role='employee'; me().perms={orders_deliver:true}; render(); }"); chk("Sans le droit de créer des commandes : pas de Terrain", await g.locator("#tr-zone,[data-tab='terrain']").count() == 0)
    await b.close()

async def main():
    serve(); log = Log()
    async with async_playwright() as pw:
        await asyncio.gather(*(f(pw, log) for f in (principal, reponse_perdue, vraie_coupure, ordinateur)))
    err = [x for x in log.items if x[1] == "pageerror"]; chk("Aucune erreur dans la page", not err, str(err[:3]))
    ko = [n for n, ok in R if not ok]; print(f"\n{len(R)-len(ko)}/{len(R)} vérifications réussies"); sys.exit(1 if ko else 0)
asyncio.run(main())
