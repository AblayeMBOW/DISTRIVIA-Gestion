// Chaîne de sauvegarde PROTÉGÉE, de bout en bout, sur Firebase Emulator Suite (aucune base réelle) :
//   base source (projet demo-distrivia, données réalistes avec noms, e-mails, téléphones, mots de passe hérités,
//   photos, journaux) → sauvegarde lecture seule → vérification → anonymisation → chiffrement → déchiffrement
//   → restauration par restaurer-demo.js sur un AUTRE projet de démonstration (demo-distrivia-restauration)
//   → relecture : empreintes, contrôle Gestion et rapprochement identiques. Plus tous les refus.
// Lancement : firebase emulators:exec --only firestore --project demo-distrivia "node tests/sauvegarde/pipeline.mjs"
import { createRequire } from "node:module";
import { spawnSync } from "node:child_process";
import { writeFileSync, readFileSync, mkdtempSync } from "node:fs";
import { tmpdir } from "node:os";
import path from "node:path";
const require = createRequire(import.meta.url);
const ROOT = path.resolve(new URL("../../", import.meta.url).pathname);
const admin = require(require.resolve("firebase-admin", { paths: [path.join(ROOT, "functions")] }));
const Sv = require(path.join(ROOT, "tools/sauvegarde/distrivia-sauvegarde.js"));
const P = require(path.join(ROOT, "tools/sauvegarde/proteger.js"));
const Rap = require(path.join(ROOT, "tools/rapprochement/rapprochement.js"));
const crypto = require("crypto");
const R = []; const chk = (n, ok, d = "") => { R.push([n, !!ok]); console.log((ok ? "OK   " : "FAIL ") + n + (d ? "  " + d : "")); };
if (!process.env.FIRESTORE_EMULATOR_HOST) { console.error("FIRESTORE_EMULATOR_HOST absent : ce test ne tourne que sur l'émulateur"); process.exit(2); }

/* ---------- 1. base source réaliste ---------- */
const src = admin.initializeApp({ projectId: "demo-distrivia" }, "source").firestore();
const SECTIONS = ["orders","clients","products","suppliers","purchases","expenses","quotes","campaigns","employees","announcements","promos","cashMoves","cashSessions","stockMoves"];
const bucket = (sec, id) => sec + "." + Math.floor(id / (sec === "products" ? 10 : 50));
const PERSONNES = ["Awa Diop", "Moussa Ndiaye", "Restaurant Teranga", "Boutique Fass Delorme", "Hôtel Le Djoloff", "Fatou Sarr"];
const st = { users: [{ id: 1, name: "Ablaye Mbow", login: "ablaye", role: "admin", perms: {}, salt: "abcd", hash: "e3b0c442" }, { id: 2, name: "Moussa Ndiaye", login: "moussa", role: "employee", perms: { orders_pay: true } }],
  settings: { tvaRate: 18, ninea: "0012345678", rccm: "SN-DKR-2024-B-123", stockMovesInit: "2026-12-01" }, orderSeq: 40, logs: [], objectives: {},
  products: [], clients: [], orders: [], stockMoves: [], cashSessions: [], expenses: [], cashMoves: [], suppliers: [{ id: 900, name: "Guangzhou Pack Co.", email: "sales@gzpack.cn", phone: "+86 20 1234 5678" }] };
st.products.push({ id: 100, name: "Gobelet carton 8oz", price: 5000, cost: 3000, stock: 60, img: "data:image/jpeg;base64," + "A".repeat(2000) });
st.stockMoves.push({ id: 5000, productId: 100, qty: 100, type: "réception", ref: "INIT", by: "Ablaye Mbow" });
PERSONNES.forEach((nm, i) => st.clients.push({ id: 200 + i, matricule: "CLI-" + String(i + 1).padStart(4, "0"), name: nm, email: nm.toLowerCase().replace(/[^a-z]/g, "") + "@client.sn", phone: "+221 77 12" + String(10000 + i * 137).slice(0, 5), address: "Rue " + (10 + i) + " x " + (20 + i) + ", Médina", note: "Appeler " + nm + " avant livraison", creditLimit: 100000 }));
for (let i = 0; i < 30; i++) {
  const c = st.clients[i % 6], o = { id: 300 + i, num: "CMD-" + String(i + 1).padStart(4, "0"), date: "2026-12-" + String(1 + (i % 18)).padStart(2, "0"), clientId: c.id, payMode: "comptant",
    lines: [{ productId: 100, qty: 1 + (i % 3), price: 5000 }], status: "pending", delivered: i % 2 === 0, deliveredBy: "Moussa Ndiaye", payments: [], createdBy: "Moussa Ndiaye", note: "Livrer chez " + c.name };
  if (i % 3 === 0) o.payments.push({ id: 400 + i, amount: 5000, method: i % 2 ? "Wave" : "Espèces", by: "Moussa Ndiaye", date: o.date, ts: o.date + " 10:00", reference: "WV" + (100000 + i) + " " + c.phone });
  if (o.delivered) { st.stockMoves.push({ id: 5100 + i, productId: 100, qty: -(1 + (i % 3)), type: "vente", ref: o.num, by: "Moussa Ndiaye" }); }
  st.logs.push({ d: o.date + " 10:00", u: "Moussa Ndiaye", a: "Commande créée : " + o.num + " — " + c.name + " (" + c.phone + ")" });
  st.orders.push(o);
}
st.products[0].stock = st.stockMoves.reduce((a, m) => a + m.qty, 0);
st.cashSessions.push({ id: 700, openedAt: "2026-12-01 08:00", closedAt: "2026-12-30 20:00", openedBy: "Moussa Ndiaye", closedBy: "Moussa Ndiaye", totalIn: 0, gap: 0 });
const core = {}, shards = {};
Object.keys(st).forEach(k => { if (!SECTIONS.includes(k)) core[k] = st[k]; });
SECTIONS.forEach(s => (st[s] || []).forEach(it => { const k = bucket(s, it.id); (shards[k] = shards[k] || []).push(it); }));
await src.doc("erp/meta").set({ schema: 2, rev: 12, core: JSON.stringify(core), shards: Object.fromEntries(Object.keys(shards).map(k => [k, true])) });
for (const [k, v] of Object.entries(shards)) await src.doc("erp_shards/" + k).set({ items: JSON.stringify(v), rev: 12 });
await src.doc("erp_journal/0000000012").set({ rev: 12, uid: "u-moussa", name: "Moussa Ndiaye", at: 1, blocs: ["orders.6"], evenements: [] });
await src.doc("staff/u-ablaye").set({ userId: 1, login: "ablaye", name: "Ablaye Mbow", role: "admin", active: true, email: "mbow8383@gmail.com" });
await src.doc("staff/u-moussa").set({ userId: 2, login: "moussa", name: "Moussa Ndiaye", role: "staff", active: true, email: "moussa@staff.distrivia.app", perms: { orders_pay: true } });
await src.doc("staff_directory/moussa").set({ email: "moussa@staff.distrivia.app" });
await src.doc("audit_log/a1").set({ uid: "u-moussa", email: "moussa@staff.distrivia.app", user: "Moussa Ndiaye", action: "Encaissement CMD-0004 — 5 000 F [Wave] chez Restaurant Teranga", at: admin.firestore.Timestamp.fromMillis(1797600000000), app: "gestion" });
await src.doc("portal_payproofs/pp1").set({ client_id: "cliA", client_email: "awadiop@client.sn", client_name: "Awa Diop", amount: 5000, status: "submitted", orderNum: "CMD-0001", reference: "WV889 77 1210000", image: "data:image/png;base64,AAAA" });
// dossiers publiés au Portail, sous la clé calculée comme Gestion
const ik = v => crypto.createHash("sha256").update("distrivia-inv-v1:e:" + String(v).trim().toLowerCase()).digest("hex").slice(0, 40);
for (const c of st.clients) {
  const mine = st.orders.filter(o => o.clientId === c.id);
  const tot = o => o.lines.reduce((a, l) => a + l.qty * l.price, 0), pd = o => o.payments.reduce((a, p) => a + p.amount, 0);
  await src.doc("portal_clientdata/" + ik(c.email)).set({ ownerEmail: c.email, client: { name: c.name, phone: c.phone }, updated: 1,
    orders: mine.map(o => ({ num: o.num, total: tot(o), paid: pd(o), due: Math.max(0, tot(o) - pd(o)) })), account: { encours: mine.reduce((a, o) => a + Math.max(0, tot(o) - pd(o)), 0), avoir: 0 } });
}
const ORIG = [...PERSONNES, "Ablaye Mbow", "ablaye", "moussa", "mbow8383@gmail.com", "awadiop@client.sn", "Rue 10 x 20", "0012345678", "SN-DKR-2024-B-123", "Guangzhou Pack Co.", "sales@gzpack.cn", "e3b0c442", ...st.clients.map(c => c.phone), ...st.clients.map(c => c.email)];

/* ---------- 2. sauvegarde lecture seule ---------- */
const before = JSON.stringify((await src.collection("erp_shards").get()).docs.map(d => [d.id, d.data()]));
const B = await Sv.exporter(src, { projet: "demo-distrivia", auteur: "test" });
const after = JSON.stringify((await src.collection("erp_shards").get()).docs.map(d => [d.id, d.data()]));
chk("Sauvegarde : lecture seule (base source inchangée)", before === after);
chk("Sauvegarde : complète (base, journal serveur, personnel, audit, Portail relu par clé)", B.controle.commandes === 30 && B.collections.erp_journal.documents === 1 && B.collections.portal_clientdata.documents === 6 && B.collections.audit_log.documents === 1, JSON.stringify({ c: B.controle.commandes, pc: B.collections.portal_clientdata }));
chk("Sauvegarde : vérification des empreintes", (await Sv.verifier(B)).ok);
const RB = Rap.analyser(B);

/* ---------- 3. anonymisation ---------- */
const CLE = "cle-anonymat-de-test-0123456789";
const A = await P.anonymiserSauvegarde(B, CLE);
const txt = JSON.stringify(A).toLowerCase();
const restes = ORIG.filter(v => txt.includes(String(v).toLowerCase()));
chk("Anonymisation : aucune donnée personnelle d'origine (noms, e-mails, téléphones, adresses, logins, NINEA, RCCM, empreinte de mot de passe)", restes.length === 0, restes.length + " reste(s) " + restes.slice(0, 3).join(", "));
chk("Anonymisation : photos et justificatifs retirés", !txt.includes("data:image"));
chk("Anonymisation : fichier anonymisé valide (empreintes recalculées)", (await Sv.verifier(A)).ok && A.source_empreinte === B.empreinte_globale);
const RA = Rap.analyser(A);
chk("Anonymisation : montants, quantités et stock conservés (contrôle Gestion identique)", ["commandes", "montant_lignes", "versements", "montant_versements", "stock_total", "mouvements_stock"].every(k => A.controle[k] === B.controle[k]), JSON.stringify(A.controle));
chk("Anonymisation : rapprochement identique (totaux et constats), Portail relu sous les nouvelles clés", JSON.stringify(RA.totaux) === JSON.stringify(RB.totaux) && RA.constats.length === RB.constats.length && RA.portail.dossiers_compares === RB.portail.dossiers_compares && RB.portail.dossiers_compares === 6,
  JSON.stringify({ avant: RB.constats.length, apres: RA.constats.length, portail: RA.portail }));
const A2 = await P.anonymiserSauvegarde(B, CLE);
chk("Anonymisation déterministe : même clé → même copie (empreinte identique)", A2.empreinte_globale === A.empreinte_globale);
const A3 = await P.anonymiserSauvegarde(B, CLE + "x");
chk("Anonymisation : une autre clé donne d'autres pseudonymes", A3.empreinte_globale !== A.empreinte_globale);

/* ---------- 4. chiffrement ---------- */
const PHRASE = "phrase secrète de démonstration 2026";
const E = P.chiffrer(A, PHRASE);
const etxt = JSON.stringify(E);
chk("Chiffrement : aucun pseudonyme ni montant lisible dans le fichier", !etxt.includes("Nom-") && !etxt.includes("CMD-0001") && !etxt.includes("anonyme.invalid"));
let refus = ""; try { P.dechiffrer(E, "mauvaise phrase secrète"); } catch (e) { refus = e.message; }
chk("Déchiffrement : phrase fausse refusée", /refusé/.test(refus), refus);
const E2 = JSON.parse(etxt); E2.donnees = E2.donnees.slice(0, 40) + (E2.donnees[40] === "A" ? "B" : "A") + E2.donnees.slice(41);
refus = ""; try { P.dechiffrer(E2, PHRASE); } catch (e) { refus = e.message; }
chk("Déchiffrement : fichier altéré refusé", /refusé/.test(refus), refus);
const D = P.dechiffrer(E, PHRASE);
chk("Déchiffrement : copie identique (empreinte)", D.empreinte_globale === A.empreinte_globale && (await Sv.verifier(D)).ok);

/* ---------- 5. restauration sur un projet de démonstration ---------- */
const dir = mkdtempSync(path.join(tmpdir(), "dsv-"));
const fE = path.join(dir, "copie.dsv"), fB = path.join(dir, "brute.json"), fA = path.join(dir, "anonyme.json");
writeFileSync(fE, etxt); writeFileSync(fB, JSON.stringify(B)); writeFileSync(fA, JSON.stringify(A));
const run = (...a) => spawnSync("node", [path.join(ROOT, "tools/sauvegarde/restaurer-demo.js"), ...a], { encoding: "utf8", env: { ...process.env, DISTRIVIA_PHRASE: PHRASE } });
let r = run("--projet", "distrivia-group", "--fichier", fE);
chk("Refus : restauration sur la production « distrivia-group »", r.status !== 0 && /PRODUCTION/.test(r.stderr), r.stderr.trim().slice(0, 120));
r = run("--projet", "demo-distrivia-restauration", "--fichier", fB);
chk("Refus : copie non anonymisée", r.status !== 0 && /anonymis/.test(r.stderr), r.stderr.trim().slice(0, 120));
r = spawnSync("node", [path.join(ROOT, "tools/sauvegarde/restaurer-demo.js"), "--projet", "demo-distrivia-restauration", "--fichier", fE], { encoding: "utf8", env: { ...process.env, DISTRIVIA_PHRASE: "mauvaise phrase secrète" } });
chk("Refus : phrase secrète fausse", r.status !== 0 && /refusé/.test(r.stderr), r.stderr.trim().slice(0, 120));
r = run("--projet", "demo-distrivia-restauration", "--fichier", fE);
let out = {}; try { out = JSON.parse(r.stdout); } catch (e) {}
console.log("     résultat de la restauration :", JSON.stringify({ documents: out.documents_ecrits, identique: out.identique, gestion: out.controle_gestion_identique, rapprochement: out.rapprochement_identique, duree_ms: out.duree_ms }));
chk("Restauration réussie sur le projet de démonstration : documents relus identiques (empreinte globale)", r.status === 0 && out.identique && out.empreinte_relue === A.empreinte_globale, r.stderr.slice(0, 200));
chk("Restauration : contrôle Gestion et rapprochement recalculés sur la base restaurée = copie", out.controle_gestion_identique && out.rapprochement_identique);
r = run("--projet", "demo-distrivia-restauration", "--fichier", fE);
chk("Refus : seconde restauration sur une base non vide (rien n'est écrasé)", r.status !== 0 && /pas vide/.test(r.stderr), r.stderr.trim().slice(0, 120));
const dst = admin.initializeApp({ projectId: "demo-distrivia-restauration" }, "cible").firestore();
const restored = await Sv.exporter(dst, { projet: "demo-distrivia-restauration" });
const g = Sv.etatGestion(restored);
chk("Base restaurée : la base Gestion se reconstitue (30 commandes, stock et versements identiques, aucun bloc manquant)", g.etat.orders.length === 30 && !g.blocsManquants.length && restored.controle.montant_versements === B.controle.montant_versements && restored.controle.stock_total === B.controle.stock_total);
const ts = Object.values(restored.donnees.audit_log)[0].at;
chk("Base restaurée : horodatages serveur restitués comme horodatages Firestore", ts && ts.__type === "timestamp" && ts.ms === 1797600000000);
const srcAfter = JSON.stringify((await src.collection("erp_shards").get()).docs.map(d => [d.id, d.data()]));
chk("Base source jamais modifiée par toute la chaîne", srcAfter === before);

/* ---------- 6. SaaS : création d'une entreprise par le script serveur (émulateur Auth requis) ---------- */
if (process.env.FIREBASE_AUTH_EMULATOR_HOST) {
  const { creerEntreprise, declarerPlateforme } = require(path.join(ROOT, "tools/saas/creer-entreprise.js"));
  const ops = await admin.app("source").auth().createUser({ email: "ops@distrivia.test", password: "Mdp-" + Date.now() });
  await declarerPlateforme(admin.app("source"), "ops@distrivia.test");
  const nbComptes = (await admin.app("source").auth().listUsers()).users.length;
  const c1 = await creerEntreprise(admin.app("source"), { id: "gamma", nom: "Gamma Distribution", email: "admin@gamma.sn", plateformeUid: ops.uid });
  const roles = await src.collection("tenants/gamma/roles").get(), inv = await src.collection("tenants/gamma/invitations").get();
  chk("SaaS : entreprise créée par le profil plateforme : fiche, 15 rôles modèles, invitation du 1er administrateur",
    (await src.doc("tenants/gamma").get()).exists && roles.size === 15 && roles.docs.every(d => d.data().modele === true) && inv.size === 1 && inv.docs[0].data().email === "admin@gamma.sn" && /#invitation=gamma%3A/.test(c1.invitation.lien));
  chk("SaaS : aucun compte ni mot de passe créé ; jeton d'invitation jamais stocké en clair",
    (await admin.app("source").auth().listUsers()).users.length === nbComptes && !JSON.stringify(inv.docs[0].data()).includes(decodeURIComponent(c1.invitation.lien.split("gamma%3A")[1])));
  let e1 = ""; try { await creerEntreprise(admin.app("source"), { id: "gamma", nom: "Autre", email: "autre@x.sn", plateformeUid: ops.uid }); } catch (e) { e1 = e.message; }
  chk("SaaS : refus de recréer une entreprise existante", /existe déjà/.test(e1), e1);
  let e2 = ""; try { await creerEntreprise(admin.app("source"), { id: "delta", nom: "Delta", email: "a@delta.sn", plateformeUid: "pas-un-profil-plateforme" }); } catch (e) { e2 = e.message; }
  chk("SaaS : refus sans profil technique de la plateforme", /plateforme/.test(e2), e2);
}
const bad = R.filter(([, ok]) => !ok);
console.log(`\n${R.length - bad.length}/${R.length} réussis`);
process.exit(bad.length ? 1 : 0);
