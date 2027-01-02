/* DISTRIVIA — scènes vivantes (02/01/2027). Même fichier dans Gestion, le Portail et le Workspace.
   Un seul décor, Dakar au fil de la journée : le ciel suit l'heure de l'appareil, les dessins suivent les vrais chiffres
   (cartons à préparer, camions en route, commandes à encaisser). Aucune image à télécharger, rien n'est inventé :
   sans commande, le quai est vide et le camion est garé. */
window.SCENES = (function(){
  const K="#CFA271",Kd="#AD7F4C",Kl="#E3C49C",C="#F6EFE2",Cd="#DFD1BB",W="#FFFFFF",Wd="#D5DDE6",N="#1D456F",Nd="#0F2A4A",T="#C4622D",Td="#96451A",G="#5F8F62",Gd="#3F6B46",S="#CBD3DB",Sd="#9BA7B4",B="#A9C5DF",Bd="#6E97BE";
  const r=(x,y,w,h,f,q)=>`<rect x="${x}" y="${y}" width="${w}" height="${h}" rx="${q||0}" fill="${f}"/>`, p=(d,f)=>`<path d="${d}" fill="${f}"/>`, c=(x,y,a,f)=>`<circle cx="${x}" cy="${y}" r="${a}" fill="${f}"/>`;
  const svg=(cl,w,h,t,x)=>`<svg class="${cl}" viewBox="0 0 ${w} ${h}" aria-hidden="true" focusable="false"${x||""}>${t}</svg>`;
  const moment=h=>{ if(h==null){ const d=new Date(); h=d.getHours()+d.getMinutes()/60; } return h<5.75||h>=19.75 ? "nuit" : h<8 ? "aube" : h<17.5 ? "jour" : "soir"; };
  const salut=h=>{ if(h==null) h=new Date().getHours(); return h>=5&&h<12 ? "Bonjour" : h>=12&&h<18 ? "Bon après-midi" : "Bonsoir"; };

  /* ---------- Décor : astre, nuages, ville. Posé derrière les chiffres, donc peu contrasté ---------- */
  const baobab=(x,b,k,f)=>`<g transform="translate(${x} ${b}) scale(${k})" fill="${f}"><path d="M-9 0Q-5 -22 -8 -38L-22 -52L-19 -54L-6 -45L-10 -66L-6 -66L0 -46L8 -68L12 -66L7 -44L22 -56L24 -53L9 -36Q5 -20 10 0Z"/><ellipse cx="-22" cy="-58" rx="15" ry="8"/><ellipse cx="-7" cy="-70" rx="15" ry="9"/><ellipse cx="11" cy="-72" rx="15" ry="9"/><ellipse cx="25" cy="-60" rx="14" ry="8"/></g>`;
  const mosquee=(x,b,f)=>`<g transform="translate(${x} ${b})" fill="${f}"><rect x="-26" y="-34" width="52" height="34"/><path d="M-17 -34Q-19 -56 0 -64Q19 -56 17 -34Z"/><rect x="-1" y="-72" width="2" height="10"/><rect x="-42" y="-92" width="11" height="92"/><rect x="-44" y="-70" width="15" height="4"/><path d="M-42 -92L-36.5 -108L-31 -92Z"/><rect x="31" y="-92" width="11" height="92"/><rect x="29" y="-70" width="15" height="4"/><path d="M31 -92L36.5 -108L42 -92Z"/></g>`;
  const blocs=(L,b,f)=>L.map(([x,w,h])=>r(x,b-h,w,h,f)).join("");
  const LOIN=[[0,46,58],[46,34,82],[80,52,44],[150,40,70],[190,30,104],[220,48,62],[330,44,76],[374,36,50],[470,40,92],[510,54,58],[640,38,68],[678,30,112],[708,50,54],[820,46,84],[866,34,60],[960,40,98],[1000,52,66],[1100,44,78],[1144,56,48]];
  const PRES=[[18,40,30],[112,56,40],[256,62,34],[430,52,44],[560,70,30],[740,64,42],[900,48,34],[1050,64,44]];
  function decor(m){
    const nuit=m==="nuit", b=200, astre = nuit ? `<g class="sc-astre">${p("M700 30a24 24 0 1 0 20 38a20 20 0 0 1 -20 -38Z","#F6EFE2")}</g>` : `<g class="sc-astre">${c(m==="jour"?720:760,m==="jour"?50:110,m==="jour"?22:30,m==="jour"?"#F7DFA8":"#F4B27C")}${c(m==="jour"?720:760,m==="jour"?50:110,m==="jour"?34:48,m==="jour"?"rgba(247,223,168,.18)":"rgba(244,178,124,.2)")}</g>`;
    const etoiles = nuit ? `<g fill="#fff" class="sc-et">${[[90,30],[210,58],[330,22],[455,46],[590,26],[700,60],[815,30],[905,64],[1095,28],[1160,70],[520,72],[140,80]].map(([x,y],i)=>`<circle cx="${x}" cy="${y}" r="${i%3?1.1:1.7}" opacity="${i%2?.55:.85}"/>`).join("")}</g>` : "";
    const nuage=(x,y,k)=>`<g transform="translate(${x} ${y}) scale(${k})"><path d="M0 18Q2 8 13 9Q18 -2 31 2Q42 -4 49 7Q62 6 64 18Z"/></g>`;
    const nuages = nuit ? "" : `<g class="sc-nu" fill="#fff" opacity="${m==="jour"?.2:.13}">${nuage(560,34,1.1)}${nuage(820,22,.8)}${nuage(300,52,.7)}</g>`;
    const f1=nuit?"#102B4B":m==="jour"?"#1A4673":"#3A3F5C", f2=nuit?"#0A2039":m==="jour"?"#153B63":"#26324F";
    const fen = nuit||m==="soir" ? `<g fill="#F7DFA8" opacity=".75">${[[56,132],[64,150],[198,110],[206,128],[198,146],[480,122],[494,140],[686,104],[694,126],[686,148],[970,116],[984,134],[1112,136],[830,130]].map(([x,y])=>`<rect x="${x}" y="${y}" width="4" height="5"/>`).join("")}</g>` : "";
    return svg("sc-decor",1200,b,astre+etoiles+nuages+blocs(LOIN,b,f1)+fen+mosquee(590,b,f1)+blocs(PRES,b,f2)+baobab(300,b,.8,f2)+baobab(790,b,1,f2)+baobab(1020,b,.7,f2),' preserveAspectRatio="xMaxYMax slice"');
  }

  /* ---------- Objets ---------- */
  const caisse=(x,y,w,h,nu)=>`<g transform="translate(${x} ${y})">${r(0,0,w,h,K)}${r(w*.76,0,w*.24,h,Kd)}${r(0,0,w,Math.max(3,h*.07),Kl)}${r(w*.32,0,w*.12,h*.34,Kl)}${nu?"":`<g transform="translate(${w*.1} ${h*.66})"><text font-family="Montserrat,sans-serif" font-weight="700" font-size="${w*.085}" letter-spacing="${w*.016}" fill="#0F2A4A">DISTRIVIA</text>${r(0,w*.034,w*.2,w*.018,"#AD4F1D")}</g>`}</g>`;
  const fourgon=(x,base,w,roule)=>`<g transform="translate(${x} ${base-w*.5}) scale(${w/300})"><g class="${roule?"sc-roule":""}">
    <path d="M0 8Q0 0 8 0H190V122H0Z" fill="${C}"/><path d="M150 0H190V122H150Z" fill="${Cd}"/>${r(0,86,190,12,T)}${r(150,86,40,12,Td)}
    <text x="22" y="56" font-family="Montserrat,sans-serif" font-weight="700" font-size="19" letter-spacing="3" fill="#0F2A4A">DISTRIVIA</text>
    <path d="M196 26H246Q254 26 258 33L278 70Q292 73 292 86V122H196Z" fill="#2E639A"/><path d="M262 40 278 70Q292 73 292 86V122H268V70Z" fill="#234F7D"/><path d="M208 38H243L260 70H208Z" fill="${B}"/><path d="M226 38H243L260 70H240Z" fill="#DCE9F4"/>${r(0,118,294,9,N,3)}${r(282,88,10,10,Kl,2)}</g>
    <g fill="#081A30"><circle cx="50" cy="126" r="24"/><circle cx="244" cy="126" r="24"/></g>${[50,244].map(a=>`<g class="${roule?"sc-roue":""}" style="transform-origin:${a}px 126px"><circle cx="${a}" cy="126" r="10" fill="${S}"/><path d="M${a} 117V135M${a-9} 126H${a+9}" stroke="#7C8996" stroke-width="2.4"/></g>`).join("")}
    ${roule?`<g class="sc-vent" stroke="#fff" stroke-width="5" stroke-linecap="round" opacity=".55"><path d="M-62 40H-20M-88 70H-26M-54 100H-20"/></g>`:""}</g>`;
  const boutique=(x,b)=>`<g transform="translate(${x} ${b})">${r(0,-92,128,92,C)}${r(100,-92,28,92,Cd)}${r(8,-106,112,18,Nd,2)}<g fill="${Kl}">${r(38,-98,52,2,Kl,1)}</g><path d="M59 -103.5H69L67.6 -91.5H60.4Z" fill="${W}"/>${r(58,-104.5,12,2.6,T,1)}
    ${r(12,-58,58,38,N)}${p("M12 -58H70L40 -20H12Z","#3C6C9C")}${r(82,-58,28,58,N)}${r(86,-54,20,30,B)}${c(104,-22,1.8,Kl)}
    ${[0,1,2,3,4,5,6,7].map(i=>p(`M${-4+i*17} -84H${13+i*17}V-66Q${4.5+i*17} -58 ${-4+i*17} -66Z`,i%2?W:T)).join("")}${r(14,-12,54,4,Kd)}${r(18,-8,4,8,Kd)}${r(60,-8,4,8,Kd)}</g>`;
  const PILES=[[0,0,34,26],[36,0,38,30],[76,0,30,24],[6,26,30,24],[40,30,32,24],[16,50,28,22],[78,24,26,20],[44,54,26,20]];
  const depot=(x,b,n)=>`<g transform="translate(${x} ${b})">${p("M0 -84L76 -108L152 -84V0H0Z","#E9EEF3")}${p("M110 -97.3L152 -84V0H110Z","#C9D4DF")}${p("M-6 -83L76 -111L158 -83V-77L76 -104L-6 -77Z","#2E639A")}<text x="59" y="-77" text-anchor="middle" font-family="Montserrat,sans-serif" font-weight="700" font-size="9" letter-spacing="2" fill="#0F2A4A">DISTRIVIA</text>${r(16,-70,86,70,"#122B47")}${[0,1,2].map(i=>r(16,-70+i*5,86,3.6,Sd)).join("")}
    <g opacity=".5">${r(22,-34,74,2,Bd)}${r(26,-46,16,12,Kd)}${r(46,-48,14,14,Kd)}${r(66,-44,20,10,Kd)}</g>${r(116,-64,26,16,Bd,1)}${r(128,-64,1.6,16,"#fff")}</g>
    <g>${PILES.slice(0,Math.min(n,PILES.length)).map(([a,y,w,h],i)=>`<g class="sc-pose" style="animation-delay:${i*60}ms">${caisse(x+46+a,b-y-h,w,h,1)}</g>`).join("")}</g>`;
  const comptoir=(x,b,n)=>`<g transform="translate(${x} ${b})">${r(0,-44,140,44,K)}${r(104,-44,36,44,Kd)}${r(-5,-50,150,8,Kl,2)}${r(14,-28,44,3,Kd)}${r(14,-18,44,3,Kd)}
    ${p("M22 -50L30 -78H84L92 -50Z",N)}${p("M66 -78H84L92 -50H72Z",Nd)}${r(36,-98,42,24,Nd,3)}${r(40,-94,34,16,"#BFE0C6",1)}${[0,1,2].map(i=>[0,1,2,3].map(j=>r(36+j*9,-71+i*6,6,3.6,i===2&&j===3?T:B,1)).join("")).join("")}
    ${n>0?`${r(102,-58,30,8,Gd,1)}${r(100,-63,30,8,G,1)}${r(103,-68,30,8,"#7FAE83",1)}${c(118,-64,2.6,C)}`:""}</g>`;
  /* Les quatre étapes de la journée */
  const ETAPES={ boutique:n=>boutique(56,130), depot:n=>depot(40,130,n), route:n=>fourgon(28,130,188,n>0), caisse:n=>comptoir(52,130,n) };
  const etape=(k,n)=>svg("sc-et-"+k+" sc-dessin",240,130,ETAPES[k](n),' preserveAspectRatio="xMidYMax meet"');

  /* Camion posé à sa vraie étape sur la route, du dépôt au client */
  function route(fait, total, fini){
    const w=600, b=56, x0=70, x1=w-64, k=Math.max(0,Math.min(1,total>1?(fait-1)/(total-1):0)), x=x0+(x1-x0-64)*k;
    return svg("sc-route",w,72,`<g transform="translate(0 ${b}) scale(.44)">${depot(0,0,3)}</g><g transform="translate(${w-58} ${b}) scale(.44)">${boutique(0,0)}</g>${r(0,b,w,3,"#AD4F1D")}${r(0,b+3,w,13,"#0A2039")}<path d="M10 ${b+9.5}H${w}" stroke="#fff" stroke-opacity=".4" stroke-width="1.6" stroke-dasharray="12 12"/>${fourgon(x,b+3,64,!fini&&fait>=3)}`,' preserveAspectRatio="xMidYMid meet"');
  }
  return { moment, salut, decor, etape, route, caisse, fourgon, depot, boutique, comptoir, svg };
})();
