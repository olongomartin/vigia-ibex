// ---------- Datos personales: cuatro cajones en el dispositivo, separados de la app y de los datos de mercado ----------
// S es la suma de todos en memoria. Lo que no esté en una lista va a «ajustes». Nada de esto sale del dispositivo
const CAJ={operaciones:["ops","pend","com","cash"],objetivo:["plan","meta","man","vol","cap","capA","pct","tope","fr"],fuera:["fuera","gen"]},CAJN=()=>({operaciones:[L("Operaciones","Trades"),L("Compras, ventas, comisiones y efectivo","Purchases, sales, fees and cash")],objetivo:[L("Objetivo y límites","Goal and limits"),L("Reparto, tamaño, reglas y frenos","Split, size, rules and brakes")],fuera:[L("Tu situación general","Your overall situation"),L("Lo que tienes fuera y tus números al mes","What you hold elsewhere and your monthly figures")],ajustes:[L("Ajustes","Settings"),L("Favoritos, brókers, idioma y aspecto","Favourites, brokers, language and appearance")]});
const cajDe=k=>Object.keys(CAJ).find(c=>CAJ[c].includes(k))||"ajustes",parte=(o,c)=>Object.fromEntries(Object.entries(o).filter(([k])=>k!="v"&&k!="cj"&&cajDe(k)==c));
// Se guardan primero los cajones que cambian y después la copia entera, en el formato de siempre: sirve de respaldo y para volver a una versión anterior.
// «cj» dice que los cajones están al día. Si falta (la escribió una versión antigua, o un cajón no cupo), manda la copia entera
const ulC={};
function guarda(cambio){if(cambio)S.cambios++;let bien=true;for(const c of Object.keys(CAJN())){const t=JSON.stringify({v:1,d:parte(S,c)});if(ulC[c]==K+t)continue;try{localStorage.setItem(K+":"+c,t);ulC[c]=K+t}catch(e){bien=false;delete ulC[c]}}
 try{localStorage.setItem(K,JSON.stringify(bien?{...S,cj:1}:S))}catch(e){if(!bien)aviso=sinGuardar()}}
// Junta los cajones. Un cajón que falta o está dañado se rellena con la copia entera, y al revés. null: no hay nada guardado
function leeTodo(g){let b=null,mal=false,hay=false;if(g!=null)try{b=JSON.parse(g);if(!b||typeof b!="object")throw 0}catch(e){b=null;mal=true}
 if(b&&!b.cj)return b;const o={v:1,ops:[],...b};for(const c of Object.keys(CAJN()))try{const q=JSON.parse(localStorage.getItem(K+":"+c));if(q?.v===1&&q.d&&typeof q.d=="object"){Object.assign(o,parte(q.d,c));hay=true}}catch(e){}
 delete o.cj;if(!b&&!hay){if(mal)throw 0;return null}return o}
const vCaj=()=>`<h2>${L("Tus datos, por partes","Your data, by part")}</h2><p class="n">${L("Todo está solo en este dispositivo, separado de la app, de los precios y de las noticias. Puedes guardar o borrar una parte sin tocar las demás.","It is all only on this device, separate from the app, prices and news. You can save or delete one part without touching the rest.")}</p><div class="lst">${Object.entries(CAJN()).map(([c,[n,d]])=>`<button class="c" data-a="cajV" data-k="${c}"><span class="x"><span><b>${n}</b><span class="n" style="display:block">${d}</span></span><span aria-hidden="true" class="n" style="align-self:center">›</span></span></button>`).join("")}</div>`;
function abreCaj(c){const[n,d]=CAJN()[c],q={operaciones:L(`${S.ops.length} operaciones`,`${S.ops.length} trades`),objetivo:S.plan||S.man?L("Objetivo escrito","Goal written"):L("Sin objetivo","No goal"),fuera:L(`${S.fuera.length} sitios anotados`,`${S.fuera.length} places logged`),ajustes:L(`${S.fav.length} favoritos`,`${S.fav.length} favourites`)}[c];
 abre(`${volver(L("Volver","Back"))}</div><h1>${n}</h1><p>${d}. ${q}.</p><button class="p w" data-a="cajG" data-k="${c}">${L("Guardar solo esta parte","Save only this part")}</button><p class="n">${L("Se recupera con «Restaurar una copia» y solo cambia esta parte. Para no perder nada, sigue haciendo la copia completa.","Bring it back with “Restore a backup”; it only changes this part. To be safe, keep making full backups.")}</p><button class="w" data-a="cajB" data-k="${c}" style="color:var(--dn)">${c=="ajustes"?L("Volver a los ajustes de fábrica","Reset settings"):L("Borrar esta parte","Delete this part")}</button>`)}
const fila=t=>D.todas.find(x=>x.ticker==t)||D.rec?.find(x=>x.ticker==t)||D.prods.find(x=>x.ticker==t)||D.criptos.find(x=>x.ticker==t);
const kc=k=>`--k:var(--k-${k})`;
const CL=()=>({accion:[L("Acciones","Stocks"),"bolsa"],fondo:[L("Fondos","Funds"),"fondos"],etf:["ETFs","etfs"],cripto:[L("Cripto","Crypto"),"cripto"]}),CLV=()=>{const{cripto,...r}=CL();return{...r,etc:["ETCs","etfs"],cripto}},claDe=x=>x.clase||(x.ticker.endsWith("-EUR")?"cripto":"accion");
// Todo en euros. o: plat, n, ent, mer, mon y fx (unidades de su moneda por euro al comprar). El impuesto de compra depende del mercado
// Fondos y cripto sin comisión de compra (los fondos ya descuentan la suya del precio); los ETF pagan la orden y no el impuesto de compra
const gasto=(o,i,compra)=>(compra?o.co:o.cierre?.co)??estG(o,i,compra),estG=(o,i,compra)=>o.cla&&o.cla!="accion"?(o.cla=="etf"?P[o.plat].c(i,"de"):0):P[o.plat].c(i,o.mer)+i*((o.mon=="€"?0:P[o.plat].cam)+(compra?MK()[o.mer][2]:0));
const costeDe=o=>{const i=o.n*o.ent/o.fx;return i+gasto(o,i,1)};
const neto=(o,sal,fx=o.fx)=>{const i=o.n*sal/fx;return i-gasto(o,i)-costeDe(o)};
// Precio actual en la moneda de la operación: en brókers que cotizan en euros no es la del valor
const enE=(o,x)=>o.mon=="€"&&x.eur||x,pxo=(o,x)=>(x=enE(o,x),px(x)*FX(o.mon)/FX(x.mon)),valor=o=>neto(o,pxo(o,fila(o.t)),FX(o.mon)),cerrada=o=>neto(o,o.cierre.precio,o.cierre.fx);
// 1R: lo que arriesgabas al comprar. Se guarda, para que mover el stop después no cambie la medida
const r0=o=>!o.stop?null:o.r0>0?o.r0:Math.max(0,-neto(o,o.stop))||null,enR=(o,v)=>{const r=r0(o);return r?v/r:null},rTxt=v=>v==null?"–":nf(v,1,1)+"R";
const riesgo=o=>!o.stop?0:Math.max(0,-neto(o,o.stop,FX(o.mon)));
const medidor=v=>`<div class="ob" aria-hidden="true"><span style="width:${Math.min(100,v/S.tope*100)}%;background:var(--${v>S.tope?"dn":v>S.tope*.75?"b":"up"})"></span></div>`;
// Una posición es un ISIN (o un ticker): junta sus compras aunque estén en varios brókeres, plazos o con stop
const junta=xs=>[...xs.reduce((m,o)=>{const k=fila(o.t)?.isin||o.t;return m.set(k,[...(m.get(k)||[]),o])},new Map()).values()];
const CHE='<svg class="che" viewBox="0 0 24 24" aria-hidden="true"><path d="M6 9l6 6 6-6"/></svg>',cG=new Set(),abP=new Set(),clP=o=>fila(o.t)?.isin||o.t;
const IC={ver:'<path d="M3 17l5-6 4 3 8-9M15 5h5v5"/>',ed:'<path d="M4 20l1-4L16.500 4.500a2.100 2.100 0 013 3L8 19z"/>',ve:'<path d="M9 4H5v16h4M13 8l4 4-4 4M17 12H9"/>',li:'<path d="M9 6h11M9 12h11M9 18h11M4.500 6h.01M4.500 12h.01M4.500 18h.01"/>',bo:'<path d="M4 7h16M9 7V4h6v3M6 7l1 13h10l1-13M10 11v5M14 11v5"/>'},ico=k=>`<svg viewBox="0 0 24 24" aria-hidden="true">${IC[k]}</svg>`;
Object.assign(IC,{tx:'<path d="M7 20V5M3.500 8.500L7 5l3.500 3.500M17 4v15M13.500 15.500L17 19l3.500-3.500"/>',corto:'<path d="M13 3L5 13.500h6L10 21l9-11h-6z"/>',medio:'<rect x="4" y="5.500" width="16" height="15" rx="3"/><path d="M4 10.500h16M8.500 3v4M15.500 3v4"/>',largo:'<path d="M3 19.500L9.500 7l4 7 2.500-4 5 9.500z"/>',jub:'<path d="M12 3v2M12 12v6.500a2.300 2.300 0 01-4.600 0M3 13a9 8 0 0118 0c-1.500-1.500-4.500-1.500-6 0-1.500-1.500-4.500-1.500-6 0-1.500-1.500-4.500-1.500-6 0z"/>'});
const abiertas=()=>S.ops.filter(o=>!o.cierre);
// Se recuerda en Avisos y dentro del Perfil
const tocaCopia=()=>S.cambios>0&&(!S.copia||S.cambios>=10||Date.now()-S.copia>14*864e5);
const sinCopiar=()=>S.cambios==1?L("Hay 1 cambio sin copiar.","1 change not backed up."):L(`Hay ${S.cambios} cambios sin copiar.`,`${S.cambios} changes not backed up.`);
const mios=()=>Object.keys(P).filter(k=>S.brk.includes(k)&&!P[k].solo);
// Brókeres que valen para una operación: primero los suyos. En acciones, solo los que la cotizan en la misma moneda
const plsDe=o=>{const x=fila(o.t);return Object.keys(P).filter(p=>p==o.plat||(P[p].solo?o.cla=="cripto":o.cla!="accion"||!x||monEn(p,x)==o.mon))};
const opsBrk=(ks,sel)=>{const op=p=>`<option value="${p}"${p==sel?" selected":""}>${P[p].n}</option>`,m=ks.filter(p=>p==sel||S.brk.includes(p)),r=ks.filter(p=>!m.includes(p));return m.length&&r.length?`<optgroup label="${L("Los que tengo","The ones I have")}">${m.map(op).join("")}</optgroup><optgroup label="${L("Otros","Others")}">${r.map(op).join("")}</optgroup>`:ks.map(op).join("")};
// Usar un bróker lo marca como suyo en Perfil
const usaBrk=p=>{if(!S.brk.includes(p))S.brk.push(p)};
const plats=id=>`<div class="${mios().length>3?"f":"seg"}" id="${id}">${mios().map(p=>`<button data-p="${p}" aria-pressed="${p==S.plat}">${P[p].n}</button>`).join("")}</div>`;

// Precio vivo solo si es de una sesión posterior al último cierre analizado
let V=null,NT=null,CA=null,cargado=0,nueva=false;const APP="19.5.2",HUELLA="__HUELLA__";
// De cuándo es el precio: día y hora de Madrid si es de la sesión; si no, el cierre. Los fondos solo tienen día
const cuaP=x=>{const z=vivo(cl(x),x.fecha);return z?`${fe(z[1])}${z[2]?`, ${z[2]}`:""}`:x.clase=="fondo"?fe(x.fecha):L(`cierre del ${fe(x.fecha)}`,`close of ${fe(x.fecha)}`)};
const vivo=(t,f)=>{const z=V?.p?.[t];return z&&z[1]>f?z:null};
const px=x=>vivo(cl(x),x.fecha)?.[0]??x.cierre,dia=x=>{const z=vivo(cl(x),x.fecha);return z?(z[0]/(z[3]??x.cierre)-1)*100:x.dia},fp=x=>vivo(cl(x),x.fecha)?.[1]??x.fecha;
// Un solo periodo para toda la app. Sin elegir: variación del día y gráficos de un año
const PER=()=>({"1D":[L("Día","Day"),L("En el día","On the day"),"1D"],YTD:[L("Este año","This year"),hoyISO().slice(0,4),"YTD"],"1S":[L("Semana","Week"),L("1 semana","1 week"),L("1S","1W")],"1M":[L("Mes","Month"),L("1 mes","1 month"),"1M"],"3M":[L("3 meses","3 months"),L("3 meses","3 months"),"3M"],"6M":[L("6 meses","6 months"),L("6 meses","6 months"),"6M"],"1A":[L("Año","Year"),L("1 año","1 year"),L("1A","1Y")]});
const per=()=>S.per||"1D",perG=()=>S.per||"1A",cl=o=>o.vt||o.ticker||o.t;
// Primera sesión del periodo: la última en o antes de la misma fecha de hace una semana, un mes…
function antesD(fin,r){if(r=="YTD")return`${+hoyISO().slice(0,4)-1}-12-31`;const d=new Date(fin+"T12:00Z"),dd=d.getUTCDate();if(r=="1S")d.setUTCDate(dd-7);else{d.setUTCDate(1);d.setUTCMonth(d.getUTCMonth()-({"1M":1,"3M":3,"6M":6,"1A":12})[r]);d.setUTCDate(Math.min(dd,new Date(Date.UTC(d.getUTCFullYear(),d.getUTCMonth()+1,0)).getUTCDate()))}return d.toISOString().slice(0,10)}
function ini(f,fin,r){const t=antesD(fin,r);let i=f.length-1;while(i>0&&f[i]>t)i--;return i}
function varP(o,r=per()){const z=vivo(cl(o),o.fecha),p=z?z[0]:o.cierre;if(r=="1D")return z?(p/(z[3]??o.cierre)-1)*100:o.dia;const b=o.c.slice(ini(o.f,z?z[1]:o.fecha,r)).find(y=>y!=null);return b?(p/b-1)*100:null}
// Sesión cada 15 minutos y cierre anterior
function sesion(o){const t=cl(o),q=V?.i?.[t],z=V?.p?.[t];if(!q||q[1].length<2||!z||z[1]<o.fecha)return null;const[h,m]=q[0].split(":").map(Number),v=vivo(t,o.fecha);return{prev:v?v[3]??o.cierre:o.cierre/(1+o.dia/100),c:q[1],f:q[1].map((_,i)=>{const k=h*60+m+15*i;return String(Math.floor(k/60)%24).padStart(2,"0")+":"+String(k%60).padStart(2,"0")})}}
function serie(o,r){if(r=="1D"){const q=sesion(o);if(q)return[q.prev,...q.c];r="1S"}const z=vivo(cl(o),o.fecha);return[...o.c.slice(ini(o.f,z?z[1]:o.fecha,r)),...(z?[z[0]]:[])].filter(y=>y!=null)}
