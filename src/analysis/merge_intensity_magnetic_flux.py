import argparse
import pandas as pd
p=argparse.ArgumentParser();p.add_argument('intensity');p.add_argument('flux');p.add_argument('output');a=p.parse_args()
i=pd.read_csv(a.intensity);f=pd.read_csv(a.flux);keys=['Date','NOAA_Number','HARP'];i.merge(f,on=keys,how='left',validate='one_to_one').to_csv(a.output,index=False)
