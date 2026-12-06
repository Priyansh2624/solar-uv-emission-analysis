import argparse
from pathlib import Path
import pandas as pd
p=argparse.ArgumentParser();p.add_argument('directory',type=Path);p.add_argument('output',type=Path);a=p.parse_args()
files=[a.directory/f'{y}_intensity.csv' for y in range(2014,2025)]; present=[f for f in files if f.exists()]
if not present: raise SystemExit('No yearly files found')
print('Missing years:',[f.name for f in files if not f.exists()]); d=pd.concat([pd.read_csv(f) for f in present],ignore_index=True)
if d.duplicated(['Date','NOAA_Number','HARP']).any(): raise ValueError('Duplicate observation keys')
d.to_csv(a.output,index=False)
