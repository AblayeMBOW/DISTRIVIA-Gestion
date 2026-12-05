import asyncio, sys, json
sys.path.insert(0, __import__("os").path.dirname(__import__("os").path.abspath(__file__)))
from harness import *
R=[]
def chk(n, ok, d=""): R.append((n,bool(ok))); print("OK  " if ok else "FAIL", n, d)
FS="()=>JSON.parse(localStorage.getItem('__fakefs__')||'{}')"
SEED = """async()=>{
  const salt='abcd1234', hash=await sha256(salt+'ancien1');
  const st={version:9, users:[{id:1,name:'Ablaye Mbow',login:'ablaye',salt,hash,role:'admin',perms:{},active:true}],
    products:[],clients:[],orders:[],expenses:[],suppliers:[],purchases:[],campaigns:[],employees:[],announcements:[],promos:[],quotes:[],cashMoves:[],cashSessions:[],objectives:{},
    settings:{tvaRate:18,tvaEnabled:true,pricesTTC:true,ninea:'',rccm:'',loyaltyEnabled:true,loyaltyRate:1,loyaltyPer:1000},logs:[],seq:2,orderSeq:1,poSeq:1,invoiceSeq:1,clientSeq:1};
  const nid=()=>st.seq++;
  for(let i=0;i<150;i++) st.products.push({id:nid(),name:'Produit '+i,family:'Restauration & take-away',price:5000+i,cost:3000,stock:1000,alert:10,img:i<3?('data:image/jpeg;base64,'+'A'.repeat(40000)):null});
  for(let i=0;i<300;i++) st.clients.push({id:nid(),matricule:'CLI-'+String(st.clientSeq++).padStart(4,'0'),name:'Client '+i,email:'c'+i+'@x.sn',type:'Restaurant',zone:'Plateau',dial:'+221',local:'77'+(1000000+i),phone:'+22177'+(1000000+i),tier:'detail',remise:0,customPrices:{},points:0,created:'2026-06-01'});
  for(let i=0;i<1200;i++){ const c=st.clients[i%300], p=st.products[i%150]; st.orders.push({id:nid(),num:'CMD-'+String(st.orderSeq++).padStart(4,'0'),date:'2026-0'+(1+i%9)+'-1'+(i%9),clientId:c.id,payMode:'comptant',dueDate:null,lines:[{productId:p.id,qty:3,price:5000,name:''},{productId:st.products[(i+7)%150].id,qty:2,price:4000,name:''}],status:'paid',delivered:true,deliveredDate:'2026-06-02',deliveredBy:'Admin',payments:[{id:nid(),date:'2026-06-02',amount:23000,method:'Wave',by:'Admin',ts:'2026-06-02 10:00'}],createdBy:'Admin',deliveryMode:'delivery',deliveryAddr:'Plateau',deliveryPhone:'+221770000000'}); }
  const blob=JSON.stringify(st);
  const f={}; f.distrivia={etat:{blob,rev:23,updated:Date.now()}}; localStorage.setItem('__fakefs__',JSON.stringify(f));
  await firebase.auth().createUserWithEmailAndPassword(window.__OWNER,'proprio123'); await firebase.auth().signOut();
  return {bytes:new Blob([blob]).size, orders:st.orders.length};
}"""
async def login(g):
    await g.wait_for_timeout(1200)
    await g.evaluate("()=>{ if(window.__noPublish){ publishPortalInvoices=function(){}; publishPublicCatalog=async function(){}; } }")
    if await g.locator("#sl-go").count():
        await g.fill("#sl-id",OWNER); await g.fill("#sl-pass","proprio123"); await g.click("#sl-go")
    await g.wait_for_timeout(3500)
async def main():
    serve(); log=Log()
    async with async_playwright() as pw:
        b, ctx = await new_ctx(pw)
        s0 = await ctx.new_page(); await s0.goto(url("gestion")); await s0.wait_for_timeout(400)
        info = await s0.evaluate(SEED); await s0.close()
        print("base d'origine :", info)
        await ctx.add_init_script("window.__noPublish=true;")
        g = await ctx.new_page(); log.attach(g,"gestion"); await g.goto(url("gestion")); await login(g)
        fs = await g.evaluate(FS)
        meta = fs.get("erp",{}).get("meta")
        chk("Migration : en-tête erp/meta créé", meta and meta.get("schema")==2, f"rev={meta and meta.get('rev')}")
        nsh = len(fs.get("erp_shards",{}))
        chk("Migration : base découpée en blocs", nsh>20, f"{nsh} blocs")
        chk("Migration : ancienne base gelée et conservée", fs["distrivia"]["etat"].get("frozen") is True and len(fs["distrivia"]["etat"]["blob"])>500000)
        counts = await g.evaluate("()=>({o:S.orders.length,c:S.clients.length,p:S.products.length,u:S.users.length, me:me()&&me().login, seq:S.seq})")
        chk("Migration : aucune donnée perdue (1200 commandes, 300 clients, 150 produits)", counts["o"]==1200 and counts["c"]==300 and counts["p"]==150 and counts["me"]=="ablaye", json.dumps(counts))
        same = await g.evaluate("""()=>{ const orig=JSON.parse(JSON.parse(localStorage.getItem('__fakefs__')).distrivia.etat.blob); const a=orig.orders.find(o=>o.num==='CMD-0777'), b2=S.orders.find(o=>o.num==='CMD-0777'); return JSON.stringify(a)===JSON.stringify(b2); }""")
        chk("Migration : commandes identiques à l'octet près", same)
        biggest = max(len(v["items"]) for v in fs["erp_shards"].values())
        chk("Migration : aucun bloc ne dépasse 900 Ko (photos comprises)", biggest < 900*1024, f"plus gros bloc {biggest//1024} Ko")
        # petite modification : un seul bloc réécrit
        await g.evaluate("()=>{ window.__txWrites=[]; }")
        await g.evaluate("async()=>{ const c=S.clients.find(c=>c.name==='Client 5'); c.zone='Almadies'; await save(); }"); await g.wait_for_timeout(600)
        w = await g.evaluate("()=>window.__txWrites")
        chk("Enregistrement : seul le bloc modifié + l'en-tête sont écrits", w and w[-1]<=3, f"écritures = {w}")
        # croissance au-delà de l'ancienne limite
        await g.evaluate("""async()=>{ for(let i=0;i<2000;i++){ const c=S.clients[i%300]; S.orders.push({id:nid(),num:'CMD-'+String(S.orderSeq++).padStart(4,'0'),date:'2026-11-01',clientId:c.id,payMode:'comptant',lines:[{productId:S.products[i%150].id,qty:1,price:5000}],status:'pending',delivered:false,payments:[]}); } await save(); }""")
        await g.wait_for_timeout(1000)
        tot = await g.evaluate("()=>({o:S.orders.length, bytes:new Blob([JSON.stringify(S)]).size, net:document.getElementById('netbanner')?document.getElementById('netbanner').style.display:'none'})")
        fs = await g.evaluate(FS)
        srv = sum(len(json.loads(v["items"])) for k,v in fs["erp_shards"].items() if k.startswith("orders."))
        chk("Croissance : 3 200 commandes enregistrées (au-delà de l'ancien plafond de 1 Mo)", srv==3200 and tot["bytes"]>1048576, f"total {tot['bytes']//1024} Ko, serveur {srv} commandes")
        # rechargement
        await g.reload(); await login(g)
        chk("Rechargement : base reconstituée depuis les blocs", await g.evaluate("()=>S.orders.length")==3200)
        # deux appareils créent une commande en même temps (même identifiant, même numéro)
        g2 = await ctx.new_page(); log.attach(g2,"gestion2"); await g2.goto(url("gestion")); await login(g2)
        NEW = "(tag)=>{ const id=nid(); const num='CMD-'+String(S.orderSeq++).padStart(4,'0'); S.orders.push({id,num,date:'2026-11-29',clientId:S.clients[0].id,payMode:'comptant',lines:[{productId:S.products[0].id,qty:1,price:777}],status:'pending',delivered:false,payments:[{id:nid(),date:'2026-11-29',amount:777,method:'Espèces',by:tag,ts:'2026-11-29 11:00'}],note:tag}); return [id,num]; }"
        a1 = await g.evaluate(NEW, "poste1"); a2 = await g2.evaluate(NEW, "poste2")
        await g2.evaluate("()=>save()"); await g.evaluate("()=>save()"); await g.wait_for_timeout(1200)
        fs = await g.evaluate(FS)
        allo = [o for k,v in fs["erp_shards"].items() if k.startswith("orders.") for o in json.loads(v["items"])]
        mine = [o for o in allo if o.get("note") in ("poste1","poste2")]
        ids = {o["id"] for o in mine}; nums = {o["num"] for o in mine}
        chk("Concurrence : deux commandes créées en même temps → les deux gardées", len(mine)==2, f"créées {a1} / {a2}")
        print("DEBUG quota:", sum('quota' in x[2].lower() for x in log.items), [x[2][:160] for x in log.items if 'save' in x[2]][-4:])
        chk("Concurrence : identifiants et numéros rendus uniques", len(ids)==2 and len(nums)==2, f"{sorted(nums)}")
        pids = [p["id"] for o in allo for p in o.get("payments",[])]
        chk("Concurrence : aucun identifiant de versement en double", len(pids)==len(set(pids)))
        await g2.wait_for_timeout(1500)
        chk("Temps réel : l'autre poste voit les deux commandes", await g2.evaluate("()=>S.orders.filter(o=>o.note==='poste1'||o.note==='poste2').length")==2)
        # double encaissement en v2
        PAY = "(by)=>{ const o=S.orders.find(o=>o.num==='CMD-3200'); const a=orderDue(o); o.payments.push({ id:nid(), date:today(), amount:a, method:'Espèces', by, ts:now() }); refreshStatus(o); return a; }"
        await g.evaluate(PAY,"Caissier 1"); await g2.evaluate(PAY,"Caissier 2")
        await g2.evaluate("()=>save()"); await g.evaluate("()=>save()"); await g.wait_for_timeout(1000)
        fs = await g.evaluate(FS)
        o = [o for k,v in fs["erp_shards"].items() if k.startswith("orders.") for o in json.loads(v["items"]) if o["num"]=="CMD-3200"][0]
        chk("Anti double encaissement toujours actif avec la base découpée", len(o["payments"])==1, str([p["by"] for p in o["payments"]]))
        # suppression
        await g.evaluate("async()=>{ S.products=S.products.filter(p=>p.name!=='Produit 3'); await save(); }"); await g.wait_for_timeout(500)
        fs = await g.evaluate(FS)
        chk("Suppression répercutée dans le bon bloc", not any(p["name"]=="Produit 3" for k,v in fs["erp_shards"].items() if k.startswith("products.") for p in json.loads(v["items"])))
        # journal d'audit
        al = fs.get("audit_log",{})
        chk("Journal d'audit : entrées écrites avec le compte Firebase", len(al)>0 and all(x.get("uid") for x in al.values()), f"{len(al)} entrées")
        # Workspace
        w = await ctx.new_page(); log.attach(w,"workspace"); await w.goto(url("workspace")); await w.wait_for_timeout(2500)
        wc = await w.evaluate("()=>({s:!!session, o:(gestionState.orders||[]).length, c:(gestionState.clients||[]).length})")
        chk("Workspace : lit la base découpée", wc["s"] and wc["o"]==3202 and wc["c"]==300, json.dumps(wc))
        # P1 — cas déterministes des deux défauts de concurrence trouvés en analysant ce test (instable sous charge) :
        # 1) versements créés des deux côtés sous des commandes DIFFÉRENTES avec le même identifiant
        m = await g.evaluate("""()=>{ const B={seq:10,orderSeq:2,orders:[{id:1,num:'CMD-0001',lines:[],payments:[]}]};
          const L=JSON.parse(JSON.stringify(B)); L.orders.push({id:10,num:'CMD-0002',lines:[{productId:1,qty:1,price:100}],payments:[{id:11,amount:100,by:'poste1'}],note:'p1'}); L.seq=12; L.orderSeq=3;
          const R=JSON.parse(JSON.stringify(B)); R.orders.push({id:10,num:'CMD-0002',lines:[{productId:1,qty:1,price:200}],payments:[{id:11,amount:200,by:'poste2'}],note:'p2'}); R.seq=12; R.orderSeq=3;
          const st=DistriviaMerge.mergeStates(B,L,R).state; const ids=st.orders.map(o=>o.id), pids=st.orders.flatMap(o=>o.payments.map(p=>p.id)), nums=st.orders.map(o=>o.num);
          const all=ids.concat(pids); return {n:st.orders.length, uniq:new Set(all).size===all.length, nums:new Set(nums).size===nums.length, seqOk:st.seq>Math.max(...all),
            p1:st.orders.filter(o=>o.note==='p1').map(o=>o.payments.map(p=>p.by).join()).join(), all}; }""")
        chk("Fusion : versements de même identifiant sous deux commandes différentes → identifiants rendus uniques", m["n"]==3 and m["uniq"] and m["nums"] and m["seqOk"] and m["p1"]=="poste1", json.dumps(m))
        # 2) une version reçue en temps réel pendant un envoi n'est pas fusionnée avant la fin de l'envoi
        d = await g.evaluate("""()=>{ _saveInFlight++; const before=JSON.stringify(S);
          applyRemoteBlob(JSON.stringify(Object.assign({}, S, {__probe:1})), (+_base.rev||0)+1);
          const held = JSON.stringify(S)===before && !!_deferredRemote; _saveInFlight--; _deferredRemote=null; return held; }""")
        chk("Temps réel : version reçue pendant un envoi mise en attente (pas de double renumérotation)", d)
        await b.close()
        b3, ctx3 = await new_ctx(pw)
        g = await ctx3.new_page(); await g.goto(url("gestion")); await owner_login(g)
        await g.fill("#su-name","Admin"); await g.fill("#su-login","admin"); await g.fill("#su-pass","test1234"); await g.fill("#su-pass2","test1234"); await g.click("#su-go"); await g.wait_for_timeout(1200)
        await g.evaluate("async()=>{ S.products.push({id:nid(),name:'P',price:1000,cost:500,stock:10,alert:1}); S.clients.push({id:nid(),matricule:nextMatricule(),name:'C',email:'c@x.sn',tier:'detail',remise:0,customPrices:{}}); for(let i=0;i<6;i++) S.orders.push({id:nid(),num:'CMD-'+String(S.orderSeq++).padStart(4,'0'),date:today(),clientId:S.clients[0].id,lines:[{productId:S.products[0].id,qty:1,price:1000}],payments:[],delivered:false,status:'pending'}); await save(); }")
        ctx = ctx3
        await g.evaluate("async()=>{ _invPubMap={}; await _publishPortalInvoicesNow(); }"); await g.wait_for_timeout(800)
        tok = await g.evaluate("()=>{ const o=S.orders.find(o=>o.num==='CMD-0005'); return o.trackToken; }")
        kn = await g.evaluate("async()=>invoiceKey('t','CMD-0005')"); kt = await g.evaluate("async(t)=>invoiceKey('t',t)", tok)
        fs = await g.evaluate(FS)
        chk("Suivi : publié sous un jeton aléatoire, plus sous le numéro", tok and len(tok)==12 and kt in fs.get("portal_track",{}) and kn not in fs.get("portal_track",{}), tok)
        p = await ctx.new_page(); await p.goto(url("portail")+"?cmd="+tok); await p.wait_for_timeout(2500)
        chk("Suivi : le lien du client affiche sa commande", "CMD-0005" in await p.evaluate("()=>document.body.innerText"))
        p2 = await ctx.new_page(); await p2.goto(url("portail")+"?cmd=CMD-0006"); await p2.wait_for_timeout(2500)
        chk("Suivi : un numéro deviné n'affiche rien", "CMD-0006" not in await p2.evaluate("()=>document.body.innerText"))
        await b3.close()
    print("\n--- erreurs ---")
    for x in log.items:
        if "404" not in x[2]: print(x)
    print(f"\n{sum(ok for _,ok in R)}/{len(R)} réussis")
asyncio.run(main())
