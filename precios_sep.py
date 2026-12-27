import json,urllib.request
d=json.load(urllib.request.urlopen("https://olongomartin.github.io/vigia-ibex/datos.json"))
for x in d["prods"]:
    if x["clase"]!="fondo": continue
    k=[(x["f"][i],x["c"][i]) for i in range(len(x["f"])) if "2026-09-03"<=x["f"][i]<="2026-09-11"]
    if x["grupo"]=="monetario" or (k and k[0][1] and k[0][1]>1000): print("RES",x["nombre"],x["isin"],x["ticker"],k,"ahora",x["cierre"],x["fecha"])
