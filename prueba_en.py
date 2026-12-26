import csv, noticias
v=list(csv.DictReader(open("valores.csv",encoding="utf-8-sig")))
for ing in (True,False):
    n,f=noticias.recoger(v,ing=ing); print("RES",ing,len(n),f)
    for x in n: print("N" if ing else "E",x["f"][5:16],x["s"],"|",x["tema"],x["d"],x["v"],"|",x["t"][:120])
