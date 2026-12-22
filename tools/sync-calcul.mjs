// Copie partage/distrivia-calcul.js entre les balises DISTRIVIA-CALCUL de chaque application.
// Usage : node tools/sync-calcul.mjs <index.html> [<index.html> …]      (--check : vérifie sans écrire)
import { readFileSync, writeFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { dirname, join } from "node:path";
const here = dirname(fileURLToPath(import.meta.url));
const src = readFileSync(join(here, "..", "partage", "distrivia-calcul.js"), "utf8")
  .replace(/\nif \(typeof module[^\n]*\n?$/, "\n");                // l'export Node n'a pas sa place dans une page
const OPEN = "/*<<DISTRIVIA-CALCUL>> ne pas modifier ici : source partage/distrivia-calcul.js */";
const CLOSE = "/*<</DISTRIVIA-CALCUL>>*/";
const check = process.argv.includes("--check");
let bad = 0;
for (const f of process.argv.slice(2).filter(a => !a.startsWith("--"))) {
  const html = readFileSync(f, "utf8");
  const a = html.indexOf(OPEN), b = html.indexOf(CLOSE);
  if (a < 0 || b < a) { console.log("SANS BALISES", f); bad++; continue; }
  const now = html.slice(a + OPEN.length, b);
  const want = "\n" + src.trimEnd() + "\n";
  if (now === want) { console.log("à jour     ", f); continue; }
  if (check) { console.log("DIFFÉRENT  ", f); bad++; continue; }
  writeFileSync(f, html.slice(0, a + OPEN.length) + want + html.slice(b));
  console.log("mis à jour ", f);
}
process.exit(bad ? 1 : 0);
