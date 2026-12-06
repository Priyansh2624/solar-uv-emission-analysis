"""Retrieve nearest SHARP CEA USFLUX for each processed HMI observation."""
import argparse,re
import pandas as pd
import drms
from astropy.time import Time
p=argparse.ArgumentParser(description=__doc__);p.add_argument('intensity');p.add_argument('output');a=p.parse_args()
d=pd.read_csv(a.intensity); client=drms.Client(); rows=[]
for _,r in d.iterrows():
    out={k:r[k] for k in ('Date','NOAA_Number','HARP')}
    try:
        m=re.search(r'(\d{8})_(\d{6})_TAI',r.HMI_Path); stamp=f'{m[1][:4]}.{m[1][4:6]}.{m[1][6:]}_{m[2][:2]}:{m[2][2:4]}:{m[2][4:]}_TAI'
        q=client.query(f'hmi.sharp_cea_720s[{int(r.HARP)}][{stamp}]',key='T_REC,USFLUX,QUALITY')
        if len(q)!=1 or int(q.iloc[0].QUALITY)!=0: raise ValueError('Missing or nonzero-quality SHARP record')
        out.update(Magnetic_flux=float(q.iloc[0].USFLUX),Flux_T_REC=q.iloc[0].T_REC,Flux_status='PASS')
    except Exception as e: out.update(Flux_status='FAIL',Flux_reason=str(e))
    rows.append(out)
pd.DataFrame(rows).to_csv(a.output,index=False)
