/* ============================================================
   DISTRIVIA — Alerte en cas de panne : ce qui part de l'appareil
   Fichier identique dans Gestion, le Portail et le Workspace (vérifié par t67_pannes).

   Un petit bloc placé tout en haut de chaque page (window.PANNES) note les erreurs dès la première seconde. Ce fichier, chargé
   sans bloquer l'ouverture, trie ces erreurs, prévient l'utilisateur si son écran est touché, et envoie un rapport à la direction.

   - Envoi direct au serveur, sans le SDK Firebase : c'est peut-être lui qui est en panne.
   - Jamais de donnée saisie, de nom, d'e-mail, de téléphone ni de montant : seulement l'erreur, l'écran et le type d'appareil.
   - Un même problème part une fois par jour et par appareil. Sans réseau, le rapport attend et part plus tard.
   - Écrit en JavaScript ancien (ES5), exprès : un vieux navigateur qui ne comprend pas l'application doit pouvoir le dire.
   Règles Firestore : regles/firestore-v2.5.rules (collection « pannes » : ajout seul, lecture par les administrateurs).
   ============================================================ */
(function(w){
  "use strict";
  var P = w.PANNES; if(!P || P.suite) return;
  var BASE = { projectId:"distrivia-group", apiKey:"AIzaSyCcl7rBRT1jiDwVR30_1dUND9HCKkq8sgg" };
  var JOUR = 86400000, MAX_PAGE = 5, MAX_JOUR = 20, MAX_FILE = 20, MAX_ESSAIS = 8;
  var CLE = "distrivia-pannes-", FILE = CLE+"file-"+P.app, FAITS = CLE+"faits-"+P.app;
  var vus = [], envoyes = 0, enCours = false;

  function lire(k, d){ try{ return JSON.parse(localStorage.getItem(k)) || d; }catch(e){ return d; } }
  function garder(k, v){ try{ localStorage.setItem(k, JSON.stringify(v)); }catch(e){} }
  function hasard(n){ var s="", i; for(i=0;i<n;i++) s+="abcdefghijklmnopqrstuvwxyz0123456789".charAt(Math.floor(Math.random()*36)); return s; }
  function poste(){ var p=lire(CLE+"poste", ""); if(!p){ p=hasard(10); garder(CLE+"poste", p); } return p; }
  function empreinte(s){ var a=0x811c9dc5, b=0x1b873593, i; for(i=0;i<s.length;i++){ a=Math.imul(a^s.charCodeAt(i), 16777619); b=Math.imul(b^s.charCodeAt(i), 2246822519); }
    return ("0000000"+(a>>>0).toString(16)).slice(-8)+("0000000"+(b>>>0).toString(16)).slice(-8); }

  /* ---------- ce qui ne part jamais ---------- */
  function propre(s, n){
    return String(s==null ? "" : s)
      .replace(/"[^]*"(\.{3})?( is not valid JSON)/g, "…$2")                 // le navigateur cite un bout des données
      .replace(/[^\s"'<>()@]+@[^\s"'<>()@]+\.[a-z]{2,}/gi, "[e-mail]")
      .replace(/(https?:\/\/[^\s?#)]+)[?#][^\s):]*/g, "$1")
      .replace(/\+?\d(?:[\s.\u00a0\u202f-]?\d){5,}/g, "[n]")
      .slice(0, n);
  }
  function pile(e){
    var l = String((e && e.stack) || "").split("\n"), out = [], i;
    for(i=0;i<l.length && out.length<8;i++) if(/:\d+(:\d+)?\)?\s*$/.test(l[i])) out.push(propre(l[i].replace(location.origin, "").replace(/^\s+/, ""), 160));
    return out.join("\n").slice(0, 1200);
  }
  /* ---------- bruit : ni l'application ni l'utilisateur n'ont de problème ---------- */
  var RESEAU = /^(auth\/network|(functions\/)?(unavailable|timeout|cancelled|deadline-exceeded))/, PAS_NOUS = /(chrome|moz|safari-web|safari)-extension:|webkit\.messageHandlers|_AutofillCallbackHandler|Java object is gone|Java bridge/;
  function bruit(err, msg, p){
    var code = String((err && err.code) || ""), nom = String((err && err.name) || "");
    return !msg || /^Script error\.?$/.test(msg) || /ResizeObserver loop/.test(msg) || PAS_NOUS.test(msg+p) || RESEAU.test(code)
      || nom==="AbortError" || nom==="NotAllowedError" || /Failed to fetch|NetworkError|Load failed|network error|client is offline/i.test(msg);
  }
  function appareil(){
    var u = navigator.userAgent || "", m, n = [["Edg","Edge"],["OPR","Opera"],["SamsungBrowser","Samsung Internet"],["Firefox","Firefox"],["CriOS","Chrome"],["Chrome","Chrome"],["Version","Safari"]], i;
    var t = /iPhone/.test(u) ? "iPhone" : /iPad/.test(u) ? "iPad" : /Android/.test(u) ? (/Mobile/.test(u) ? "Téléphone Android" : "Tablette Android") : /Windows/.test(u) ? "Ordinateur Windows" : /Macintosh/.test(u) ? "Mac" : "Autre appareil";
    for(i=0;i<n.length;i++) if((m = new RegExp(n[i][0]+"/(\\d+)").exec(u))) return t+", "+n[i][1]+" "+m[1];
    return t;
  }
  function version(){                                                          // celle du service worker, lue dans le nom de son cache
    try{ return caches.keys().then(function(k){ k=k.filter(function(x){ return x.indexOf("distrivia-"+P.app+"-20")===0; }).sort(); return k.length ? k[k.length-1].slice(P.app.length+11) : ""; })["catch"](function(){ return ""; }); }
    catch(e){ return Promise.resolve(""); }
  }
  function vide(){ var r=document.getElementById(P.racine); return !!r && !r.querySelector("[data-attente]") && (r.innerText||"").replace(/\s/g,"").length<3 && !r.querySelector("img,canvas,svg"); }
  function attente(){ var r=document.getElementById(P.racine); return !!r && !!r.querySelector("[data-attente]"); }

  /* ---------- une erreur notée devient un rapport ---------- */
  function trier(x){
    var e = x[0], genre = x[1], quand = x[2], clic = x[3], precision = x[4], err = e, msg, p;
    if(e && e.type==="error" && e.target && e.target!==w && e.target.tagName){   // fichier non reçu
      var src = String(e.target.src || e.target.href || "");
      if(!/^(SCRIPT|LINK)$/.test(e.target.tagName) || !(src.indexOf(location.origin)===0 || /gstatic|cdnjs/.test(src)) || /distrivia-pannes/.test(src)) return null;
      if(navigator.onLine===false) return null;
      genre = "fichier"; err = null; msg = "Fichier non reçu : "+src.replace(location.origin, "").replace(/[?#].*$/, ""); p = "";
    } else {
      if(e && e.type==="unhandledrejection") err = e.reason;
      else if(e && e.type==="error") err = e.error || { message:e.message, stack:"@"+(e.filename||"")+":"+(e.lineno||0)+":"+(e.colno||0) };
      if(err && typeof err==="object"){ if(vus.indexOf(err)>=0) return null; vus.push(err); }
      msg = err && typeof err==="object" ? ((err.name && err.name!=="Error" ? err.name+" : " : "")+(err.message || err.code || "Erreur sans message")) : String(err==null ? "" : err);
      if(err && err.code && msg.indexOf(err.code)<0) msg += " ("+err.code+")";
      p = pile(err);
      if(genre!=="lenteur" && genre!=="essai" && bruit(err, String((err && err.message) || msg), p)) return null;
    }
    msg = propre(msg, 300);
    if(!genre) genre = attente() ? "ouverture" : clic && quand-clic<3000 ? "action" : "erreur";
    if(genre==="ecran" && attente()) genre = "ouverture";
    var f = /(?:at\s+(?:async\s+)?|^)([\w$.<>]+)\s*[(@]/m.exec(p), ou = f ? f[1] : (p.split("\n")[0]||"").replace(/[:\d]+\)?$/, "");
    var lieu = ""; try{ lieu = P.ecran ? P.ecran() : ""; }catch(x1){}
    var c = {}; try{ c = (P.compte && P.compte()) || {}; }catch(x2){}
    return { genre:genre, msg:msg, pile:p, lieu:propre(precision || lieu, 60), quand:quand, profil:c.profil || "visiteur", uid:c.uid || null,
      sig:empreinte([P.app, genre==="lenteur"||genre==="fichier"||genre==="essai" ? genre : "", msg.replace(/\d+/g, "#"), ou].join("|")) };
  }
  P.suite = function(){
    while(P.q.length){
      (function(x){
        var r = null; try{ r = trier(x); }catch(e){}
        if(!r) return;
        /* court délai : l'écran est-il resté vide ? */
        setTimeout(function(){
          if(r.genre!=="lenteur" && r.genre!=="fichier" && r.genre!=="essai" && vide()) r.genre = "vide";
          var montre = /^(ecran|vide|ouverture|action)$/.test(r.genre) ? avertir(r) : null;
          mettreEnFile(r).then(function(ok){ if(ok && montre) montre(); });
        }, 700);
      })(P.q.shift());
    }
  };
  function mettreEnFile(r){
    var j = Math.floor(Date.now()/JOUR), faits = lire(FAITS, {}), f = faits.j===j ? faits : { j:j, n:0, s:{} };
    if(w.DISTRIVIA_PREPROD) return Promise.resolve(false);                     // pré-production : rien ne part
    if(r.genre!=="essai"){
      if(f.s[r.sig]){ f.s[r.sig]++; garder(FAITS, f); return Promise.resolve(true); }     // déjà signalé aujourd'hui
      if(envoyes>=MAX_PAGE || f.n>=MAX_JOUR) return Promise.resolve(false);
    }
    f.n++; f.s[r.sig] = 1; garder(FAITS, f); envoyes++;
    r.app = P.app; r.poste = poste(); r.appareil = appareil(); r.largeur = Math.round(w.innerWidth||0); r.essais = 0; r.cle = hasard(8);
    return version().then(function(v){
      r.version = String(v).slice(0, 20);
      var file = lire(FILE, []); file.push(r); garder(FILE, file.slice(-MAX_FILE));
      return envoyer(r.cle);
    });
  }

  /* ---------- envoi ---------- */
  function champ(v){ return v===null ? { nullValue:null } : typeof v==="number" ? { integerValue:String(v) } : { stringValue:String(v) }; }
  var CHAMPS = ["app","genre","sig","msg","pile","lieu","version","appareil","largeur","profil","poste","quand"];
  /* Identifiant : « p » (public) puis le jour et une case de 0 à 499 ; « e » (employé connecté). Les règles n'acceptent rien d'autre :
     un visiteur malveillant ne peut pas créer plus de 500 rapports par jour, ni empêcher ceux des employés d'arriver. */
  function poster(r, jeton, uid, employe){
    var b = w.DISTRIVIA_FIREBASE || BASE, j = Math.floor(Date.now()/JOUR), F = { uid:champ(uid) }, racine = "projects/"+b.projectId+"/databases/(default)/documents";
    CHAMPS.forEach(function(k){ F[k] = champ(r[k]); });
    var id = employe ? "e"+j+"-"+r.cle+hasard(4) : "p"+j+"-"+Math.floor(Math.random()*500);
    return fetch((P.serveur || "https://firestore.googleapis.com")+"/v1/"+racine+":commit?key="+encodeURIComponent(b.apiKey), {
      method:"POST", keepalive:true, headers:jeton ? { Authorization:"Bearer "+jeton } : {},
      body:JSON.stringify({ writes:[{ update:{ name:racine+"/pannes/"+id, fields:F }, updateTransforms:[{ fieldPath:"at", setToServerValue:"REQUEST_TIME" }], currentDocument:{ exists:false } }] })
    }).then(function(x){ return x.status; }, function(){ return 0; });
  }
  function tenter(r){
    var c = {}; try{ c = (P.compte && P.compte()) || {}; }catch(e){}
    var J; try{ J = Promise.resolve(P.jeton ? P.jeton() : null)["catch"](function(){ return null; }); }catch(e){ J = Promise.resolve(null); }
    return J.then(function(jeton){
      var uid = jeton && r.uid && c.uid===r.uid ? r.uid : null, employe = !!jeton && c.profil==="employe";
      return poster(r, jeton, uid, employe).then(function(s){
        if(s===409) return poster(r, jeton, uid, employe);                     // case déjà prise : une autre
        if((s===401 || s===403) && jeton) return poster(r, null, null, false); // session refusée : rapport anonyme
        return s;
      });
    });
  }
  function envoyer(cle){
    if(enCours) return new Promise(function(ok){ setTimeout(function(){ ok(envoyer(cle)); }, 600); });
    enCours = true; var bon = !lire(FILE, []).some(function(x){ return x.cle===cle; });
    function suivant(liste){
      if(!liste.length) return Promise.resolve();
      var r = liste[0];
      return tenter(r).then(function(s){
        var file = lire(FILE, []).filter(function(x){ return x.cle!==r.cle; });
        if(s===200){ if(r.cle===cle) bon = true; }
        else if(s!==400){                                                      // refusé pour l'instant ou sans réseau : on garde
          if(s) r.essais++;
          if(r.essais<MAX_ESSAIS && Date.now()-r.quand<7*JOUR) file.push(r);
        }
        garder(FILE, file);
        return s ? suivant(liste.slice(1)) : null;                             // pas de réseau : inutile d'insister
      });
    }
    return suivant(lire(FILE, [])).then(function(){ enCours = false; return bon; }, function(){ enCours = false; return false; });
  }

  /* ---------- l'utilisateur n'est pas laissé devant un écran figé ---------- */
  var TX = {
    fr:{ ecran:"Cet écran a rencontré un problème.", ouverture:"DISTRIVIA n'a pas pu s'ouvrir correctement.", action:"Cette action n'a peut-être pas abouti.", suite:"Rechargez la page pour continuer.", dit:"DISTRIVIA est prévenu.", go:"Recharger", x:"Fermer" },
    en:{ ecran:"This screen ran into a problem.", ouverture:"DISTRIVIA could not open properly.", action:"This action may not have worked.", suite:"Reload the page to continue.", dit:"DISTRIVIA has been notified.", go:"Reload", x:"Close" },
    zh:{ ecran:"此页面出现问题。", ouverture:"DISTRIVIA 未能正常打开。", action:"此操作可能未成功。", suite:"请刷新页面后继续。", dit:"已通知 DISTRIVIA。", go:"刷新", x:"关闭" },
    es:{ ecran:"Esta pantalla ha tenido un problema.", ouverture:"DISTRIVIA no se ha podido abrir correctamente.", action:"Es posible que esta acción no se haya completado.", suite:"Recargue la página para continuar.", dit:"DISTRIVIA ha sido avisado.", go:"Recargar", x:"Cerrar" }
  };
  function avertir(r){
    var T = TX.fr; if(P.app==="portail") try{ T = TX[localStorage.getItem("distrivia-lang")] || T; }catch(e){}
    var b = document.getElementById("panne-avis"); if(b) b.parentNode.removeChild(b);
    b = document.createElement("div"); b.id = "panne-avis"; b.setAttribute("role", "alert");
    b.style.cssText = "position:fixed;left:50%;transform:translateX(-50%);bottom:calc(84px + env(safe-area-inset-bottom,0px));z-index:99990;box-sizing:border-box;width:calc(100% - 24px);max-width:460px;padding:14px 16px;border-radius:12px;background:var(--ds-surface,#fff);color:var(--ds-text,#1d2733);border:1px solid var(--ds-border,#d9d9d4);border-left:4px solid var(--ds-danger,#b3261e);box-shadow:0 12px 32px rgba(0,0,0,.22);font-size:14px;line-height:1.45;display:flex;flex-wrap:wrap;gap:10px 12px;align-items:center";
    var t = document.createElement("div"), g = document.createElement("strong"), s = document.createElement("span"), d = document.createElement("span");
    t.style.cssText = "flex:1 1 220px;min-width:0"; g.style.cssText = "display:block;font-weight:600"; g.textContent = T[r.genre==="vide" ? "ecran" : r.genre]; s.textContent = T.suite; t.appendChild(g); t.appendChild(s); t.appendChild(d);
    function bouton(texte, plein, f){ var x=document.createElement("button"); x.type="button"; x.textContent=texte; x.onclick=f;
      x.style.cssText = "min-height:40px;padding:8px 14px;border-radius:8px;font:inherit;font-weight:600;cursor:pointer;"+(plein ? "border:0;background:var(--ds-primary,#0F2A4A);color:var(--ds-on-primary,#fff)" : "border:1px solid var(--ds-border-strong,#8a8a84);background:transparent;color:inherit"); return x; }
    var a = document.createElement("div"); a.style.cssText = "display:flex;gap:8px;flex-wrap:wrap";
    b.appendChild(t); b.appendChild(a); a.appendChild(bouton(T.x, false, function(){ b.parentNode && b.parentNode.removeChild(b); })); a.appendChild(bouton(T.go, true, function(){ location.reload(); }));
    document.body.appendChild(b);
    return function(){ d.textContent = " "+T.dit; };                           // dit seulement quand le rapport est vraiment arrivé
  }

  w.addEventListener("online", function(){ if(lire(FILE, []).length) envoyer(""); });
  setTimeout(function(){ if(lire(FILE, []).length) envoyer(""); }, 6000);       // ce qui attendait d'une visite précédente
  P.suite();
})(window);
