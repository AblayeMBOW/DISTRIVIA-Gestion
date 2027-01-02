// Règles des commandes groupées (v2.6 et v3) : ce que fait le Portail passe, chaque abus possible est refusé.
import { test, before, after, beforeEach } from "node:test";
import { readFileSync } from "node:fs";
import { initializeTestEnvironment, assertSucceeds, assertFails } from "@firebase/rules-unit-testing";

const RULES = readFileSync(process.env.RULES_FILE || new URL("../../regles/firestore-v2.6.rules", import.meta.url), "utf8");
const C = "ABCDEFGH", H = 36e5, D = "portal_groupes/", P = "portal_groupes_parts/";
let env;
const user = (uid, sur = true) => env.authenticatedContext(uid, { email: uid + "@exemple.sn", email_verified: sur, firebase: { sign_in_provider: "password" } }).firestore();
const membre = (x = {}) => ({ n: "Boutique", v: 120000, c: 2, at: Date.now(), ...x });
const groupe = (u, x = {}) => ({ code: C, n: "Rue 10", lieu: "Médina, rue 10", par: u, created: new Date().toISOString(), updated: new Date().toISOString(), fin: Date.now() + 48 * H, st: "ouvert", v: 1, m: { [u]: membre() }, ...x });
const part = (u, x = {}) => ({ id: C + "_" + u, g: C, ref: "GRP-" + C + "-AB12C", client_id: u, client_name: "Boutique", client_email: u + "@exemple.sn", client_phone: "77", items: [{ name: "Gobelet", family: "", qty: 10, productId: 1 }], inc: "annuler", note: "", status: "new", created: new Date().toISOString(), updated: new Date().toISOString(), ...x });
const creer = (db, u, g, p) => { const b = db.batch(); b.set(db.doc(D + C), groupe(u, g)); if (p !== null) b.set(db.doc(P + C + "_" + u), part(u, p)); return b.commit(); };
const rejoindre = (db, u, m, p, autres = {}) => { const b = db.batch(); b.update(db.doc(D + C), { m: { awa: membre(), ...autres, [u]: membre(m) }, updated: "2027-01-02T10:00:00Z" }); if (p !== null) b.set(db.doc(P + C + "_" + u), part(u, p)); return b.commit(); };
let M;      // ligne d'awa telle qu'enregistrée : la modifier, même d'une heure, compte comme toucher à la ligne d'un autre
const seme = x => env.withSecurityRulesDisabled(async c => { const g = groupe("awa", x); M = g.m.awa; const db = c.firestore(); await db.doc(D + C).set(g); await db.doc(P + C + "_awa").set(part("awa")); });

before(async () => { env = await initializeTestEnvironment({ projectId: "demo-distrivia", firestore: { rules: RULES, host: "127.0.0.1", port: 8085 } }); });
after(async () => { await env.cleanup(); });
beforeEach(async () => { await env.clearFirestore(); await env.withSecurityRulesDisabled(c => c.firestore().doc("staff/emp").set({ userId: 2, role: "staff", active: true })); });

test("créer un groupe avec sa part", async () => { await assertSucceeds(creer(user("awa"), "awa")); });
test("création refusée : sans part, e-mail non vérifié, durée, état, au nom d'un autre, champ en trop", async () => {
  const a = user("awa");
  await assertFails(creer(a, "awa", {}, null)); await assertFails(creer(user("awa", false), "awa"));
  await assertFails(creer(a, "awa", { fin: Date.now() + 16 * 24 * H })); await assertFails(creer(a, "awa", { fin: Date.now() - H }));
  await assertFails(creer(a, "awa", { st: "clos" })); await assertFails(creer(a, "awa", { par: "binta" })); await assertFails(creer(a, "awa", { r: 50 }));
  await assertFails(creer(a, "awa", { m: { awa: membre(), faux: membre() } })); await assertFails(creer(a, "awa", {}, { status: "accepted" }));
});
test("rejoindre, modifier, quitter, revenir", async () => {
  await seme(); const b = user("binta"), au = { awa: M };
  await assertSucceeds(rejoindre(b, "binta", {}, {}, au)); await assertSucceeds(rejoindre(b, "binta", { v: 5000 }, {}, au));
  await assertSucceeds((async () => { const x = b.batch(); x.update(b.doc(D + C), { m: au, updated: "2027" }); x.update(b.doc(P + C + "_binta"), { status: "retire", updated: "2027" }); await x.commit(); })());
  await assertSucceeds(rejoindre(b, "binta", {}, {}, au));
});
test("un client ne touche ni aux autres, ni au groupe", async () => {
  await seme(); const b = user("binta"), d = b.doc(D + C);
  await assertFails(rejoindre(b, "binta", {}, {}, { awa: { ...M, v: 9e6 } })); await assertFails(rejoindre(b, "binta", {}, null, { awa: M }));
  await assertFails(d.update({ m: {} })); await assertFails(d.update({ st: "clos" })); await assertFails(d.update({ fin: Date.now() + 99 * H })); await assertFails(d.delete());
  await assertFails(rejoindre(b, "binta", { v: -5 }, {}, { awa: M })); await assertFails(rejoindre(b, "binta", {}, { client_id: "awa" }, { awa: M }));
  await assertFails(b.doc(P + C + "_binta").set(part("binta"))); await assertFails(b.doc(P + C + "_awa").update({ status: "retire" }));
});
test("la part et la ligne publique restent ensemble", async () => {
  await seme(); const a = user("awa");
  await assertFails(a.doc(P + C + "_awa").update({ status: "retire" })); await assertFails(a.doc(D + C).update({ m: {} })); await assertFails(a.doc(P + C + "_awa").update({ status: "accepted" }));
});
test("plus rien après la fin ou la clôture, ni au-delà de 40 participants", async () => {
  const b = user("binta");
  await seme({ fin: Date.now() - 1000 }); await assertFails(rejoindre(b, "binta", {}, {}, { awa: M }));
  await seme({ st: "cloture" }); await assertFails(rejoindre(b, "binta", {}, {}, { awa: M }));
  const m = {}; for (let i = 0; i < 39; i++) m["u" + i] = membre(); m.awa = membre(); await seme({ m }); await assertFails(rejoindre(b, "binta", {}, {}, m));
});
test("lecture : le groupe avec son code, jamais la liste ; les parts pour le client et l'équipe", async () => {
  await seme(); const v = env.unauthenticatedContext().firestore(), b = user("binta"), e = user("emp");
  await assertSucceeds(v.doc(D + C).get()); await assertFails(v.collection("portal_groupes").get()); await assertFails(b.collection("portal_groupes").get());
  await assertFails(b.doc(P + C + "_awa").get()); await assertFails(b.collection("portal_groupes_parts").get()); await assertSucceeds(user("awa").collection("portal_groupes_parts").where("client_id", "==", "awa").get());
  await assertSucceeds(e.collection("portal_groupes").where("st", "in", ["ouvert", "cloture"]).get()); await assertSucceeds(e.collection("portal_groupes_parts").get());
});
test("l'équipe clôture et répond aux parts, sans pouvoir effacer", async () => {
  await seme(); const e = user("emp");
  await assertSucceeds(e.doc(D + C).update({ st: "clos", r: 5, total: 1, nb: 1, closAt: "x" })); await assertSucceeds(e.doc(P + C + "_awa").update({ status: "accepted", orderNum: "CMD-0001" })); await assertFails(e.doc(D + C).delete());
  await assertFails(user("awa").doc(P + C + "_awa").update({ status: "new" }));
});
