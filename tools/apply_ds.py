"""Insère le Design System dans une application : python3 apply_ds.py index.html tokens.css composants.css [...]
Le bloc /*DS-START*/…/*DS-END*/ est placé à la fin de la feuille de style principale (avant le thème sombre généré)."""
import re,sys
p=sys.argv[1]; s=open(p).read()
css="\n".join(open(f).read() for f in sys.argv[2:])
s=re.sub(r'\n?<style id="ds">.*?</style>','',s,flags=re.S)
s=re.sub(r'\n?/\*DS-START\*/.*?/\*DS-END\*/\n?','',s,flags=re.S)
block='\n<style id="ds">/*DS-START*/\n'+css+"\n/*DS-END*/</style>"
i=s.find('<style id="ds-dark">')
if i<0: i=s.find("</head>")
s=s[:i].rstrip("\n")+block+"\n"+s[i:]
open(p,"w").write(s); print(p,"DS",len(css),"octets")
