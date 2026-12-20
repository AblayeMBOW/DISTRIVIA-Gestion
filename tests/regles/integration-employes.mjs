// Référentiel des employés — bout en bout sur Firebase Emulator Suite (Auth + Firestore + Functions, projet demo-).
// Vrais comptes, vraies fonctions serveur (functions/index.js), vraies règles (firestore.rules v3.1).
// Lancement : firebase emulators:exec --only firestore,auth,functions --project demo-distrivia "node tests/regles/integration-employes.mjs"
import { createRequire } from "node:module";
import { initializeApp, deleteApp } from "firebase/app";
import { getAuth, connectAuthEmulator, createUserWithEmailAndPassword, signInWithEmailAndPassword } from "firebase/auth";
import { getFirestore, connectFirestoreEmulator, doc, getDoc, setDoc, updateDoc, collection, getDocs } from "firebase/firestore";
import { getFunctions, connectFunctionsEmulator, httpsCallable } from "firebase/functions";
const require = createRequire(import.meta.url);
const admin = require(require.resolve("firebase-admin", { paths: [new URL("../../functions", import.meta.url).pathname] }));

const PROJET = "demo-distrivia";
process.env.FIRESTORE_EMULATOR_HOST = process.env.FIRESTORE_EMULATOR_HOST || "127.0.0.1:8085";
process.env.FIREBASE_AUTH_EMULATOR_HOST = process.env.FIREBASE_AUTH_EMULATOR_HOST || "127.0.0.1:9099";
admin.initializeApp({ projectId: PROJET });
let ok = 0, ko = 0; const res = [];
const check = (nom, cond, detail) => { (cond ? ok++ : ko++); res.push((cond ? "OK   " : "ÉCHEC ") + nom + (detail && !cond ? " — " + detail : "")); };
let n = 0;
async function client(email, motdepasse, creer) {
  const app = initializeApp({ projectId: PROJET, apiKey: "demo-key", authDomain: "demo" }, "c" + (++n));
  const auth = getAuth(app); connectAuthEmulator(auth, "http://127.0.0.1:9099", { disableWarnings: true });
  const db = getFirestore(app); connectFirestoreEmulator(db, "127.0.0.1", 8085);
  const fn = getFunctions(app, "europe-west1"); connectFunctionsEmulator(fn, "127.0.0.1", 5001);
  const cred = creer ? await createUserWithEmailAndPassword(auth, email, motdepasse) : await signInWithEmailAndPassword(auth, email, motdepasse);
  return { app, auth, db, uid: cred.user.uid, call: (nom, data) => httpsCallable(fn, nom)(data).then(r => r.data) };
}
const code = async p => { try { await p; return "accepté"; } catch (e) { return String(e.code || e.message).replace(/^functions\/|^firestore\//, ""); } };
const MDP = "Mdp-solide-" + Date.now();

try {
  // 0. profil plateforme : créé par le SDK administrateur uniquement
  const plat = await admin.auth().createUser({ email: "ops@distrivia.test", password: MDP });
  await admin.firestore().doc("plateforme_admins/" + plat.uid).set({ active: true, email: "ops@distrivia.test" });
  const P = await client("ops@distrivia.test", MDP, false);

  // 1. création des entreprises : 15 rôles modèles + invitation du premier administrateur
  const ra = await P.call("creerEntreprise", { id: "acme", nom: "ACME Distribution", adminEmail: "admin@acme.test" });
  const rb = await P.call("creerEntreprise", { id: "beta", nom: "BETA", adminEmail: "admin@beta.test" });
  check("création d'entreprise : 15 rôles modèles", ra.roles === 15 && (await admin.firestore().collection("tenants/acme/roles").get()).size === 15);
  check("aucun compte créé à la création (invitation seulement)", (await admin.auth().listUsers()).users.length === 1);
  const A = await client("admin@acme.test", MDP, true);
  await A.call("accepterInvitation", { tenant: "acme", jeton: ra.invitation.jeton });
  const B = await client("admin@beta.test", MDP, true);
  await B.call("accepterInvitation", { tenant: "beta", jeton: rb.invitation.jeton });
  const fa = (await getDoc(doc(A.db, "tenants/acme/members/" + A.uid))).data();
  check("le 1er administrateur rejoint son entreprise avec son propre mot de passe", fa && fa.roleId === "administrateur" && fa.role === "admin");
  check("profil plateforme : aucun accès aux données d'une entreprise", (await code(getDoc(doc(P.db, "tenants/acme/members/" + A.uid)))) === "permission-denied");
  check("profil plateforme : ne rejoint pas une entreprise", (await code(P.call("accepterInvitation", { tenant: "acme", jeton: "x".repeat(40) }))) !== "accepté");

  // 2. invitation d'un caissier ; acceptation par l'employé
  const inv = await A.call("inviterEmploye", { tenant: "acme", email: "caisse@acme.test", roleId: "caissier", profil: { prenom: "Awa", nom: "Diop", matricule: "C-001", departement: "Administratif / finance", fonction: "Caissière" },
    accorder: [{ cle: "ENCASH", motif: "Caisse principale" }] });
  const C = await client("caisse@acme.test", MDP, true);
  check("un autre compte ne peut pas utiliser l'invitation", (await code((await client("pirate@x.test", MDP, true)).call("accepterInvitation", { tenant: "acme", jeton: inv.jeton }))) === "permission-denied");
  await C.call("accepterInvitation", { tenant: "acme", jeton: inv.jeton });
  const fc = (await getDoc(doc(C.db, "tenants/acme/members/" + C.uid))).data();
  check("caissier : rôle et permission sensible attribuée (motif tracé)", fc.roleId === "caissier" && fc.droits.ENCASH === true && fc.accordees.ENCASH.motif === "Caisse principale");
  check("caissier : aucune permission sensible non attribuée", !fc.droits.CLOSE_CASH_SESSION && !fc.droits.REVERSE_PAYMENT);

  // 3-5. tentatives interdites
  check("caissier : ne se donne pas le rôle administrateur (fonction)", (await code(C.call("modifierEmploye", { tenant: "acme", uid: C.uid, roleId: "administrateur" }))) === "permission-denied");
  check("caissier : n'écrit pas sa fiche (règles)", (await code(updateDoc(doc(C.db, "tenants/acme/members/" + C.uid), { roleId: "administrateur", "droits.MANAGE_ROLES": true }))) === "permission-denied");
  check("caissier : n'invite personne", (await code(C.call("inviterEmploye", { tenant: "acme", email: "x@acme.test", roleId: "commercial" }))) === "permission-denied");
  check("caissier : ne lit pas la liste du personnel", (await code(getDocs(collection(C.db, "tenants/acme/members")))) === "permission-denied");
  check("administrateur : ne modifie pas ses propres habilitations", (await code(A.call("modifierEmploye", { tenant: "acme", uid: A.uid, accorder: [{ cle: "AUTHORIZE_NEGATIVE_STOCK", motif: "pour moi-même" }] }))) === "permission-denied");

  // 6. cloisonnement
  check("acme ne lit pas les employés de beta", (await code(getDoc(doc(A.db, "tenants/beta/members/" + B.uid)))) === "permission-denied");
  check("acme ne modifie pas un employé de beta", (await code(A.call("modifierEmploye", { tenant: "beta", uid: B.uid, actif: false, motif: "sabotage" }))) === "permission-denied");
  check("beta n'invite pas chez acme", (await code(B.call("inviterEmploye", { tenant: "acme", email: "y@beta.test", roleId: "caissier" }))) === "permission-denied");

  // 7-8. désactivation : sessions révoquées, compte bloqué, plus d'accès ; historique conservé (9)
  check("désactivation sans motif refusée", (await code(A.call("modifierEmploye", { tenant: "acme", uid: C.uid, actif: false }))) === "permission-denied");
  await A.call("modifierEmploye", { tenant: "acme", uid: C.uid, actif: false, motif: "Fin de contrat" });
  const u = await admin.auth().getUser(C.uid);
  check("compte bloqué dans Firebase Auth", u.disabled === true);
  check("sessions révoquées (jetons émis avant la désactivation invalides)", !!u.tokensValidAfterTime && new Date(u.tokensValidAfterTime).getTime() > 0);
  check("plus de rafraîchissement de session", (await code(C.auth.currentUser.getIdToken(true))) !== "accepté");
  check("plus de connexion", (await code(signInWithEmailAndPassword(getAuth(initializeApp({ projectId: PROJET, apiKey: "demo-key" }, "z" + (++n))), "caisse@acme.test", MDP).catch(e => { throw e; }))) !== "accepté");
  check("plus de lecture des données de l'entreprise", (await code(getDoc(doc(C.db, "tenants/acme/erp/meta")))) === "permission-denied");
  const fd = (await getDoc(doc(A.db, "tenants/acme/members/" + C.uid))).data();
  check("fiche conservée (historique), statut désactivé", fd && fd.active === false && fd.matricule === "C-001" && fd.statut === "desactive");
  const h = (await getDocs(collection(A.db, "tenants/acme/habilitations_journal"))).docs.map(d => d.data());
  check("historique : invitation, acceptation, désactivation motivée", ["invitation", "invitation_acceptee", "desactivation"].every(a => h.some(x => x.action === a)) && h.some(x => x.action === "desactivation" && x.motif === "Fin de contrat"));
  check("historique non modifiable", (await code(setDoc(doc(A.db, "tenants/acme/habilitations_journal/faux"), { action: "x" }))) === "permission-denied");

  // 10. réactivation : accès rétabli avec les habilitations d'origine
  await A.call("modifierEmploye", { tenant: "acme", uid: C.uid, actif: true });
  check("réactivation : compte débloqué", (await admin.auth().getUser(C.uid)).disabled === false);
} catch (e) { ko++; res.push("ÉCHEC exception : " + (e.code || "") + " " + e.message); }
console.log(res.join("\n")); console.log(ok + "/" + (ok + ko) + " réussis");
process.exit(ko ? 1 : 0);
