"""Génère le thème sombre d'une application DISTRIVIA à partir de sa propre feuille de style.
usage: python3 darkgen.py index.html  (régénère le bloc /*DARK-START*/…/*DARK-END*/)"""
import re,sys,colorsys
p=sys.argv[1]; s=open(p).read()
s=re.sub(r'\n?/\*DARK-START\*/.*?/\*DARK-END\*/\n?','',s,flags=re.S)
s=re.sub(r'\n?<style id="ds-dark">.*?</style>','',s,flags=re.S)
head_end=s.find("</head>")
blocks=re.findall(r'<style[^>]*>(.*?)</style>',s[:head_end],re.S)
css="\n".join(blocks)
en=s.find("</style>",s.find("<style"))   # styles inline du HTML généré : analysés après la 1re feuille
# Design System : ses composants sont déjà thémés par jetons — on ne génère rien pour ses sélecteurs
DS=set(); m=re.search(r'/\*DS-START\*/(.*?)/\*DS-END\*/',css,re.S)
if m:
    for sel in re.findall(r'([^{}]+)\{[^{}]*\}',re.sub(r'/\*.*?\*/','',m.group(1),flags=re.S)):
        for x in sel.split(","): DS.add(re.sub(r'\s+',' ',x.strip()))
    css=css.replace(m.group(0),"")
VARS={"--bleu":"#0F2A4A","--bleu2":"#1B3D63","--terra":"#AD4F1D","--creme":"#F5F1E8","--anthra":"#1A1A1A","--gris":"#6B6B64","--blanc":"#FFFFFF","--vert":"#2E6B3E","--rouge":"#A33B3B","--jaune":"#C9962B"}
NAMED={"white":"#FFFFFF","black":"#000000"}
def hx(c):
    c=c.strip(); c=NAMED.get(c.lower(),c)
    m=re.fullmatch(r'var\((--[a-z0-9]+)\)',c)
    if m: c=VARS.get(m.group(1),"")
    if not re.fullmatch(r'#[0-9A-Fa-f]{3}|#[0-9A-Fa-f]{6}',c): return None
    c=c[1:]; c="".join(ch*2 for ch in c) if len(c)==3 else c
    return tuple(int(c[i:i+2],16)/255 for i in (0,2,4))
def tohex(t): return "#%02X%02X%02X"%tuple(max(0,min(255,round(x*255))) for x in t)
def lum(t):
    f=lambda x: x/12.92 if x<=.03928 else ((x+.055)/1.055)**2.4
    r,g,b=map(f,t); return .2126*r+.7152*g+.0722*b
BASE=(0x1B/255,0x21/255,0x29/255)
def bg_dark(t):
    h,l,sat=colorsys.rgb_to_hls(*t)
    if l>0.93 and sat<0.6:   # blanc / crème → surface
        return BASE if l>0.985 else tuple(b+(x-b)*0.10 for x,b in zip(t,(0x22/255,0x29/255,0x33/255)))
    # teinte claire → même teinte, sombre et peu saturée
    return colorsys.hls_to_rgb(h,0.17,min(sat,0.35))
def fg_light(t):
    h,l,sat=colorsys.rgb_to_hls(*t)
    if sat<0.12: return colorsys.hls_to_rgb(h,max(0.70,1-l*0.55),sat)   # gris → gris clair
    return colorsys.hls_to_rgb(h,0.72,min(sat,0.6))
def bd_dark(t):
    return (0x33/255,0x3B/255,0x47/255)
out=[]
def handle(sel,body):
    decl=[]
    for prop,val in re.findall(r'([a-z-]+)\s*:\s*([^;]+)',body):
        prop=prop.strip(); v=val.replace("!important","").strip()
        if prop in("background","background-color"):
            if "gradient" in v or "url(" in v: continue
            m=re.match(r'(#[0-9A-Fa-f]{3,6}|var\(--[a-z0-9-]+\)|white)(?![\w-])',v)
            if not m: continue
            if m.group(1)=="var(--gris)": decl.append("background:#5C6168"); continue
            t=hx(m.group(1))
            if t and lum(t)>0.55: decl.append(f"background:{tohex(bg_dark(t))}")
        elif prop=="color":
            t=hx(v)
            if t and lum(t)<0.25: decl.append(f"color:{tohex(fg_light(t))}")
            elif t and lum(t)>0.55 and re.search(r'background(-color)?:\s*(#fff|#ffffff|white|var\(--blanc\))',body,re.I) is None and False: pass
        elif prop.startswith("border") and prop not in("border-radius","border-collapse","border-spacing","border-width","border-style"):
            m=re.search(r'(#[0-9A-Fa-f]{3,6}\b|var\(--(creme|blanc)\))',v)
            if m:
                t=hx(m.group(1))
                if t and lum(t)>0.55:
                    decl.append(f"{prop}:{v.replace(m.group(1),tohex(bd_dark(t)))}")
    if DS:
        keep=[x for x in sel.split(",") if re.sub(r'\s+',' ',x.strip()) not in DS]
        if not keep: return
        sel=",".join(keep)
    if decl:
        sels=",".join(f'html[data-theme="dark"] {x.strip()}' if x.strip() not in("body","html") else 'html[data-theme="dark"] body' for x in sel.split(","))
        out.append(sels+"{"+";".join(decl)+"}")
def walk(c):
    i=0
    for m in re.finditer(r'(@media[^{]+)\{((?:[^{}]*\{[^{}]*\})*)\s*\}|([^{}@]+)\{([^{}]*)\}',c):
        if m.group(1):
            if "print" in m.group(1): continue
            before=len(out); walk(m.group(2)); inner=out[before:]; del out[before:]
            if inner: out.append(m.group(1)+"{"+"".join(inner)+"}")
        else:
            sel=re.sub(r'/\*.*?\*/','',m.group(3),flags=re.S).strip()
            if sel: handle(sel,m.group(4))
walk(re.sub(r'/\*.*?\*/','',css,flags=re.S))
# styles écrits dans le HTML généré (attribut style=)
js=s[en:]
inline=set(re.findall(r'(background(?:-color)?:\s*(?:#[0-9A-Fa-f]{3,6}\b|var\(--(?:creme|blanc)\))|(?<![-\w])color:\s*(?:#[0-9A-Fa-f]{3,6}\b|var\(--(?:bleu|anthra|vert|rouge|terra|jaune)\)))',js))
for d in sorted(inline):
    prop,v=[x.strip() for x in d.split(":",1)]; t=hx(v)
    if not t: continue
    if prop.startswith("background") and lum(t)>0.55: rep=f"background:{tohex(bg_dark(t))}!important"
    elif prop=="color" and lum(t)<0.25: rep=f"color:{tohex(fg_light(t))}!important"
    else: continue
    out.append(f'html[data-theme="dark"] [style*="{d}"]{{{rep}}}')
head=('html[data-theme="dark"]{color-scheme:dark;--creme:#12161C;--anthra:#E7E3DA;--gris:#A3A39C;--blanc:#1B2129}'
      +('' if DS else 'html[data-theme="dark"] body{background:#12161C;color:#E7E3DA}'
      'html[data-theme="dark"] h2{color:#A9C4E6}'
      'html[data-theme="dark"] input,html[data-theme="dark"] select,html[data-theme="dark"] textarea{color:#E7E3DA;border-color:#3A4350}')+
      'html[data-theme="dark"] ::placeholder{color:#8A8F96}'
      'html[data-theme="dark"]{--al-crit:#F0A0A0;--al-crit-bg:#3A2226;--al-warn:#E8C278;--al-warn-bg:#3A3020;--al-info:#A9C4E6;--al-info-bg:#1F2E42;--al-on:#12161C;--jaune-txt:#8C6A1E}'
      'html[data-theme="dark"] .opill{color:color-mix(in srgb,var(--c) 45%,#fff);background:color-mix(in srgb,var(--c) 30%,#1B2129)}'
      'html[data-theme="dark"] .pipe .pn{color:color-mix(in srgb,var(--c) 45%,#fff)}'
      'html[data-theme="dark"] table tbody tr:hover,html[data-theme="dark"] table tr:hover td{background:rgba(255,255,255,.06)}'
      'html[data-theme="dark"] .prod-fav{background:rgba(27,33,41,.88);color:#D9D4CA}'
      'html[data-theme="dark"] img:not([src$=".svg"]){filter:brightness(.92)}')
block='\n<style id="ds-dark">/*DARK-START*/\n@media screen{'+head+"\n"+"\n".join(out)+"\n}\n/*DARK-END*/</style>"
he=s.find("</head>")
s=s[:he].rstrip("\n")+block+"\n"+s[he:]
open(p,"w").write(s); print(p,len(out),"règles")
