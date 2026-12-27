import subprocess,sys
subprocess.run([sys.executable,"-m","pip","install","-q","playwright"],check=True)
from playwright.sync_api import sync_playwright as P
with P() as p:
    b=p.chromium.launch(channel="chrome");c=b.new_context(viewport=dict(width=393,height=852),locale="es-ES");g=c.new_page()
    g.on("console",lambda m:print("RES consola",m.type,m.text[:400]));g.on("pageerror",lambda e:print("RES error",e))
    g.on("requestfailed",lambda r:print("RES fallo",r.url[:90],r.failure));g.on("response",lambda r:print("RES resp",r.status,r.url[:90]) if "kraken" in r.url or r.status>399 else None)
    g.goto("https://olongomartin.github.io/vigia-ibex/");g.wait_for_selector("#li button");g.wait_for_timeout(5000)
    print("RES version",g.evaluate("[APP,!!INLINE,!!LV,LV&&Object.keys(LV.p).length,D.genc]"))
    try:print("RES directo",g.evaluate("precC().then(()=>'bien').catch(e=>String(e))"))
    except Exception as e:print("RES ex",e)
    g.evaluate("A.lab({dataset:{q:'acc'}})");g.wait_for_selector("#m table",timeout=20000);print("RES",g.inner_text("#m table").replace("\n"," | "))
    g.click("[data-a=labB]");g.wait_for_selector("#labR");print("RES",g.inner_text("#labR").replace("\n"," "))
    g.click('[data-lq=cri]');g.wait_for_timeout(300);print("RES",g.inner_text("#m table").replace("\n"," | "));g.click("[data-a=labB]");g.wait_for_selector("#labR");print("RES",g.inner_text("#labR").replace("\n"," "))
