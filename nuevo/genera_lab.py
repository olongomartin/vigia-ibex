import csv,json,time,sys
import vigia as v
from pathlib import Path
(v.DIR/"sitio").mkdir(exist_ok=True)
with open(v.DIR/"valores.csv",encoding="utf-8-sig",newline="") as fh: vs=[x for x in csv.DictReader(fh) if x["ticker"].strip()]
print("RES",len(v.monedas(vs)[0]))
dss,idx={},{}
for x in vs:
    t,m=x["ticker"].strip(),x["mercado"].strip()
    if x["grupo"].strip()=="Cripto": continue
    try:
        df=v.descargar(t,False,m)
        if t.startswith("^"): idx[m]=df; continue
        dss.setdefault(m,{})[t]=v.analizar(t,x["nombre"],df)[1]
    except Exception as e: print("RES fallo",t,e)
for m,ds in dss.items(): v.metodo(ds)
t0=time.time(); v.escribe_lab(dss,idx); print("RES segundos",time.time()-t0)
