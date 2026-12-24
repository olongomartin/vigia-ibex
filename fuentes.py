import urllib.request,re,html
F="""https://e00-expansion.uecdn.es/rss/mercados.xml
https://e00-expansion.uecdn.es/rss/economia.xml
https://e00-expansion.uecdn.es/rss/empresas.xml
https://www.eleconomista.es/rss/rss-mercados.php
https://www.eleconomista.es/rss/rss-empresas-finanzas.php
https://feeds.elpais.com/mrss-s/pages/ep/site/cincodias.elpais.com/section/mercados-financieros/portada
https://feeds.elpais.com/mrss-s/pages/ep/site/cincodias.elpais.com/portada
https://www.bolsamania.com/rss/noticias.xml
https://es.investing.com/rss/news_25.rss
https://es.investing.com/rss/news_14.rss
https://www.ecb.europa.eu/rss/press.html
https://www.europapress.es/rss/rss.aspx?ch=00136
https://www.abc.es/rss/2.0/economia/
https://rss.elconfidencial.com/mercados/
https://www.cnmv.es/portal/Otros-Accesos/RSS.aspx
https://news.google.com/rss/search?q=IBEX+35+when:1d&hl=es&gl=ES&ceid=ES:es""".split()
for u in F:
    try:
        b=urllib.request.urlopen(urllib.request.Request(u,headers={"User-Agent":"Mozilla/5.0 (vigia-ibex; uso personal)"}),timeout=20).read()
        t=b.decode('iso-8859-15' if b'iso-8859' in b[:200].lower() else 'utf-8','replace');it=re.findall(r'<item[ >].*?</item>',t,re.S)
        print('\n##',u,len(it))
        for x in it[:7]:
            g=lambda k:html.unescape(re.sub(r'<!\[CDATA\[|\]\]>|<[^>]+>','',(re.search(rf'<{k}[^>]*>(.*?)</{k}>',x,re.S) or [0,''])[1])).strip()
            print('  -',g('pubDate')[:31],'|',g('title')[:130],'|',g('description')[:60].replace('\n',' '))
    except Exception as e:print('\n##',u,'ERR',type(e).__name__,getattr(e,'code',''))
