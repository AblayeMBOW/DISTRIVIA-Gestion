"""Taux de conformité à la norme corporate, par application et par composant (à partir de dsaudit-<vue>.json)."""
import json,sys,collections
mode=sys.argv[1] if len(sys.argv)>1 else "desktop"; mob=mode=="mobile"
R=json.load(open(f"dsaudit-{mode}.json"))
EXEMPT=("pipe","ca","cs-kpi","cs-notif","prod-fav","del","theme-toggle","ds-ibtn","gside-collapse","ds-user","icon-btn","mg-","mp-","x","navtoggle",
  "tuile","sb-moi","search-fake","lien",   # accueil et menu du Workspace : tuiles, profil, recherche, liens dans une phrase
  "es-row-m","es-due-l")   # espace client du Portail : lignes de liste cliquables sur plusieurs lignes de texte, comme cs-notif
# Applications passées à Figtree, lues sur la page : Gestion toujours, le Portail et le Workspace depuis leur nouvel habillage
FIG={"gestion"}|{r["tag"].split(":")[0] for r in R if r["kind"]=="body" and r["font"]=="Figtree"}
def ok(r):
    k=r["kind"]; fs=r["fs"]; h=r["h"]; f=r["font"]; ws=r["tag"].split(":")[0]=="workspace" and "workspace" in FIG; g=r["tag"].split(":")[0] in FIG   # échelle Figtree (Gestion : tools/ds-gestion-typo.css ; Portail : <style id="portail">)
    if k in("h1","h2","h3","h4","button","input","textarea","label","th","td","badge","navitem") and f!=("Figtree" if g else "Inter") and not any(x in r["sel"] for x in("wordmark","logo","brand")): return False,"police "+f
    if k=="button":
        if any(x in r["sel"] for x in EXEMPT): return True,""
        if mob: return (h>=36, f"h={h}")
        return (h in(28,32,38,40,44) and fs in(12,13,14) or (ws and h==38 and fs==13.5), f"h={h} fs={fs}")
    if k=="input": return ((h>=44 and fs>=16) if mob else (h in (38,32) and fs==(13.5 if g else 13)) or r["sel"].startswith("#c2-q"), f"h={h} fs={fs}")
    if k=="label": return (fs==13 and r["fw"]==500, f"fs={fs}/{r['fw']}")
    if k=="th": return (fs==12 and r["fw"]==(500 if g else 600) and (mob or h==40) and r["tt"]=="none", f"fs={fs} h={h} {r['tt']}")
    if k=="td": return (fs==(13.5 if g else 13) and (mob or 44<=r["rowh"]<=64), f"fs={fs} row={r['rowh']}")
    if k=="badge": return ((fs==11.5 and r["fw"]==500) if g else (fs==11 and r["fw"]==600), f"fs={fs}")
    if k=="navitem": return (fs==(13.5 if g else 13) and (mob or h==(26 if ws else 32)), f"fs={fs} h={h}")   # menus rangés sans défiler : Gestion 32 px depuis le 02/01/2027 ; Workspace : 31 entrées visibles sans défiler à 900 px de haut, lignes de 26
    if k=="h2": return (fs in(((19,22) if mob else (20,22)) if g else ((18,20,24) if mob else (24,))), f"fs={fs}")
    if k=="h3": return (fs in((14,16) if g else ((15,16,18) if mob else (18,15))), f"fs={fs}")
    if k=="surface": return (r["rad"] in(0,8,10), f"r={r['rad']}")
    return True,""
T=collections.defaultdict(lambda:[0,0]); BAD=collections.Counter()
for r in R:
    if r["kind"] in("body","topnav","h1","h4","textarea"): continue
    a=r["tag"].split(":")[0]; g,why=ok(r); T[(a,r["kind"])][0]+=g; T[(a,r["kind"])][1]+=1
    if not g: BAD[(a,r["kind"],r["sel"][:40],why)]+=1
tot=[0,0]
for (a,k),(g,n) in sorted(T.items()): tot[0]+=g; tot[1]+=n; print(f"{a:10} {k:9} {g:4}/{n:<4} {100*g/n:5.1f} %")
print(f"TOTAL {mode}: {tot[0]}/{tot[1]} = {100*tot[0]/tot[1]:.1f} %")
for k,v in BAD.most_common(25): print("  ✗",v,k)
