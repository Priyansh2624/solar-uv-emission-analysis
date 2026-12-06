import os
import glob
import pandas as pd
import drms
from datetime import timedelta
import numpy as np
import math
from sunpy.map import Map

dir_path= r"D:\Minor_project\data"
# list all files inside the directories

files=glob.glob(os.path.join(dir_path, '**/*.bitmap.fits'), recursive=True)

print(f"Total number of files found: {len(files)}")
# print(files[9])
# Extract only the base names
base_names = [os.path.basename(f) for f in files]
print(base_names[9])
    
CSV_FILE = r"D:\Minor_project\Disc_Centre_CSV\mapped\2014_disc_centre_mapped.csv" #Disc_Centre_CSV/mapped/2014_disc_centre_mapped.csv
df = pd.read_csv( CSV_FILE)
# print(df.head())
# print(df.columns)
# print each rows of the dataframe
for index, row in df.iterrows():
    if math.isnan(row['HARP']):
        continue
    dt_str = pd.to_datetime(row['Date']).strftime('%Y%m%d_%H%M%S')

    # print((pd.to_datetime(row['Date'])).dt.strftime('%Y%m%d%H%M%S').astype(int))
    f_string=f"hmi.sharp_720s.{int(row['HARP'])}.{dt_str}_TAI.bitmap.fits"
    f_idx=np.where(np.array(base_names)==f_string)[0]
    # print(f_string)
    print(f_idx)
    # print( base_names[f_idx[0]] if len(f_idx)>0 else "File not found")
    if len(f_idx)>0:
        print(base_names[f_idx[0]], files[f_idx[0]] )
        study_file=Map(files[f_idx[0]]) 
        # study_file.peek()
        print(study_file.date)