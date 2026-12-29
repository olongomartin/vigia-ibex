// ---------- Feed de precios: llega por su propio canal (rama «precios», la escribe feed_precios.py). Si falla, vale la copia que va con la web ----------
const FEED="https://raw.githubusercontent.com/olongomartin/vigia-ibex/precios/precios.json";
async function traeFeed(){try{const r=await fetch(FEED+"?t="+Math.floor(Date.now()/6e4),{cache:"no-store",signal:AbortSignal.timeout?.(6e3)});if(!r.ok)return null;const o=await r.json();return o&&o.p&&typeof o.p=="object"&&o.fx&&Date.parse(o.hora)>0?o:null}catch(e){return null}}
// La pasada más nueva de las que haya
const masNuevo=(...xs)=>xs.filter(Boolean).reduce((a,b)=>!a||Date.parse(b.hora)>Date.parse(a.hora)?b:a,null);
async function precRed(){const[a,b]=await Promise.all([deRed("precios.json").catch(()=>null),traeFeed()]),z=masNuevo(a,b);if(z&&z==b)caja()?.then(c=>c?.put(urlD("precios.json"),new Response(JSON.stringify(z),{headers:{"Content-Type":"application/json"}}))).catch(()=>{});return z}
// Con la app abierta, se mira cada 5 minutos. Solo repinta si hay algo nuevo y no estás escribiendo ni con una ventana abierta
async function miraFeed(){if(INLINE||document.hidden||!cargado||ocupado)return;const z=await traeFeed();if(!z||V&&Date.parse(z.hora)<=Date.parse(V.hora))return;V=z;ponC();if(tapa()||document.querySelector("dialog[open]")||["INPUT","TEXTAREA","SELECT"].includes(document.activeElement?.tagName))return;const y=scrollY;pinta();scrollTo(0,y)}
setInterval(miraFeed,3e5);
// Fondos: un valor por día hábil, que se publica después
const fonT=()=>L("Los fondos publican un solo valor por día hábil, con uno o dos días de retraso. Los festivos no cuentan.","Funds publish a single value per business day, one or two days later. Holidays don't count.");
const fonR=()=>{const fs=D.prods.filter(x=>x.clase=="fondo").map(fp).sort(),u=fs.at(-1);return u?`${fe(u)}`:"–"};
