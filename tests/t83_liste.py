"""Ma liste (Portail) : une liste dictée, collée ou écrite devient un panier. Lecture (quantités, formats, budget, fautes, wolof, anglais,
espagnol, chinois), doutes jamais ajoutés seuls, choix retenus d'un appareil à l'autre, voix simulée, partage depuis WhatsApp, annulation,
formats et prix par quantité, stock, langues et largeurs."""
import asyncio, sys, os, json, hashlib, re
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from harness import *
R = []
def chk(n, ok, d=""): R.append((n, bool(ok))); print("OK  " if ok else "FAIL", n, "" if ok else str(d)[:900])
N = lambda s: s.replace("\u202f"," ").replace("\xa0"," ")
FS = "JSON.parse(localStorage.getItem('__fakefs__'))"
CLE = hashlib.sha256(b"distrivia-inv-v1:e:fanta@test.sn").hexdigest()[:40]
JEU = (AUD / "jeu_stock_client.js").read_text(encoding="utf-8")
CAT = [{"id":i+1,"name":n,"family":f,"price":x,"stock":500,**({"sku":"GOB-CART-25CL-1000","barcode":"6001234567895"} if n.startswith("Gobelet carton 25cl") else {})} for i,(n,f,x) in enumerate(json.loads((AUD / "jeu_liste.json").read_text(encoding="utf-8")))]
# texte → [(état, quantité, début du nom)] ; « ? » à confirmer, « c » plusieurs choix, « - » non trouvé
CAS = [
 ("Bonjour, il me faut 3 cartons de gobelets 25cl, 2 bidons de savon et 5 boîtes de gants nitrile svp", [("c",3,"Gobelet"),("ok",2,"Savon"),("ok",5,"Gants nitrile")]),
 ("trois cartons de gobelets kraft deux bidons de savon liquide dix boîtes de masques chirurgicaux un carton de paille papier", [("ok",3,"Gobelet carton kraft"),("ok",2,"Savon"),("ok",10,"Masque chir"),("ok",1,"Paille papier")]),
 ("[01/01/2027 10:33:12] Awa Resto: 2 ctn boite kraft 1000ml\n01/01/2027, 10:34 - Awa Resto: papier toilette jumbo x3\n01/01/2027, 10:34 - Awa Resto: <Médias omis>\n[01/01/2027 10:34:02] Awa Resto: Merci 🙏🏾", [("ok",2,"Boites Kraft"),("ok",3,"Papier hygiénique jumbo")]),
 ("1. Gobelé café : 3 cartons\n2. sérviettes cocktail - 2\n3. sac poubelle 100L 2 cartons", [("ok",3,"Gobelet carton 18cl"),("ok",2,"Serviette cocktail"),("ok",2,"Sac poubelle 100L")]),
 ("Désignation\tQté\tPrix\tTotal\nGants latex\t10\t4000\t40 000\nRame papier A4\t3\t15 000\t45 000", [("ok",10,"Gants latex"),("ok",3,"Rame")]),
 ("gobelets café 3 cartons savon 2 bidons masques ffp2 4 boites", [("ok",3,"Gobelet carton 18cl"),("ok",2,"Savon"),("ok",4,"Masque FFP2")]),
 ("2000 gobelets café, 500 assiettes canne à sucre et 250 gants vinyle", [("ok",2,"Gobelet carton 18cl"),("ok",1,"Assiette canne"),("ok",3,"Gants vinyle")]),
 ("une douzaine de flacons d'alcool, vingt-cinq boîtes de gants latex, quatre-vingt-dix-sept stylos", [("ok",12,"Alcool"),("ok",25,"Gants latex"),("ok",2,"Stylo")]),
 ("3 cartons de gobelets café, non, 5 cartons. 2 toner. enlève le toner", [("ok",5,"Gobelet carton 18cl")]),
 ("ñaari kart gobelet café, juróom-ñett paquet charlotte, fukk ak benn bidon savon", [("ok",2,"Gobelet carton 18cl"),("ok",8,"Charlotte"),("ok",11,"Savon")]),
 ("3 boxes of nitrile gloves and two cartons of coffee cups 18cl", [("ok",3,"Gants nitrile"),("ok",2,"Gobelet carton 18cl")]),
 ("tres cajas de vasos de plastico 30cl y dos bidones de jabon", [("ok",3,"Gobelet plastique"),("ok",2,"Savon")]),
 ("2桶肥皂，十二盒口罩", [("ok",2,"Savon"),("c",12,"Masque")]),
 ("3 cartons de 1000 gobelets plastique 30cl ; gobelet carton 25cl (carton de 1000) x 3", [("ok",3,"Gobelet plastique"),("ok",3,"Gobelet carton 25cl")]),
 ("ref GOB-CART-25CL-1000 x2\n6001234567895 4", [("ok",2,"Gobelet carton 25cl"),("ok",4,"Gobelet carton 25cl")]),
 ("12 rouleaux de papier hygiénique double\n20 sacs poubelle 50L\n2 cartons de paille bambou", [("?",1,"Papier hygiénique double"),("?",20,"Sac poubelle 50L"),("?",2,"Paille bambou")]),
 ("gobelet 50 cl 2 cartons", [("c",2,"Gobelet")]),
 ("5 pizzas\n4 paniers en osier\nlivraison demain matin à Point E\n77 527 82 24", [("-",0,""),("-",0,""),("-",0,"")]),
 ("savon et toner", [("ok",1,"Savon"),("ok",1,"Toner")]),
]
LIRE = "t=>LI.analyser(t).map(x=>{ const p=x.r.p; if(!p||x.r.k==='non') return ['-',0,'']; const c=LI.chiffrer(x.d,p,x.r.pack); return [x.r.k==='choix'?'c':c.doute?'?':'ok',c.q,p.name]; })"
VOIX = """window.__voix=[]; window.SpeechRecognition=window.webkitSpeechRecognition=class{ start(){ window.__rec=this; window.__n=(window.__n||0)+1; } abort(){ this.onend&&this.onend(); } };
 window.__dit=(t,fin)=>{ const r=window.__rec; r.onresult({ resultIndex:0, results:[Object.assign([{ transcript:t }],{ isFinal:fin })] }); if(fin) r.onend(); };"""

async def entrer(p):
    await p.evaluate("()=>{ go('client-auth'); switchAuth('login'); }"); await p.wait_for_timeout(200)
    await p.fill("#a-email","fanta@test.sn"); await p.fill("#a-pass","secret12"); await p.evaluate("()=>doLogin('client')"); await p.wait_for_timeout(1300)
async def ecrire(p, t):
    await p.fill("#li-txt", t); await p.wait_for_timeout(350)
etat = lambda p: p.evaluate("()=>[...document.querySelectorAll('[data-lil]')].map(x=>({ t:x.innerText.replace(/[\\u00a0\\u202f]/g,' '), q:(x.querySelector('[data-lin]')||{}).value, inc:x.classList.contains('inc') }))")
panier = lambda p: p.evaluate("()=>cart.map(l=>[l.name,l.packId||'',l.qty])")

async def main():
    serve(); log = Log()
    async with async_playwright() as pw:
        b, ctx = await new_ctx(pw); await ctx.add_init_script(VOIX); p = await ctx.new_page(); log.attach(p,"portail"); P = p.evaluate
        # ---------- Lecture, sur les 64 noms du catalogue
        await p.goto(url("portail")); await p.wait_for_timeout(500); await P("c=>{ catalogProducts=c; }", CAT)
        for t, att in CAS:
            r = await P(LIRE, t); chk("Lecture : "+t.replace("\n"," / ").replace("\t"," ")[:70], len(r)==len(att) and all(a[0]==x[0] and (a[0]=="-" or a[1]==x[1]) and x[2].startswith(a[2]) for a,x in zip(att,r)), r)
        nb = await P("()=>{ const F={71:'soixante et onze',76:'soixante-seize',80:'quatre-vingts',91:'quatre-vingt-onze',99:'quatre-vingt-dix-neuf',121:'cent vingt et un',250:'deux cent cinquante',1200:'mille deux cents',2000:'deux mille',35:'treinta y cinco',48:'forty eight',30:'fanweer',20:'ñaar fukk',150:'téeméer ak juróom fukk'}; return Object.entries(F).filter(([n,t])=>{ const T=LI.jetons(t), r=LI.nombre(T,0); return !r||r.v!=n||r.n!==T.length; }).map(([n,t])=>[n,t,LI.nombre(LI.jetons(t),0)]); }"); chk("Nombres en lettres, quatre langues", nb==[], nb)
        ex = await P("()=>catalogProducts.filter(p=>{ const r=LI.analyser('3 x '+p.name); return !(r.length===1&&r[0].r.k!=='non'&&r[0].r.p.name===p.name&&LI.chiffrer(r[0].d,r[0].r.p).q===3); }).map(p=>p.name)"); chk("Chaque nom du catalogue, recopié tel quel, est retrouvé", ex==[], ex)
        g = await P("()=>{ const M='3 2,5 x pour F de carton boîte ( ) ; , . \\n \\t - gobelet savon enlève non d\\' 🙏 <b> \" 一 箱 ñaar 1000000000 et comme d\\'habitude'.split(' '); let n=0; for(let i=0;i<1500;i++){ const t=Array.from({length:1+Math.random()*12|0},()=>M[Math.random()*M.length|0]).join(' '); try{ LI.analyser(t).forEach(x=>{ if(x.r.p){ const c=LI.chiffrer(x.d,x.r.p); if(!(c.q>=1&&c.q<=99999&&Number.isInteger(c.q))) n++; } }); }catch(e){ return t+' : '+e.stack; } } return n; }"); chk("1 500 textes au hasard : aucune erreur, quantités entières", g==0, g)
        ms = await P("()=>{ const s=catalogProducts; catalogProducts=Array.from({length:2000},(_,i)=>({...s[i%64],id:i,name:s[i%64].name+' '+i})); const t=Array.from({length:60},(_,i)=>(i+1)+' cartons '+s[i].name).join('\\n'), a=performance.now(); LI.analyser(t); const d=performance.now()-a, c=performance.now(); LI.analyser(t+'\\n2 savons'); catalogProducts=s; return [d,performance.now()-c]; }"); print("    2 000 produits, 60 lignes :", ms, "ms"); chk("Frappe fluide avec 2 000 produits", ms[1]<400, ms)
        # ---------- Écran, avec des formats
        await P(JEU + "; const o=jeuStock('%s'); for(const k in o) localStorage.setItem(k,o[k]);" % CLE)
        await p.reload(); await p.wait_for_timeout(800); await p.click(".li-in"); await p.wait_for_timeout(300); chk("Ouverture depuis l'accueil, sans compte", "liste=1" in p.url and await p.locator("#li-txt").is_visible())
        await ecrire(p, "2 cartons gobelets\n3 paquets boite kraft\n2000 gobelets\n5 cartons gobelet\n2 gants\n4 savon\n<img src=x onerror=window.__xss=1> 3"); e = await etat(p)
        chk("Format demandé : carton, puis paquet", "64 000 F" in e[0]["t"] and "13 500 F" in e[1]["t"], e[:2]); chk("2 000 gobelets : 2 cartons entiers", e[2]["q"]=="2" and "2 000 demandés" in e[2]["t"], e[2])
        chk("Prix par quantité : 5 cartons au tarif de 5", "152 500 F" in e[3]["t"], e[3]); chk("Texte hostile affiché, jamais exécuté", not await P("()=>window.__xss"))
        await p.evaluate("()=>{}"); await ecrire(p, "2 gants\n2 gants"); e = await etat(p); chk("Stock partagé entre deux lignes (3 en stock)", e[0]["q"]=="2" and e[1]["q"]=="1" and "Il en reste 1" in e[1]["t"], e)
        await ecrire(p, "2 cartons gobelets\n4 savon\n3 pizzas\n2 serviettes ou essuie"); e = await etat(p); await p.select_option("[data-lif]", ""); await p.wait_for_timeout(200); chk("Changer de format : le prix suit", "70 F" in (await etat(p))[0]["t"], await etat(p))
        await p.select_option("[data-lif]", "c"); await p.wait_for_timeout(200)
        await p.locator('[data-liq$="|1"]').first.click(); await p.wait_for_timeout(200); chk("Quantité réglée à la main", (await etat(p))[0]["q"]=="3")
        av = await panier(p); await p.locator("#cv-side [data-limettre]").click(); await p.wait_for_timeout(400); c = await panier(p)
        chk("Au panier : les lignes sûres seulement", av==[] and ["Gobelet carton 25 cl","c",3] in c and ["Savon liquide mains 5 L","",4] in c and not any("pizza" in x[0] for x in c), c)
        reste = await p.input_value("#li-txt"); chk("Les lignes à préciser restent dans la liste", "pizzas" in reste and "gobelets" not in reste, reste)
        await p.click("[data-liannule]"); await p.wait_for_timeout(300); chk("Annuler : panier et liste d'avant", await panier(p)==[] and "gobelets" in await p.input_value("#li-txt") and (await etat(p))[0]["q"]=="3", await panier(p))
        await ecrire(p, "15 savon\nnon, 20"); e = await etat(p); chk("Correction « non, 20 » : appliquée et citée", len(e)==1 and e[0]["q"]=="20" and "15 savon, non, 20" in e[0]["t"], e)
        # ---------- Choix retenu
        await ecrire(p, "3 mes petits trucs"); await p.locator("[data-lio]").first.click(); await p.fill("[data-lis]","savon"); await p.wait_for_timeout(400); await p.locator("[data-lip]").first.click(); await p.wait_for_timeout(300)
        e = await etat(p); chk("Produit choisi par la recherche", "Savon" in e[0]["t"] and e[0]["q"]=="3", e)
        await ecrire(p, "5 petits trucs"); e = await etat(p); chk("Choix retenu pour la prochaine liste", "Savon" in e[0]["t"] and e[0]["q"]=="5" and "choix habituel" in e[0]["t"], e)
        # ---------- Voix
        await ecrire(p, ""); await p.click('[data-limic="1"]'); await p.wait_for_timeout(150); await P("()=>__dit('deux cartons de',false)"); chk("Voix : ce qui est entendu s'affiche", "deux cartons de" in await p.inner_text(".li-dit"))
        await P("()=>__dit('deux cartons de gobelets',true)"); await p.wait_for_timeout(300); await P("()=>__dit('trois savons',true)"); await p.wait_for_timeout(400); e = await etat(p)
        chk("Voix : une phrase par ligne, l'écoute continue", await p.input_value("#li-txt")=="deux cartons de gobelets\ntrois savons" and [x["q"] for x in e]==["2","3"] and await P("()=>__n")==3, (e, await P("()=>__n")))
        await p.click('[data-limic="0"]'); await p.wait_for_timeout(300); n = await P("()=>__n"); await p.wait_for_timeout(400); chk("Voix : arrêt immédiat", await P("()=>__n")==n and await p.locator('[data-limic="1"]').count()==1)
        await p.wait_for_timeout(1000); await p.click('[data-limic="1"]'); await P("()=>__rec.onerror({ error:'not-allowed' })"); chk("Voix : micro refusé, expliqué", "micro est bloqué" in await p.inner_text("#li-err") and await p.locator('[data-limic="1"]').count()==1)
        await p.wait_for_timeout(1000); await p.click('[data-limic="1"]'); await P("()=>{ __rec.onend(); }"); await p.wait_for_timeout(200); await P("()=>{ __rec.onend(); }"); await p.wait_for_timeout(200); chk("Voix : s'arrête seule après un long silence", await p.locator('[data-limic="1"]').count()==1)
        await p.wait_for_timeout(1000); await p.click('[data-limic="1"]'); await p.go_back(); await p.wait_for_timeout(300); chk("Retour du navigateur : accueil, micro coupé", await P("()=>view")=="home")
        # ---------- Partage vers l'application, connexion, dernière commande
        await p.goto(url("portail")+"?liste="+"3%20savon%0A2%20cartons%20gobelets"); await p.wait_for_timeout(900); v = await p.input_value("#li-txt"); chk("Liste reçue par l'adresse (WhatsApp)", "3 savon\n2 cartons gobelets" in v and p.url.endswith("?liste=1"), (v, p.url))
        await p.reload(); await p.wait_for_timeout(700); chk("Recharger ne double rien", await p.input_value("#li-txt")==v)
        await ecrire(p, "comme d'habitude"); chk("Comme d'habitude : demande la connexion", "Connectez-vous" in (await p.inner_text("#li-l")))
        await ecrire(p, "2 savon"); await entrer(p); await P("()=>LIV.ouvrir()"); await p.wait_for_timeout(900); chk("Liste gardée après la connexion", await p.input_value("#li-txt")=="2 savon")
        await ecrire(p, "comme la dernière fois, et 2 savon"); e = await etat(p); o = await P("()=>lastOrder().items.length"); chk("Comme la dernière fois : articles repris, plus le reste", len(e)==o+1 and "Dernière commande" in e[0]["t"] and "Savon" in e[-1]["t"], e)
        await ecrire(p, "4 truc du chef"); await p.locator("[data-lio]").first.click(); await p.fill("[data-lis]","papier a4"); await p.wait_for_timeout(400); await p.locator("[data-lip]").first.click(); await p.wait_for_timeout(1900)
        m = await P(f"()=>{FS}.portal_clients.demofanta"); chk("Choix gardé dans le compte, le reste du compte intact", any(x["id"]=="18" for x in (m.get("mots") or {}).values()) and m["stock"]["bk"] and m["email"]=="fanta@test.sn", m.get("mots"))
        b2, c2 = await new_ctx(pw, mobile=True); q = await c2.new_page(); log.attach(q,"tel"); await q.goto(url("portail")); dump = await P("()=>[localStorage.getItem('__fakefs__'),localStorage.getItem('__fakeauth__')]")
        await q.evaluate("([a,b])=>{ localStorage.setItem('__fakefs__',a); localStorage.setItem('__fakeauth__',b); }", dump); await q.reload(); await q.wait_for_timeout(700); await entrer(q); await q.evaluate("()=>LIV.ouvrir()"); await q.wait_for_timeout(900)
        await ecrire(q, "2 trucs du chef"); e = await etat(q); chk("Autre appareil : choix connu", e and "Papier A4" in e[0]["t"] and e[0]["q"]=="2", e)
        # ---------- Demande à l'équipe
        await ecrire(p, "3 pizzas\n2 savon"); await p.click("[data-lidem]"); await p.wait_for_timeout(700); th = await P(f"()=>JSON.stringify({FS}.portal_threads||{{}})"); chk("Non trouvé : demandé à l'équipe en un appui", "3 pizzas" in th and "2 savon" not in th and len(await etat(p))==1, th)
        # ---------- Largeurs, thèmes, langues
        LONG = "2 cartons gobelets\n3 serviettes ou boite\n4 savon\npour 20 000 F de papier a4\n5 pizzas\nlivraison demain à Point E"
        for w in (360, 390, 768, 1000, 1440):
            await p.set_viewport_size({"width":w,"height":850}); await p.wait_for_timeout(450); await ecrire(p, LONG)
            d = await P("()=>[document.documentElement.scrollWidth-innerWidth, [...document.querySelectorAll('.li button,.li input,.li select')].filter(x=>{ const r=x.getBoundingClientRect(); return r.width&&(r.right>innerWidth+1||r.left<-1); }).length]"); chk(f"{w} px : rien ne déborde", d==[0,0], d)
            if os.environ.get("DISTRIVIA_SHOTS") and w in (390,1440): await p.screenshot(path=f"{os.environ['DISTRIVIA_SHOTS']}/liste-{w}.png", full_page=True)
        petits = await q.evaluate("()=>[...document.querySelectorAll('.li button,.li select,.li input')].filter(x=>{ const r=x.getBoundingClientRect(); return r.width&&r.height<43; }).map(x=>x.outerHTML.slice(0,90))"); chk("Téléphone : zones d'appui de 44 px", petits==[], petits)
        for l in ("en","zh","es"):
            await P(f"()=>setLang('{l}')"); await p.wait_for_timeout(350); t = N(await p.inner_text(".li")); chk(f"Langue {l} : rien en français, rien de cassé", not re.search(r"undefined|NaN|\{[a-z]\}|Dicter|Lequel|Mettre au panier|Pas trouvé|Changer", t), t)
        await P("()=>setLang('fr')"); await P("()=>logout()"); await p.wait_for_timeout(300); await P("()=>LIV.ouvrir()"); await p.wait_for_timeout(300); chk("Déconnexion : la liste du client n'est plus sur l'écran", await p.input_value("#li-txt")=="", await p.input_value("#li-txt"))
        err = [i for i in log.items if i[1]=="pageerror" or (i[1]=="console.error" and "ERR_FAILED" not in i[2])]; chk("Aucune erreur dans la console", err==[], err)
        await b.close(); await b2.close()
    ko = [n for n,o in R if not o]; print(f"\n{len(R)-len(ko)}/{len(R)} vérifications"); sys.exit(1 if ko else 0)
asyncio.run(main())
