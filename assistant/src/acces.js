/* Qui a le droit d'utiliser l'assistant : un ADMINISTRATEUR de DISTRIVIA, prouvé par son jeton Firebase.
   Mêmes conditions que isStaffAdmin() dans firestore.rules : propriétaire, ou fiche staff/{uid} active avec le rôle admin. */
import { createRemoteJWKSet, jwtVerify } from "jose";

export class Refus extends Error { constructor(statut, message) { super(message); this.statut = statut; } }

const CLES_GOOGLE = createRemoteJWKSet(new URL("https://www.googleapis.com/service_accounts/v1/jwk/securetoken@system.gserviceaccount.com"));

export async function verifierAdmin(request, env, { cles = CLES_GOOGLE, fetcher = fetch } = {}) {
  const jeton = (/^Bearer (.+)$/.exec(request.headers.get("Authorization") || "") || [])[1];
  if (!jeton) throw new Refus(401, "Connexion requise.");
  let p;
  try {
    ({ payload: p } = await jwtVerify(jeton, cles, {
      algorithms: ["RS256"], audience: env.PROJET_FIREBASE, issuer: "https://securetoken.google.com/" + env.PROJET_FIREBASE
    }));
  } catch (e) {
    // clés de Google injoignables : ce n'est pas la faute de l'utilisateur
    if (!e || !/^ERR_J(WT|WS|OSE|WKS_NO_MATCHING_KEY)/.test(e.code || "") || e.code === "ERR_JWKS_TIMEOUT") throw new Refus(503, "Vérification de la connexion impossible pour le moment. Réessayez.");
    throw new Refus(401, "Session expirée. Reconnectez-vous.");
  }
  if (!p.sub || !p.firebase || p.firebase.sign_in_provider !== "password") throw new Refus(403, "Réservé aux administrateurs.");
  const proprietaires = String(env.PROPRIETAIRES || "").toLowerCase().split(",").map(s => s.trim()).filter(Boolean);
  if (proprietaires.includes(String(p.email || "").toLowerCase())) return { uid: p.sub };

  // fiche lue avec le jeton de la personne elle-même : les règles Firestore s'appliquent, aucun compte de service à stocker
  const r = await fetcher(`https://firestore.googleapis.com/v1/projects/${env.PROJET_FIREBASE}/databases/(default)/documents/staff/${encodeURIComponent(p.sub)}`,
    { headers: { Authorization: "Bearer " + jeton } });
  if (r.status === 403 || r.status === 404) throw new Refus(403, "Réservé aux administrateurs.");
  if (!r.ok) throw new Refus(503, "Vérification des droits impossible pour le moment. Réessayez.");
  const f = (await r.json()).fields || {};
  if (!(f.role && f.role.stringValue === "admin" && f.active && f.active.booleanValue === true && !f.tenantId)) throw new Refus(403, "Réservé aux administrateurs.");
  return { uid: p.sub };
}
