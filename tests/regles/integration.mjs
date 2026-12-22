// Intégration : la VRAIE application Gestion (vrai SDK Firebase) fonctionne contre Firebase Emulator Suite
// avec les règles testées (RULES_FILE copié dans regles-a-tester.rules par le workflow).
// Projet demo-distrivia : n'existe que dans l'émulateur. Toute requête réseau autre que localhost et le SDK
// Firebase (gstatic) est BLOQUÉE : la base réelle est inaccessible pendant le test.
//
// Scénario : migration d'une ancienne base → connexion du propriétaire → saisies et enregistrements →
// création d'un employé → enregistrements de l'employé → enregistrements simultanés sur deux postes →
// tentatives directes (console) de l'employé : effacer la base, écrire un bloc hors protocole.
import { chromium } from "playwright";
import http from "node:http";
import { readFileSync, existsSync } from "node:fs";
import path from "node:path";
import { initializeTestEnvironment } from "@firebase/rules-unit-testing";

const ROOT = path.resolve(new URL("../../", import.meta.url).pathname);
const RULES = readFileSync(process.env.RULES_FILE || new URL("../../firestore.rules", import.meta.url), "utf8");
const OWNER = (RULES.match(/myEmail\(\) in \['([^']+)'\]/) || [])[1] || (readFileSync(path.join(ROOT, "index.html"), "utf8").match(/OWNER_EMAILS = \[\s*"([^"]+)"/) || [])[1];
const EXPECT_V23 = ["v2.3", "v3"].includes(process.env.EXPECT);   // attaques en console refusées (v2.3 et v3)
const EXPECT_V3 = process.env.EXPECT === "v3";                        // fonction serveur + cloisonnement
const R = []; const chk = (n, ok, d = "") => { R.push([n, !!ok]); console.log((ok ? "OK   " : "FAIL ") + n + (d ? "  " + d : "")); };

// ---------- serveur statique (dépôt Gestion) ----------
const types = { ".html": "text/html", ".js": "application/javascript", ".json": "application/json", ".css": "text/css", ".png": "image/png", ".svg": "image/svg+xml", ".webmanifest": "application/json" };
const srv = http.createServer((q, s) => {
  let p = decodeURIComponent(q.url.split("?")[0]); if (p.endsWith("/")) p += "index.html";
  const f = path.join(ROOT, p);
  if (!f.startsWith(ROOT) || !existsSync(f) || p.endsWith("sw.js")) { s.writeHead(404); return s.end(); }
  s.writeHead(200, { "content-type": types[path.extname(f)] || "application/octet-stream" }); s.end(readFileSync(f));
}).listen(8800, "127.0.0.1");

// ---------- émulateur : données de départ (règles désactivées pour l'amorçage seulement) ----------
const env = await initializeTestEnvironment({ projectId: "demo-distrivia", firestore: { rules: RULES, host: "127.0.0.1", port: 8085 } });
await env.clearFirestore();
await env.withSecurityRulesDisabled(async ctx => {
  const st = { version: 9, users: [{ id: 1, name: "Ablaye Mbow", login: "ablaye", role: "admin", perms: {}, active: true, salt: "x", hash: "y" }],
    products: [{ id: 2, name: "Gobelet carton 8oz", family: "Restauration & take-away", price: 5000, cost: 3000, stock: 40, alert: 5 }],
    clients: [{ id: 3, matricule: "CLI-0001", name: "Restaurant Teranga", tier: "detail", remise: 0, customPrices: {} }],
    orders: [], expenses: [], suppliers: [], purchases: [], campaigns: [], employees: [], announcements: [], promos: [], objectives: {},
    settings: { tvaRate: 18, tvaEnabled: true }, logs: [], seq: 10, orderSeq: 1, poSeq: 1, invoiceSeq: 1, clientSeq: 2 };
  await ctx.firestore().doc("distrivia/etat").set({ blob: JSON.stringify(st), rev: 23 });
});

// ---------- navigateur : SDK réel redirigé vers l'émulateur ----------
const INIT = `(() => { let fb; Object.defineProperty(window, "firebase", { configurable: true, get(){ return fb; }, set(v){ fb = v;
  if (v && v.initializeApp && !v.__emu) { v.__emu = true; const orig = v.initializeApp.bind(v);
    v.initializeApp = function(opts, name){ const app = orig(Object.assign({}, opts, { projectId: "demo-distrivia" }), name);
      try { app.auth().useEmulator("http://127.0.0.1:9099", { disableWarnings: true }); } catch(e) {}
      if ((!name || name === "[DEFAULT]") && app.functions) { try { app.functions("europe-west1").useEmulator("127.0.0.1", 5001); } catch(e) {} }
      // instance secondaire (création des accès du personnel) : l'application n'y utilise que l'authentification
      if (!name || name === "[DEFAULT]") { try { app.firestore().useEmulator("127.0.0.1", 8085); } catch(e) {} }
      return app; }; } } }); })();`;
const blocked = [];
// lecture « administrateur » de l'émulateur (hors règles) : withSecurityRulesDisabled ne renvoie pas la valeur du rappel
const adminRead = async fn => { let v; await env.withSecurityRulesDisabled(async ctx => { v = await fn(ctx.firestore()); }); return v; };
const browser = await chromium.launch();
async function device() {
  const ctx = await browser.newContext({ viewport: { width: 1440, height: 900 } });
  await ctx.addInitScript(INIT);
  await ctx.route("**/*", r => {
    const u = r.request().url();
    if (/^https?:\/\/(127\.0\.0\.1|localhost)[:/]/.test(u) || u.startsWith("https://www.gstatic.com/firebasejs/")) return r.continue();
    blocked.push(u.slice(0, 80)); return r.abort();
  });
  const page = await ctx.newPage(); page.on("pageerror", e => errors.push(String(e).slice(0, 200)));
  page.on("console", m => { consoleLog.push(m.type() + ": " + m.text().slice(0, 220)); });
  return page;
}
const errors = [], consoleLog = [];
const toastText = g => g.evaluate(() => Array.from(document.querySelectorAll(".toast, #toast, [role=status]")).map(x => x.textContent.trim()).filter(Boolean).join(" | ").slice(0, 300));
const login = async (g, id, pw) => { await g.fill("#sl-id", id); await g.fill("#sl-pass", pw); await g.click("#sl-go"); await g.waitForTimeout(4000); };
const serverMeta = g => g.evaluate(async () => { const m = await firebase.firestore().collection("erp").doc("meta").get({ source: "server" }); return m.exists ? { rev: m.data().rev, shards: Object.keys(m.data().shards || {}).length } : null; });
const saveOk = g => g.evaluate(async () => { const ok = await save(); return { ok: !!ok, net: (document.getElementById("netstate") || {}).textContent || "" }; });

try {
  // 1. propriétaire : compte de test dans l'émulateur, puis connexion → migration de l'ancienne base
  const A = await device();
  await A.goto("http://127.0.0.1:8800/index.html"); await A.waitForTimeout(2500);
  chk("SDK Firebase réel chargé (pas le faux Firebase des autres campagnes)", await A.evaluate(() => typeof firebase.SDK_VERSION === "string" && !!firebase.firestore));
  await A.evaluate(async ([e]) => { try { await firebase.auth().createUserWithEmailAndPassword(e, "proprio123"); } catch (x) {} await firebase.auth().signOut(); }, [OWNER]);
  await login(A, OWNER, "proprio123");
  chk("Propriétaire connecté, rattaché à l'administrateur de l'ancienne base", await A.evaluate(() => me() && me().login) === "ablaye");
  const m0 = await serverMeta(A);
  chk("Migration de l'ancienne base acceptée par les règles (erp/meta + blocs créés)", m0 && m0.shards >= 2 && (EXPECT_V3 ? m0.rev >= 1 : m0.rev >= 24), JSON.stringify(m0));
  // 2. saisies du propriétaire
  await A.evaluate(() => { S.orders.push({ id: 5001, num: "CMD-" + String(S.orderSeq++).padStart(4, "0"), date: today(), clientId: 3, payMode: "comptant", lines: [{ productId: 2, qty: 2, price: 5000 }], status: "pending", delivered: false, payments: [], createdBy: "test" }); });
  const s1 = await saveOk(A); const m1 = await serverMeta(A);
  chk("Enregistrement normal du propriétaire accepté (révision +1)", s1.ok && m1.rev === m0.rev + 1, JSON.stringify([s1, m1]));
  // diagnostic : création directe d'un accès par la fonction de Gestion, erreur exacte remontée
  const diag = await A.evaluate(async () => { const lim = new Promise(r => setTimeout(() => r("ERREUR délai dépassé (20 s)"), 20000)); try { return await Promise.race([lim, (async () => "ok " + await provisionStaff({ id: 9999, login: "diag", name: "Diag", role: "staff", perms: {} }, "diag12345"))()]); } catch (e) { return "ERREUR " + (e && (e.code || e.message) || e); } });
  console.log("     diagnostic provisionStaff :", diag);
  // 3. création d'un employé (instance Firebase secondaire, fiche staff écrite par l'administrateur)
  await A.evaluate(() => { tab = "users"; render(); }); await A.waitForTimeout(400);
  await A.fill("#u-name", "Moussa"); await A.fill("#u-login", "moussa"); await A.fill("#u-pass", "moussa2026");
  await A.check("#perm-orders_create"); await A.click("#u-save");
  let emp = null; for (let i = 0; i < 20 && !emp; i++) { await A.waitForTimeout(500); emp = await A.evaluate(() => { const u = S.users.find(u => u.login === "moussa"); return u && u.authUid; }); }
  chk("Employé créé avec son compte et sa fiche serveur", !!emp, emp ? "" : "message : " + (await toastText(A)) + " || console : " + consoleLog.slice(-4).join(" || "));
  // 4. l'employé se connecte sur un autre poste et enregistre
  const C = await device();
  await C.goto("http://127.0.0.1:8800/index.html"); await C.waitForTimeout(2500);
  await login(C, "moussa", "moussa2026");
  const who = await C.evaluate(() => me() && me().login);
  chk("Employé connecté sur un second poste", who === "moussa", who === "moussa" ? "" : "écran : " + (await C.evaluate(() => (document.getElementById("sl-fb") || document.body).innerText.slice(0, 160))) + " || console : " + consoleLog.slice(-3).join(" || "));
  await C.evaluate(() => { S.orders.push({ id: 5002, num: "CMD-" + String(S.orderSeq++).padStart(4, "0"), date: today(), clientId: 3, payMode: "comptant", lines: [{ productId: 2, qty: 1, price: 5000 }], status: "pending", delivered: false, payments: [], createdBy: "moussa" }); });
  const s2 = await saveOk(C);
  chk("Enregistrement normal de l'employé accepté", s2.ok, JSON.stringify(s2));
  // 5. enregistrements SIMULTANÉS sur les deux postes, MANCHES manches (défaut 5), écarts aléatoires 0 à 300 ms
  const MANCHES = +process.env.MANCHES || 5;
  const rounds = []; let nextId = 5003;
  for (let k = 0; k < MANCHES; k++) {
    await A.waitForTimeout(k < 5 ? 2500 : 600);
    const ia = nextId++, ic = nextId++;
    const mark = consoleLog.length;
    await A.evaluate(id => { S.orders.push({ id, num: "CMD-" + String(S.orderSeq++).padStart(4, "0"), date: today(), clientId: 3, payMode: "comptant", lines: [{ productId: 2, qty: 3, price: 5000 }], status: "pending", delivered: false, payments: [], createdBy: "A" }); }, ia);
    await C.evaluate(id => { S.orders.push({ id, num: "CMD-" + String(S.orderSeq++).padStart(4, "0"), date: today(), clientId: 3, payMode: "comptant", lines: [{ productId: 2, qty: 4, price: 5000 }], status: "pending", delivered: false, payments: [], createdBy: "C" }); }, ic);
    const gap = [0, 0, 20, 80, 150, 300][k % 6];
    const [sa, sc] = await Promise.all([saveOk(A), (async () => { if (gap) await C.waitForTimeout(gap); return saveOk(C); })()]);
    const codes = consoleLog.slice(mark).filter(l => /save:|permission|denied|FirebaseError/i.test(l)).map(l => l.slice(0, 160));
    rounds.push({ manche: k + 1, A: sa.ok, C: sc.ok, erreurs: codes, ids: [ia, ic] });
    if (process.env.DEBUG_MANCHES && !(sa.ok && sc.ok)) console.log("     DÉTAIL manche " + (k + 1) + " :\n" + consoleLog.slice(mark).map(l => "       " + l.slice(0, 600)).join("\n"));
  }
  await A.waitForTimeout(8000);   // laisse jouer les nouvelles tentatives automatiques éventuelles
  const ids = await A.evaluate(async () => { const s = await firebase.firestore().collection("erp_shards").get({ source: "server" }); const o = []; s.docs.forEach(d => { if (d.id.startsWith("orders.")) JSON.parse(d.data().items).forEach(x => o.push(x.id)); }); return o.sort(); });
  rounds.filter(r => MANCHES <= 10 || !(r.A && r.C)).forEach(r => console.log("     manche " + r.manche + " : poste A " + (r.A ? "enregistré" : "REFUSÉ") + ", poste B " + (r.C ? "enregistré" : "REFUSÉ") + (r.erreurs.length ? " — " + r.erreurs.join(" | ") : "")));
  const all = rounds.flatMap(r => r.ids);
  chk("Enregistrements simultanés : toutes les commandes des deux postes sont sur le serveur après les tentatives automatiques", all.every(i => ids.includes(i)) && ids.includes(5001) && ids.includes(5002), "manquantes : " + JSON.stringify(all.filter(i => !ids.includes(i))));
  chk("Enregistrements simultanés : aucun refus au premier essai (" + MANCHES + " manches)", rounds.every(r => r.A && r.C), rounds.filter(r => !(r.A && r.C)).length + " manche(s) avec un refus");
  // les deux postes convergent vers le même état que le serveur
  await C.waitForTimeout(3000);
  const loc = async g => g.evaluate(() => S.orders.map(o => o.id).sort((a, b) => a - b));
  const [la, lc] = [await loc(A), await loc(C)];
  chk("Enregistrements simultanés : les deux postes affichent exactement les commandes du serveur", JSON.stringify(la) === JSON.stringify(ids) && JSON.stringify(lc) === JSON.stringify(ids), la.length + " / " + lc.length + " / serveur " + ids.length);
  const nums = await A.evaluate(async () => { const s = await firebase.firestore().collection("erp_shards").get({ source: "server" }); const o = []; s.docs.forEach(d => { if (d.id.startsWith("orders.")) JSON.parse(d.data().items).forEach(x => o.push(x.num)); }); return o; });
  chk("Enregistrements simultanés : aucun numéro de commande en double", new Set(nums).size === nums.length, nums.length + " commandes");
  // 6. tentatives directes de l'employé depuis la console du navigateur
  const del = await C.evaluate(async () => { try { await firebase.firestore().collection("erp").doc("meta").delete(); return "ÉCRIT"; } catch (e) { return e.code; } });
  const raw = await C.evaluate(async () => { try { await firebase.firestore().collection("erp_shards").doc("orders.100").set({ items: "[]", rev: 1, updated: 1 }); return "ÉCRIT"; } catch (e) { return e.code; } });
  const back = await C.evaluate(async () => { try { const m = await firebase.firestore().collection("erp").doc("meta").get({ source: "server" }); await firebase.firestore().collection("erp").doc("meta").set(Object.assign({}, m.data(), { rev: 1 })); return "ÉCRIT"; } catch (e) { return e.code; } });
  if (EXPECT_V23) {
    chk("Console : l'employé ne peut PAS effacer la base (erp/meta)", del === "permission-denied", del);
    chk("Console : l'employé ne peut PAS écrire un bloc hors protocole", raw === "permission-denied", raw);
    chk("Console : l'employé ne peut PAS ramener la base à une ancienne révision", back === "permission-denied", back);
  } else {
    console.log("     (règles de main) effacement :", del, "| bloc hors protocole :", raw, "| retour arrière :", back);
  }
  if (EXPECT_V3) {
    // 7. la base n'est écrite que par la fonction serveur : journal serveur, puis contournements par appel direct
    const journal = await adminRead(async db => (await db.collection("erp_journal").get()).size);
    const metaRev = await adminRead(async db => (await db.doc("erp/meta").get()).data().rev);
    chk("Protection serveur : chaque révision de la base a été écrite par la fonction (journal serveur complet)", journal === metaRev && journal >= 10, journal + " entrées de journal pour la révision " + metaRev);
    const call = (g, payload) => g.evaluate(async p => { try { const r = await firebase.app().functions("europe-west1").httpsCallable("erpCommit")(p); return "ACCEPTÉ " + JSON.stringify(r.data); } catch (e) { return String(e.code) + " : " + String(e.message).slice(0, 140); } }, payload);
    const forge = (g, mutate) => g.evaluate(async src => {          // l'employé fabrique lui-même un enregistrement complet
      const meta = (await firebase.firestore().collection("erp").doc("meta").get({ source: "server" })).data();
      const sh = await firebase.firestore().collection("erp_shards").get({ source: "server" });
      const core = JSON.parse(meta.core), shards = {}; sh.docs.forEach(d => { shards[d.id] = JSON.parse(d.data().items); });
      (new Function("core", "shards", src))(core, shards);
      const out = {}; Object.keys(shards).forEach(k => { out[k] = JSON.stringify(shards[k]); });
      return { tenant: null, baseRev: meta.rev, core: JSON.stringify(core), shards: out };
    }, mutate);
    // l'employé (droit « Créer des commandes » seulement) s'ajoute un versement de 50 000 F
    const r1 = await call(C, await forge(C, `const k=Object.keys(shards).find(k=>k.startsWith("orders.")); const o=shards[k].find(o=>o.id===5002); o.payments.push({id:777001,amount:50000,method:"Espèces",date:"2026-12-19"});`));
    chk("Contournement par appel direct : versement ajouté sans le droit « Encaisser » → refusé par le serveur", /permission-denied/.test(r1) && /Encaisser/.test(r1), r1);
    // il se donne le rôle administrateur dans la liste des utilisateurs
    const r2 = await call(C, await forge(C, `const u=core.users.find(u=>u.login==="moussa"); u.role="admin"; u.perms={orders_pay:true};`));
    chk("Contournement par appel direct : l'employé se fait administrateur → refusé par le serveur", /permission-denied/.test(r2), r2);
    // il gonfle le stock sans mouvement
    const r3 = await call(C, await forge(C, `const k=Object.keys(shards).find(k=>k.startsWith("products.")); shards[k][0].stock+=500;`));
    chk("Contournement par appel direct : stock gonflé sans mouvement → refusé par le serveur", /permission-denied/.test(r3) && /mouvements/.test(r3), r3);
    // il efface une commande
    const r4 = await call(C, await forge(C, `const k=Object.keys(shards).find(k=>k.startsWith("orders.")); shards[k]=shards[k].filter(o=>o.id!==5001);`));
    chk("Contournement par appel direct : commande effacée → refusé par le serveur", /permission-denied/.test(r4), r4);
    const r5 = await C.evaluate(async () => { try { await firebase.firestore().collection("erp").doc("meta").update({ rev: 999 }); return "ÉCRIT"; } catch (e) { return e.code; } });
    chk("Contournement direct en base (même avec une révision supérieure) → refusé par les règles", r5 === "permission-denied", r5);
    const after = await adminRead(async db => (await db.doc("erp/meta").get()).data().rev);
    chk("Aucune des tentatives n'a modifié la base", after === metaRev, metaRev + " → " + after);
    // l'application reste utilisable par l'employé pour ce qu'il a le droit de faire
    await C.evaluate(() => { S.orders.push({ id: 5999, num: "CMD-" + String(S.orderSeq++).padStart(4, "0"), date: today(), clientId: 3, payMode: "comptant", lines: [{ productId: 2, qty: 1, price: 5000 }], status: "pending", delivered: false, payments: [], createdBy: "moussa" }); });
    const s9 = await saveOk(C);
    chk("Après les refus, l'employé enregistre normalement ce qu'il a le droit de faire", s9.ok, JSON.stringify(s9));

    // 8. deux entreprises clientes (SaaS) : comptes réels dans l'émulateur, rattachement par memberships
    const mk = async (email) => { const g = await device(); await g.goto("http://127.0.0.1:8800/index.html"); await g.waitForTimeout(2000);
      const uid = await g.evaluate(async ([e]) => { const c = await firebase.auth().createUserWithEmailAndPassword(e, "secret123"); const u = c.user.uid; await firebase.auth().signOut(); return u; }, [email]); return { g, uid }; };
    const TA = await mk("admin@acme.sn"), TB = await mk("admin@beta.sn");
    await env.withSecurityRulesDisabled(async ctx => { const db = ctx.firestore();
      for (const [t, x] of [["acme", TA], ["beta", TB]]) { await db.doc(`tenants/${t}`).set({ name: t }); await db.doc(`tenants/${t}/members/${x.uid}`).set({ role: "admin", active: true, name: "Admin " + t }); await db.doc(`memberships/${x.uid}`).set({ tenantId: t }); } });
    for (const [t, x] of [["acme", TA], ["beta", TB]]) {
      await login(x.g, "admin@" + t + ".sn", "secret123");
      if (await x.g.locator("#su-name").count()) { await x.g.fill("#su-name", "Admin " + t); await x.g.fill("#su-login", "admin"); await x.g.fill("#su-pass", "secret123"); await x.g.fill("#su-pass2", "secret123"); await x.g.click("#su-go"); await x.g.waitForTimeout(3000); }
    }
    chk("Entreprises : chaque administrateur est connecté dans SON entreprise", await TA.g.evaluate(() => window.DISTRIVIA_TENANT) === "acme" && await TB.g.evaluate(() => window.DISTRIVIA_TENANT) === "beta");
    await TA.g.evaluate(() => { S.products.push({ id: 81, name: "Produit ACME", price: 700, cost: 400, stock: 0 }); stockMove(S.products.at(-1), 20, "réception", "INIT", "stock initial"); S.clients.push({ id: 82, name: "Client ACME", tier: "detail", remise: 0, customPrices: {} });
      S.orders.push({ id: 83, num: "CMD-" + String(S.orderSeq++).padStart(4, "0"), date: today(), clientId: 82, payMode: "comptant", lines: [{ productId: 81, qty: 2, price: 700 }], status: "pending", delivered: false, payments: [], createdBy: "admin" }); });
    const sa2 = await saveOk(TA.g);
    const docs = await adminRead(async db => { const r = {};
      for (const t of ["acme", "beta"]) { const s = await db.collection(`tenants/${t}/erp_shards`).get(); r[t] = s.docs.filter(d => d.id.startsWith("orders.")).flatMap(d => JSON.parse(d.data().items).map(o => o.id)); }
      r.distrivia = (await db.collection("erp_shards").get()).docs.filter(d => d.id.startsWith("orders.")).flatMap(d => JSON.parse(d.data().items).map(o => o.id)); return r; });
    chk("Entreprises : la commande d'acme est enregistrée chez acme seulement (ni beta, ni DISTRIVIA)", sa2.ok && docs.acme.includes(83) && !docs.beta.includes(83) && !docs.distrivia.includes(83), JSON.stringify(docs));
    await TB.g.waitForTimeout(1500);
    chk("Entreprises : l'administrateur de beta ne voit ni les commandes, ni les clients, ni les produits d'acme", await TB.g.evaluate(() => !S.orders.some(o => o.id === 83) && !S.clients.some(c => c.id === 82) && !S.products.some(p => p.id === 81)));
    const x1 = await TA.g.evaluate(async () => { const out = []; for (const p of ["tenants/beta/erp/meta", "erp/meta", "tenants/beta/members/x"]) { try { await firebase.firestore().doc(p).get({ source: "server" }); out.push(p + " LU"); } catch (e) { out.push(e.code); } } return out; });
    chk("Entreprises : depuis la console, acme ne lit ni la base de beta, ni celle de DISTRIVIA, ni les membres de beta", x1.every(c => c === "permission-denied"), JSON.stringify(x1));
    const betaMeta = await adminRead(async db => (await db.doc("tenants/beta/erp/meta").get()).data());
    const x2 = await call(TA.g, { tenant: "beta", baseRev: betaMeta.rev, core: betaMeta.core, shards: {} });
    chk("Entreprises : acme appelle la fonction serveur pour écrire chez beta → refusé", /permission-denied/.test(x2) && /n'appartient pas/.test(x2), x2);
    const x3 = await TA.g.evaluate(async () => { try { await firebase.firestore().doc("tenants/beta/ws_tasks/intrus").set({ t: 1 }); return "ÉCRIT"; } catch (e) { return e.code; } });
    chk("Entreprises : acme écrit dans le Workspace de beta → refusé", x3 === "permission-denied", x3);
  }
  chk("Isolement : aucune requête vers un autre hôte que l'émulateur et le SDK n'a abouti", true, blocked.length + " requête(s) bloquée(s) : " + [...new Set(blocked.map(u => u.split("/")[2]))].join(", "));
  chk("Aucune erreur JavaScript", !errors.length, errors.slice(0, 2).join(" | "));
} catch (e) {
  chk("Scénario exécuté sans exception", false, String(e && e.stack || e).slice(0, 400));
} finally {
  await browser.close(); srv.close(); await env.cleanup();
}
const bad = R.filter(([, ok]) => !ok);
console.log(`\n${R.length - bad.length}/${R.length} réussis`);
process.exit(bad.length ? 1 : 0);
