"""Insère le code commun (ds-common.js : formats, messages) dans une application : python3 apply_common.py index.html ds-common.js
Le bloc <script id="ds-common"> est placé juste après le premier script (thème) pour être défini avant tout code applicatif."""
import re,sys
p=sys.argv[1]; s=open(p).read(); js=open(sys.argv[2]).read()
s=re.sub(r'\n?<script id="ds-common">.*?</script>','',s,flags=re.S)
i=s.find("</script>")+len("</script>")
s=s[:i]+'\n<script id="ds-common">\n'+js.strip()+"\n</script>"+s[i:]
open(p,"w").write(s); print(p,"code commun",len(js),"octets")
