"""Fill missing HARP identifiers only from unambiguous verified recoveries."""
import argparse
import pandas as pd
p=argparse.ArgumentParser(description=__doc__)
for n in ('mapped','recovered','output'): p.add_argument(n)
p.add_argument('--dayfirst',action='store_true'); a=p.parse_args()
m=pd.read_csv(a.mapped); r=pd.read_csv(a.recovered)
for d in (m,r):
    d['_date']=pd.to_datetime(d.Date,dayfirst=a.dayfirst,errors='raise').dt.date
    d['_noaa']=pd.to_numeric(d.NOAA_Normalized,errors='raise')
r=r[r.Verification.isin(['STRONG','NOAA_MATCH'])].dropna(subset=['HARP'])
lookup=r.groupby(['_date','_noaa']).HARP.agg(lambda x: x.iloc[0] if x.nunique()==1 else float('nan'))
missing=m.HARP.isna(); m.loc[missing,'HARP']=[lookup.get((d,n),float('nan')) for d,n in zip(m.loc[missing,'_date'],m.loc[missing,'_noaa'])]
m.drop(columns=['_date','_noaa']).to_csv(a.output,index=False)
