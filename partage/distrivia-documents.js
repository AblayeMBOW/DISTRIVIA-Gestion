/* =====================================================================
   DISTRIVIA — présentation commune des documents : PDF, Excel et impression.
   Un seul endroit décide de l'en-tête, des tableaux, des totaux et du pied de page ; chaque document n'apporte que ses données.
   Même fichier dans Gestion et le Portail : toute modification se recopie dans l'autre dépôt.

   DOC.config = () => ({ societe:{ name, tagline, address, phone1, phone2, email, website }, ninea, rccm, par })

   PDF     const D = DOC.pdf({ titre, ref, sous, format:"a4"|"a5", paysage });  D.y : position, D.doc : jsPDF
           D.parties({ libelle, nom, lignes }, [[libellé, valeur], …])   client à gauche, repères à droite
           D.titre(texte)   D.infos([[libellé, valeur], …])   D.note(texte)   D.chiffres([[libellé, valeur, ton], …])
           D.tableau({ cols:[{ t, l, d, ton }], lignes:[[…] | { c:[…], fort, groupe }], total:[…], taille, dense })
           D.totaux([[libellé, valeur, { fort, ton }], …])   D.encadre(libellé, valeur, ton, sous)
           D.signatures([texte, …], hauteur)   D.place(hauteur)   D.fin() → jsPDF, avec en-têtes de suite, pieds et pagination
   Excel   DOC.excel({ fichier, feuilles:[{ nom, titre, sous, cols:[{ t, type, total, l }], lignes }] })
           types : texte, date (AAAA-MM-JJ), montant, nombre, pct
   Papier  DOC.page({ titre, ref, sous, corps, etroit }) → HTML à imprimer
   ===================================================================== */
(function(){
"use strict";
const BLEU=[15,42,74], TERRA=[200,94,45], ENCRE=[26,32,43], TEXTE=[62,72,86], GRIS=[112,114,110], FILET=[222,217,206], CREME=[248,245,238], BLANC=[255,255,255];
const TON={ bleu:BLEU, terra:[173,79,29], vert:[46,107,62], rouge:[163,59,59], gris:GRIS };
const DOC={ config:()=>({}) };
const cfg=()=>{ const c=DOC.config()||{}, s=c.societe||{}; return { ...c, nom:s.name||"DISTRIVIA", ligne:s.tagline||"DISTRIBUTION GROUP", adresse:s.address||"Dakar, Sénégal", tel:[s.phone1||s.phone, s.phone2].filter(Boolean).join(" · "), mail:s.email||"", site:s.website||"" }; };
const legal=c=>[c.nom, c.adresse, c.ninea?"NINEA "+c.ninea:"", c.rccm?"RCCM "+c.rccm:""].filter(Boolean).join(" · ");
const jour=d=>{ const x=/^(\d{4})-(\d{2})-(\d{2})/.exec(d||""); return x ? x[3]+"/"+x[2]+"/"+x[1] : String(d||""); };
const auj=()=>{ const d=new Date(), z=n=>String(n).padStart(2,"0"); return z(d.getDate())+"/"+z(d.getMonth()+1)+"/"+d.getFullYear(); };
const montant=n=>(Math.round(+n)||0).toLocaleString("fr-FR").replace(/\s/g," ").replace(/^-/,"−")+" F";
DOC.jour=jour; DOC.montant=montant;

/* ---------- Nombre en toutes lettres (arrêté d'un montant) ---------- */
const UN=["zéro","un","deux","trois","quatre","cinq","six","sept","huit","neuf","dix","onze","douze","treize","quatorze","quinze","seize","dix-sept","dix-huit","dix-neuf"], DIZ=["","","vingt","trente","quarante","cinquante","soixante"];
function cent(n, fin){   // 1 à 999 ; fin : rien ne suit, « cents » et « quatre-vingts » prennent leur s
  const c=Math.floor(n/100), r=n%100; let s=c ? (c>1?UN[c]+" ":"")+"cent"+(c>1&&!r&&fin?"s":"") : "";
  if(!r) return s; let t;
  if(r<20) t=UN[r]; else { let d=Math.floor(r/10), u=r%10; if(d===7||d===9){ d--; u+=10; } t=d===8 ? "quatre-vingt"+(u?"-"+UN[u]:fin?"s":"") : DIZ[d]+(!u?"":u===1||u===11?" et "+UN[u]:"-"+UN[u]); }
  return s ? s+" "+t : t;
}
DOC.enLettres=function(n){
  n=Math.round(Math.abs(+n||0)); if(!n) return "zéro"; if(n>=1e12) return n.toLocaleString("fr-FR"); const P=[];
  [[1e9,"milliard"],[1e6,"million"]].forEach(([v,m])=>{ const q=Math.floor(n/v); if(q){ P.push(cent(q,true)+" "+m+(q>1?"s":"")); n%=v; } });
  const k=Math.floor(n/1000); if(k) P.push(k===1?"mille":cent(k,false)+" mille"); if(n%1000) P.push(cent(n%1000,true)); return P.join(" ");
};
/* « … francs CFA », ou « … de francs CFA » après un nombre rond de millions */
DOC.somme=n=>{ const t=DOC.enLettres(n); return t+(/(million|milliard)s?$/.test(t)?" de":"")+" "+(Math.round(Math.abs(+n||0))>1?"francs":"franc")+" CFA"; };

/* ---------- Fichiers ---------- */
DOC.nom=(...m)=>m.filter(Boolean).join(" ").replace(/[\\/:*?"<>|\u0000-\u001f]+/g," ").replace(/\s+/g," ").trim().slice(0,110);
DOC.telecharger=function(nom, blob){ const a=document.createElement("a"); a.href=URL.createObjectURL(blob); a.download=nom; document.body.appendChild(a); a.click(); a.remove(); setTimeout(()=>URL.revokeObjectURL(a.href), 30000); };

/* =====================================================================  PDF  ===================================================================== */
DOC.pdf=function(o){
  const J=window.jspdf.jsPDF, doc=o.suite||new J({ unit:"mm", format:o.format||"a4", orientation:o.paysage?"landscape":"portrait", compress:true });   // suite : document ajouté à la suite d'un autre, avec son propre en-tête et ses propres numéros de page
  if(o.suite) doc.addPage(); const p0=o.suite?doc.internal.getNumberOfPages():1;
  const pol=window.DISTRIVIA_POLICES; let ok=false;
  if(pol) try{ if(!o.suite) pol.forEach(([n,s,b])=>{ const f=n+"-"+s+".ttf"; doc.addFileToVFS(f,b); doc.addFont(f,n,s); }); ok=true; }catch(e){}
  const W=doc.internal.pageSize.getWidth(), H=doc.internal.pageSize.getHeight(), A5=o.format==="a5", M=A5?12:16, c=cfg(), BAS=H-(A5?17:19);
  /* caractères absents de la police : espaces insécables, émojis ; sans nos polices, jsPDF ne connaît que le latin de base */
  const T=s=>{ s=String(s==null?"":s).replace(/[\u202f\u00a0\t]/g," ").replace(/[\u{1F000}-\u{1FFFF}\u2600-\u27bf\ufe0f\u200b-\u200f]/gu,"").trim(); return ok ? s : s.replace(/→/g,"-").replace(/−/g,"-").replace(/[’‘]/g,"'").replace(/≥/g,">=").replace(/≤/g,"<="); };
  const pol1=(gras,t,coul)=>{ doc.setFont(ok?"Figtree":"helvetica", gras?"bold":"normal"); if(t) doc.setFontSize(t); if(coul) doc.setTextColor(...coul); };
  const txt=(s,x,y,op)=>doc.text(Array.isArray(s)?s.map(T):T(s),x,y,op), larg=s=>doc.getTextWidth(T(s));
  const coupe=(s,l)=>String(s==null?"":s).split("\n").flatMap(p=>doc.splitTextToSize(T(p),l));
  const D={ doc, W, H, M, y:0, bas:BAS, police:pol1, txt, coupe, larg };
  const filet=(y,coul,ep,x1,x2)=>{ doc.setDrawColor(...(coul||FILET)); doc.setLineWidth(ep||.2); doc.line(x1||M,y,x2||W-M,y); doc.setLineWidth(.2); };
  const marque=(x,y,t,coul)=>{ doc.setFont(ok?"Montserrat":"helvetica","bold"); doc.setFontSize(t); doc.setTextColor(...(coul||BLEU)); const e=t*.05; doc.text(T(c.nom),x,y,{ charSpace:e }); const l=doc.getTextWidth(T(c.nom))+e*(T(c.nom).length-1); doc.setFillColor(...TERRA); doc.rect(x+.2,y+t*.1,l*.42,t*.045,"F"); return l; };
  D.marque=marque;

  /* première page : papier à en-tête de la charte (logotype à gauche, coordonnées à droite, filet terracotta) */
  const entete=()=>{
    const t=A5?15:19, h=A5?13:17; marque(M,h,t); pol1(false,A5?5.4:6.4,GRIS); doc.text(T(c.ligne),M+.2,h+(A5?5:6.2),{ charSpace:.55 });
    pol1(false,A5?6.6:7.8,TEXTE); let y=h-(A5?3.4:4.4); [[c.adresse,c.site].filter(Boolean).join(" · "), c.tel, c.mail, [c.ninea?"NINEA "+c.ninea:"",c.rccm?"RCCM "+c.rccm:""].filter(Boolean).join(" · ")].filter(Boolean).forEach(l=>{ txt(l,W-M,y,{ align:"right" }); y+=A5?3.1:3.7; });
    y=h+(A5?8.6:10.6); filet(y,TERRA,.5); D.y=y+(A5?9:11.5);
    if(o.titre){ let tt=A5?14:18; pol1(true,tt,BLEU); const l=o.ref?(pol1(true,A5?11:13), larg(o.ref)+6):0; pol1(true,tt); while(larg(o.titre)>W-2*M-l && tt>10){ tt-=.5; doc.setFontSize(tt); }
      txt(o.titre,M,D.y); if(o.ref){ pol1(true,A5?11:13,TON.terra); txt(o.ref,W-M,D.y,{ align:"right" }); }
      if(o.sous){ pol1(false,A5?8:9,GRIS); const L=coupe(o.sous,W-2*M); D.y+=A5?5:5.8; txt(L,M,D.y); D.y+=(L.length-1)*4; }
      D.y+=A5?7:9; }
  };
  D.saut=()=>{ doc.addPage(); D.y=A5?20:24; };
  D.place=h=>{ if(D.y+h<=BAS) return false; D.saut(); return true; };

  D.titre=(t,suite)=>{ D.place(8+(suite||18)); pol1(true,A5?9.5:11,BLEU); txt(t,M,D.y+2); D.y+=A5?6:7.5; };
  D.parties=(P,R)=>{
    const y0=D.y, xr=W-M-(A5?58:78), wl=xr-M-6; pol1(false,7.6,GRIS); txt(P.libelle,M,D.y); D.y+=5.4; pol1(true,A5?10.5:12,ENCRE); const N=coupe(P.nom||"Client",wl); txt(N,M,D.y); D.y+=N.length*5; pol1(false,A5?8.2:9,TEXTE);
    (P.lignes||[]).filter(Boolean).forEach(l=>{ const L=coupe(l,wl); txt(L,M,D.y); D.y+=L.length*4.3; });
    let y=y0; (R||[]).filter(r=>r&&r[1]!==""&&r[1]!=null).forEach(([k,v,ton])=>{ pol1(false,A5?8.2:9,GRIS); txt(k,xr,y); pol1(true,A5?8.2:9,TON[ton]||ENCRE); const L=coupe(v,W-M-xr-(pol1(false),larg(k))-4); pol1(true); txt(L,W-M,y,{ align:"right" }); y+=L.length*4.3+1; });
    D.y=Math.max(D.y,y)+(A5?4:6);
  };
  D.infos=L=>{ L.filter(r=>r&&r[1]!==""&&r[1]!=null).forEach(([k,v,ton])=>{ const t=A5?8.8:9.4; pol1(false,t,GRIS); const w=larg(k); pol1(true,t,TON[ton]||ENCRE); const V=coupe(v,W-2*M-w-8), h=V.length*4.4+3; if(D.place(h)){} pol1(false,t,GRIS); txt(k,M,D.y+1); pol1(true,t,TON[ton]||ENCRE); txt(V,W-M,D.y+1,{ align:"right" }); D.y+=h; filet(D.y-2.3); D.y+=1.4; }); D.y+=2; };
  D.note=(s,op)=>{ op=op||{}; const t=op.taille||(A5?7.8:8.6); pol1(!!op.gras,t,op.ton?TON[op.ton]:TEXTE); const L=coupe(s,(op.l||W-2*M)), i=t*.46; if(D.y+L.length*i>BAS) D.saut(); pol1(!!op.gras,t,op.ton?TON[op.ton]:TEXTE); txt(L,op.x||M,D.y+1); D.y+=L.length*i+(op.apres==null?3:op.apres); };
  D.chiffres=L=>{ D.y+=1.5; const n=Math.min(L.length,o.paysage?6:3), g=4, l=(W-2*M-g*(n-1))/n; for(let i=0;i<L.length;i+=n){ D.place(20); L.slice(i,i+n).forEach(([k,v,ton],j)=>{ const x=M+j*(l+g); doc.setFillColor(...CREME); doc.rect(x,D.y-3,l,16,"F"); pol1(false,7.8,GRIS); txt(k,x+3.5,D.y+2); let t=13; pol1(true,t,TON[ton]||BLEU); while(larg(v)>l-7&&t>8){ t-=.5; doc.setFontSize(t); } txt(v,x+3.5,D.y+8.8); }); D.y+=20; } D.y+=1; };

  /* Tableau : largeurs tirées du contenu, texte jamais coupé (il passe à la ligne), en-têtes répétés à chaque page */
  D.tableau=function(op){
    const C=op.cols, n=C.length, P=2.3, dispo=W-2*M, B=op.lignes.map(r=>Array.isArray(r)?{ c:r }:r); let t=op.taille||(A5?8:8.8), L;
    const cel=v=>v&&typeof v==="object"?v:{ t:v }, mots=s=>Math.max(0,...T(s).split(/\s+/).map(m=>doc.getTextWidth(m)));
    for(;; t-=.4){   // un tableau très large se resserre un peu plutôt que de déborder ; seuls les textes parmi les plus longs sont mesurés
      const nat=C.map(()=>0), min=C.map(()=>0), long=C.map(()=>0); const voir=(r,g)=>{ pol1(g,t); r.forEach((v,i)=>{ if(i>=n) return; const s=T(cel(v).t); if(s.length<long[i]-3) return; long[i]=Math.max(long[i],s.length); s && (nat[i]=Math.max(nat[i],larg(s)), min[i]=Math.max(min[i],C[i].d||C[i].fixe?larg(s):Math.min(mots(s),46))); }); };
      pol1(true,t); C.forEach((k,i)=>{ nat[i]=larg(k.t); min[i]=mots(k.t); }); B.forEach(r=>{ if(!r.groupe) voir(r.c,r.fort); }); if(op.total) voir(op.total,true);
      const N=nat.map(x=>Math.min(x,90)+2*P), K=min.map(x=>x+2*P); L=C.map((k,i)=>k.l||N[i]); let S=L.reduce((a,b)=>a+b,0);
      if(S<=dispo){ const F=C.map((k,i)=>k.l||k.d||k.fixe?0:N[i]), f=F.reduce((a,b)=>a+b,0); if(f) L=L.map((x,i)=>x+(dispo-S)*F[i]/f); else L=L.map(x=>x*dispo/S); break; }
      const jeu=L.map((x,i)=>C[i].l?0:Math.max(0,x-K[i])), J=jeu.reduce((a,b)=>a+b,0);
      if(J>=S-dispo){ L=L.map((x,i)=>x-(S-dispo)*jeu[i]/J); break; }
      if(t<=5.6){ L=L.map(x=>x*dispo/S); break; }
    }
    const X=[]; L.reduce((a,l,i)=>(X[i]=a,a+l),M); const i1=t*.42, haut=op.dense?2.5:t*.3+1.5;
    const poser=(r,y,coul,g)=>r.forEach((ls,i)=>{ if(!ls||i>=n) return; pol1(g||ls.g,t,ls.ton?TON[ls.ton]:coul); C[i].d ? txt(ls.L,X[i]+L[i]-P,y,{ align:"right" }) : txt(ls.L,X[i]+P,y); });
    const lire=(r,g)=>r.map((v,i)=>{ if(i>=n) return null; const k=cel(v); pol1(g||k.g,t); return { ...k, L:coupe(k.t,L[i]-2*P+.05) }; }), nb=R=>Math.max(1,...R.map(x=>x?x.L.length:1));
    pol1(true,t); const E=lire(C.map(k=>k.t),true), hE=nb(E)*i1+haut;
    const tete=()=>{ doc.setFillColor(...BLEU); doc.rect(M,D.y,dispo,hE,"F"); poser(E,D.y+haut*.5+i1*.72,BLANC,true); D.y+=hE; };
    D.place(hE+3*(i1+haut)); tete();
    if(!B.length){ pol1(false,t,GRIS); txt(op.vide||"Aucune ligne.",M+P,D.y+6); D.y+=10; filet(D.y); }
    B.forEach((r,k)=>{
      const g=r.fort||r.groupe, R=r.groupe?null:lire(r.c,g), h=(r.groupe?1:nb(R))*i1+haut, reste=k===B.length-1&&op.total?i1+haut+1:r.groupe?i1+haut:0;
      if(D.y+h+reste>BAS){ D.saut(); tete(); }
      if(r.groupe){ doc.setFillColor(...CREME); doc.rect(M,D.y,dispo,h,"F"); }
      if(r.groupe){ pol1(true,t,BLEU); txt(r.c[0],M+P,D.y+haut*.5+i1*.72); if(r.c[1]!=null) txt(r.c[1],W-M-P,D.y+haut*.5+i1*.72,{ align:"right" }); } else poser(R,D.y+haut*.5+i1*.72,g?BLEU:ENCRE,g);
      D.y+=h; filet(D.y);
    });
    if(op.total){ const R=lire(op.total,true), h=nb(R)*i1+haut+.8; D.place(h); doc.setFillColor(...CREME); doc.rect(M,D.y,dispo,h,"F"); filet(D.y,BLEU,.4); poser(R,D.y+haut*.5+i1*.72+.4,BLEU,true); D.y+=h; }
    D.y+=A5?6:8;
  };
  D.totaux=L=>{ L=L.filter(Boolean); const l=A5?70:86, x=W-M-l; D.place(L.reduce((a,r)=>a+(r[2]&&r[2].fort?11:6),0)); L.forEach(([k,v,op])=>{ op=op||{}; if(op.fort){ doc.setFillColor(...BLEU); doc.rect(x,D.y-2.6,l,9.6,"F"); pol1(true,A5?10:11.5,BLANC); txt(k,x+3,D.y+3.7); txt(v,W-M-3,D.y+3.7,{ align:"right" }); D.y+=12; }
      else { const f=TON[op.ton]; pol1(!!op.ton,9.2,f||TEXTE); txt(k,x+3,D.y+1.4); pol1(true,9.2,f||ENCRE); txt(v,W-M-3,D.y+1.4,{ align:"right" }); D.y+=6; } }); D.y+=3; };
  D.encadre=(k,v,ton,sous)=>{ const h=sous?21:17; D.place(h+4); doc.setFillColor(...CREME); doc.rect(M,D.y,W-2*M,h,"F"); doc.setFillColor(...(TON[ton]||BLEU)); doc.rect(M,D.y,1.2,h,"F"); pol1(false,A5?8.6:9.4,TEXTE); txt(k,M+5,D.y+(sous?8:10)); let t=A5?16:18; pol1(true,t,TON[ton]||BLEU); while(larg(v)>(W-2*M)*.62&&t>9){ t-=.5; doc.setFontSize(t); } txt(v,W-M-5,D.y+(sous?10:11),{ align:"right" }); if(sous){ pol1(false,A5?7.4:8.2,GRIS); const L=coupe(sous,W-2*M-10); txt(L[0],M+5,D.y+16.4); } D.y+=h+(A5?6:8); };
  D.signatures=(L,h)=>{ h=h||(A5?20:26); D.place(h+8); const g=8, l=Math.min((W-2*M-g*(L.length-1))/L.length,84), x0=L.length===1?W-M-l:M, pas=L.length===1?0:(W-2*M-l)/(L.length-1); L.forEach((t,i)=>{ const x=x0+i*pas; pol1(false,A5?7.6:8.4,GRIS); txt(t,x,D.y); doc.setDrawColor(...FILET); doc.setLineWidth(.3); doc.rect(x,D.y+2.4,l,h-3); doc.setLineWidth(.2); }); D.y+=h+5; };
  D.fin=function(op){
    op=op||{}; const n=doc.internal.getNumberOfPages();
    for(let i=op.couverture?p0+1:p0;i<=n;i++){ doc.setPage(i); const y=H-(A5?11:12.5);
      if(i>p0){ marque(M,A5?10:12,A5?9:10.5); pol1(false,A5?7:8,GRIS); txt([o.titre,o.ref].filter(Boolean).join(" · "),W-M,A5?10:12,{ align:"right" }); filet(A5?14:16.5); }
      filet(y-(A5?3.4:4)); pol1(false,A5?6.2:7,GRIS); txt(legal(c),M,y); const pg=n>p0?"Page "+(i-p0+1)+" sur "+(n-p0+1):""; txt(["Édité le "+auj()+(c.par&&!o.public?" par "+c.par:""),A5?"":pg].filter(Boolean).join(" · "),W-M,A5?y+3.4:y,{ align:"right" }); if(A5&&pg) txt(pg,W-M,y,{ align:"right" }); }
    doc.setProperties({ title:[o.titre,o.ref].filter(Boolean).join(" "), author:c.nom, creator:"DISTRIVIA" }); return doc;
  };
  if(!o.sansEntete) entete(); D.entete=entete;
  return D;
};
/* en-tête et pied seuls, pour un document encore dessiné à la main */
DOC.nomSociete=()=>cfg().nom;

/* =====================================================================  EXCEL  =====================================================================
   Classeur écrit directement (aucune bibliothèque, donc aussi sans réseau) : vraies dates, vrais nombres, titres figés, filtres, totaux recalculés
   selon le filtre, impression A4 sur une page de large. */
const X=s=>String(s==null?"":s).replace(/[\u0000-\u0008\u000b\u000c\u000e-\u001f\ufffe\uffff]/g,"").replace(/[\ud800-\udbff](?![\udc00-\udfff])|(?<![\ud800-\udbff])[\udc00-\udfff]/g,"").replace(/&/g,"&amp;").replace(/</g,"&lt;").replace(/>/g,"&gt;").replace(/"/g,"&quot;");
const col=i=>{ let s=""; i++; while(i){ const r=(i-1)%26; s=String.fromCharCode(65+r)+s; i=(i-1-r)/26; } return s; };
const serie=d=>{ const x=/^(\d{4})-(\d{2})-(\d{2})(?:[ T](\d{2}):(\d{2}))?/.exec(d||""); return x ? Date.UTC(+x[1],x[2]-1,+x[3])/864e5+25569+(x[4]?(+x[4]*60+ +x[5])/1440:0) : null; };
/* styles : numéro de la cellule dans cellXfs */
const FMT={ texte:0, date:1, montant:2, nombre:3, pct:4, decimal:5, dateheure:6 };
function stylesXML(){
  const f=(b,s,c)=>`<font>${b?"<b/>":""}<sz val="${s}"/><color rgb="FF${c}"/><name val="Calibri"/><family val="2"/></font>`;
  const fonts=[f(0,11,"1A202B"),f(1,18,"0F2A4A"),f(1,14,"0F2A4A"),f(0,10,"70726E"),f(1,11,"FFFFFF"),f(1,11,"0F2A4A")];
  const fill=c=>`<fill><patternFill patternType="solid"><fgColor rgb="FF${c}"/><bgColor indexed="64"/></patternFill></fill>`;
  const bord=(b,h)=>`<border><left/><right/>${h?`<top style="medium"><color rgb="FF${h}"/></top>`:"<top/>"}${b?`<bottom style="${b[0]}"><color rgb="FF${b[1]}"/></bottom>`:"<bottom/>"}<diagonal/></border>`;
  const num=[0,168,164,164,165,166,167];
  const xf=(n,p,r,b,al)=>`<xf numFmtId="${n}" fontId="${p}" fillId="${r}" borderId="${b}" xfId="0" applyNumberFormat="1" applyFont="1" applyFill="1" applyBorder="1" applyAlignment="1">${al}</xf>`;
  const al=(h,w)=>`<alignment${h?` horizontal="${h}"`:""} vertical="${w?"top":"center"}"${h&&h!=="center"?' indent="1"':""}${w?' wrapText="1"':""}/>`, H=i=>i===0?"left":i===1||i===6?"center":"right";
  const L=[xf(0,0,0,0,al())];                                                      // 0 vide
  num.forEach((n,i)=>L.push(xf(n,0,0,1,al(H(i),i===0))));                           // 1-7 cellules
  num.forEach((n,i)=>L.push(xf(n,5,3,2,al(H(i)))));                                // 8-14 totaux
  L.push(xf(0,1,0,0,al()),xf(0,2,0,0,al()),xf(0,3,0,0,al()),xf(0,0,0,3,al()));     // 15 marque, 16 titre, 17 sous-titre, 18 filet
  L.push(xf(0,4,2,0,al("left",true).replace("top","center")),xf(0,4,2,0,al("right",true).replace("top","center")),xf(0,4,2,0,al("center",true).replace("top","center")));   // 19-21 en-têtes
  return `<?xml version="1.0" encoding="UTF-8" standalone="yes"?><styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><numFmts count="5"><numFmt numFmtId="168" formatCode="dd/mm/yyyy"/><numFmt numFmtId="164" formatCode="#,##0;[Red]\\-#,##0"/><numFmt numFmtId="165" formatCode="0.0&quot; %&quot;"/><numFmt numFmtId="166" formatCode="#,##0.00;[Red]\\-#,##0.00"/><numFmt numFmtId="167" formatCode="dd/mm/yyyy\\ hh:mm"/></numFmts><fonts count="${fonts.length}">${fonts.join("")}</fonts><fills count="4"><fill><patternFill patternType="none"/></fill><fill><patternFill patternType="gray125"/></fill>${fill("0F2A4A")}${fill("F5F1E8")}</fills><borders count="4">${bord()}${bord(["hair","CFC8B8"])}${bord(null,"0F2A4A")}${bord(["medium","C85E2D"])}</borders><cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs><cellXfs count="${L.length}">${L.join("")}</cellXfs><cellStyles count="1"><cellStyle name="Normal" xfId="0" builtinId="0"/></cellStyles></styleSheet>`;
}
function feuilleXML(f, noms){
  const c=cfg(), C=f.cols.map((k,i)=>{ k={ type:"texte", ...k }; if((k.type==="montant"||k.type==="nombre")&&f.lignes.some(r=>typeof r[i]==="number"&&Math.abs(r[i]-Math.round(r[i]))>1e-9)) k.fin="decimal"; else k.fin=k.type; return k; });
  const n=C.length, T0=5, dern=T0+f.lignes.length, fin=col(n-1), s=(v,st,r)=>v===""||v==null?`<c r="${r}" s="${st}"/>`:`<c r="${r}" s="${st}" t="inlineStr"><is><t xml:space="preserve">${X(v)}</t></is></c>`;
  const lar=C.map(k=>Math.max(...k.t.split(/\s+/).map(m=>m.length))+4);
  const cel=(v,i,r,base)=>{ const k=C[i], ref=col(i)+r; if(v===""||v==null) return `<c r="${ref}" s="${base+FMT[k.fin]}"/>`;
    if(k.type==="date"){ const d=serie(v); if(d!=null){ const h=/\d[ T]\d/.test(v); lar[i]=Math.max(lar[i],h?18:12); return `<c r="${ref}" s="${base+(h?6:1)}"><v>${d}</v></c>`; } }
    else if(k.type!=="texte"&&typeof v==="number"&&isFinite(v)){ lar[i]=Math.max(lar[i],Math.round(Math.abs(v)).toString().length*1.35+(k.fin==="decimal"?6:3)); return `<c r="${ref}" s="${base+FMT[k.fin]}"><v>${v}</v></c>`; }
    lar[i]=Math.max(lar[i],Math.min(String(v).length*1.05+2,46)); return s(v,base,ref); };
  const rows=[`<row r="1" ht="27" customHeight="1">${s(c.nom,15,"A1")}</row>`,`<row r="2" ht="21" customHeight="1">${s(f.titre,16,"A2")}</row>`,`<row r="3" ht="17" customHeight="1">${s(f.sous||"",17,"A3")}</row>`,`<row r="4" ht="6" customHeight="1">${C.map((_,i)=>s("",18,col(i)+4)).join("")}</row>`,
    `<row r="5" ht="32" customHeight="1">${C.map((k,i)=>s(k.t,k.type==="texte"?19:k.type==="date"?21:20,col(i)+5)).join("")}</row>`];
  f.lignes.forEach((r,j)=>rows.push(`<row r="${T0+1+j}">${C.map((_,i)=>cel(r[i],i,T0+1+j,1)).join("")}</row>`));
  if(f.lignes.length&&C.some(k=>k.total)){ const R=dern+1; rows.push(`<row r="${R}" ht="21" customHeight="1">${C.map((k,i)=>{ if(!k.total) return s(i===0?"Total":"",8,col(i)+R); const v=f.lignes.reduce((a,r)=>a+(+r[i]||0),0); lar[i]=Math.max(lar[i],Math.round(Math.abs(v)).toString().length*1.4+4); return `<c r="${col(i)+R}" s="${8+FMT[k.fin]}"><f>SUBTOTAL(109,${col(i)}${T0+1}:${col(i)}${dern})</f><v>${v}</v></c>`; }).join("")}</row>`); }
  else if(!f.lignes.length) rows.push(`<row r="6">${s("Aucune ligne pour cette sélection.",17,"A6")}</row>`);
  const nom="'"+f.nom.replace(/'/g,"''")+"'"; noms.push(`<definedName name="_xlnm.Print_Titles" localSheetId="${f.i}">${X(nom)}!$5:$5</definedName>`); if(f.lignes.length) noms.push(`<definedName name="_xlnm._FilterDatabase" localSheetId="${f.i}" hidden="1">${X(nom)}!$A$5:$${fin}$${dern}</definedName>`);
  const total=lar.reduce((a,b)=>a+b,0);
  return `<?xml version="1.0" encoding="UTF-8" standalone="yes"?><worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetPr><tabColor rgb="FF${f.i?"0F2A4A":"C85E2D"}"/><pageSetUpPr fitToPage="1"/></sheetPr><sheetViews><sheetView showGridLines="0" workbookViewId="0"${f.i?"":' tabSelected="1"'}><pane ySplit="5" topLeftCell="A6" activePane="bottomLeft" state="frozen"/><selection pane="bottomLeft" activeCell="A6" sqref="A6"/></sheetView></sheetViews><sheetFormatPr defaultRowHeight="16"/><cols>${lar.map((l,i)=>`<col min="${i+1}" max="${i+1}" width="${Math.min(C[i].l||l+2,60).toFixed(1)}" customWidth="1"/>`).join("")}</cols><sheetData>${rows.join("")}</sheetData>${f.lignes.length?`<autoFilter ref="A5:${fin}${dern}"/>`:""}<printOptions horizontalCentered="1"/><pageMargins left="0.4" right="0.4" top="0.5" bottom="0.6" header="0.3" footer="0.3"/><pageSetup paperSize="9" orientation="${total>95?"landscape":"portrait"}" fitToWidth="1" fitToHeight="0"/><headerFooter><oddFooter>&amp;L&amp;8${X(legal(c).replace(/&/g,"&&"))}&amp;R&amp;8Page &amp;P sur &amp;N</oddFooter></headerFooter></worksheet>`;
}
const CRC=(()=>{ const t=new Uint32Array(256); for(let i=0;i<256;i++){ let c=i; for(let k=0;k<8;k++) c=c&1?0xEDB88320^(c>>>1):c>>>1; t[i]=c>>>0; } return b=>{ let c=~0; for(let i=0;i<b.length;i++) c=t[(c^b[i])&255]^(c>>>8); return ~c>>>0; }; })();
function zip(F){
  const E=new TextEncoder(), P=[], K=[]; let pos=0; const d=new Date(), h=(d.getHours()<<11)|(d.getMinutes()<<5)|(d.getSeconds()>>1), j=((d.getFullYear()-1980)<<9)|((d.getMonth()+1)<<5)|d.getDate();
  F.forEach(([nom,s])=>{ const N=E.encode(nom), B=E.encode(s), crc=CRC(B), champ=(sig,c)=>{ const v=new DataView(new ArrayBuffer(c?46:30)); let o=0; const u2=x=>{ v.setUint16(o,x,true); o+=2; }, u4=x=>{ v.setUint32(o,x,true); o+=4; }; u4(sig); if(c) u2(20); u2(20); u2(0x800); u2(0); u2(h); u2(j); u4(crc); u4(B.length); u4(B.length); u2(N.length); u2(0); if(c){ u2(0); u2(0); u2(0); u4(0); u4(pos); } return new Uint8Array(v.buffer); };
    K.push(champ(0x02014b50,true),N); P.push(champ(0x04034b50,false),N,B); pos+=30+N.length+B.length; });
  const t=K.reduce((a,b)=>a+b.length,0), v=new DataView(new ArrayBuffer(22)); v.setUint32(0,0x06054b50,true); v.setUint16(8,F.length,true); v.setUint16(10,F.length,true); v.setUint32(12,t,true); v.setUint32(16,pos,true);
  return new Blob([...P,...K,new Uint8Array(v.buffer)],{ type:"application/vnd.openxmlformats-officedocument.spreadsheetml.sheet" });
}
DOC.classeur=function(o){
  const vus=new Set(), noms=[], R="http://schemas.openxmlformats.org/officeDocument/2006/relationships", tete='<?xml version="1.0" encoding="UTF-8" standalone="yes"?>';
  const F=o.feuilles.map((f,i)=>{ const b=String(f.nom||"Feuille").replace(/[\\\/?*\[\]:]/g," ").replace(/^'+|'+$/g,"").trim().slice(0,31)||"Feuille"; let k=b, j=2; while(vus.has(k.toLowerCase())) k=b.slice(0,27)+" "+(j++); vus.add(k.toLowerCase()); return { ...f, nom:k, i }; });
  const S=F.map(f=>feuilleXML(f,noms)), c=cfg();
  return zip([["[Content_Types].xml",`${tete}<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>${F.map(f=>`<Override PartName="/xl/worksheets/sheet${f.i+1}.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>`).join("")}<Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/><Override PartName="/docProps/core.xml" ContentType="application/vnd.openxmlformats-package.core-properties+xml"/></Types>`],
    ["_rels/.rels",`${tete}<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="${R}/officeDocument" Target="xl/workbook.xml"/><Relationship Id="rId2" Type="http://schemas.openxmlformats.org/package/2006/relationships/metadata/core-properties" Target="docProps/core.xml"/></Relationships>`],
    ["docProps/core.xml",`${tete}<cp:coreProperties xmlns:cp="http://schemas.openxmlformats.org/package/2006/metadata/core-properties" xmlns:dc="http://purl.org/dc/elements/1.1/" xmlns:dcterms="http://purl.org/dc/terms/" xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"><dc:title>${X(F[0].titre)}</dc:title><dc:creator>${X(c.nom)}</dc:creator><dcterms:created xsi:type="dcterms:W3CDTF">${new Date().toISOString().slice(0,19)}Z</dcterms:created></cp:coreProperties>`],
    ["xl/workbook.xml",`${tete}<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" xmlns:r="${R}"><bookViews><workbookView xWindow="0" yWindow="0" windowWidth="24000" windowHeight="12000"/></bookViews><sheets>${F.map(f=>`<sheet name="${X(f.nom)}" sheetId="${f.i+1}" r:id="rId${f.i+1}"/>`).join("")}</sheets><definedNames>${noms.join("")}</definedNames><calcPr calcId="0" fullCalcOnLoad="1"/></workbook>`],
    ["xl/_rels/workbook.xml.rels",`${tete}<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">${F.map(f=>`<Relationship Id="rId${f.i+1}" Type="${R}/worksheet" Target="worksheets/sheet${f.i+1}.xml"/>`).join("")}<Relationship Id="rId${F.length+1}" Type="${R}/styles" Target="styles.xml"/></Relationships>`],
    ["xl/styles.xml",stylesXML()], ...S.map((s,i)=>["xl/worksheets/sheet"+(i+1)+".xml",s])]);
};
DOC.excel=o=>DOC.telecharger(o.fichier, DOC.classeur(o));
/* « 128 lignes · édité le 30/12/2026 par Ablaye » */
DOC.sous=(...m)=>{ const c=cfg(); return [...m,"édité le "+auj()+(c.par?" par "+c.par:"")].filter(Boolean).join(" · "); };

/* =====================================================================  PAPIER (impression directe)  ===================================================================== */
const H=s=>String(s==null?"":s).replace(/&/g,"&amp;").replace(/</g,"&lt;").replace(/>/g,"&gt;").replace(/"/g,"&quot;");
const CSS=`.dp{font-family:Figtree,Arial,sans-serif;color:#1A202B;font-size:13px;line-height:1.45;max-width:720px;margin:0 auto;-webkit-print-color-adjust:exact;print-color-adjust:exact;font-variant-numeric:tabular-nums}.dp.et{max-width:440px;font-size:12px}
.dp .dp-h{display:flex;justify-content:space-between;gap:16px;border-bottom:2px solid #C85E2D;padding-bottom:12px}.dp .dp-m{font:700 24px Montserrat,Arial,sans-serif;letter-spacing:.09em;color:#0F2A4A;line-height:1}.dp.et .dp-m{font-size:18px}.dp .dp-m i{display:block;width:42%;height:2.5px;background:#C85E2D;margin:5px 0 6px}.dp .dp-m small{display:block;font:400 8px Figtree,Arial,sans-serif;letter-spacing:.24em;color:#70726E}
.dp .dp-c{text-align:right;font-size:10.5px;color:#3E4856}.dp.et .dp-c{font-size:9px}.dp .dp-t{display:flex;justify-content:space-between;align-items:baseline;gap:12px;margin:16px 0 2px}.dp .dp-t b{font-size:21px;color:#0F2A4A}.dp.et .dp-t b{font-size:16px}.dp .dp-t span{font-size:15px;font-weight:700;color:#AD4F1D;white-space:nowrap}.dp .dp-s{color:#70726E;font-size:12px}
.dp .dp-p{display:flex;justify-content:space-between;gap:20px;margin:16px 0}.dp .dp-p small,.dp dt{color:#70726E;font-size:11.5px}.dp .dp-p strong{display:block;font-size:15px}.dp dl{margin:0;display:grid;grid-template-columns:auto auto;gap:2px 16px;align-content:start}.dp dd{margin:0;text-align:right;font-weight:600}
.dp table{width:100%;border-collapse:collapse;margin:12px 0}.dp thead{display:table-header-group}.dp tr{break-inside:avoid}.dp th{background:#0F2A4A!important;color:#fff!important;text-align:left;font-size:11.5px;font-weight:600;padding:7px 8px;text-transform:none;letter-spacing:0;border:0!important;height:auto!important}.dp td{padding:6px 8px;border-bottom:1px solid #DED9CE;vertical-align:top;color:inherit;background:none;height:auto!important}.dp .n{text-align:right;white-space:nowrap}.dp td .muted{color:#70726E;font-size:11px}
.dp .dp-x{margin:0 0 0 auto;width:300px;break-inside:avoid}.dp.et .dp-x{width:240px}.dp .dp-x div{display:flex;justify-content:space-between;padding:3px 10px}.dp .dp-x .f{background:#0F2A4A;color:#fff;font-weight:700;font-size:15px;padding:8px 10px;margin:4px 0}.dp .v{color:#2E6B3E;font-weight:600}.dp .r{color:#A33B3B;font-weight:600}.dp .o{color:#AD4F1D;font-weight:700}
.dp .dp-e{display:flex;justify-content:space-between;align-items:center;gap:12px;background:#F8F5EE;border-left:4px solid #0F2A4A;padding:12px 14px;margin:14px 0}.dp .dp-e b{font-size:23px;color:#0F2A4A;white-space:nowrap}.dp .dp-n{margin-top:14px;font-size:11.5px;color:#3E4856;break-inside:avoid}.dp .dp-g{display:flex;gap:24px;margin-top:22px;break-inside:avoid;font-size:11px;color:#70726E}.dp .dp-g div{flex:1}.dp .dp-g i{display:block;height:64px;border:1px solid #DED9CE;margin-top:5px}.dp .dp-f{margin-top:20px;border-top:1px solid #DED9CE;padding-top:7px;font-size:9.5px;color:#70726E;display:flex;justify-content:space-between;gap:12px}`;
DOC.page=function(o){ const c=cfg(), L=[[c.adresse,c.site].filter(Boolean).join(" · "),c.tel,c.mail,[c.ninea?"NINEA "+c.ninea:"",c.rccm?"RCCM "+c.rccm:""].filter(Boolean).join(" · ")].filter(Boolean);
  return `<style>${CSS}@page{size:${o.etroit?"A5":"A4"};margin:12mm}</style><div class="dp${o.etroit?" et":""}"><div class="dp-h"><div class="dp-m">${H(c.nom)}<i></i><small>${H(c.ligne)}</small></div><div class="dp-c">${L.map(H).join("<br>")}</div></div>
  <div class="dp-t"><b>${H(o.titre)}</b>${o.ref?`<span>${H(o.ref)}</span>`:""}</div>${o.sous?`<div class="dp-s">${H(o.sous)}</div>`:""}${o.corps}<div class="dp-f"><span>${H(legal(c))}</span><span>Édité le ${auj()}</span></div></div>`; };
/* morceaux de page : déjà échappés par l'appelant quand ils contiennent du HTML */
DOC.h={ dl:L=>`<dl>${L.filter(r=>r&&r[1]!==""&&r[1]!=null).map(([k,v])=>`<dt>${H(k)}</dt><dd>${H(v)}</dd>`).join("")}</dl>`, totaux:L=>`<div class="dp-x">${L.filter(Boolean).map(([k,v,cl])=>`<div class="${cl||""}"><span>${H(k)}</span><span>${H(v)}</span></div>`).join("")}</div>`, encadre:(k,v)=>`<div class="dp-e"><span>${H(k)}</span><b>${H(v)}</b></div>`, signatures:L=>`<div class="dp-g">${L.map(t=>`<div>${H(t)}<i></i></div>`).join("")}</div>` };
window.DOC=DOC;
})();
