import csv,time,json
from datetime import datetime
import yfinance as yf
ps=[p for p in csv.DictReader(open('productos.csv',encoding='utf-8'),delimiter='|',quoting=csv.QUOTE_NONE) if p['clase']=='fondo']
tk=[p['ticker'] for p in ps];t0=time.time()
df=yf.download(tk,period='1mo',interval='1d',group_by='ticker',auto_adjust=False,progress=False,threads=4)
print('descarga',round(time.time()-t0,1),'s',len(tk))
for p in ps:
    t=p['ticker']
    try: c=df[t]['Close'].dropna();a=[(str(i.date()),round(float(v),4)) for i,v in c.iloc[-3:].items()]
    except Exception as e: a=repr(e)
    try:
        q=yf.Ticker(t);h=q.history(period='5d');m=q.history_metadata;b=(str(datetime.utcfromtimestamp(m['regularMarketTime']) if not hasattr(m['regularMarketTime'],'date') else m['regularMarketTime']),m['regularMarketPrice'],m.get('currency'))
    except Exception as e: b=repr(e)
    try: i=q.info;d=(i.get('regularMarketPrice'),i.get('regularMarketPreviousClose'),str(datetime.utcfromtimestamp(i['regularMarketTime'])) if i.get('regularMarketTime') else None)
    except Exception as e: d=repr(e)[:80]
    print(t,p['isin'],p['nombre'][:28],'|',a,'|',b,'|',d)
