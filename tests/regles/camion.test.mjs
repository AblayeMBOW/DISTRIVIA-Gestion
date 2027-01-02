// Règles du camion suivi en direct (v2.7 et v3) : le téléphone du livreur et le Portail passent, chaque abus possible est refusé.
import { test, before, after, beforeEach } from "node:test";
import { readFileSync } from "node:fs";
import { initializeTestEnvironment, assertSucceeds, assertFails } from "@firebase/rules-unit-testing";

const RULES = readFileSync(process.env.RULES_FILE || new URL("../../regles/firestore-v2.7.rules", import.meta.url), "utf8");
const K = "a".repeat(40), D = "livreurs_direct/", P = "portal_camion/"; let env;
const user = (uid, sur = true) => env.authenticatedContext(uid, { email: uid + "@exemple.sn", email_verified: sur, firebase: { sign_in_provider: "password" } }).firestore(), anonyme = () => env.unauthenticatedContext().firestore();
const pos = (u, x = {}) => ({ uid: u, n: "Modou", tour: "T1", la: 14.7, lo: -17.45, acc: 12, at: Date.now(), depuis: Date.now(), tr: "14.7,-17.45", et: { 5: Date.now() }, cles: [K], ...x });
const vu = (x = {}) => ({ st: "route", av: 0, eta: Date.now(), mg: 5, at: Date.now(), dest: { la: 14.7, lo: -17.4, sur: true }, cam: { la: 14.7, lo: -17.45 }, ...x });
before(async () => { env = await initializeTestEnvironment({ projectId: "demo-distrivia", firestore: { rules: RULES, host: "127.0.0.1", port: 8085 } }); });
after(async () => { await env.cleanup(); });
beforeEach(async () => { await env.clearFirestore(); await env.withSecurityRulesDisabled(async c => { const f = c.firestore(); for (const u of ["modou", "fatou"]) await f.doc("staff/" + u).set({ userId: 2, role: "staff", active: true }); await f.doc("staff/parti").set({ userId: 9, role: "staff", active: false }); await f.doc(P + K).set(vu()); await f.doc(D + "modou").set(pos("modou")); await f.doc("portal_clients/awa").set({ email: "awa@exemple.sn", name: "Awa" }); }); });

test("le livreur écrit sa position et celle des clients ouverts, ensemble, puis efface", async () => {
  const m = user("modou"), b = m.batch(); b.set(m.doc(D + "modou"), pos("modou")); b.set(m.doc(P + K), vu({ cam: null })); b.set(m.doc(P + "b".repeat(40)), vu({ st: "fini", dest: null, cam: null })); await assertSucceeds(b.commit()); await assertSucceeds(m.doc(D + "modou").delete());
});
test("un employé n'écrit pas la position d'un autre, mais la lit et peut l'effacer", async () => {
  const f = user("fatou"); await assertFails(f.doc(D + "modou").set(pos("modou"))); await assertFails(f.doc(D + "fatou").set(pos("modou"))); await assertSucceeds(f.collection(D.slice(0, -1)).get()); await assertSucceeds(f.doc(D + "modou").delete());
});
test("clients, visiteurs et employés désactivés ne voient ni ne touchent les positions de l'équipe", async () => {
  for (const x of [user("awa"), anonyme(), user("parti")]) { await assertFails(x.doc(D + "modou").get()); await assertFails(x.collection(D.slice(0, -1)).get()); await assertFails(x.doc(D + "modou").delete()); await assertFails(x.doc(P + K).set(vu())); await assertFails(x.doc(P + K).delete()); }
  await assertFails(user("awa").doc(D + "awa").set(pos("awa")));
});
test("suivi client : lu avec la clé, jamais listé", async () => { for (const x of [user("awa"), anonyme()]) { await assertSucceeds(x.doc(P + K).get()); await assertFails(x.collection(P.slice(0, -1)).get()); } await assertFails(user("modou").collection(P.slice(0, -1)).get()); });
test("champs en trop, clé devinable et tailles refusés", async () => {
  const m = user("modou"); await assertFails(m.doc(P + K).set(vu({ livreur: "Modou" }))); await assertFails(m.doc(P + "CMD-0001").set(vu())); await assertFails(m.doc(P + K).set(vu({ st: "x" }))); await assertFails(m.doc(D + "modou").set(pos("modou", { tel: "77" }))); await assertFails(m.doc(D + "modou").set(pos("modou", { tr: "x".repeat(9000) })));
});
test("le client pose son propre point de livraison, pas celui d'un autre", async () => { const geo = { la: 14.7, lo: -17.4, at: "2027", ref: "CMD-1" }; await assertSucceeds(user("awa").doc("portal_clients/awa").update({ geo })); await assertFails(user("binta").doc("portal_clients/awa").update({ geo })); await assertSucceeds(user("modou").collection("portal_clients").where("email", "in", ["awa@exemple.sn"]).get()); });
