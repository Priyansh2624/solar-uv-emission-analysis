"""Process all mapped regions with available FITS pairs; no fixed sample size."""
import argparse, re
from pathlib import Path
import pandas as pd
import numpy as np

def main():
    import sunpy.map
    import astropy.units as u
    from astropy.time import Time
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('mapped','aia','hmi','output'): p.add_argument(name,type=Path)
    p.add_argument('--dayfirst',action='store_true')
    p.add_argument('--min-coverage',type=float,default=.99)
    p.add_argument('--max-seconds',type=float,default=720)
    a=p.parse_args(); a.output.mkdir(parents=True,exist_ok=True)
    df=pd.read_csv(a.mapped); dates=pd.to_datetime(df['Date'],dayfirst=a.dayfirst,errors='raise')
    noaa_col=next(c for c in ('NOAA_Normalized','NOAA_Number','NOAA Number','NOAA') if c in df)
    aia_index={}; hmi_index={}
    for f in a.aia.rglob('*.fits'):
        m=re.search(r'AIA1600_NOAA(\d+)_HARP(\d+)_(\d{8}T\d{6})UTC',f.name)
        if m: aia_index.setdefault((int(m[1]),int(m[2]),m[3][:8]),[]).append(f)
    for f in a.hmi.rglob('*.fits'):
        m=re.search(r'\.([0-9]+)\.(\d{8})_(\d{6})_TAI\.bitmap',f.name)
        if m: hmi_index.setdefault(int(m[1]),[]).append((f,Time(f'{m[2][:4]}-{m[2][4:6]}-{m[2][6:]}T{m[3][:2]}:{m[3][2:4]}:{m[3][4:]}',scale='tai')))
    rows=[]; audit=[]
    for (_,r),date in zip(df.iterrows(),dates):
        if not 2014<=date.year<=2024: continue
        record={'Date':date.date().isoformat(),'NOAA_Number':r[noaa_col],'HARP':r['HARP']}
        try:
            n,h=int(r[noaa_col]),int(r['HARP']); candidates=aia_index.get((n,h,date.strftime('%Y%m%d')),[])
            pairs=[]
            for f in candidates:
                stamp=re.search(r'(\d{8}T\d{6})UTC',f.name)[1]; t=Time(pd.to_datetime(stamp,format='%Y%m%dT%H%M%S').to_pydatetime(),scale='utc')
                for b,bt in hmi_index.get(h,[]):
                    delta=abs((t-bt).sec)
                    if delta<=a.max_seconds: pairs.append((delta,str(f),str(b)))
            if not pairs: raise ValueError('No temporally matched FITS pair')
            delta,f,b=min(pairs); record.update(AIA_Path=f,HMI_Path=b,Time_difference_s=delta)
            am,bm=sunpy.map.Map(f),sunpy.map.Map(b)
            if int(am.meta['wavelnth'])!=1600 or int(am.meta['quality'])!=0: raise ValueError('AIA wavelength or quality check failed')
            if int(bm.meta['harpnum'])!=h: raise ValueError('HARP header mismatch')
            rotated=bm.rotate(angle=180*u.deg,order=0,missing=0)
            projected=am.reproject_to(rotated.wcs,shape_out=rotated.data.shape)
            mask=np.isin(rotated.data,[33,34]); valid=mask & np.isfinite(projected.data)
            coverage=valid.sum()/mask.sum() if mask.any() else 0
            if not valid.any() or coverage<a.min_coverage: raise ValueError(f'Insufficient coverage: {coverage}')
            values=projected.data[valid]; stem=f'{date:%Y%m%d}_NOAA{n}_HARP{h}'
            for folder,mp in [('aia_reprojected',projected),('bitmap_masks',sunpy.map.Map(mask.astype('uint8'),rotated.meta))]:
                dest=a.output/folder/str(date.year);dest.mkdir(parents=True,exist_ok=True);mp.save(dest/(stem+'.fits'),overwrite=True)
            rows.append(dict(record,year=date.year,Total_intensity=float(values.sum()),Intensity_Mean=float(values.mean()),Intensity_Median=float(np.median(values)),Coverage=coverage,Selected_pixels=int(mask.sum()),Valid_pixels=int(valid.sum()),Intensity_unit=str(am.unit)))
            audit.append(dict(record,Status='PASS'))
        except Exception as e: audit.append(dict(record,Status='FAIL',Reason=str(e)))
    result=pd.DataFrame(rows); pd.DataFrame(audit).to_csv(a.output/'processing_audit.csv',index=False)
    if result.empty: raise SystemExit('No successful observations; inspect processing_audit.csv')
    result.to_csv(a.output/'all_years_intensity.csv',index=False)
    for year,group in result.groupby('year'): group.to_csv(a.output/f'{year}_intensity.csv',index=False)
    print(f'Successful rows: {len(result)} / {len(audit)}')
if __name__=='__main__': main()
