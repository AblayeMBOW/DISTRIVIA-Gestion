/* DISTRIVIA Workspace — dessins (24/12/2026).
   Illustrations de produits reprises du Portail (objet ART), plus celles propres à l'équipe :
   camion, lettre, scènes de l'accueil et de la connexion. Aucune image à télécharger. */
const ART = (function(){
  const sansAccent=s=>String(s||"").normalize("NFD").replace(/[\u0300-\u036f]/g,"").toLowerCase();
  const K="#CFA271",Kd="#AD7F4C",Kl="#E3C49C",C="#F6EFE2",Cd="#DFD1BB",W="#FFFFFF",Wd="#D5DDE6",N="#1D456F",Nd="#0F2A4A",T="#C4622D",Td="#96451A",G="#5F8F62",Gd="#3F6B46",S="#CBD3DB",Sd="#9BA7B4",B="#A9C5DF",Bd="#6E97BE";
  const p=(d,f,x)=>`<path d="${d}" fill="${f}"${x||""}/>`, r=(x,y,w,h,f,q)=>`<rect x="${x}" y="${y}" width="${w}" height="${h}" rx="${q||0}" fill="${f}"/>`,
    e=(x,y,a,b,f)=>`<ellipse cx="${x}" cy="${y}" rx="${a}" ry="${b}" fill="${f}"/>`, l=(d,c,w)=>`<path d="${d}" fill="none" stroke="${c}" stroke-width="${w||2}" stroke-linecap="round" stroke-linejoin="round"/>`;
  const cup=(a,b,band,bandd)=>p("M37 35H83L77 101Q60 106 43 101Z",a)+p("M67 35H83L77 101Q72 102.8 66 103.6Z",b)+(band?p("M39 55H81L78.8 81H41.3Z",band)+p("M67 55H81L78.8 81H66.8Z",bandd):"")+r(34,29,52,8,a,4)+r(66,29,20,8,b,4);
  const bag=(a,b)=>l("M48 36V27Q48 18 60 18T72 27V36",b,3.5)+p("M34 35H86V103H34Z",a)+p("M70 35H86V103H70Z",b)+p("M34 35H86V41H34Z",Kl);
  const roll=(x,y,w,h,a,b)=>r(x,y,w,h,a)+e(x+w/2,y+h,w/2,w/7,a)+p(`M${x+w*.66} ${y}H${x+w}V${y+h}Q${x+w} ${y+h+w/9} ${x+w*.66} ${y+h+w/7.6}Z`,b)+e(x+w/2,y,w/2,w/7,W)+e(x+w/2,y,w/6,w/20,Sd);
  const box=(a,b,c)=>p("M60 34 98 48V88L60 104 22 88V48Z",a)+p("M60 62 98 48V88L60 104Z",b)+p("M60 34 98 48 60 62 22 48Z",c);
  const pack=(a,b,lab)=>r(28,44,64,56,a,4)+p("M74 44H88Q92 44 92 48V96Q92 100 88 100H74Z",b)+(lab||"");
  const glove=(a,b)=>p("M44 104V74L33 58Q30 52 35 50T44 54L48 60V30Q48 25 52 25T56 30V52V24Q56 19 60 19T64 24V52V27Q64 22 68 22T72 27V54V35Q72 31 76 31T80 35V72Q80 80 75 86V104Z",a)+p("M66 58 72 54V35Q72 31 76 31T80 35V72Q80 80 75 86V104H64Z",b)+r(42,96,35,8,b,3);
  const fork=(x,a)=>p(`M${x-7} 24V44Q${x-7} 52 ${x-3} 54V100Q${x} 104 ${x+3} 100V54Q${x+7} 52 ${x+7} 44V24H${x+4}V42H${x+1.5}V24H${x-1.5}V42H${x-4}V24Z`,a);
  const knife=(x,a)=>p(`M${x-4} 100Q${x} 104 ${x+3} 100V62H${x+6}V34Q${x+5} 24 ${x-4} 22Z`,a);
  const spoon=(x,a,b)=>e(x,37,9,14,a)+e(x+1,37,5.5,9.5,b)+r(x-2.6,48,5.2,54,a,2.6);
  const plate=(a,b,c)=>e(60,66,44,30,b)+e(60,62,44,30,a)+e(60,62,31,20,b)+e(60,64,29,18,c);
  const flask=(a,b,cap,lab)=>r(52,20,16,12,cap,2)+p("M50 32H70Q82 36 82 50V98Q82 104 76 104H44Q38 104 38 98V50Q38 36 50 32Z",a)+p("M68 32H70Q82 36 82 50V98Q82 104 76 104H68Z",b)+r(38,60,44,26,lab,0);
  const D={
    gobelet:cup(C,Cd,T,Td), gobeletkraft:cup(K,Kd,G,Gd), gobeletclair:cup("#DCE9F4",B,"",""),
    couvercle:e(60,80,40,13,Sd)+e(60,75,40,13,W)+p("M34 72 40 54H80L86 72Q60 86 34 72Z",W)+p("M68 54H80L86 72Q78 77 68 78.4Z",Wd)+e(60,54,20,6,Wd)+e(68,54,4,1.6,Nd),
    assiette:plate(W,Wd,"#EEF2F6"), assiettekraft:plate(Kl,K,"#EBD3B2"),
    barquette:p("M18 50H102L90 92H30Z",S)+p("M74 50H102L90 92H72Z",Sd)+l("M38 58 42 84M50 58 52 84M62 58V84M80 58 77 84",W,1.6)+r(14,43,92,9,S,3)+r(14,43,92,4,W,2),
    barquetteclair:p("M20 54H100L90 94H30Z",B)+p("M74 54H100L90 94H72Z",Bd)+r(15,47,90,8,"#DCE9F4",3)+p("M24 47 30 34H90L96 47Z","#EAF2F9"),
    boite:p("M24 52H96L88 100H32Z",K)+p("M70 52H96L88 100H68Z",Kd)+p("M24 52 34 32H86L96 52Z",Kl)+p("M44 32H76L72 46H48Z",K)+r(54,41,12,4,Kd,2),
    bol:p("M20 50H100Q98 96 72 100H48Q22 96 20 50Z",W)+p("M70 50H100Q98 96 72 100H66Q70 74 70 50Z",Wd)+e(60,50,40,11,Wd)+e(60,51,35,8.5,T)+l("M44 50Q50 47 56 50T68 50T78 50","#E9A27C",2.4),
    bolkraft:p("M20 50H100Q98 96 72 100H48Q22 96 20 50Z",Kl)+p("M70 50H100Q98 96 72 100H66Q70 74 70 50Z",K)+e(60,50,40,11,K)+e(60,51,35,8.5,"#F1E1C9"),
    couverts:fork(43,Bd)+knife(60,N)+spoon(79,Bd,B), couvertsbois:fork(43,K)+knife(60,Kd)+spoon(79,K,Kl),
    cuillere:`<g transform="rotate(28 60 60)">${spoon(50,Bd,B)}${spoon(72,N,Bd)}</g>`,
    paille:`<g transform="rotate(14 60 60)">${[[38,W,T],[53,W,N],[68,W,G],[83,W,T]].map(([x,a,c])=>r(x-5,18,10,86,a,2)+[24,40,56,72,88].map(y=>p(`M${x-5} ${y+7}L${x+5} ${y}V${y+7}L${x-5} ${y+14}Z`,c)).join("")).join("")}</g>`,
    paillebois:`<g transform="rotate(14 60 60)">${[38,53,68,83].map((x,i)=>r(x-5,18,10,86,i%2?K:Kl,2)+r(x+1,18,4,86,Kd,2)+r(x-5,46+i*6,10,2.4,Kd)).join("")}</g>`,
    sac:bag(K,Kd), sacbrun:p("M36 28 42 24 48 28 54 24 60 28 66 24 72 28 78 24 84 28V104H36Z",K)+p("M70 25.4 72 28 78 24 84 28V104H70Z",Kd)+l("M42 40V94",Kl,2),
    poubelle:roll(32,38,56,54,"#33465C","#1E2D3F")+r(32,56,56,18,T)+p("M69 56H88V74H69Z",Td)+p("M88 90 104 97 96 106 80 98Z","#33465C"),
    papierwc:roll(24,40,50,48,W,Wd)+roll(56,54,44,40,W,Wd), essuie:roll(38,24,44,74,W,Wd)+l("M44 48H60M44 62H60M44 76H60",B,2.4),
    jumbo:roll(24,42,72,46,W,Wd),
    mouchoir:p("M46 50Q50 24 60 34Q72 18 74 50Z",W)+p("M60 34Q72 18 74 50H62Z",Wd)+r(22,50,76,48,N,4)+p("M74 50H94Q98 50 98 54V94Q98 98 94 98H74Z",Nd)+e(60,53,20,4,Nd)+r(32,68,32,5,B,2)+r(32,78,20,5,Bd,2),
    lingette:pack("#DCEBF5",B,r(36,54,30,16,N,3)+r(42,60,18,4,W,2)+l("M42 84H64",Bd,3)),
    savon:l("M60 24H76V30",Sd,5)+r(55,22,10,16,Sd,2)+p("M48 36H72Q84 40 84 54V98Q84 104 78 104H42Q36 104 36 98V54Q36 40 48 36Z","#BFD9C6")+p("M70 36H72Q84 40 84 54V98Q84 104 78 104H70Z","#8FB89B")+r(36,60,48,26,W)+p("M60 64Q68 74 60 81Q52 74 60 64Z",G),
    alcool:flask(W,Wd,T,B)+p("M57 66H63V70H67V76H63V80H57V76H53V70H57Z",W),
    gant:glove(Bd,N), gantclair:glove("#F3E8D2",Cd),
    masque:l("M22 52Q6 62 22 80M98 52Q114 62 98 80",Sd,3)+p("M22 46Q60 34 98 46V82Q60 100 22 82Z",B)+p("M72 40.4Q86 42 98 46V82Q86 88 72 91Z",Bd)+l("M28 56Q60 48 92 56M28 66Q60 62 92 66M28 76Q60 80 92 76",W,2),
    ffp2:l("M26 48Q60 10 94 48M26 82Q60 116 94 82",Sd,2.6)+p("M22 64Q26 38 60 32Q94 38 98 64Q94 90 60 96Q26 90 22 64Z",W)+p("M60 32Q94 38 98 64Q94 90 60 96Z",Wd)+r(48,38,24,5,Sd,2.5),
    charlotte:p("M20 78Q18 34 60 32T100 78Z",B)+p("M70 33Q101 40 100 78H76Q80 52 70 33Z",Bd)+l("M36 74Q36 54 46 42M54 74V38M72 74Q76 54 70 40",W,1.8)+r(18,75,84,11,W,5.5)+r(74,75,28,11,Wd,5.5),
    blouse:p("M44 24H76L98 40 90 60 82 55V104H38V55L30 60 22 40Z",B)+p("M66 24H76L98 40 90 60 82 55V104H66Z",Bd)+p("M50 24H70L60 38Z",N)+l("M60 42V100",W,2),
    chaussure:p("M18 86V62Q18 52 30 52H48Q54 66 78 68T102 86V92H18Z",B)+p("M60 64.6Q68 67 78 68 102 70 102 86V92H60Z",Bd)+r(16,88,88,8,N,4)+r(18,50,32,7,W,3.5),
    seringue:`<g transform="rotate(42 60 60)">${r(57.8,8,4.4,22,Sd)}${r(48,30,24,54,"#E4EEF7",3)}${r(48,48,24,36,B)}${r(64,30,8,54,Bd,3)}${l("M50 42H56M50 52H56M50 62H56M50 72H56",N,1.8)}${r(42,84,36,5,Sd,2)}${r(56,88,8,18,Sd)}${r(48,104,24,5,N,2.5)}</g>`,
    kit:e(60,68,34,26,Wd)+e(60,65,34,26,W)+e(60,65,23,16,"#EEF2F6")+fork(16,T)+knife(101,T),
    nappe:`<g transform="rotate(-14 60 60)">${r(14,46,92,30,T,3)}${r(14,64,92,12,Td,3)}${e(14,61,5,15,Kl)}${e(14,61,2,6,Kd)}</g>${p("M26 74 82 60 98 98 42 106Z","#D98A5F")}${l("M36 80 86 68M41 90 90 79",C,1.8)}`,
    serviette:p("M24 66 66 48 100 64 58 86Z",W)+p("M24 66 58 86V96L24 76Z",Cd)+p("M58 86 100 64V74L58 96Z",Wd)+p("M30 52 68 36 98 50 58 70Z","#E9A27C")+p("M30 52 58 70V77L30 59Z",T)+p("M58 70 98 50V57L58 77Z",Td),
    encre:r(32,34,56,62,N,5)+p("M70 34H83Q88 34 88 39V91Q88 96 83 96H70Z",Nd)+r(40,46,24,28,W,2)+p("M52 50Q60 61 52 67Q44 61 52 50Z",Nd)+r(44,96,18,7,Sd,2)+r(40,27,14,8,Sd,2),
    toner:p("M18 58 32 44H102V72L90 84H18Z","#3A4B60")+p("M90 58 102 44V72L90 84Z","#1E2D3F")+r(18,58,72,26,"#52657B",3)+r(24,76,60,12,T,6)+r(30,63,28,6,W,2),
    papier:p("M22 58 64 42 100 54 58 72Z",W)+p("M22 58 58 72V102L22 86Z","#E8EDF3")+p("M58 72 100 54V84L58 102Z",Wd)+p("M22 66 58 80V94L22 79Z",N)+p("M58 80 100 62V76L58 94Z",Nd),
    usb:`<g transform="rotate(-32 60 60)">${r(76,49,24,22,S,2)}${r(84,53,6,5,Sd)}${r(84,62,6,5,Sd)}${r(20,44,58,32,N,7)}${r(20,62,58,14,Nd,7)}${e(33,60,4.5,4.5,B)}${r(46,57,22,5,T,2.5)}</g>`,
    stylo:`<g transform="rotate(38 60 60)">${[[48,N,Nd],[72,Bd,N]].map(([x,a,b])=>r(x-6,28,12,58,a,3)+r(x+1,28,5,58,b,2)+p(`M${x-6} 86H${x+6}L${x} 104Z`,S)+r(x-4,16,8,13,b,3)+r(x+5,26,3.4,26,S,1.7)).join("")}</g>`,
    bloc:p("M30 28H90V104H30Z",W)+p("M74 28H90V104H74Z",Wd)+r(30,28,60,14,T,2)+l("M38 54H80M38 65H80M38 76H80M38 87H64",B,2.4)+l("M40 22V33M50 22V33M60 22V33M70 22V33M80 22V33",Nd,3),
    chemise:p("M20 42H52L59 34H94V96H20Z",Kd)+p("M28 30H90V80H28Z",W)+p("M20 50H100L94 98H20Z",Kl)+p("M72 50H100L94 98H72Z",K)+r(30,60,26,8,W,2),
    ruban:e(64,82,34,18,Kd)+r(30,58,68,24,K)+e(64,58,34,18,Kl)+e(64,58,20,10,C)+e(64,59,16,7.5,Kd)+p("M30 60V82Q26 92 14 92V82Q24 82 24 60Z",Kl),
    agrafeuse:p("M20 88H98V98H20Z",Nd)+p("M22 80 88 52Q100 52 100 64V74L30 88Z",T)+p("M30 88 100 74V68L26 84Z",Td)+r(24,78,14,12,Sd,2)+e(90,64,4,4,W),
    chaise:r(38,20,42,40,N,8)+p("M66 20H72Q80 20 80 28V52Q80 60 72 60H66Z",Nd)+r(56,58,6,12,Sd)+r(32,66,54,11,Bd,5)+r(70,66,16,11,N,5)+r(56,77,6,15,Sd)+l("M36 98 59 90 82 98M59 90V99",Nd,4)+e(35,101,3.6,3.6,Sd)+e(59,102,3.6,3.6,Sd)+e(83,101,3.6,3.6,Sd),
    table:p("M12 50 30 40H108L90 50Z",Kl)+r(12,50,78,7,K)+p("M90 50 108 40V47L90 57Z",Kd)+r(17,57,5,44,Nd)+r(80,57,5,44,Nd)+r(99,50,4.6,40,N),
    caisson:p("M30 32 42 22H94L82 32Z",S)+r(30,32,52,68,W)+p("M82 32 94 22V90L82 100Z",Sd)+l("M30 53H82M30 75H82",S,2.4)+r(48,40,16,4,N,2)+r(48,62,16,4,N,2)+r(48,85,16,4,N,2)+e(37,103,3.4,3.4,Nd)+e(75,103,3.4,3.4,Nd),
    carton:box(K,Kd,Kl)+p("M41 41 47 38.8 85 52.8V62L79 64.4V55Z",T)
  };
  /* Premier motif reconnu dans le nom (sans accent, en minuscules) */
  const M=[["^couvercle","couvercle"],["kit|vaisselle","kit"],["gobelet.*(plast|pla\\b)|verre","gobeletclair"],["gobelet.*(kraft|bio)","gobeletkraft"],["gobelet|tasse","gobelet"],
    ["assiette.*(canne|bagasse|bambou|kraft)","assiettekraft"],["assiette","assiette"],["bar[qg]uet.*plast","barquetteclair"],["bar[qg]uet","barquette"],["bol.*(canne|kraft|bagasse)","bolkraft"],["\\bbols?\\b|saladier","bol"],
    ["mouchoir","mouchoir"],["bo[iî]tes?\\b.*(kraft|repas|away|burger|pizza)|emballage","boite"],["(couvert|fourchette|couteau).*(bambou|bois)","couvertsbois"],["couvert|fourchette|couteau","couverts"],["cuill","cuillere"],
    ["paille.*(bambou|bois)","paillebois"],["paille","paille"],["poubelle","poubelle"],["sac.*(brun|papier)","sacbrun"],["\\bsacs?\\b|sachet","sac"],["jumbo","jumbo"],["hygienique|toilette","papierwc"],["essuie|bobine|sopalin","essuie"],["lingette","lingette"],
    ["savon|detergent|javel|liquide|desinfect","savon"],["alcool|gel hydro|flacon","alcool"],["gants?.*(latex|vinyl)","gantclair"],["\\bgants?\\b","gant"],["ffp2","ffp2"],["masque","masque"],["charlotte","charlotte"],["blouse|tablier","blouse"],
    ["surchauss|sur-chauss","chaussure"],["seringue","seringue"],["nappe","nappe"],["serviette","serviette"],["toner","toner"],["cartouche|encre","encre"],["rame|ramette|papier a[34]","papier"],["usb|cable","usb"],["stylo|crayon|marqueur","stylo"],
    ["bloc|cahier|carnet","bloc"],["chemise|classeur|dossier","chemise"],["ruban|adhesif|scotch","ruban"],["agraf","agrafeuse"],["chaise|fauteuil","chaise"],["table|bureau \\d","table"],["caisson|tiroir|armoire","caisson"]].map(([m,k])=>[new RegExp(m),k]);
    D.lettre=r(18,40,84,60,W,5)+p("M74 40H97Q102 40 102 45V95Q102 100 97 100H74Z",Wd)+p("M18 45Q18 40 23 40H97Q102 40 102 45L60 76Z",Kl)+l("M20 43 60 74 100 43",Kd,2.4)+e(84,42,13,13,T)+l("M79 42 83 46 90 38",W,3);
  D.camion=p("M4 34H72V88H4Z",W)+p("M54 34H72V88H54Z",Wd)+r(4,66,68,7,T)+p("M72 48H94L112 66V88H72Z",N)+p("M92 88H112V66L94 48H92Z",Nd)+p("M79 54H92L102 66H79Z",B)+r(2,86,112,6,Nd,2)+e(25,92,11,11,"#1E2D3F")+e(25,92,4.6,4.6,S)+e(90,92,11,11,"#1E2D3F")+e(90,92,4.6,4.6,S);
  const kinds=new Map();
  function kind(name){ if(!kinds.has(name)){ const n=sansAccent(name), m=M.find(x=>x[0].test(n)); kinds.set(name, m?m[1]:"carton"); } return kinds.get(name); }
  const draw=k=>`<svg class="art" viewBox="0 0 120 120" aria-hidden="true" focusable="false"><ellipse cx="60" cy="104" rx="40" ry="5" fill="#0F2A4A" opacity=".13"/>${D[k]||D.carton}</svg>`;
  /* Scènes posées sur la barre terracotta de la marque */
  const pose=(k,x,w,base)=>`<svg x="${x}" y="${base-w*103/120}" width="${w}" height="${w}" viewBox="0 0 120 120">${D[k]}</svg>`;
  const caisse=(x,y,w,h,nu)=>`<g transform="translate(${x} ${y})"><rect width="${w}" height="${h}" fill="${K}"/><rect x="${w*.76}" width="${w*.24}" height="${h}" fill="${Kd}"/><rect width="${w}" height="5" fill="${Kl}"/><rect x="${w*.32}" width="${w*.12}" height="${h*.34}" fill="${Kl}"/>${nu?"":`<g transform="translate(${w*.1} ${h*.62})"><text font-family="Montserrat,sans-serif" font-weight="700" font-size="${w*.085}" letter-spacing="${w*.016}" fill="#0F2A4A">DISTRIVIA</text><rect y="${w*.034}" width="${w*.2}" height="${w*.018}" fill="#AD4F1D"/></g>`}</g>`;
  const fourgon=(x,base,w)=>`<g transform="translate(${x} ${base-w*.5}) scale(${w/300})">
    <path d="M0 8Q0 0 8 0H190V122H0Z" fill="${C}"/><path d="M150 0H190V122H150Z" fill="${Cd}"/><rect y="86" width="190" height="12" fill="${T}"/><rect x="150" y="86" width="40" height="12" fill="${Td}"/>
    <text x="22" y="56" font-family="Montserrat,sans-serif" font-weight="700" font-size="19" letter-spacing="3" fill="#0F2A4A">DISTRIVIA</text>
    <path d="M196 26H246Q254 26 258 33L278 70Q292 73 292 86V122H196Z" fill="#2E639A"/><path d="M262 40 278 70Q292 73 292 86V122H268V70Z" fill="#234F7D"/><path d="M208 38H243L260 70H208Z" fill="${B}"/><path d="M226 38H243L260 70H240Z" fill="#DCE9F4"/>
    <rect y="118" width="294" height="9" rx="3" fill="#1D456F"/><rect x="282" y="88" width="10" height="10" rx="2" fill="${Kl}"/>
    <g fill="#081A30"><circle cx="50" cy="126" r="24"/><circle cx="244" cy="126" r="24"/></g><g fill="${S}"><circle cx="50" cy="126" r="10"/><circle cx="244" cy="126" r="10"/></g></g>`;
  function bande(){ const b=150; return `<svg class="scene" viewBox="0 0 470 150" aria-hidden="true" focusable="false">${caisse(20,b-62,88,62)}${caisse(36,b-112,62,50,1)}${pose("gobelet",92,66,b)}${fourgon(158,b,210)}${pose("savon",372,68,b)}${pose("papierwc",414,62,b)}</svg>`; }
  function quai(){ const b=330; return `<svg class="scene" viewBox="0 0 640 330" aria-hidden="true" focusable="false">${caisse(18,b-118,164,118,1)}${caisse(40,b-216,136,98)}${pose("boite",58,96,b-216)}${pose("gobelet",164,112,b)}${fourgon(250,b,300)}${pose("savon",536,104,b)}</svg>`; }
  return { D, kind, draw, bande, quai };
})();
window.ART = ART;
/* Fond pastel attribué à une personne : toujours le même d'un écran à l'autre */
function teinte(nom){ let n=0; for(const c of String(nom||"")) n=(n*31+c.charCodeAt(0))%9973; return "t"+(n%7); }
window.teinte = teinte;
