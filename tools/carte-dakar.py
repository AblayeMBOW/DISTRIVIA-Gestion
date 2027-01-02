"""Fabrique la carte de Dakar de DISTRIVIA (carte/base.json et carte/rues-X-Y.json), sans service payant ni appel extérieur à l'usage.
Source : Overture Maps, thèmes transportation, divisions, base (données OpenStreetMap, licence ODbL 1.0, mention obligatoire à l'écran).
    pip install pyarrow shapely requests
    python3 tools/carte-dakar.py <version Overture, ex. 2026-12-16.0> <dossier de téléchargement> carte ../distrivia-portail/carte
base.json : o = emprise, n = carrefours, e = tronçons [a, b, classe, sens unique, nom, tracé], m/w/v2 = terre, eau, verdure, q = quartiers.
Coordonnées entières : 1 unité = 0,00001 degré (environ 1 m), en écarts successifs."""
import sys, os, re, json, collections, concurrent.futures as cf
import requests, shapely, pyarrow as pa, pyarrow.parquet as pq, pyarrow.compute as pc
from shapely.geometry import box
B = "https://overturemaps-us-west-2.s3.amazonaws.com/"
W, S, E, N = -17.56, 14.62, -17.10, 14.90
CAD = box(W, S, E, N); K = 1e5; PAS = 0.04
CL = {"motorway":0, "motorway_link":0, "trunk":1, "primary":2, "secondary":3, "tertiary":4, "unclassified":5}

class Distant:                                   # lit seulement les morceaux utiles des gros fichiers publics
    def __init__(s, u): s.u = u; s.s = requests.Session(); s.n = int(s.s.head(u).headers["Content-Length"]); s.p = 0; s.closed = False
    def seek(s, o, w=0): s.p = o if w==0 else s.p+o if w==1 else s.n+o; return s.p
    def tell(s): return s.p
    def read(s, k=-1):
        if k<0: k = s.n-s.p
        if not k: return b""
        for _ in range(4):
            r = s.s.get(s.u, headers={"Range":f"bytes={s.p}-{s.p+k-1}"}, timeout=120)
            if r.status_code==206: break
        r.raise_for_status(); s.p += len(r.content); return r.content
    readable = seekable = lambda s: True
    writable = lambda s: False
    def close(s): pass
    def flush(s): pass

def charge(version, theme, cols, dossier):
    f = os.path.join(dossier, version+"-"+theme.split("=")[-1]+".parquet")
    if os.path.exists(f): return pq.read_table(f).to_pylist()
    x = requests.get(B, params={"list-type":2, "prefix":f"release/{version}/theme={theme}/", "max-keys":1000}).text
    def un(k):
        p = pq.ParquetFile(Distant(B+k)); m = p.metadata; g0 = m.row_group(0); ix = {g0.column(i).path_in_schema:i for i in range(g0.num_columns)}; G = []
        for r in range(m.num_row_groups):
            q = lambda c: m.row_group(r).column(ix["bbox."+c]).statistics
            if q("xmin").min<=E and q("xmax").max>=W and q("ymin").min<=N and q("ymax").max>=S: G.append(r)
        if not G: return None
        T = p.read_row_groups(G, columns=cols+["bbox"]); b = T["bbox"].combine_chunks(); F = lambda n: pc.struct_field(b, n)
        return T.filter(pc.and_(pc.and_(pc.less_equal(F("xmin"), E), pc.greater_equal(F("xmax"), W)), pc.and_(pc.less_equal(F("ymin"), N), pc.greater_equal(F("ymax"), S))))
    with cf.ThreadPoolExecutor(12) as ex: R = [r for r in ex.map(un, re.findall("<Key>(.*?)</Key>", x)) if r is not None and r.num_rows]
    T = pa.concat_tables(R, promote_options="default"); pq.write_table(T, f); return T.to_pylist()

ent = lambda c: (round((c[0]-W)*K), round((c[1]-S)*K))
def ecarts(C):
    out = []; x = y = 0
    for c in C:
        a, b = ent(c); out += [a-x, b-y]; x, y = a, b
    return out
nom = lambda r: ((r.get("names") or {}).get("primary") or "").strip()

def main():
    version, dossier, *sorties = sys.argv[1:]; os.makedirs(dossier, exist_ok=True)
    seg = charge(version, "transportation/type=segment", ["id","geometry","names","subtype","class","connectors","access_restrictions"], dossier)
    G = lambda r: shapely.from_wkb(r["geometry"])
    # ---------- routes principales : carrefours et tronçons
    R = [r for r in seg if r["subtype"]=="road" and r["class"] in CL and CAD.intersects(G(r))]
    nb = collections.Counter(c["connector_id"] for r in R for c in r["connectors"])
    def interdit(r, h): return any(a["access_type"]=="denied" and (a.get("when") or {}).get("heading")==h and not (a["when"].get("mode") or a["when"].get("vehicle") or a["when"].get("using")) for a in (r["access_restrictions"] or []))
    ferme = lambda r: any(a["access_type"]=="denied" and not a.get("when") and not a.get("between") for a in (r["access_restrictions"] or []))
    T = []
    for r in R:
        if ferme(r): continue
        g = G(r); C = sorted(r["connectors"], key=lambda c: c["at"]); C = [c for i, c in enumerate(C) if i in (0, len(C)-1) or nb[c["connector_id"]]>1]
        av, ar = interdit(r, "forward"), interdit(r, "backward")
        if av and ar: continue
        for a, b in zip(C, C[1:]):
            if b["at"]-a["at"]<1e-9: continue
            p = list(shapely.ops.substring(g, a["at"], b["at"], normalized=True).simplify(.000035).coords)
            A, Z = a["connector_id"], b["connector_id"]
            if av: p.reverse(); A, Z = Z, A
            T.append([A, Z, CL[r["class"]], 1 if av or ar else 0, nom(r), p])
    # on garde le réseau d'un seul tenant : un tronçon isolé ne mène nulle part
    par = {}
    def rac(x):
        while par.setdefault(x, x)!=x: par[x] = par[par[x]]; x = par[x]
        return x
    for t in T: par[rac(t[0])] = rac(t[1])
    gros = collections.Counter(rac(t[0]) for t in T).most_common(1)[0][0]; T = [t for t in T if rac(t[0])==gros]
    pos = {}
    for t in T: pos[t[0]] = t[5][0]; pos[t[1]] = t[5][-1]
    ids = sorted(pos, key=lambda i: (round(pos[i][0]/.005), pos[i][1])); ix = {i:k for k, i in enumerate(ids)}
    noms = sorted({t[4] for t in T if t[4]}); nx = {n:i+1 for i, n in enumerate(noms)}
    e = []
    for a, b, c, s, n, p in sorted(T, key=lambda t: ix[t[0]]):
        d = ecarts(p); e.append([ix[a], ix[b], c, s, nx.get(n, 0), d[2:-2] if len(d)>4 else 0])      # tracé : écarts depuis le carrefour a, arrivée = carrefour b
    # ---------- fonds
    def poly(rows, tol, mini):
        out = []
        for r in rows:
            g = G(r)
            if g.geom_type not in ("Polygon","MultiPolygon"): continue
            g = shapely.make_valid(g).intersection(CAD).simplify(tol)
            for p in getattr(g, "geoms", [g]):
                if p.geom_type=="Polygon" and p.area>mini: out.append([ecarts(a.coords) for a in [p.exterior, *[i for i in p.interiors if shapely.Polygon(i).area>mini]]])
        return out
    bc = ["id","geometry","names","subtype","class"]
    eau, terre, sol = (charge(version, "base/type="+t, bc, dossier) for t in ("water","land","land_use"))
    m = poly([r for r in terre if r["subtype"]=="land"], .00006, 2e-8)
    w = poly([r for r in eau if r["class"] in ("water","lake","pond","reservoir","basin","dock","river","salt_pond")], .00008, 3e-7)
    v = poly([r for r in sol if r["subtype"] in ("park","golf") or r["class"] in ("cemetery","national_park","stadium")]+[r for r in terre if r["subtype"]=="forest"], .0001, 4e-7)
    # ---------- quartiers : nom, rang (1 = visible de loin), position
    RG = {"locality":1, "macrohood":1, "neighborhood":2, "microhood":3}; Q = {}
    for r in charge(version, "divisions/type=division", bc, dossier):
        n = nom(r); g = G(r)
        if r["subtype"] not in RG or not n or len(n)>40 or not CAD.contains(g) or re.match(r"(Commune|Arrondissement|Département|Chef de|Communauté|Lotissement|Gardien)", n): continue
        k = re.sub(r"\W+", " ", n.lower()); k2 = (k, round(g.x/.03), round(g.y/.03))
        if k2 not in Q or RG[r["subtype"]]<Q[k2][1]: Q[k2] = [n if not n.isupper() or len(n)<5 else n.title(), RG[r["subtype"]], *ent((g.x, g.y))]
    base = { "v":version, "o":[W, S, E, N], "n":ecarts([pos[i] for i in ids]), "e":e, "noms":noms, "m":m, "w":w, "v2":v, "q":sorted(Q.values(), key=lambda q: (q[1], q[0])) }
    # ---------- petites rues, par carreaux chargés seulement quand on s'approche
    C = collections.defaultdict(list)
    for r in seg:
        if r["subtype"]!="road" or r["class"] not in ("residential","living_street","pedestrian"): continue
        g = G(r).intersection(CAD)
        if g.is_empty or g.geom_type!="LineString" or g.length<.0001: continue
        c = g.centroid; C[int((c.x-W)/PAS), int((c.y-S)/PAS)].append((nom(r), ecarts(g.simplify(.00004).coords)))
    J = lambda x: json.dumps(x, ensure_ascii=False, separators=(",", ":"))
    for s in sorties:
        os.makedirs(s, exist_ok=True)
        for f in os.listdir(s):
            if re.fullmatch(r"(base|rues-\d+-\d+)\.json", f): os.remove(os.path.join(s, f))
        open(os.path.join(s, "base.json"), "w", encoding="utf-8").write(J({ **base, "pas":PAS, "c":sorted(f"{x}-{y}" for x, y in C) }))
        for (x, y), L in C.items():
            no = sorted({n for n, _ in L if n}); i = {n:k+1 for k, n in enumerate(no)}
            open(os.path.join(s, f"rues-{x}-{y}.json"), "w", encoding="utf-8").write(J({ "noms":no, "r":[[i.get(n, 0), d] for n, d in L] }))
    print(len(ids), "carrefours,", len(e), "tronçons,", len(C), "carreaux,", len(Q), "quartiers,", {k:len(J(base[k])) for k in base})
import shapely.ops
if __name__=="__main__": main()
