// ---------- MÁX: un cierre al mes desde que hay datos. Se descarga la primera vez que se pide ----------
let perR0=0,MX=null,mxA=false,mxR="T",mxC=[null,null];
async function traeMax(){if(MX)return;try{if(INLINE)MX=INLINE.max;else{const r=await fetch(DAT+"max.json?d="+hoyISO());if(!r.ok)throw 0;MX=await r.json()}}catch(e){MX=null}}
// El mismo valor con su serie larga: los meses cerrados y, al final, el precio de ahora
function mxO(x,todo){const q=MX?.[cl(x)];if(!q)return null;const f=[],c=[],hy=fp(x),ym=hy.slice(0,7);let[a,m]=q.d.split("-").map(Number);for(const p of q.c){const k=`${a}-${String(m).padStart(2,"0")}`;if(k>=ym)break;f.push(k+"-01");c.push(p);if(++m>12){m=1;a++}}
 const u=f.at(-1)?.slice(0,7);x.f.forEach((d,i)=>{const k=d.slice(0,7);if(k>u&&k<ym&&x.c[i]!=null){if(f.at(-1)==k+"-01")c[c.length-1]=x.c[i];else{f.push(k+"-01");c.push(x.c[i])}}});f.push(hy);c.push(px(x));if(c.length<14)return null;
 const n=mxR=="T"||todo?c.length:Math.min(c.length,mxR*12+1);return{...x,mx:1,tot:c.length,f:f.slice(-n),c:c.slice(-n),m:c.slice(-n).map(()=>null),m50:null,opo:null,e:[],niv:{}}}
const mesT=f=>f.slice(5,7)+"/"+f.slice(0,4),mxDe=x=>mxA&&!x.mx?mxO(x):null;
function mxBot(x,q){const h=q?[["5",L("5 años","5 years")],["10",L("10 años","10 years")],["20",L("20 años","20 years")]].filter(([n])=>q.tot>n*12+3):[],t=h.length?[...h,["T",L("Todo","All")]].map(([k,n])=>`<button data-a="mxT" data-m="${k}" aria-pressed="${k==mxR}">${n}</button>`).join(""):"";return t}
function mxPinta(){if($("d").open){if($("ix"))return abreIndice($("ix").dataset.m,1);const x=fila($("re")?.dataset.t);if(x){pintaH(x)}}else if($("g1"))graf($("g1"),coin())}
const segR=()=>`<div class="seg" id="rg">${Object.entries(PER()).map(([r,n])=>`<button data-r="${r}" aria-pressed="${!mxA&&r==perG()}" aria-label="${n[1]}">${n[2]}</button>`).join("")}<button data-a="mxT" class="mxb" aria-pressed="${!!mxA}" aria-label="${L("Todo el histórico","Full history")}">${L("MÁX","MAX")}</button></div><div class="mxr"></div>`;
// Una línea sobre los índices dice en qué periodo están las variaciones, y al tocarla cambia
const linD=()=>`<div class="lpd"><button data-a="irDat" aria-label="${L("Abrir Radar: precios, gráficos y fichas","Open Radar: prices, charts and details")}"><svg class="i" viewBox="0 0 24 24" aria-hidden="true"><path d="M20.500 12a8.500 8.500 0 11-4.250-7.360M16 12a4 4 0 11-2-3.460M12 12l6.500-6.500M12 12h.01"/></svg>Radar</button>${linP()}</div>`;
const linP=()=>`<button class="pe3" data-a="per" aria-label="${L("Periodo: ","Period: ")+PER()[per()][0]+L(". Toca para cambiar",". Tap to change")}">${L("Variación","Change")} <u>${per()=="1D"?L("en el día","on the day"):L("en ","in ")+PER()[per()][1]}</u></button>`;
const botP=(v,n)=>`<button class="per" data-a="per" aria-label="${n||PER()[per()][1]}, ${pc(v,2)}. ${L("Toca para cambiar de periodo","Tap to change period")}"><u>${n||PER()[per()][1]}</u> ${chip(v)}</button>`;
function ponPer(r){mxA=false;S.per=r;guarda();if($("d").open){document.querySelectorAll("#d #rg button").forEach(z=>z.setAttribute("aria-pressed",z.dataset.r==r));if($("ix"))return abreIndice($("ix").dataset.m,1);const x=fila($("re")?.dataset.t);if(x){pintaH(x)}}else{const y=scrollY;pintaHot();scrollTo(0,y)}}
const col=v=>v>0?"up":v<0?"dn":"ig",chip=(v,k=2)=>`<span class="pi ${col(v)}">${pc(v,k)}</span>`;
const hayVivo=()=>D.filas.some(x=>vivo(x.ticker,x.fecha));
function spark(x){const v=S.per?serie(x,S.per):x.c.slice(-60).filter(z=>z!=null),a=Math.min(...v),b=Math.max(...v),n=v.length-1;return`<svg viewBox="0 0 54 26" aria-hidden="true"><path d="${v.map((y,i)=>(i?"L":"M")+(1+52*i/n).toFixed(1)+" "+(24-22*(y-a)/(b-a||1)).toFixed(1)).join("")}" fill="none" stroke="var(--${v[n]>=v[0]?"up":"dn"})" stroke-width="1.8" stroke-linejoin="round"/></svg>`}
const cuando=iso=>new Date(iso).toLocaleString(en()?"en-GB":"es-ES",{timeZone:"Europe/Madrid",day:"2-digit",month:"2-digit",hour:"2-digit",minute:"2-digit"});
const ultimaHora=()=>V&&V.hora>D.gen?V.hora:D.gen;
// Edad de los datos: nunca son en directo, y hay que decirlo
const edad=()=>(Date.now()-new Date(ultimaHora()))/6e4,haceT=m=>m<90?L(`hace ${Math.max(1,Math.round(m))} min`,`${Math.max(1,Math.round(m))} min ago`):m<1440?L(`hace ${Math.round(m/60)} h`,`${Math.round(m/60)} h ago`):L("del ","from ")+cuando(ultimaHora()),
 horaTxt=()=>arranca?L("Actualizando precios…","Updating prices…"):frC()&&(enCri()||vista=="hot"&&hm=="cripto")?`${L("Cripto a las","Crypto at")} ${horaL(new Date(LV.t))}<span> · Kraken</span>`:`${L("Datos","Data")} ${haceT(edad())}${edad()<1440?`<span> · ${L("no en directo","not live")}</span>`:""}`,enHorario=()=>mks().some(m=>{const tz=HM[m][0],q=enTZ(new Date(),tz),t=+q.hour*60+ +q.minute,s=sesB(m,diaTZ(new Date(),tz));return s&&t>=s[0]&&t<s[1]}),
 atrasados=()=>!D.demo&&enHorario()&&edad()>150;
function aviso2(t){const e=$("to");([...document.querySelectorAll("dialog[open]")].at(-1)||document.body).append(e);e.textContent=t;e.hidden=false;clearTimeout(aviso2.t);aviso2.t=setTimeout(()=>e.hidden=true,3500)}
async function miraVersion(){if(INLINE)return;try{const r=await fetch("version.json?t="+Date.now(),{cache:"no-store"});if(r.ok)nueva=(await r.json()).v!=HUELLA}catch(e){}}
// Resúmenes que escribe Claude con una tarea programada y publica en otra rama. Llegan aparte: si fallan, la app sigue igual. Son públicos y no saben nada de tu cartera
let RS=null;const RSK=["global","es","us","uk","de","cripto"],dosT=x=>Array.isArray(x)&&x.length==2&&x.every(z=>typeof z=="string");
const rsOk=r=>r?.v==1&&!isNaN(new Date(r.gen))&&typeof r.datos=="string"&&RSK.every(k=>{const b=r.b?.[k];return b&&dosT(b.t)&&dosT(b.r)&&[b.pq,b.vi].every(v=>Array.isArray(v)&&v.every(z=>dosT(z.x)))&&b.pq.every(z=>Array.isArray(z.fu)&&z.fu.every(f=>dosT(f)&&/^https:\/\//.test(f[1])))});
async function traeRS(){try{let r=INLINE?.resumenes;if(!INLINE){const q=await fetch("https://raw.githubusercontent.com/olongomartin/vigia-ibex/resumenes/resumenes.json?t="+Math.floor(Date.now()/6e4),{cache:"no-store",signal:AbortSignal.timeout?.(8000)});if(!q.ok)throw 0;r=await q.json()}if(rsOk(r))RS=r}catch(e){}
 {const q=vista=="ops"&&$("impl");if(q&&!q.querySelector("details[open]"))q.innerHTML=vImpl()}
 document.querySelectorAll("[data-rs]").forEach(e=>{e.innerHTML=tarRS(e.dataset.rs)})}
const rsH=()=>(Date.now()-new Date(RS.gen))/36e5,rsNom=k=>k=="macro"?L("Macro y geopolítica","Macro and geopolitics"):k=="global"?L("General","Overall"):k=="cripto"?L("Cripto","Crypto"):MK()[k][0];
// ¿Hay una sesión posterior a los datos con los que se escribió? Cripto y general no cierran: ahí cuenta la edad
const rsViejo=k=>{const p=D.mer[k]&&V?.p?.[D.mer[k].indice.t];return p?new Date(p[1]+"T"+p[2])-new Date(RS.datos.slice(0,16))>36e5:rsH()>16};
const rsAv=k=>rsViejo(k)?D.mer[k]?L("Ya hay precios posteriores: este resumen no los tiene en cuenta.","There are newer prices: this summary doesn't include them."):L(`Escrito ${hace(RS.gen)}: puede haber cambiado.`,`Written ${hace(RS.gen)}: things may have changed.`):"";
const hueRS=k=>`<div data-rs="${k}">${tarRS(k)}</div>`;
function tarRS(k){if(!RS||rsH()>168)return D.mer[k]?iaB("mercado"):"";const b=RS.b[k],i=en()?1:0;
 return`<button class="c rsm" data-a="rsm" data-k="${k}"><span class="n"><span aria-hidden="true">✦</span> ${L("Resumen de Claude","Claude's summary")} · ${rsNom(k)} · ${hace(RS.gen)}</span><b>${esc(b.t[i])}</b><span class="rsr">${esc(b.r[i])}</span>${rsViejo(k)?`<span class="n">${D.mer[k]?L("Anterior a los últimos precios.","Older than the latest prices."):rsAv(k)}</span>`:""}<span class="n">${L("Por qué y qué vigilar","Why, and what to watch")} ›</span></button>`}
function abreRS(k){if(!RS)return;const b=RS.b[k],i=en()?1:0,xs=["global","macro",...mks(),"cripto"].filter(q=>RS.b[q]);
 abre(`${volver(L("Volver","Back"))}</div><h1>${L("Resumen del mercado","Market summary")}</h1><div class="f" id="rsf">${xs.map(q=>`<button data-a="rsm" data-k="${q}" aria-pressed="${q==k}">${rsNom(q)}</button>`).join("")}</div>
 <h2 style="margin-top:14px">${esc(b.t[i])}</h2><p>${esc(b.r[i])}</p>${rsViejo(k)?`<div class="av">${rsAv(k)}</div>`:""}
 <h2>${k=="macro"?L("Claves y cómo pueden afectar","Key points and how they may matter"):L("Por qué","Why")}</h2><div class="c rsl">${b.pq.map(z=>`<p>${esc(z.x[i])}<br><span class="n">${z.fu.length?z.fu.map(f=>`<a href="${esc(f[1])}" target="_blank" rel="noopener noreferrer">${esc(f[0])} ↗</a>`).join(" · "):L("Interpretación, sin fuente","Interpretation, no source")}</span></p>`).join("")}</div>
 <h2>${L("Qué vigilar","What to watch")}</h2><div class="c rsl">${b.vi.map(z=>`<p>${z.f?`<b>${fe(z.f)}</b> · `:""}${esc(z.x[i])}</p>`).join("")}</div>
 <button class="iab" data-ia="mercado" data-iat=""><span aria-hidden="true">✦</span>${L("Preguntar más a la IA","Ask the AI more")}</button>
 <p class="n">${L(`Lo escribe Claude solo, dos veces al día de lunes a viernes. Este es del ${cuando(RS.gen)}, con precios de las ${RS.datos.slice(11,16)} (Madrid). Puede equivocarse: comprueba la fuente. No conoce tu cartera ni te dice qué comprar.`,`Claude writes it on its own, twice a day from Monday to Friday. This one is from ${cuando(RS.gen)}, with prices from ${RS.datos.slice(11,16)} (Madrid). It can be wrong: check the source. It doesn't know your portfolio or tell you what to buy.`)}</p>`);
 $("rsf").querySelector("[aria-pressed=true]")?.scrollIntoView({block:"nearest",inline:"center"})}
// Lo último descargado se guarda en el navegador: la app abre con eso al momento y se pone al día por detrás.
// version.json lleva la huella del análisis (g): si no ha cambiado, no se vuelve a descargar
let DH=null,arranca=false;
const caja=()=>"caches"in window?caches.open("vigia:"+new URL("./",location.href).pathname).catch(()=>null):null,urlD=u=>new URL(DAT+u,location.href).href.split("?")[0];
async function deRed(u){const ya=window.PRE?.[u];if(ya)delete PRE[u];const r=await(ya||fetch(DAT+u+"?t="+Date.now(),{cache:"no-store"}));if(!r.ok)throw r.status;
 if(!navigator.serviceWorker?.controller){const c=r.clone();Promise.resolve(caja()).then(q=>q?.put(urlD(u),c)).catch(()=>{})}return r.json()}
// Deshace comprime() de vigia.py
function desempaca(d){const cal=(d["~cal"]||[]).map(f=>{let t=Date.parse(f[0]+"T00:00Z");return[f[0],...f.slice(1).map(n=>new Date(t+=n*864e5).toISOString().slice(0,10))]});delete d["~cal"];
 const num=([dec,or,...r])=>{const k=10**dec;let a=0,b=0;return r.map(x=>{if(x==null)return null;const n=x+a+(or==2?b:0);b=n-a;a=n;return n/k})};
 const ve=o=>{if(Array.isArray(o)){for(let i=0;i<o.length;i++)if(o[i]&&typeof o[i]=="object")o[i]=ve(o[i]);return o}if("~"in o)return num(o["~"]);if("~f"in o)return cal[o["~f"]].slice();for(const k in o)if(o[k]&&typeof o[k]=="object")o[k]=ve(o[k]);return o};return ve(d)}
// El análisis (precios, medias, señales) y la info de cada activo (nombre, ISIN, cuentas, dividendos) llegan por separado y se juntan por ticker
function une(an,ac){for(const n in ac){const t=an[n]?.length||0;an[n]=(an[n]||[]).filter(x=>ac[n][x.ticker]).map(x=>Object.assign(x,ac[n][x.ticker]));if(an[n].length<t*.9)throw"info incompleta"}return an}
// Baja solo lo que ha cambiado; lo otro sale de lo guardado. Si falta algo, valen los archivos de las versiones anteriores
let junto=false;
async function deRedD(ve){const f=async(u,igual)=>{if(igual){const r=await(await caja())?.match(urlD(u));if(r)return r.json()}return deRed(u)};
 try{const[a,b]=await Promise.all([f("analisis.json",ve?.g&&ve.g==DH?.g),f("activos.json",ve?.i&&ve.i==DH?.i)]);const d=une(desempaca(a),b);junto=true;return d}catch(e){junto=false;return deRed("datos2.json").then(desempaca).catch(()=>deRed("datos.json"))}}
async function deCaja(){const m=(()=>{try{return JSON.parse(localStorage.getItem(K0+"-dh"))}catch(e){return null}})();if(INLINE||m?.app!=APP)return false;const c=await caja();if(!c)return false;const f=async u=>{const r=await c.match(urlD(u));return r?r.json():null};
 try{const[n,...x]=await Promise.all([Promise.all([f("analisis.json"),f("activos.json")]).then(([a,b])=>a&&b&&m.h?une(desempaca(a),b):f("datos2.json").then(d=>d?desempaca(d):f("datos.json"))),...["precios.json","noticias.json","caidas.json"].map(f)]);if(!n?.filas)return false;D=n;[V,NT,CA]=x;DH=m.h;procesa(true);return true}catch(e){D=null;DH=null;return false}}
async function carga(){
 if(INLINE){D=INLINE;V=D.precios||null;NT=D.noticias;CA=D.caidas;procesa(true)}else{
  const ve=await deRed("version.json").catch(()=>null),igual=D&&DH?.g&&ve?.g==DH.g&&ve.i==DH.i,[n,...x]=await Promise.all([igual?null:deRedD(ve),precRed(),...["noticias.json","caidas.json"].map(u=>deRed(u).catch(()=>null))]);
  if(n){if(!n.filas)throw 0;D=n;DH=ve?.g&&junto?{g:ve.g,i:ve.i}:null;try{localStorage.setItem(K0+"-dh",JSON.stringify({h:DH,app:APP}))}catch(e){}}
  x[0]=masNuevo(V,x[0]);[V,NT,CA]=x.map((z,i)=>z||[V,NT,CA][i]);procesa(!!n);if(!ESPRU&&ve)nueva=ve.v!=HUELLA}
 traeRS();if(ESPRU)await miraVersion()}
function procesa(nuevo){
 // Titulares en el idioma de la app. Si faltan los ingleses, salen los españoles y se avisa
 if(NT&&!NT.es){NT.es=NT.n||[];Object.defineProperty(NT,"n",{get(){return en()&&NT.en?.length?NT.en:NT.es}})}
 if(nuevo){D.prods??=[];if(!D.crE){D.crE=D.criptos||[];D.crE.forEach(x=>x.mon="€");
  // En dólares cambian precio, medias y regla. "eur" guarda la versión en euros: tu cartera de cripto se lleva siempre en euros
  D.crU=D.crE.map(k=>k.usd?{...k,...k.usd,mon:"$",vt:k.ticker.replace("-EUR","-USD"),eur:k}:k);Object.defineProperty(D,"criptos",{configurable:true,get(){return S.cmon=="$"?D.crU:D.crE}})}D.todas=D.filas;D.rec??=[];D.todas.forEach(x=>x.f??=D.mer[gru(x)].f);Object.defineProperties(D,{filas:{get(){return deM(merc())}},...Object.fromEntries(["indice","ultima","mercado","global"].map(k=>[k,{get(){return D.mer[merc()][k]}}]))})}
 C=D.cfg;cargado=Date.now();if(nuevo){LAB=null;labP={};labT=0}aplicaR();ponC()}
const merc=()=>D.mer[S.mer]?S.mer:"es";
matchMedia("(prefers-color-scheme:dark)").addEventListener("change",()=>{ponTema(S.tema)});
const ponLetra=()=>{document.documentElement.dataset.letra=S.let||"normal"},LET=()=>[["normal",L("Normal","Normal"),16],["grande",L("Grande","Large"),19],["enorme",L("Muy grande","Very large"),22]],vLet=a=>`<div class="seg" style="margin-bottom:0" role="group" aria-label="${L("Tamaño de letra","Text size")}">${LET().map(([k,n,p])=>`<button data-a="${a}" data-k="${k}" aria-pressed="${S.let==k}" aria-label="${n}"><span style="font-size:${p}px;line-height:1">A</span></button>`).join("")}</div>`;
function pinta(){ponLetra();
 ponTema(S.tema);ponVista(S.vis);$("m").classList.toggle("leer",vista=="guia"||vista=="perfil"&&!!pf);
 $("lu").hidden=vista=="perfil"||vista=="guia";$("lu").setAttribute("aria-label",L("Buscar","Search"));$("ti").textContent={hoy:L("Mercado","Market"),hot:"Hot",not:L("Noticias","News"),ops:L("Mi cartera","My portfolio"),guia:L("Guía","Guide"),perfil:pf?PF()[pf][0]:L("Perfil","Profile")}[vista];
 avatar();$("hora").innerHTML=horaTxt();$("rf").setAttribute("aria-label",L("Actualizar datos","Refresh data"));
 document.documentElement.lang=S.idioma;const T={hoy:L("Mercado","Market"),hot:"Hot",not:L("Noticias","News"),ops:L("Cartera","Portfolio")};
 document.querySelectorAll("nav button").forEach(b=>{b.lastChild.textContent=T[b.dataset.v];b.hidden=b.dataset.v=="hot"&&senc();b.dataset.v==vista?b.setAttribute("aria-current","page"):b.removeAttribute("aria-current")});
 let h=D.demo?`<div class="av"><b>DEMO:</b> ${L("todos los precios y resultados son inventados.","all prices and results are made up.")}</div>`:"";
 const ult=mks().map(k=>D.mer[k].ultima).sort().at(-1),dias=Math.floor((Date.now()-new Date(ult+"T18:00"))/864e5);
 if(arranca)h+="";else if(!D.demo&&dias>4)h+=`<div class="av"><b>${L("Datos antiguos.","Old data.")}</b> ${L(`La última sesión es del ${fe(ult)}. No los uses para decidir.`,`The last session is ${fe(ult)}. Don't use it to decide.`)}</div>`;
 else if(atrasados()&&["hoy","hot","ops"].includes(vista))h+=`<div class="av"><b>${L("Precios atrasados.","Prices are behind.")}</b> ${L(`Se recogieron ${haceT(edad()).replace("del ","el ")}. Mira el precio en tu bróker antes de decidir.`,`They were collected ${haceT(edad()).replace("from ","on ")}. Check the price at your broker before deciding.`)}</div>`;
 if(nueva)h+=`<div class="av"><b>${L("Hay una versión nueva de la app.","A new version of the app is available.")}</b> ${L("Tus operaciones no se tocan.","Your trades stay as they are.")}<br><button class="p" data-a="actualizar">${L("Actualizar la app","Update the app")}</button></div>`;
 if(!navigator.onLine&&!INLINE)h+=`<div class="av"><b>${L("Sin conexión.","Offline.")}</b> ${L(`Ves los últimos datos guardados, de ${haceT(edad()).replace("del ","el ")}. Puedes consultar y anotar; no los uses para decidir.`,`You are seeing the last saved data, ${haceT(edad())}. You can look and log; don't use it to decide.`)}</div>`;
 if(ESPRU)h+=`<div class="av"><b>${L("VERSIÓN DE PRUEBAS.","TEST VERSION.")}</b> ${L("Usa una copia de tu cartera: lo que cambies aquí no toca la de verdad.","It uses a copy of your portfolio: changes here don't touch the real one.")}<br><button data-a="pruC">${L("Copiar otra vez mi cartera","Copy my portfolio again")}</button></div>`;
 if(aviso)h+=`<div class="av">${esc(aviso)}</div>`;
 $("m").innerHTML=h+segura({hoy:vHoy,hot:vHot,not:vNot,ops:vOps,guia:vGuia,perfil:vPerfil}[vista]);if(vista=="ops"){asoma();pintaExc()}
 if(vista=="hoy"){if(mvista=="cripto"){if(coin())pieCripto()}else if(mvista=="bolsa")lista();carril()}}
// Carrusel: al parar en una tarjeta se cambia de mercado o de moneda, y solo se repinta lo de debajo
const claves=()=>mvista=="cripto"?D.criptos.map(k=>k.ticker):mks(),actual=()=>mvista=="cripto"?coin().ticker:merc();
function elige(k){if(k==actual())return;if(mvista=="cripto"){csel=k;$("hb").innerHTML=criptoB();pieCripto()}else{S.mer=k;guarda();$("hb").innerHTML=bolsaB();lista()}puntos()}
const bucle=xs=>xs.length>1?[xs.at(-1),...xs,xs[0]]:xs;
const puntos=(k=actual())=>{document.querySelectorAll("#car>.c").forEach(h=>h.classList.toggle("on",h.dataset.k==k&&!h.hasAttribute("aria-hidden")));document.querySelectorAll(".pt button").forEach(b=>{const v=b.dataset.ir==k;if(v!=(b.getAttribute("aria-pressed")=="true"))b.setAttribute("aria-pressed",v);if(v){const p=b.parentNode;if(p.scrollWidth>p.clientWidth+2)p.scrollLeft=b.offsetLeft-p.offsetLeft-(p.clientWidth-b.offsetWidth)/2}})};
const sitio=(c,i)=>{const h=c.children[i];return h.offsetLeft-c.offsetLeft-(c.clientWidth-h.offsetWidth)/2},cerca=c=>{const x=c.scrollLeft;let m=0,d=1e9;[...c.children].forEach((h,i)=>{const z=Math.abs(sitio(c,i)-x);if(z<d){d=z;m=i}});return[m,d]};
// Coloca el carrusel en una tarjeta sin animación
function pon(c,i){c.style.scrollSnapType="none";c.scrollLeft=sitio(c,i);c.offsetWidth;c.style.scrollSnapType=""}
function irA(k){if(enPC())return elige(k);const c=$("car"),ks=claves(),i=ks.indexOf(k)+(ks.length>1?1:0);puntos(k);if(matchMedia("(prefers-reduced-motion:reduce)").matches){pon(c,i);elige(k)}else c.scrollTo({left:sitio(c,i),behavior:"smooth"})}
function carril(){const c=$("car");if(!c)return;const ks=claves(),n=ks.length,b=n>1?1:0;
 [...c.children].forEach((h,z)=>{const i=(z-b+n)%n,o=mvista=="cripto"?D.criptos[i]:D.mer[ks[i]].indice,el=h.querySelector(".g");h.dataset.k=ks[i];if(b&&(z==0||z==n+1)){h.setAttribute("aria-hidden","true");h.inert=true}else if(enPC()&&mvista!="cripto"){h.tabIndex=0;h.setAttribute("aria-label",nomM(ks[i]))}if(!o||!el)return;grafI(el,serie(o,perG()),o.nombre)});
 pon(c,ks.indexOf(actual())+b);puntos();let t,t2,ult=actual();
 const cual=()=>ks[(cerca(c)[0]-b+n)%n],fin=()=>{if(!c.isConnected)return;const[z,d]=cerca(c);if(d>6&&z>0&&z<c.children.length-1)return;if(b&&z==0)pon(c,n);else if(b&&z==n+1)pon(c,1);elige(cual())};
 // Al cruzar la mitad cambian el país de arriba y lo de debajo; al parar se recoloca el bucle
 c.addEventListener("scroll",()=>{const k=cual();if(k&&k!=ult){ult=k;puntos(k);clearTimeout(t2);t2=setTimeout(()=>{if(c.isConnected&&cual()==k)elige(k)},30)}clearTimeout(t);t=setTimeout(fin,70)},{passive:true});c.addEventListener("scrollend",()=>{clearTimeout(t);fin()})}
const pts=(ks,f,n,c=ks.length>5?" lg":"")=>`<div class="pt${c}">${ks.map(k=>`<button data-ir="${k}" aria-pressed="${k==actual()}" aria-label="${n(k)}">${f(k)}</button>`).join("")}</div>`;
// Bandera redonda: recorte cuadrado de la normal
const banR=k=>`<svg viewBox="${paisM(k)=="us"?0:5} 0 20 20" aria-hidden="true">${BN[k]}</svg>`;
// k: un mercado (su índice de referencia) o mercado~ticker, para los otros, como us~^RUT
const ixD=k=>{const[m,t]=String(k).split("~"),d=D.mer[m];return(t?d?.otros?.find(i=>i.t==t):d?.indice)||null},ixO=()=>mks().flatMap(m=>(D.mer[m].otros||[]).map(i=>m+"~"+i.t));
const idx=m=>{const ix=ixD(m);if(!ix)return null;const z=vivo(ix.t,ix.fecha);return{ix,p:z?z[0]:ix.cierre,d:varP(ix)}};
// Abierta solo si es su horario y hay un precio reciente (así un festivo no sale como abierto). null: en horario, pero sin precio reciente
const HM={es:["Europe/Madrid",540,1050],de:["Europe/Berlin",540,1050],uk:["Europe/London",480,990],us:["America/New_York",570,960]};HM.nq=HM.us;
function abierta(m,ya=new Date()){const[tz]=HM[m],q=Object.fromEntries(new Intl.DateTimeFormat("en-GB",{timeZone:tz,hour:"2-digit",minute:"2-digit",hourCycle:"h23"}).formatToParts(ya).map(z=>[z.type,z.value])),t=+q.hour*60+ +q.minute,se=sesB(m,diaTZ(ya,tz));if(!se||t<se[0]||t>=se[1])return false;
 const z=V?.p?.[D.mer[m].indice?.t];if(!z)return null;const M=ya.toLocaleString("sv-SE",{timeZone:"Europe/Madrid"}),mn=h=>+h.slice(0,2)*60+ +h.slice(3,5);return z[1]==M.slice(0,10)&&mn(M.slice(11,16))-mn(z[2])<=100?true:null}
const estM=m=>{const o=abierta(m);return o==null?"":`<span class="es n ${o?"ab":""}"><i></i>${o?L("Abierta","Open"):L("Cerrada","Closed")}</span>`};
const nomM=m=>{const q=idx(m);return`${MK()[m][0]}${q?`, ${pc(q.d)}`:""}${abierta(m)?L(", bolsa abierta",", market open"):""}`};
// Cada bolsa: a qué hora abre o cierra (en la hora del móvil) y cuándo salen sus señales
const enTZ=(d,tz)=>Object.fromEntries(new Intl.DateTimeFormat("sv-SE",{timeZone:tz,year:"numeric",month:"2-digit",day:"2-digit",hour:"2-digit",minute:"2-digit",hourCycle:"h23"}).formatToParts(d).map(z=>[z.type,z.value])),
 diaTZ=(d,tz)=>{const q=enTZ(d,tz);return`${q.year}-${q.month}-${q.day}`},
 momento=(tz,dia,min)=>{const u=Date.parse(dia+"T00:00Z")+min*6e4;let t=u;for(let i=0;i<2;i++){const q=enTZ(new Date(t),tz);t+=u-Date.UTC(+q.year,q.month-1,+q.day,+q.hour,+q.minute)}return new Date(t)},
 mas=(dia,n)=>new Date(Date.parse(dia+"T00:00Z")+n*864e5).toISOString().slice(0,10),
 hm2=d=>d.toLocaleTimeString("en-GB",{hour:"2-digit",minute:"2-digit"}),
 horaD=d=>{const m=d.toLocaleTimeString("en-GB",{timeZone:"Europe/Madrid",hour:"2-digit",minute:"2-digit"});return hm2(d)+(m!=hm2(d)?` (${m} ${L("en Madrid","in Madrid")})`:"")},
 // El análisis se lanza a esta hora UTC (ver diario.yml)
 senalD=(m,dia)=>new Date(dia+(paisM(m)=="us"?"T21:45Z":"T17:30Z"));
function cierreT(m,ya=new Date()){const[tz,a,b]=HM[m],hoy=diaTZ(ya,tz),lab=d=>!!sesB(m,d),se=sesB(m,hoy)||[a,b],ab=momento(tz,hoy,se[0]),ci=momento(tz,hoy,se[1]),o=abierta(m,ya);
 const falta=d=>{const t=Math.max(1,Math.round((d-ya)/6e4)),h=Math.floor(t/60);return(h?h+" h ":"")+(t%60?t%60+" min":"").trim()},ult=D.mer[m].ultima;
 let e,t;
 if(lab(hoy)&&ya>=ab&&ya<ci){e=o?"ab":"du";t=o?L(`Cierra a las <b>${horaD(ci)}</b>, en ${falta(ci)}.${se[1]<b?" Hoy es sesión corta.":""}`,`Closes at <b>${horaD(ci)}</b>, in ${falta(ci)}.${se[1]<b?" Short session today.":""}`):L(`Aún no llegan precios de hoy. Debería estar abierta y cierra a las <b>${horaD(ci)}</b>.`,`No prices from today yet. It should be open and closes at <b>${horaD(ci)}</b>.`)}
 else{let d=hoy;if(!lab(d)||ya>=ci)do d=mas(d,1);while(!lab(d));const fh=festB(m,hoy),nc=d>CALF,x=momento(tz,d,a),n=x.toDateString()==ya.toDateString()?L("hoy","today"):x.toLocaleDateString(en()?"en-GB":"es-ES",{weekday:"long",day:"numeric",month:"short"}).replace(",","");e="ce";t=(fh?L("Hoy es festivo. ","Holiday today. "):"")+L(`Abre ${n=="hoy"?n:"el "+n} a las <b>${horaD(x)}</b>${nc?", si no es festivo":""}.`,`Opens ${n=="today"?n:"on "+n} at <b>${horaD(x)}</b>${nc?", unless it's a holiday":""}.`)}
 const s=senalD(m,hoy),tras=lab(hoy)&&ya>=ci&&ult<hoy,q=ult>=hoy&&ya>=ci?L("Las señales del último cierre ya están.","Signals from the latest close are ready."):tras?L(`Señales del cierre de hoy: a partir de las ${horaD(s)}, si ha habido sesión.`,`Signals from today's close: from ${horaD(s)}, if there was a session.`):L(`Señales: cierre del ${fe(ult)}. Las nuevas salen tras cada cierre, a partir de las ${horaD(s)}.`,`Signals: close of ${fe(ult)}. New ones come after each close, from ${horaD(s)}.`);
 return[e,t,q]}
const vCierre=()=>`<div id="cie">${pais4().filter(k=>D.mer[k]).map(m=>{const[e,t,q]=cierreT(m),n={ab:L("Abierta","Open"),du:L("Sin confirmar","Unconfirmed"),ce:L("Cerrada","Closed")}[e];return`<div class="c"><span class="x"><b>${ban(m)} ${MK()[m][0]}</b><span class="es n ${e}"><i></i>${n}</span></span><span style="display:block;margin-top:4px">${t}</span><span class="n" style="display:block">${q}${proxC(m)?`<br>${L("Festivos y sesiones cortas","Holidays and short sessions")}: ${proxC(m)}`:""}</span></div>`}).join("")}</div>`;
const abreReg=()=>abre(`${volver(L("Volver","Back"))}</div><h1>${L("Horarios de las bolsas","Market hours")}</h1>${vCierre()}<p class="n">${L("Horas de tu dispositivo. Los festivos y sesiones cortas están puestos hasta el final de 2027; un cierre extraordinario no saldría. Las señales pueden retrasarse un poco.","Times on your device. Holidays and short sessions are included until the end of 2027; an exceptional closure wouldn't show. Signals may run a little late.")}</p>`);
// Avatar: abre el Perfil
function avatar(){pintaCam();const e=$("yo");e.innerHTML=`<span><svg class="i" viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="8.500" r="3.800"/><path d="M4.500 20.500c.6-4 3.700-6 7.500-6s6.900 2 7.500 6"/></svg></span>`;e.setAttribute("aria-label",L("Perfil","Profile"));["perfil","guia"].includes(vista)?e.setAttribute("aria-current","page"):e.removeAttribute("aria-current")}
setInterval(()=>{const c=$("cie");if(document.hidden||!cargado)return;avatar();$("hora").innerHTML=horaTxt();if(c)c.outerHTML=vCierre()},6e4);
let nG=0;
function grafI(el,c,nom,H=90,per0=perG()){const W=el.clientWidth,a=Math.min(...c),b=Math.max(...c),M=H>120?26:12,X=i=>(W-M)*i/(c.length-1),Y=y=>8+(b-y)*(H-16)/(b-a||1),d=c.map((y,i)=>(i?"L":"M")+X(i).toFixed(1)+" "+Y(y).toFixed(1)).join(""),r=Y(c[0]).toFixed(1),u=X(c.length-1).toFixed(1),v=Y(c.at(-1)).toFixed(1),g="gr"+ ++nG;
 el.innerHTML=`<svg viewBox="0 0 ${W} ${H}" height="${H}" role="img" aria-label="${esc(nom)}, ${PER()[per0]?.[1]||L("todo el histórico","full history")}: ${pc((c.at(-1)/c[0]-1)*100)}"><path d="${d}L${u} ${r}L0 ${r}Z" fill="var(--a)" opacity=".13"/><path d="M0 ${r}H${W}" stroke="var(--t2)" stroke-width="1" stroke-dasharray="4 5" opacity=".55"/><path d="${d}" fill="none" stroke="var(--a)" stroke-width="${H>120?2.4:2}" stroke-linejoin="round" stroke-linecap="round"/><circle cx="${u}" cy="${v}" r="${H>120?10:7}" fill="var(--a)" opacity=".28"/><circle cx="${u}" cy="${v}" r="${H>120?3.6:3}" fill="var(--a)"/></svg>`}
// Cabecera de las fichas. Un solo periodo para el dato y el dibujo: el elegido o, si no hay, el día; sin detalle de la sesión, un año
const perH=x=>S.per||(sesion(x)?"1D":"1A"),FLE={up:'<path d="M2 12l6-6 4 4 8-8M14 2h6v6"/>',dn:'<path d="M2 2l6 6 4-4 8 8M14 12h6V6"/>',ig:'<path d="M2 7h18"/>'};
// Precio que viene de la segunda fuente: sus condiciones piden citarla
const deS2=x=>V?.s2?.includes(cl(x))?`<span class="n" style="display:block">${L("Precio de su bolsa, con 15 min de retraso.","Price from its exchange, 15 min delayed.")} Data by Sparcero</span>`:"";
function lineaV(x){const r=perH(x),v=varP(x,r)||0,p=px(x),d=p-p/(1+v/100),m=x.mon||"€",k=col(v);return`<span class="vr ${k}"><svg viewBox="0 0 22 14" aria-hidden="true">${FLE[k]}</svg>${pc(v,2)} (${nf(d,p>1000?0:p<.1?5:p<1?4:p<10?3:2,1)}\u00a0${m}) <span class="n">${r=="1D"?L("en el día","on the day"):L("en ","in ")+PER()[r][1]}</span></span>`}
function pintaH(x){const e=$("gh");if(!e)return;const mq=mxDe(x),bx=e.closest(".fic").querySelector(".mxr");bx.innerHTML=mxBot(x,mq);e.closest(".fic").querySelector(".mxb").setAttribute("aria-pressed",!!mq);
 if(mq){const c=mq.c,n=c.length,v=(c[n-1]/c[0]-1)*100,d=c[n-1]-c[0],p=c[n-1],m=x.mon||"€",an=(Date.parse(mq.f[n-1])-Date.parse(mq.f[0]))/3.15576e10,iM=c.indexOf(Math.max(...c));$("dp").innerHTML=`<span class="vr ${col(v)}"><svg viewBox="0 0 22 14" aria-hidden="true">${FLE[col(v)]}</svg>${pc(v,Math.abs(v)<1000?1:0)} (${nf(d,p>1000?0:p<1?4:2,1)}\u00a0${m}) <span class="n">${L("desde","since")} ${mesT(mq.f[0])}</span></span>`;
  $("dp").setAttribute("aria-label",$("dp").textContent.trim()+". "+L("Toca para cambiar de periodo","Tap to change period"));grafI(e,c,x.nombre,190,"MAX");$("ejx").innerHTML=[0,1,2,3].map(i=>`<span>${mq.f[Math.round((n-1)*i/3)].slice(0,4)}</span>`).join("");
  $("ejn").textContent=`${an>=2?L(`Al año, ${pc((Math.pow(c[n-1]/c[0],1/an)-1)*100,1)} de media. `,`Per year, ${pc((Math.pow(c[n-1]/c[0],1/an)-1)*100,1)} on average. `):""}${iM==n-1?L("Está en su máximo del periodo. ","It is at its high for the period. "):L(`Mes más alto: ${pr(c[iM],m)}, en ${mesT(mq.f[iM])}. `,`Highest month: ${pr(c[iM],m)}, in ${mesT(mq.f[iM])}. `)}${claDe(x)=="accion"?L("Un cierre al mes, corregido por splits y sin sumar dividendos.","One close per month, adjusted for splits, excluding dividends."):L("Un cierre al mes.","One close per month.")}`;
  document.querySelectorAll("#d .prs button[data-r]").forEach(b=>b.setAttribute("aria-pressed",false));return}const r=perH(x),q=r=="1D"?sesion(x):null,R=r=="1D"&&!q?"1S":r,z=vivo(cl(x),x.fecha),F=z?[...x.f,z[1]]:x.f,fs=q?q.f:F.slice(ini(x.f,F.at(-1),R)),c=serie(x,r),n=fs.length,f2=t=>q?t:n<130?t.slice(8)+"/"+t.slice(5,7):t.slice(5,7)+"/"+t.slice(2,4);
 $("dp").innerHTML=lineaV(x);$("dp").setAttribute("aria-label",$("dp").textContent.trim()+". "+L("Toca para cambiar de periodo","Tap to change period"));grafI(e,c,x.nombre,190,R);$("ejx").innerHTML=[0,1,2,3].map(i=>`<span>${f2(fs[Math.round((n-1)*i/3)])}</span>`).join("");$("ejn").textContent=r=="1D"&&!q?L("Dibujo de la última semana: no hay detalle de la sesión.","Chart of the last week: no session detail."):"";
 document.querySelectorAll("#d .prs button[data-r]").forEach(b=>b.setAttribute("aria-pressed",b.dataset.r==r))}
const heroG=x=>`<button id="dp" data-a="perR"></button><div class="gh2" id="gh"></div><div class="ejx" id="ejx"></div><div class="prs">${Object.entries(PER()).map(([r,n])=>`<button data-r="${r}" aria-label="${n[1]}">${n[2]}</button>`).join("")}<button data-a="mxT" class="mxb" aria-pressed="false" aria-label="${L("Todo el histórico","Full history")}">${L("MÁX","MAX")}</button></div><div class="mxr"></div><p class="n" id="ejn" style="margin:0"></p>${deS2(x)}${gAv(x.ticker)}`;
// Medias, niveles, velas y comparaciones están en Radar, la otra aplicación (precios.html). Al cerrar, vuelve aquí
const gAv=t=>`<button class="gav" data-a="irGra" data-t="${esc(t)}"><svg class="i" viewBox="0 0 24 24" aria-hidden="true"><path d="M20.500 12a8.500 8.500 0 11-4.250-7.360M16 12a4 4 0 11-2-3.460M12 12l6.500-6.500M12 12h.01"/></svg>${L("Gráfico avanzado","Advanced chart")} ›</button>`;
const EST='<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 3l2.8 5.8 6.200.9-4.500 4.400 1.100 6.300L12 17.400l-5.600 3 1.100-6.300L3 9.700l6.200-.9z"/></svg>';
const cabF=x=>`<div class="cab cf"><button data-a="cerrar" aria-label="${L("Volver","Back")}"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M20 12H4M11 5l-7 7 7 7"/></svg></button><b>${esc(tkB(x)||L("Fondo","Fund"))}</b><button data-a="fav" data-ic="1" data-t="${esc(x.ticker)}" aria-pressed="${S.fav.includes(x.ticker)}" aria-label="${L("Favorito","Favourite")}">${EST}</button></div>`;
function tarjetaM(m){const ix=ixD(m),n=MK()[m][0],ti=`${ban(m)} <b style="color:var(--t)">${ix?esc(ix.nombre):n}</b>`;if(!ix)return`<div class="c no"><span>${ti}</span><p class="n">${L("Hoy sin datos del índice.","No index data today.")}</p></div>`;
 const{p,d}=idx(m),xs=[...deM(m),...(m=="nq"?D.rec:[])],su=xs.filter(x=>varP(x)>0).length,ba=xs.filter(x=>varP(x)<0).length;
 return`<div class="c no" data-ix="${m}"><div class="x" style="align-items:center"><button class="per" data-ix="${m}" aria-label="${n}: ${esc(ix.nombre)}" style="font-size:var(--l4)">${ti} ›</button>${estM(m)}</div><div class="x" style="align-items:end"><span class="gr">${nf(p,0)}</span>${botP(d)}</div><div class="g"></div><div class="x n" style="margin:0"><span><span class="up">▲ ${su} ${L("suben","up")}</span> · <span class="dn">▼ ${ba} ${L("bajan","down")}</span></span>${per()=="1D"?`<span>${L("Gráfico: 1 año","Chart: 1 year")}</span>`:""}</div></div>`}
// Pie de cada ficha: de cuándo es cada dato. En naranja lo que lleva más tiempo del normal
const COMI="2026-12-25";    // última revisión a mano de comisiones de fondos y ETFs
const haceD=d=>{const n=Math.round((Date.parse(hoyISO())-Date.parse(d))/864e5);return n<=0?L("hoy","today"):n==1?L("ayer","yesterday"):L(`hace ${n} días`,`${n} days ago`)};
function pieFechas(fs){return`<section class="pf"><h3>${L("De cuándo son los datos","How recent the data is")}</h3><table>${fs.filter(z=>z&&z[1]).map(([n,d,t,max,sub])=>{const v=(Date.parse(hoyISO())-Date.parse(d))/864e5>max;return`<tr><td>${n}</td><td><b${v?' class="lz1"':""}>${t||fe(d)}</b><span>${sub?sub+"<br>":""}${v?"▲ ":""}${haceD(d)}</span></td></tr>`}).join("")}</table><p class="n">${enCri()&&frC()?L("Horas de Madrid. El precio se renueva solo; las medias y la regla usan el último cierre.","Madrid times. The price refreshes by itself; averages and the rule use the last close."):L("Horas de Madrid. Nada es en directo.","Madrid times. Nothing is live.")}</p></section>`}
const fPrecio=(t,f,n)=>{const z=vivo(t,f);return[n||L("Últimos precios","Latest prices"),z?z[1]:f,z?fe(z[1])+(z[2]?`, ${z[2]}`:""):L(`Cierre del ${fe(f)}`,`Close of ${fe(f)}`),5]},
 fResumen=(f,n,g)=>[n||L("Último resumen","Latest summary"),(g>D.gen?g:D.gen).slice(0,10),cuando(g>D.gen?g:D.gen),4,`${L("con el cierre del","using the close of")} ${fe(f)}`],
 fNoticias=()=>NT?.hora&&[L("Últimas noticias","Latest news"),NT.hora.slice(0,10),cuando(NT.hora),4];
