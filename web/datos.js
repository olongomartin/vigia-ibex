// Radar: datos con memoria. Lo último que llegó se guarda en el navegador (Cache Storage) y se enseña al momento; la red lo pone al día por detrás.
// Son solo datos de mercado. Lo de la persona va en localStorage
const CAJR="radar:datos",RED=new Map();
const abreCaja=async()=>{try{return await caches.open(CAJR)}catch(e){return null}};
// Lo guardado de una dirección: {o, h: horas desde que llegó}, o null
async function guardado(u){try{const r=await(await abreCaja())?.match(new URL(u,location.href).href);return r?{h:(Date.now()-r.headers.get("x-t"))/36e5,o:await r.json()}:null}catch(e){return null}}
async function guardaR(u,t){const c=await abreCaja();if(!c)return;try{const k=new URL(u,location.href).href;await c.delete(k);await c.put(k,new Response(t,{headers:{"x-t":Date.now()}}));const ks=await c.keys();for(const v of ks.slice(0,Math.max(0,ks.length-120)))await c.delete(v)}catch(e){}}
// De la red. Dos peticiones iguales a la vez son una sola
function trae(u,ms=12e3){const y=RED.get(u);if(y)return y;const p=(async()=>{const r=await fetch(u+"?t="+Math.floor(Date.now()/6e4),{cache:"no-store",signal:AbortSignal.timeout?.(ms)});if(!r.ok)throw 0;const t=await r.text(),o=JSON.parse(t);guardaR(u,t);return o})();RED.set(u,p);const fin=()=>RED.delete(u);p.then(fin,fin);return p}
// Primero lo guardado y después lo nuevo, si cambia. Con menos de `horas`, no se pide. pon(datos) se llama una o dos veces; con null, si no hay nada
async function rapido(u,horas,pon){const g=await guardado(u);if(g)pon(g.o);if(g&&g.h<horas)return;try{const o=await trae(u,2e4);if(!g||JSON.stringify(o)!=JSON.stringify(g.o))pon(o)}catch(e){if(!g)pon(null)}}
// Junta en un solo repintado lo que se pida en el mismo fotograma
const enCuadro=f=>{let p=0;return()=>{if(!p)p=requestAnimationFrame(()=>{p=0;f()})}};
