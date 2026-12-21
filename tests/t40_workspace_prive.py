"""Workspace — lot 1 (règles v2.4) : messages lus par requêtes ciblées, brouillon invisible des destinataires,
sondages rattachés à leur fil, rôle lu sur la fiche serveur, aucune décision sur sa propre demande.
(Les refus des règles elles-mêmes sont prouvés sur l'émulateur : tests/regles/workspace.test.mjs.)"""
import asyncio, sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from harness import *
R = []
def chk(n, ok, d=""): R.append((n, bool(ok))); print("OK  " if ok else "FAIL", n, ("" if ok else d))
FS = "()=>JSON.parse(localStorage.getItem('__fakefs__'))||{}"

async def ws_login(w, login, pw):
    await w.evaluate("()=>{ try{ logout(); }catch(e){} }"); await w.wait_for_timeout(500)
    await w.goto(url("workspace")); await w.wait_for_timeout(1500)
    if await w.locator("#lg-login").count():
        await w.fill("#lg-login", login); await w.fill("#lg-pass", pw); await w.click("#lg-go"); await w.wait_for_timeout(2000)
    return await w.evaluate("()=>session && session.login")

async def main():
    serve(); log = Log()
    async with async_playwright() as pw:
        b, ctx = await new_ctx(pw)
        g = await ctx.new_page(); log.attach(g, "gestion")
        await g.goto(url("gestion")); await owner_login(g)
        if await g.locator("#su-name").count():
            await g.fill("#su-name", "Ablaye"); await g.fill("#su-login", "ablaye"); await g.fill("#su-pass", "test1234"); await g.fill("#su-pass2", "test1234"); await g.click("#su-go"); await g.wait_for_timeout(1500)
        for name, login in (("Moussa Ndiaye", "moussa"), ("Fatou Diop", "fatou")):
            await g.evaluate("()=>{ tab='users'; render(); }"); await g.wait_for_timeout(400)
            await g.fill("#u-name", name); await g.fill("#u-login", login); await g.fill("#u-pass", login + "2026x"); await g.click("#u-save"); await g.wait_for_timeout(1500)
        ids = await g.evaluate("()=>Object.fromEntries(S.users.map(u=>[u.login,u.id]))")
        chk("Deux employés créés avec leur fiche serveur", "moussa" in ids and "fatou" in ids, json.dumps(ids))
        await g.click("#logout"); await g.wait_for_timeout(800)

        w = await ctx.new_page(); log.attach(w, "workspace")
        who = await ws_login(w, "moussa", "moussa2026x")
        chk("Moussa connecté au Workspace, rôle employé lu sur sa fiche serveur", who == "moussa" and await w.evaluate("()=>session.role")!="admin", str(who))
        M, F, A = ids["moussa"], ids["fatou"], ids["ablaye"]
        # message privé à Fatou (fil privé, saisie réelle)
        await w.evaluate(f"()=>{{ view='messages'; dmWith={F}; render(); }}"); await w.wait_for_timeout(600)
        await w.fill("#msg-input", "Message privé pour Fatou"); await w.evaluate("()=>document.getElementById('msg-send').click()"); await w.wait_for_timeout(800)
        # sondage dans le canal général
        await w.evaluate("()=>{ dmWith=null; currentChannel='general'; renderMain(); pollDialog(); }"); await w.wait_for_timeout(300)
        await w.fill("#pl-q", "Livraison Touba lundi ?")
        opts = w.locator(".pl-o"); await opts.nth(0).fill("Oui"); await opts.nth(1).fill("Non")
        await w.click("#pl-send"); await w.wait_for_timeout(800)
        # brouillon d'e-mail destiné à Fatou, puis e-mail envoyé à Ablaye
        await w.evaluate("()=>composeEmail({})"); await w.wait_for_timeout(300)
        await w.click(f"[data-recip='{F}']"); await w.fill("#cm-subject", "Brouillon confidentiel"); await w.click("#cm-draft"); await w.wait_for_timeout(800)
        await w.evaluate("()=>composeEmail({})"); await w.wait_for_timeout(300)
        await w.click(f"[data-recip='{A}']"); await w.fill("#cm-subject", "Pour la Direction"); await w.fill("#cm-body", "Rapport"); await w.click("#cm-send"); await w.wait_for_timeout(800)
        msgs = list((await w.evaluate(FS)).get("ws_messages", {}).values())
        dm = next((m for m in msgs if m.get("text") == "Message privé pour Fatou"), {})
        poll = next((m for m in msgs if m.get("poll")), {})
        draft = next((m for m in msgs if m.get("subject") == "Brouillon confidentiel"), {})
        mail = next((m for m in msgs if m.get("subject") == "Pour la Direction"), {})
        chk("Message privé : type dm, expéditeur et destinataire", dm.get("type") == "dm" and dm.get("from") == M and dm.get("to") == F, json.dumps(dm)[:200])
        chk("Sondage de canal : type « chan » (lisible par tous), rattaché au canal", poll.get("type") == "chan" and poll.get("channel") == "general" and "to" not in poll, json.dumps(poll)[:200])
        chk("Brouillon : destinataires dans draftTo, aucun « to » lisible", draft.get("draft") is True and draft.get("draftTo") == [F] and not draft.get("to"), json.dumps(draft)[:200])
        chk("E-mail envoyé : destinataires dans « to »", mail.get("to") == [A] and not mail.get("draft"), json.dumps(mail)[:200])
        chk("Le sondage s'affiche dans le canal", await w.evaluate("()=>{ dmWith=null; currentChannel='general'; view='messages'; render(); return !!document.querySelector('.poll, [data-vote], .pl-bar') || document.body.innerText.includes('Livraison Touba lundi'); }"))
        # envoi du brouillon : draftTo retiré, to renseigné
        await w.evaluate("()=>{ const d=wsMessages.find(m=>m.subject==='Brouillon confidentiel'); composeEmail({mode:'draft', srcId:d._id}); }"); await w.wait_for_timeout(400)
        chk("Le brouillon rouvert garde ses destinataires", await w.evaluate(f"()=>!document.querySelector(\"[data-recip='{F}']\").classList.contains('off')"))
        await w.click("#cm-send"); await w.wait_for_timeout(800)
        sent = next((m for m in (await w.evaluate(FS)).get("ws_messages", {}).values() if m.get("subject") == "Brouillon confidentiel"), {})
        chk("Brouillon envoyé : to = destinataires, draftTo supprimé", sent.get("to") == [F] and sent.get("draft") is False and not sent.get("draftTo"), json.dumps(sent)[:200])
        # Moussa : demande d'approbation désignant Fatou
        await w.evaluate(f"()=>wsAdd('ws_approvals', {{ id:'apM', title:'Achat cartons', kind:'achat', amount:50000, approver:{F}, note:'', requester:{M}, status:'pending', created:nowISO() }})"); await w.wait_for_timeout(600)
        await w.evaluate("()=>{ view='approvals'; apprFilter='all'; render(); }"); await w.wait_for_timeout(500)
        chk("Le demandeur ne voit pas de bouton de décision sur sa propre demande", await w.locator("[data-aok='apM']").count() == 0)

        # Fatou : voit le message privé, pas le brouillon ni l'e-mail adressé à la Direction
        who = await ws_login(w, "fatou", "fatou2026x")
        chk("Fatou connectée", who == "fatou", str(who))
        await w.wait_for_timeout(800)
        seen = await w.evaluate("()=>wsMessages.map(m=>m.text||m.subject||'')")
        chk("Fatou reçoit le message privé et le canal", "Message privé pour Fatou" in seen and any("Livraison Touba" in s for s in seen), json.dumps(seen)[:300])
        chk("Fatou reçoit l'e-mail qui lui a été envoyé", "Brouillon confidentiel" in seen)
        chk("Fatou ne reçoit pas l'e-mail adressé à la Direction", "Pour la Direction" not in seen)
        await w.evaluate("()=>{ view='approvals'; apprFilter='all'; render(); }"); await w.wait_for_timeout(500)
        chk("L'approbatrice désignée voit les boutons de décision", await w.locator("[data-aok='apM']").count() == 1)
        chk("Compteur des approbations à traiter = 1", await w.evaluate("()=>pendingApprovals()") == 1)
        await w.evaluate(f"()=>wsAdd('ws_approvals', {{ id:'apF', title:'Formation', kind:'autre', amount:0, approver:null, note:'', requester:{F}, status:'pending', created:nowISO() }})"); await w.wait_for_timeout(500)
        chk("Sa propre demande n'entre pas dans son compteur", await w.evaluate("()=>pendingApprovals()") == 1)

        # Ablaye (admin) : congé et note de frais de lui-même → pas de bouton ; ceux de Fatou → boutons
        await w.evaluate(f"()=>Promise.all([wsAdd('ws_leave', {{ id:'lvF', user:{F}, from:'2026-12-24', to:'2026-12-26', type:'Congé', reason:'', status:'pending', created:nowISO() }}), wsAdd('ws_expenses', {{ id:'exF', userId:{F}, name:'Fatou', date:'2026-12-20', category:'Transport', amount:3000, desc:'taxi', status:'pending', created:nowISO() }})])"); await w.wait_for_timeout(500)
        who = await ws_login(w, OWNER, "proprio123")
        chk("Administrateur connecté", await w.evaluate("()=>session && session.role")=="admin", str(who))
        await w.evaluate(f"()=>Promise.all([wsAdd('ws_leave', {{ id:'lvA', user:{A}, from:'2026-12-27', to:'2026-12-28', type:'Congé', reason:'', status:'pending', created:nowISO() }}), wsAdd('ws_expenses', {{ id:'exA', userId:{A}, name:'Ablaye', date:'2026-12-20', category:'Transport', amount:9000, desc:'carburant', status:'pending', created:nowISO() }})])"); await w.wait_for_timeout(600)
        await w.evaluate("()=>{ view='leave'; render(); }"); await w.wait_for_timeout(500)
        chk("Congés : boutons pour la demande de Fatou, pas pour la sienne", await w.locator("[data-lvok='lvF']").count() == 1 and await w.locator("[data-lvok='lvA']").count() == 0)
        await w.evaluate("()=>{ view='expenses'; try{ expFilter='all'; }catch(e){} render(); }"); await w.wait_for_timeout(500)
        chk("Notes de frais : boutons pour celle de Fatou, pas pour la sienne", await w.locator("[data-expok='exF']").count() == 1 and await w.locator("[data-expok='exA']").count() == 0)
        chk("Compteur des notes à traiter exclut la sienne", await w.evaluate("()=>pendingExpenses()") == 1)
        await w.evaluate("()=>{ view='approvals'; apprFilter='all'; render(); }"); await w.wait_for_timeout(400)
        chk("L'administrateur peut décider la demande de Moussa", await w.locator("[data-aok='apM']").count() == 1)
        seen = await w.evaluate("()=>wsMessages.map(m=>m.text||m.subject||'')")
        chk("L'administrateur ne reçoit pas le message privé Moussa → Fatou", "Message privé pour Fatou" not in seen and "Pour la Direction" in seen, json.dumps(seen)[:300])
        await b.close()
    bad = [x for x in log.items if x[1] == "pageerror"]
    chk("Aucune erreur JavaScript", not bad, str(bad[:3]))
    print(f"\n{sum(1 for _,o in R if o)}/{len(R)} réussis")

asyncio.run(main())
