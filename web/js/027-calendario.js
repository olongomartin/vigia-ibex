// Festivos y medias sesiones de cada bolsa. Días sin sesión (no) y hora de cierre, en minutos de allí, de los días cortos (me).
// Fuentes: BME para España; calendarios de Xetra, Londres y Nueva York para el resto. Al acabar CALF hay que añadir el año siguiente
const CALF="2027-12-31",CAL={
 es:{no:"2026-12-25 2027-01-01 2027-03-26 2027-03-29",me:{"2026-12-24":840,"2026-12-31":840,"2027-12-24":840,"2027-12-31":840}},
 de:{no:"2026-12-24 2026-12-25 2026-12-31 2027-01-01 2027-03-26 2027-03-29 2027-12-24 2027-12-31",me:{"2026-12-30":840,"2027-12-30":840}},
 uk:{no:"2026-12-25 2026-12-28 2027-01-01 2027-03-26 2027-03-29 2027-05-03 2027-05-31 2027-08-30 2027-12-27 2027-12-28",me:{"2026-12-24":750,"2026-12-31":750,"2027-12-24":750,"2027-12-31":750}},
 us:{no:"2026-12-25 2027-01-01 2027-01-18 2027-02-15 2027-03-26 2027-05-31 2027-06-18 2027-07-05 2027-09-06 2027-11-25 2027-12-24",me:{"2026-12-24":780,"2027-11-26":780}}};
// Apertura y cierre de ese día en minutos, o null si no hay sesión
const sesB=(m,dia)=>[0,6].includes(new Date(dia+"T00:00Z").getUTCDay())||CAL[m].no.includes(dia)?null:[HM[m][1],CAL[m].me[dia]||HM[m][2]],festB=(m,dia)=>CAL[m].no.includes(dia);
// Trade Republic y Scalable van por defecto con el calendario alemán, aunque la acción sea de otra bolsa
const brAle=()=>["tr","scal"].filter(k=>S.brk.includes(k)).map(k=>P[k].n);
// Lo que hoy se sale de lo normal: una línea por cosa. Vacío casi todos los días
function linCal(ya=new Date()){const ks=mks().filter(m=>CAL[m]),h=m=>diaTZ(ya,HM[m][0]),n=m=>MK()[m][0],y=xs=>xs.length>1?xs.slice(0,-1).join(", ")+L(" y "," and ")+xs.at(-1):xs[0],r=[];
 const no=ks.filter(m=>festB(m,h(m))),me=ks.filter(m=>CAL[m].me[h(m)]);
 if(no.length)r.push(no.length==ks.length?L("Hoy es festivo en todas las bolsas.","Every market is closed today for a holiday."):L(`Hoy no abre la bolsa de ${y(no.map(n))}: es festivo.`,`Closed today for a holiday: ${y(no.map(n))}.`));
 if(me.length)r.push(L("Hoy es sesión corta: ","Short session today: ")+me.map(m=>`${n(m)}, ${L("hasta las","until")} ${horaD(momento(HM[m][0],h(m),CAL[m].me[h(m)]))}`).join("; ")+".");
 const br=brAle(),d=diaTZ(ya,"Europe/Berlin"),corto=CAL.de.me[d],otra=ks.some(m=>m!="de"&&sesB(m,h(m)));
 if(br.length&&otra&&(festB("de",d)||corto))r.push(`<b>${y(br)}:</b> `+(corto?L("hoy suele cerrar a las 14:00, como las bolsas alemanas.","usually closes at 14:00 today, like the German exchanges."):L("hoy puede no dejarte operar: sigue el calendario alemán.","may not let you trade today: it follows the German calendar."))+(br.includes("Trade Republic")?" "+L("Con «Precio Directo» manda la bolsa que elijas; compruébalo en su app.","With \"Direct Price\" the hours are those of the exchange you pick: check it in their app."):""));
 return r.length?`<div class="c n" id="cal">${r.map(x=>`<p style="margin:4px 0">${x}</p>`).join("")}</div>`:""}
// Próximos días especiales de una bolsa, para la pantalla de Tu mercado
const proxC=(m,ya=new Date())=>{const h=diaTZ(ya,HM[m][0]);return[...CAL[m].no.split(" ").map(d=>[d,0]),...Object.entries(CAL[m].me)].filter(x=>x[0]>=h).sort().slice(0,4).map(([d,c])=>`${new Date(d+"T12:00Z").toLocaleDateString(en()?"en-GB":"es-ES",{weekday:"short",day:"numeric",month:"short"}).replace(/[.,]/g,"")}${c?` (${L("hasta las","until")} ${hm2(momento(HM[m][0],d,c))})`:""}`).join(" · ")};
