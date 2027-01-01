import yfinance as yf
T="^FCHI AC.PA AI.PA AIR.PA MT.AS CS.PA BNP.PA EN.PA BVI.PA CAP.PA CA.PA ACA.PA BN.PA DSY.PA FGR.PA ENGI.PA EL.PA ERF.PA ENX.PA RMS.PA KER.PA OR.PA LR.PA MC.PA ML.PA ORA.PA RI.PA PUB.PA RNO.PA SAF.PA SGO.PA SAN.PA SU.PA GLE.PA STLAP.PA STMPA.PA HO.PA TTE.PA URW.PA VIE.PA DG.PA FTSEMIB.MI A2A.MI AMP.MI AVIO.MI AZM.MI BGN.MI BMED.MI BMPS.MI BAMI.MI BPE.MI BC.MI BZU.MI CPR.MI ENEL.MI ENI.MI RACE.MI FCT.MI FBK.MI G.MI HER.MI ISP.MI INW.MI IG.MI LDO.MI LTMC.MI MB.MI MONC.MI NEXI.MI PIRC.MI PST.MI PRY.MI SPM.MI SRG.MI STLAM.MI STMMI.MI TPRO.MI TIT.MI TEN.MI TRN.MI UCG.MI UNI.MI".split()
d=yf.download(T,period="2y",interval="1d",group_by="ticker",auto_adjust=False,progress=False,threads=4)
i5=yf.download(T,period="5d",interval="5m",group_by="ticker",auto_adjust=False,progress=False,threads=4)
for t in T:
    try:
        c=d[t]["Close"].dropna();q=i5[t]["Close"].dropna();m=yf.Ticker(t).info
        v=d[t]["Volume"].dropna()
        print(t,len(c),c.index[0].date(),c.index[-1].date(),round(float(c.iloc[-1]),3),q.index[-1] if len(q) else "SIN5M",m.get("currency"),m.get("longName"),int(v.iloc[-20:].mean()),"saltos",int((c.pct_change().abs()>.25).sum()),sep="|")
    except Exception as e: print(t,"FALLO",repr(e)[:150])
