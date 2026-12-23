"""Insère la typographie de Gestion en dernier dans le <head> : python3 tools/apply_typo.py index.html tools/ds-gestion-typo.css
Bloc à part : la feuille commune (<style id="ds">) n'est pas réécrite."""
import re, sys
p, css = sys.argv[1], open(sys.argv[2], encoding="utf-8").read()
s = open(p, encoding="utf-8").read()
s = re.sub(r'<style id="ds-typo">.*?</style>\n', "", s, flags=re.S)
i = s.index("</head>")
s = s[:i] + '<style id="ds-typo">\n' + css + "</style>\n" + s[i:]
open(p, "w", encoding="utf-8").write(s); print(p, "typographie", len(css), "octets")
