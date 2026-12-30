// Con una ficha abierta, lo de detrás no se mueve. En iPhone no basta con overflow:hidden: se fija la página y al cerrar vuelve a su sitio
{const d=document.getElementById("d"),b=document.body.style;let y=0,fijo=false;
 new MutationObserver(()=>{if(d.open==fijo)return;fijo=d.open;if(fijo){y=scrollY;b.cssText=`position:fixed;top:${-y}px;left:0;right:0;overflow:hidden`}else{b.cssText="";scrollTo(0,y)}}).observe(d,{attributes:true,attributeFilter:["open"]})}
