/* Beispieldaten für alle drei Entwürfe. Alles hier ist erfunden: keine echten
   Drucke, Adressen oder Seriennummern. Dazu das Wenige, was jeder Entwurf
   gleich macht: Ansicht wechseln, hell/dunkel, Icons, Tagesdaten. */
const FARBE = {gruen:["#356b38","Kieferngrün"], weiss:["#f1efe9","Jade-Weiß"], rot:["#c62b27","Scharlachrot"],
  blau:["#1f5fa8","Kobaltblau"], schwarz:["#1c1c1e","Schwarz"], gelb:["#eda81f","Sonnengelb"],
  orange:["#e5662a","Orange"], rosa:["#d49fb3","Sakurarosa"], grau:["#808284","Nardo-Grau"]};
const hex = f => FARBE[f][0], fname = f => FARBE[f][1];

const DRUCKER = [
  {id:"x2d", name:"X2D", zustand:"Druckt", auftrag:"Sechseck-Pflanztopf, zweifarbig", bild:"pflanztopf",
   pct:47, rest:"3h 48m", ende:"19:11", start:"11:59", laeuft:"3h 24m", schicht:113, schichten:240, hoehe:"0,20 mm",
   wechsel:[12,28], tempo:"Standard", kuehlung:80, profil:"0.20mm Standard @BBL X2D",
   temps:[["Düse 1",220,220,300],["Düse 2",151,150,300],["Bett",65,65,120],["Kammer",36,0,65]],
   spulen:[["1","PLA Basic","weiss",62,"620 g"],["2","PLA Basic","schwarz",34,"340 g"],["3","PLA Matte","blau",9,"90 g"],["4","PETG Basic","gruen",81,"810 g"]],
   aktiv:"4", feuchte:"21 %", watt:123, heute:"1,39 kWh", bisher:"1,82 €", gesamt:"3,86 €",
   material:"≈ 77 von 164 g", matEur:"1,67 €", energie:"0,48 kWh", stromEur:"0,16 €", zuletzt:["09.11.","3,71 €"],
   duese:"0,4 / 0,4 mm", wlan:"−43 dBm"},
  {id:"p2s", name:"P2S", zustand:"Druckt", auftrag:"Laterne mit Tropfenmuster", bild:"laterne",
   pct:82, rest:"0h 41m", ende:"16:04", start:"12:50", laeuft:"2h 33m", schicht:262, schichten:320, hoehe:"0,20 mm",
   wechsel:[41,52], tempo:"Leise", kuehlung:60, profil:"0.20mm Standard @BBL P2S",
   temps:[["Düse",218,220,300],["Bett",55,55,110],["Kammer",31,0,0]],
   spulen:[["1","PLA Basic","schwarz",71,"710 g"],["2","PLA Basic","gelb",48,"480 g"],["3","PLA Basic","rot",100,"1000 g"],["4","","",0,""]],
   aktiv:"1", feuchte:"18 %", watt:96, heute:"0,62 kWh", bisher:"1,31 €", gesamt:"1,58 €",
   material:"≈ 59 von 72 g", matEur:"1,21 €", energie:"0,29 kWh", stromEur:"0,10 €", zuletzt:null,
   duese:"0,4 mm", wlan:"−51 dBm"}];

// Zustand des laufenden Drucks je Schicht: welche Spulen (für die Schichtsäule)
const SCHICHTFARBEN = s => s < 26 ? ["gruen"] : s < 138 ? ["gruen","weiss"] : ["weiss"];

// Verlauf: Tag, Uhrzeit, Name, Datei, Drucker, Ergebnis, Schichten, Höhe, Dauer, Wh, g, Strom, Material, Gesamt, Farben, Bild, Gruppe
const V = [
 ["21.12.","12:50","Laterne mit Tropfenmuster","laterne_v3_plate_1","P2S","läuft",320,"0,20","2h 33m",290,null,"0,10",null,"0,10",["schwarz","gelb"],"laterne"],
 ["21.12.","11:59","Sechseck-Pflanztopf, zweifarbig","hex_planter_2c_plate_1","X2D","läuft",240,"0,20","3h 24m",478,null,"0,16",null,"0,16",["gruen","weiss"],"pflanztopf"],
 ["21.12.","08:12","Würfelturm für den Spieleabend","turm_boden","X2D","fertig",190,"0,20","2h 51m",456,"108,7","0,17","2,18","2,35",["schwarz","rosa"],"turm","Spieleabend"],
 ["21.12.","00:35","Weihnachtsstern, 7 Zacken","stern_arm_4","X2D","fertig",42,"0,20","4h 29m",688,"96,0","0,25","1,92","2,17",["weiss"],"stern","Weihnachtsstern"],
 ["20.12.","21:15","Weihnachtsstern, 7 Zacken","stern_arm_5","P2S","fertig",42,"0,20","4h 27m",512,"96,0","0,19","1,92","2,11",["weiss"],"stern","Weihnachtsstern"],
 ["20.12.","18:50","Würfelturm für den Spieleabend","turm_deckel","P2S","fertig",96,"0,20","1h 22m",171,"41,3","0,07","0,83","0,90",["schwarz","rosa"],"turm","Spieleabend"],
 ["20.12.","07:58","Weihnachtsstern, 7 Zacken","stern_fuss_a","X2D","fertig",38,"0,20","3h 49m",560,"71,4","0,21","1,43","1,64",["weiss"],"stern","Weihnachtsstern"],
 ["19.12.","22:15","Gedrehte Vase","twisted_vase_large","X2D","fehlgeschlagen",412,"0,16","1h 07m",166,"22,8","0,06","0,46","0,52",["blau"],"vase"],
 ["19.12.","16:20","Gedrehte Vase","twisted_vase_large","X2D","fertig",412,"0,16","5h 38m",834,"118,2","0,31","2,37","2,68",["blau"],"vase"],
 ["18.12.","19:47","Untersetzer Zahnrad, 6er-Set","gear_coaster_x6","P2S","fertig",22,"0,20","2h 48m",359,"85,0","0,13","1,70","1,83",["orange","grau"],"untersetzer"],
 ["18.12.","14:02","Eierbecher","egg_cup_v2","P2S","fertig",122,"0,16","1h 12m",167,"27,0","0,07","0,54","0,61",["gelb","weiss"],"eierbecher"],
 ["17.12.","20:31","Kabelclip Schreibtisch","clip_x12","X2D","fertig",55,"0,20","0h 48m",123,"10,2","0,05","0,21","0,26",["rot"],"clip"],
 ["17.12.","09:14","Sechseck-Pflanztopf, zweifarbig","hex_planter_2c_plate_1","X2D","fertig",240,"0,20","7h 02m",1012,"163,8","0,37","3,34","3,71",["gruen","weiss"],"pflanztopf"],
 ["16.12.","17:40","Halterung Lötkolben mit Ablage und Kabelführung (überarbeitet)","soldering_stand_final_v7_plate_2","P2S","fertig",164,"0,20","3h 16m",377,"74,9","0,14","1,50","1,64",["grau"],""],
].map(a=>({tag:a[0],zeit:a[1],name:a[2],datei:a[3],drucker:a[4],erg:a[5],sch:a[6],lh:a[7],dauer:a[8],wh:a[9],g:a[10],strom:a[11],mat:a[12],ges:a[13],farben:a[14],bild:a[15],gruppe:a[16]}));
const TAGNAME = {"21.12.":"Heute, 21. Dezember","20.12.":"Gestern, 20. Dezember","19.12.":"Samstag, 19. Dezember","18.12.":"Freitag, 18. Dezember","17.12.":"Donnerstag, 17. Dezember","16.12.":"Mittwoch, 16. Dezember"};
const SUMME = {drucke:148, kosten:"213,40 €", energie:"61,8 kWh", filament:"9,12 kg", schnitt:"1,44 €"};

// 90 Tage: je Tag die Farben der Drucke, fest gewürfelt, damit jeder Entwurf dasselbe zeigt
const TAGE = (()=>{ let s = 11; const z = () => (s = (s*16807) % 2147483647) / 2147483647, f = Object.keys(FARBE), out = [];
  for(let i=0;i<90;i++){ const n = z() < .34 ? 0 : 1 + Math.floor(z()*z()*8); out.push(Array.from({length:n},()=>f[Math.floor(z()*f.length)])); }
  out[89] = ["schwarz","gruen","schwarz"]; out[88] = ["schwarz","weiss","weiss","weiss"]; out[87] = ["blau","blau"]; return out; })();
const TAGDATUM = i => { const d = new Date(2026, 11, 21 - (89 - i)); return String(d.getDate()).padStart(2,"0") + "." + String(d.getMonth()+1).padStart(2,"0") + "."; };
// Was heute auf den Druckern lief, in Stunden
const HEUTE = {x2d:[[.58,5.07,"Weihnachtsstern, Arm 4"],[8.2,11.05,"Würfelturm"],[11.98,19.18,"Sechseck-Pflanztopf",1]], p2s:[[0,1.7,"Weihnachtsstern, Arm 5"],[12.83,16.07,"Laterne",1]]};
const JETZT = 15.38;

const I = (()=>{ const p = {
  drucker:'<path d="M5 3h14v18H5z"/><path d="M8 7h8v6H8zM9 17h6"/>', drucke:'<path d="M12 3 3 8l9 5 9-5-9-5z"/><path d="m3 13 9 5 9-5"/>',
  filament:'<circle cx="12" cy="12" r="9"/><circle cx="12" cy="12" r="3"/><path d="M12 3v6M12 15v6"/>',
  werkstatt:'<path d="M14.5 6.5a4 4 0 0 0 5 5L12 19a2.1 2.1 0 0 1-3-3z"/><path d="M14.5 6.5 17 4"/>',
  welt:'<circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3c3 3 3 15 0 18M12 3c-3 3-3 15 0 18"/>',
  zahnrad:'<circle cx="12" cy="12" r="3.2"/><path d="M12 3v3M12 18v3M3 12h3M18 12h3M5.6 5.6l2.2 2.2M16.2 16.2l2.2 2.2M18.4 5.6l-2.2 2.2M7.8 16.2l-2.2 2.2"/>',
  pause:'<path d="M8 5v14M16 5v14"/>', stopp:'<path d="M6 6h12v12H6z"/>', licht:'<path d="M9 18h6M10 22h4M15 14c.2-1 .7-1.7 1.4-2.5A5 5 0 0 0 18 8 6 6 0 0 0 6 8c0 1 .2 2.2 1.5 3.5A4.6 4.6 0 0 1 9 14"/>',
  ok:'<path d="m5 12 5 5 9-10"/>', lupe:'<circle cx="11" cy="11" r="6.5"/><path d="m16 16 5 5"/>', auf:'<path d="m9 6 6 6-6 6"/>', zu:'<path d="m6 9 6 6 6-6"/>',
  weg:'<path d="M6 6l12 12M18 6 6 18"/>', achtung:'<path d="M12 4 21.5 20h-19z"/><path d="M12 10v4.5M12 17.3v.2"/>', uhr:'<circle cx="12" cy="12" r="8.5"/><path d="M12 7.5V12l3 2"/>', raus:'<path d="M8 16 17 7M9 7h8v8"/>', stift:'<path d="M4 20h4L19 9l-4-4L4 16z"/>'};
  return (n, s=18) => `<svg class="ic" width="${s}" height="${s}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${p[n]}</svg>`; })();
const LOGO = s => `<svg width="${s}" height="${s}" viewBox="0 0 32 32" aria-hidden="true"><path d="M16 3 28 9.5 16 16 4 9.5z" fill="#e8402a"/><path d="M4 9.5 16 16v13L4 22.5z" fill="#d9d9d6"/><path d="M28 9.5 16 16v13l12-6.500z" fill="#77787a"/></svg>`;
const bild = n => n ? `<img src="bilder/${n}.jpg" alt="">` : `<span class="keinbild">${I("drucke",20)}</span>`;

/* Ansicht über den Anker, hell/dunkel über den Knopf in der Entwurfsleiste */
function start(entwurf, dunkelZuerst){
  const l = document.createElement("div"); l.className = "ebar";
  l.innerHTML = `<b>Entwurf</b>` + [["leitstand","A Leitstand"],["werkbank","B Werkbank"],["schichtbuch","C Schichtbuch"]].map(([f,n])=>
    `<a data-f="${f}"${f===entwurf?' class="on"':""}>${n}</a>`).join("") + `<button type="button">Hell / Dunkel</button>`;
  document.body.append(l);
  const q = new URLSearchParams(location.search), set = t => { document.documentElement.dataset.theme = t; };
  set(q.get("t") || (dunkelZuerst ? "dark" : "light"));
  l.querySelector("button").onclick = () => set(document.documentElement.dataset.theme === "dark" ? "light" : "dark");
  const zeig = () => { const v = ["ueberblick","jetzt","verlauf"].includes(location.hash.slice(1)) ? location.hash.slice(1) : "ueberblick";
    document.querySelectorAll("[data-view]").forEach(e => e.hidden = e.dataset.view !== v);
    document.querySelectorAll("a[href^='#']").forEach(a => a.classList.toggle("on", a.getAttribute("href") === "#"+v || (a.dataset.auch||"").split(" ").includes(v)));
    l.querySelectorAll("a").forEach(a => a.href = a.dataset.f + ".html#" + v); scrollTo(0,0); };
  addEventListener("hashchange", zeig); zeig();
  document.querySelectorAll("nav a:not([href])").forEach(a => a.title = "in diesem Entwurf nicht gebaut");
  const st = document.createElement("style"); st.textContent = `.ebar{position:fixed;z-index:99;left:50%;bottom:14px;transform:translateX(-50%);display:flex;align-items:center;gap:4px;
    padding:5px 6px 5px 14px;background:#111;color:#bbb;border-radius:8px;font:500 13px/1 system-ui,sans-serif;box-shadow:0 6px 20px rgb(0 0 0/.3);white-space:nowrap}
    .ebar b{color:#fff;margin-right:6px}.ebar a,.ebar button{color:#ccc;background:none;border:0;font:inherit;text-decoration:none;padding:8px 10px;border-radius:5px;cursor:pointer}
    .ebar a:hover,.ebar button:hover{background:#2a2a2a;color:#fff}.ebar a.on{background:#fff;color:#111}[hidden]{display:none!important}main{padding-bottom:72px!important}`; document.head.append(st);
}
