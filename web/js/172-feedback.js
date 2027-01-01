// Perfil, abajo del todo: mandar la app a un amigo y enviar feedback.
// El feedback se junta en las «issues» del repositorio, con el título «Feedback: …». Desde la app no se puede escribir en GitHub sin una clave, y aquí cualquiera la vería:
// se abre allí ya escrito y lo envía la persona con su cuenta. Sin cuenta, se comparte como texto. No va nada de la cartera
const REPO="https://github.com/olongomartin/vigia-ibex",urlA=()=>location.protocol=="file:"?"https://olongomartin.github.io/vigia-ibex/":new URL(ESPRU?"../":"./",location.href.split(/[?#]/)[0]).href;
let fbk={q:"idea",t:"",d:true};
const FBQ=()=>({idea:L("Idea","Idea"),fallo:L("Fallo","Bug"),otra:L("Otra cosa","Something else")}),
 fbTit=()=>{const p=fbk.t.trim().split("\n")[0];return`Feedback: ${FBQ()[fbk.q]}. ${p.length>70?p.slice(0,69)+"…":p}`},
 fbTxt=()=>fbk.t.trim()+(fbk.d?`\n\n---\nVigía ${APP}${ESPRU?" (pruebas)":""} · ${SIS||"?"} · ${document.documentElement.dataset.vista} · ${S.idioma} · ${S.mod} · ${innerWidth}x${innerHeight}`:""),
 fbUrl=()=>`${REPO}/issues/new?title=${encodeURIComponent(fbTit())}&body=${encodeURIComponent(fbTxt())}`;
function abreFb(){abre(`${volver(L("Volver","Back"))}</div><h1>${L("Enviar feedback","Send feedback")}</h1><div class="seg" role="group" aria-label="${L("De qué va","What it's about")}">${Object.entries(FBQ()).map(([k,n])=>`<button data-a="fbQ" data-k="${k}" aria-pressed="${fbk.q==k}">${n}</button>`).join("")}</div>
 <label style="display:block;margin-top:14px">${L("Cuéntalo","Tell us")}<textarea id="fbt" rows="6" maxlength="1500" placeholder="${L("Qué echas de menos, qué sobra o qué ha fallado y dónde","What's missing, what's too much, or what failed and where")}">${esc(fbk.t)}</textarea></label>
 <label class="ck"><input type="checkbox" id="fbd"${fbk.d?" checked":""}> ${L("Añadir versión y tipo de dispositivo","Add version and device type")}</label><p id="er" role="alert"></p>
 <button class="p w" data-a="fbG">${L("Enviar por GitHub","Send through GitHub")}</button><p class="n">${L("Se abre GitHub con el texto ya puesto y lo envías allí. Hace falta cuenta. Es público: no pongas importes ni datos personales.","GitHub opens with the text filled in and you submit it there. You need an account. It's public: leave out amounts and personal data.")}</p>
 <button class="w" data-a="fbC">${L("No tengo GitHub: enviar de otra forma","No GitHub account: send another way")}</button><p class="n">${L("Mándaselo a quien te pasó la app, por mensaje o por correo.","Send it to whoever gave you the app, by message or email.")}</p>`);
 $("fbt").oninput=e=>{fbk.t=e.target.value};$("fbd").onchange=e=>{fbk.d=e.target.checked}}
const fbOk=()=>{if(fbk.t.trim().length>4)return true;$("er").textContent=L("Escribe algo antes de enviarlo.","Write something before sending it.");$("fbt").focus();return false};
// El menú de compartir del móvil; si no hay, se copia. Devuelve si ha salido, para avisar
async function comparte(o,ok){if(navigator.share&&matchMedia("(pointer:coarse)").matches)try{await navigator.share(o);return true}catch(e){if(e.name=="AbortError")return false}
 const t=[o.text,o.url].filter(Boolean).join("\n");try{await navigator.clipboard.writeText(t);aviso2(ok)}catch(e){prompt(L("Copia el texto","Copy the text"),t)}return true}
Object.assign(A,{fb:()=>abreFb(),fbQ:b=>{fbk.q=b.dataset.k;abreFb()},fbG:()=>{if(fbOk())open(fbUrl(),"_blank","noopener")},
 fbC:()=>fbOk()&&comparte({title:fbTit(),text:fbTit()+"\n\n"+fbTxt()},L("Copiado. Pégalo en un mensaje o un correo.","Copied. Paste it into a message or an email.")),
 amigo:()=>comparte({title:"Vigía",text:L("Vigía, una app para seguir la bolsa y tu cartera. Tus datos se quedan en tu móvil. Ábrela y ponla en la pantalla de inicio:","Vigía, an app to follow the markets and your portfolio. Your data stays on your phone. Open it and add it to your home screen:"),url:urlA()},L("Enlace copiado.","Link copied."))});
