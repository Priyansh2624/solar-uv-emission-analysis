from astropy.io import fits
import numpy as np

file = r"D:\Minor_project\data\intensity_results\intensity_maps\2014\hmi.sharp_720s.3542.20140101_000000_TAI_AIA1600_intensity.fits"

with fits.open(file) as hdul:

    intensity_data = hdul[0].data

    total_intensity = np.nansum(intensity_data)

    print("Total intensity:", total_intensity)

    print("Mean intensity:", np.nanmean(intensity_data))