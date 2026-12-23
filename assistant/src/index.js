/* DISTRIVIA — relais entre les applications et Claude.
   1. n'accepte que les pages DISTRIVIA (ORIGINES) ;  2. vérifie que la personne est administrateur ;
   3. ajoute la clé, le modèle, les consignes et les outils ;  4. renvoie la réponse au fil de l'eau.
   Rien n'est enregistré ici : ni question, ni réponse. */
import Anthropic from "@anthropic-ai/sdk";
import { verifierAdmin, Refus } from "./acces.js";
import { MODELE, CONSIGNES, OUTILS } from "./consignes.js";

const TAILLE_MAX = 600_000;      // caractères : au-delà, l'application propose une nouvelle conversation

export function lireDemande(texte) {
  if (texte.length > TAILLE_MAX) throw new Refus(413, "Conversation trop longue. Commencez-en une nouvelle.");
  let d; try { d = JSON.parse(texte); } catch { throw new Refus(400, "Demande illisible."); }
  const m = d && d.messages;
  if (!Object.hasOwn(OUTILS, d && d.app) || !Array.isArray(m) || !m.length) throw new Refus(400, "Demande incomplète.");
  // seulement user / assistant : une consigne « system » glissée par le navigateur est refusée
  if (m.some(x => !x || !["user", "assistant"].includes(x.role) || !Array.isArray(x.content) || !x.content.length) || m[m.length - 1].role !== "user") throw new Refus(400, "Demande incorrecte.");
  return { app: d.app, messages: m.map(x => ({ role: x.role, content: x.content })) };
}

export function erreurClaude(e) {
  if (e instanceof Refus) return e;
  const msg = String((e && e.message) || "");
  if (e instanceof Anthropic.AuthenticationError || e instanceof Anthropic.PermissionDeniedError) return new Refus(502, "La clé Claude est absente ou refusée. Vérifiez-la dans Cloudflare.");
  if ((e && e.status === 402) || /credit balance|spend limit|usage limit/i.test(msg)) return new Refus(502, "Le crédit Claude est épuisé ou plafonné. Rechargez-le dans la console Anthropic.");
  if (e instanceof Anthropic.RateLimitError || (e && e.status === 529)) return new Refus(503, "Claude est très demandé. Réessayez dans une minute.");
  if (e instanceof Anthropic.BadRequestError) return new Refus(502, "Claude a refusé la demande. Commencez une nouvelle conversation.");
  return new Refus(502, "Claude est injoignable pour le moment. Réessayez.");
}

export async function traiter(request, env, options = {}) {
  const origines = String(env.ORIGINES || "").split(",").map(s => s.trim()).filter(Boolean);
  const origine = request.headers.get("Origin") || "";
  const cors = { "Vary": "Origin", "Cache-Control": "no-store" };
  const json = (statut, o) => new Response(JSON.stringify(o), { status: statut, headers: { ...cors, "Content-Type": "application/json; charset=utf-8" } });
  if (!origines.includes(origine)) return json(403, { erreur: "Origine non autorisée." });
  cors["Access-Control-Allow-Origin"] = origine;
  if (request.method === "OPTIONS") return new Response(null, { status: 204, headers: { ...cors, "Access-Control-Allow-Methods": "POST", "Access-Control-Allow-Headers": "Authorization, Content-Type", "Access-Control-Max-Age": "86400" } });
  if (request.method !== "POST") return json(405, { erreur: "Méthode non autorisée." });
  try {
    await verifierAdmin(request, env, options);
    const { app, messages } = lireDemande(await request.text());
    if (!env.ANTHROPIC_API_KEY) throw new Refus(502, "La clé Claude est absente ou refusée. Vérifiez-la dans Cloudflare.");
    const client = new Anthropic({ apiKey: env.ANTHROPIC_API_KEY, ...(options.fetcherClaude ? { fetch: options.fetcherClaude, maxRetries: 0 } : {}) });
    const flux = await client.beta.messages.create({
      model: MODELE, max_tokens: 16000, stream: true,
      thinking: { type: "adaptive" }, output_config: { effort: "medium" },
      cache_control: { type: "ephemeral" },
      // si un filtre de sécurité refuse à tort, l'API reprend la demande avec un autre modèle Claude
      betas: ["server-side-fallback-2026-07-01"], fallbacks: "default",
      system: CONSIGNES, tools: OUTILS[app], messages
    }, { signal: request.signal }).asResponse();
    return new Response(flux.body, { headers: { ...cors, "Content-Type": "text/event-stream; charset=utf-8" } });
  } catch (e) {
    const r = erreurClaude(e);
    if (!(e instanceof Refus)) console.error("claude", e && e.status, e && e.name);   // jamais le contenu de la conversation
    return json(r.statut, { erreur: r.message });
  }
}

export default { fetch: (request, env) => traiter(request, env) };
