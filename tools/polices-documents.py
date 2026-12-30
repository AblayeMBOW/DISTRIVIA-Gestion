"""Fabrique partage/distrivia-polices.js (polices intégrées aux PDF, voir partage/distrivia-documents.js).
Prérequis : pip install fonttools ; dans le dossier courant, figtree.ttf et mont.ttf (fichiers variables de
https://github.com/google/fonts, dossiers ofl/figtree et ofl/montserrat).
Usage : python3 tools/polices-documents.py partage/distrivia-polices.js"""
import base64,io
from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont
from fontTools import subset
from fontTools.ttLib.scaleUpem import scale_upem
U=list(range(0x20,0x7f))+list(range(0xa0,0x180))+[0x2013,0x2014,0x2018,0x2019,0x201c,0x201d,0x2022,0x2026,0x202f,0x2030,0x20ac,0x2190,0x2192,0x2212,0x2264,0x2265,0xd7]
def fab(src,w,uni,nom):
    f=TTFont(src); print(nom,'tnum' in {r.FeatureTag for r in f['GSUB'].table.FeatureList.FeatureRecord})
    f=instantiateVariableFont(f,{"wght":w})
    # chiffres de même largeur (tnum) écrits directement dans la table des caractères : jsPDF n'applique pas les options OpenType
    G=f['GSUB'].table; m={}
    for r in G.FeatureList.FeatureRecord:
        if r.FeatureTag=='tnum':
            for i in r.Feature.LookupListIndex:
                for s in G.LookupList.Lookup[i].SubTable:
                    s=getattr(s,'ExtSubTable',s); m.update(getattr(s,'mapping',{}))
    for t in f['cmap'].tables:
        for c,g in list(t.cmap.items()):
            if 0x30<=c<=0x39 and g in m: t.cmap[c]=m[g]
        for c in (0x202f,0xa0): 
            if t.isUnicode(): t.cmap[c]=t.cmap[0x20]
    o=subset.Options(); o.layout_features=[]; o.hinting=False; o.name_IDs=[0,1,2,3,4,6,13,14]; o.notdef_outline=True; o.glyph_names=False; o.legacy_cmap=False; o.drop_tables+=['GSUB','GPOS','GDEF','STAT','DSIG']
    s=subset.Subsetter(o); s.populate(unicodes=uni); s.subset(f)
    f['cmap'].tables=[t for t in f['cmap'].tables if t.format==4 and t.platformID==3]
    if f['head'].unitsPerEm!=1000: scale_upem(f,1000)
    b=io.BytesIO(); f.save(b); 
    miss=[hex(c) for c in uni if c not in f.getBestCmap()]; print(nom,len(b.getvalue()),'manquants',miss); return base64.b64encode(b.getvalue()).decode()
P=[("Figtree","normal","figtree.ttf",400,U),("Figtree","bold","figtree.ttf",650,U),("Montserrat","bold","mont.ttf",700,list(range(0x20,0x7f))+[0xc9,0xc8,0xc0,0xca,0xc7])]
out="""/* Polices des documents PDF de DISTRIVIA : Figtree (textes) et Montserrat (logotype), réduites aux caractères utiles, chiffres de même
   largeur pour aligner les montants. Licence SIL Open Font 1.1 : Copyright 2022 The Figtree Project Authors
   (https://github.com/erikdkennedy/figtree) ; Copyright 2024 The Montserrat.Git Project Authors (https://github.com/JulietaUla/Montserrat.git).
   Texte de la licence : https://openfontlicense.org. Fichier fabriqué par tools/polices-documents.py, ne pas modifier à la main. */
window.DISTRIVIA_POLICES=["""+",\n".join('["%s","%s","%s"]'%(n,s,fab(src,w,u,n+s)) for n,s,src,w,u in P)+"];\n"
import sys; open(sys.argv[1],"w").write(out); print(len(out))
