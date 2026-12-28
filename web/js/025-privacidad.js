// ---------- Importes ocultos ----------
// Todo lo que pasa por priv() (eu, euR, uds) queda dentro de .ocu, y con data-tapado sale borroso. S.ocu dice cómo se abre la app; tapado, cómo está ahora
let tapado=false;
const ojT=()=>`<svg class="i" viewBox="0 0 24 24" aria-hidden="true"><path d="M2 12s4-7 10-7 10 7 10 7-4 7-10 7S2 12 2 12z"/><circle cx="12" cy="12" r="3"/>${tapado?"":'<path d="M4 20L20 4"/>'}</svg>${tapado?L("Mostrar","Show"):L("Ocultar","Hide")}`,ojA=()=>tapado?L("Mostrar importes","Show amounts"):L("Ocultar importes","Hide amounts");
const ojo=()=>`<button class="ojo" data-a="ojo" aria-label="${ojA()}">${ojT()}</button>`;
function ponOcu(v){tapado=!!v;document.documentElement.toggleAttribute("data-tapado",tapado);document.querySelectorAll(".ojo").forEach(b=>{b.innerHTML=ojT();b.setAttribute("aria-label",ojA())})}
const sinM=t=>String(t).replace(/[\u2063\u2064]/g,"");
// Una marca puede empezar en un texto y acabar en otro hermano: los decimales van en su propio <span>
function envuelve(t){const p=t.parentNode;if(!p)return;
 if(p.closest("textarea,option,title,pre,script,style")){t.data=sinM(t.data);return}
 if(p.namespaceURI!="http://www.w3.org/1999/xhtml"){p.classList.add("ocu");t.data=sinM(t.data);return}
 const i=t.data.indexOf(PRA);if(i<0){if(t.data.includes(PRZ))t.data=sinM(t.data);return}
 const a=i?t.splitText(i):t;let f=a;while(f&&!f.textContent.includes(PRZ))f=f.nextSibling;
 if(!f){p.classList.add("ocu");a.data=a.data.replace(PRA,"");return}
 if(f.nodeType==3){const j=f.data.indexOf(PRZ)+1;if(j<f.data.length)f.splitText(j)}
 const s=document.createElement("span");s.className="ocu";p.insertBefore(s,a);for(let n=a;n;){const q=n==f?null:n.nextSibling;s.append(n);n=q}
 a.data=a.data.replace(PRA,"");if(f.nodeType==3)f.data=f.data.replace(PRZ,"");else{const w=document.createTreeWalker(f,NodeFilter.SHOW_TEXT);while(w.nextNode())w.currentNode.data=sinM(w.currentNode.data)}if(s.nextSibling?.nodeType==3)envuelve(s.nextSibling)}
function tapaEn(n){if(!/[\u2063\u2064]/.test(n.nodeType==3?n.data:n.textContent))return;if(n.nodeType==3)return envuelve(n);
 const w=document.createTreeWalker(n,NodeFilter.SHOW_TEXT),xs=[];while(w.nextNode())if(w.currentNode.data.includes(PRA))xs.push(w.currentNode);xs.forEach(envuelve)}
new MutationObserver(ms=>{for(const m of ms)if(m.type=="characterData")tapaEn(m.target);else m.addedNodes.forEach(n=>{if(n.isConnected&&(n.nodeType==1||n.nodeType==3))tapaEn(n)})}).observe(document.documentElement,{childList:true,subtree:true,characterData:true});
// Tocar un importe borroso los enseña todos, sin abrir lo que haya debajo
addEventListener("click",e=>{if(!tapado||!e.target.closest?.(".ocu"))return;e.preventDefault();e.stopImmediatePropagation();ponOcu(false)},true);
document.addEventListener("visibilitychange",()=>{if(document.hidden&&cargado&&S.ocu)ponOcu(true)});
