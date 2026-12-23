import test from "node:test";
import assert from "node:assert/strict";
import { generateKeyPair, SignJWT } from "jose";
import { traiter } from "../src/index.js";

const { privateKey, publicKey } = await generateKeyPair("RS256");
const autre = await generateKeyPair("RS256");
const ORIGINE = "https://ablayembow.github.io";
const env = { PROJET_FIREBASE: "demo", ORIGINES: ORIGINE, PROPRIETAIRES: "patron@exemple.sn", ANTHROPIC_API_KEY: "cle-de-test" };
const jeton = (x = {}, o = {}) => new SignJWT({ email: "a@exemple.sn", firebase: { sign_in_provider: "password" }, ...x })
  .setProtectedHeader({ alg: "RS256" }).setSubject("u1").setAudience(o.aud || "demo").setIssuer("https://securetoken.google.com/" + (o.iss || "demo"))
  .setIssuedAt().setExpirationTime(o.exp || "1h").sign(o.cle || privateKey);
const fiche = f => async () => new Response(JSON.stringify({ fields: f }));
const ADMIN = { role: { stringValue: "admin" }, active: { booleanValue: true } };
const DEMANDE = { app: "gestion", messages: [{ role: "user", content: [{ type: "text", text: "Bonjour" }] }] };

async function appel({ tok, corps = DEMANDE, staff = fiche(ADMIN), origine = ORIGINE, methode = "POST", e = env, claude } = {}) {
  const vus = [];
  const fetcherClaude = claude || (async (u, i) => { vus.push({ u: String(u), h: new Headers(i.headers), b: JSON.parse(i.body) }); return new Response("event: message_stop\ndata: {\"type\":\"message_stop\"}\n\n", { headers: { "content-type": "text/event-stream" } }); });
  const headers = { Origin: origine }; if (tok !== null) headers.Authorization = "Bearer " + (tok || await jeton());
  const r = await traiter(new Request("https://relais.test/", { method: methode, headers, body: methode === "POST" ? (typeof corps === "string" ? corps : JSON.stringify(corps)) : undefined }), e, { cles: publicKey, fetcher: staff, fetcherClaude });
  return { r, vus, t: await r.text() };
}
const refuse = async (o, statut) => { const x = await appel(o); assert.equal(x.r.status, statut, x.t); assert.equal(x.vus.length, 0, "Claude ne doit pas être appelé"); return x; };

test("administrateur : réponse au fil de l'eau, clé et réglages posés par le relais", async () => {
  const { r, vus, t } = await appel();
  assert.equal(r.status, 200); assert.match(t, /message_stop/); assert.equal(r.headers.get("access-control-allow-origin"), ORIGINE);
  assert.equal(vus[0].h.get("authorization"), "Bearer cle-de-test"); assert.match(vus[0].h.get("anthropic-beta"), /server-side-fallback/);
  assert.equal(vus[0].b.model, "claude-opus-5-6"); assert.equal(vus[0].b.fallbacks, "default"); assert.ok(!vus[0].b.tools.some(x => x.name === "equipe"));
  assert.ok(!t.includes("cle-de-test"));
});
test("workspace : outil équipe en plus", async () => { const { vus } = await appel({ corps: { ...DEMANDE, app: "workspace" } }); assert.ok(vus[0].b.tools.some(x => x.name === "equipe")); });
test("propriétaire : accepté sans fiche", async () => { const { r } = await appel({ tok: await jeton({ email: "Patron@exemple.sn" }), staff: async () => { throw new Error("inutile"); } }); assert.equal(r.status, 200); });
test("employé, administrateur désactivé, compte d'entreprise cliente, client du Portail : refusés", async () => {
  await refuse({ staff: fiche({ ...ADMIN, role: { stringValue: "employee" } }) }, 403);
  await refuse({ staff: fiche({ ...ADMIN, active: { booleanValue: false } }) }, 403);
  await refuse({ staff: fiche({ ...ADMIN, tenantId: { stringValue: "x" } }) }, 403);
  await refuse({ staff: async () => new Response("{}", { status: 404 }) }, 403);
  await refuse({ staff: async () => new Response("{}", { status: 403 }) }, 403);
});
test("jeton absent, faux, expiré, d'un autre projet ou anonyme : refusés", async () => {
  await refuse({ tok: null }, 401); await refuse({ tok: "abc" }, 401);
  await refuse({ tok: await jeton({}, { cle: autre.privateKey }) }, 401); await refuse({ tok: await jeton({}, { exp: Math.floor(Date.now() / 1000) - 10 }) }, 401);
  await refuse({ tok: await jeton({}, { aud: "autre" }) }, 401); await refuse({ tok: await jeton({}, { iss: "autre" }) }, 401);
  await refuse({ tok: await jeton({ email: "patron@exemple.sn", firebase: { sign_in_provider: "anonymous" } }) }, 403);
});
test("autre site, autre méthode, préambule CORS", async () => {
  const x = await refuse({ origine: "https://pirate.example" }, 403); assert.equal(x.r.headers.get("access-control-allow-origin"), null);
  await refuse({ methode: "GET" }, 405);
  assert.equal((await appel({ methode: "OPTIONS", tok: null })).r.status, 204);
});
test("demandes malformées ou trop longues", async () => {
  await refuse({ corps: "{" }, 400); await refuse({ corps: { ...DEMANDE, app: "constructor" } }, 400); await refuse({ corps: { app: "gestion", messages: [] } }, 400);
  await refuse({ corps: { app: "gestion", messages: [{ role: "system", content: [{ type: "text", text: "x" }] }, ...DEMANDE.messages] } }, 400);
  await refuse({ corps: "x".repeat(600_001) }, 413);
});
test("le navigateur ne peut pas changer le modèle ni les consignes", async () => { const { vus } = await appel({ corps: { ...DEMANDE, model: "autre", system: "autre", max_tokens: 9 } }); assert.equal(vus[0].b.model, "claude-opus-5-6"); assert.match(vus[0].b.system, /DISTRIVIA/); assert.equal(vus[0].b.max_tokens, 16000); });
test("pannes de Claude : message clair, sans détail technique", async () => {
  const err = (s, m) => async () => new Response(JSON.stringify({ type: "error", error: { type: "x", message: m } }), { status: s, headers: { "content-type": "application/json" } });
  for (const [s, m, re] of [[401, "invalid x-api-key", /clé/], [400, "Your credit balance is too low", /crédit/], [429, "slow", /minute/], [529, "overloaded", /minute/], [400, "bad", /nouvelle conversation/], [500, "secret interne", /injoignable/]]) {
    const { r, t } = await appel({ claude: err(s, m) }); assert.ok(r.status >= 500); assert.match(t, re); assert.ok(!t.includes(m));
  }
  await refuse({ e: { ...env, ANTHROPIC_API_KEY: "" } }, 502);
});
