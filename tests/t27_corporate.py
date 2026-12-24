"""Norme corporate : mesure des styles calculés sur toutes les vues des 3 applications (ordinateur et mobile)
et exige ≥ 98 % de composants conformes (Figtree pour Gestion et le Portail, Inter pour le Workspace ; boutons 32/38/44, champs 38, tableaux 40/44, titres 24/18…)
et aucun débordement horizontal."""
import subprocess, sys, os, re
D = os.path.dirname(os.path.abspath(__file__)); ok_all = True; n = 0
for m in ("desktop", "mobile"):
    out = subprocess.run([sys.executable, os.path.join(D, "dsaudit.py"), m], capture_output=True, text=True, cwd=D, env=os.environ).stdout
    ov = re.search(r"débordement horizontal: (\{.*\})", out)
    sc = subprocess.run([sys.executable, os.path.join(D, "dsscore.py"), m], capture_output=True, text=True, cwd=D).stdout
    t = re.search(r"TOTAL \w+: (\d+)/(\d+) = ([\d.]+) %", sc)
    pct = float(t.group(3)) if t else 0
    c1 = pct >= 98.0; c2 = bool(ov) and "True" not in ov.group(1)
    print(("OK  " if c1 else "FAIL"), f"{m} : {t.group(1) if t else 0}/{t.group(2) if t else 0} composants conformes ({pct} %)"); n += 1
    print(("OK  " if c2 else "FAIL"), f"{m} : aucun débordement horizontal {ov.group(1) if ov else '?'}"); n += 1
    if not c1: print(sc[-1500:])
    ok_all &= c1 and c2
print(f"\n{n if ok_all else 0}/{n} réussis")
