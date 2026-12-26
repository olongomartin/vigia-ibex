import noticias
from datetime import datetime, timezone
F=[("CNBC","https://search.cnbc.com/rs/search/combinedcms/view.xml?partnerId=wrss01&id=10000664"),("CNBC top","https://search.cnbc.com/rs/search/combinedcms/view.xml?partnerId=wrss01&id=100003114"),("CNBC mkts","https://search.cnbc.com/rs/search/combinedcms/view.xml?partnerId=wrss01&id=15839135"),("CNBC eco","https://search.cnbc.com/rs/search/combinedcms/view.xml?partnerId=wrss01&id=20910258"),
("BBC","https://feeds.bbci.co.uk/news/business/rss.xml"),("Guardian","https://www.theguardian.com/uk/business/rss"),("Guardian stock","https://www.theguardian.com/business/stock-markets/rss"),
("MarketWatch","https://feeds.content.dowjones.io/public/rss/mw_topstories"),("MW pulse","https://feeds.content.dowjones.io/public/rss/mw_marketpulse"),("WSJ mkts","https://feeds.content.dowjones.io/public/rss/RSSMarketsMain"),
("Yahoo","https://finance.yahoo.com/news/rssindex"),("Investing","https://www.investing.com/rss/news_25.rss"),("Investing eco","https://www.investing.com/rss/news_14.rss"),("CoinDesk","https://www.coindesk.com/arc/outboundfeeds/rss/"),("Euronews","https://www.euronews.com/rss?level=vertical&name=business"),("Sky","https://feeds.skynews.com/feeds/rss/business.xml"),("DW","https://rss.dw.com/rdf/rss-en-bus")]
for n,u in F:
    try:
        x=sorted(noticias.leer(u),key=lambda z:z[2],reverse=True); h=(datetime.now(timezone.utc)-x[0][2]).total_seconds()/3600 if x else None
        r=sum((datetime.now(timezone.utc)-z[2]).total_seconds()<96*3600 for z in x); print("OK",n,len(x),"96h",r,"última hace",h and round(h,1),x[0][1][:60] if x else "",flush=True)
        for t,_,f in x[:14]: print("   T",n,"|",t[:150])
    except Exception as e: print("MAL",n,type(e).__name__,str(e)[:60],flush=True)
