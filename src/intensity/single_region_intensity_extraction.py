import numpy as np
import matplotlib.pyplot as plt
import astropy.units as u
import sunpy.map

# File paths
bitmap_file = r"D:\Minor_project\data\bitmap\2014\hmi.sharp_720s.3542.20140101_000000_TAI.bitmap.fits"

aia_file = r"D:\Minor_project\data\aia_1600\2014\AIA1600_NOAA1937_HARP3542_20140101T000013UTC.fits"

# 1. Load images
bitmap = sunpy.map.Map(bitmap_file)
aia = sunpy.map.Map(aia_file)

# 2. Rotate HMI bitmap by 180 degrees
bitmap_rotated = bitmap.rotate(
    angle=180 * u.deg,
    missing=0
) 

# 3. Reproject AIA onto rotated bitmap WCS
aia_map = aia.reproject_to(bitmap_rotated.wcs)

print("Rotated bitmap shape:", bitmap_rotated.data.shape)
print("Reprojected AIA shape:", aia_map.data.shape)

# 4. Generate mask using bitmap values > 32
bit_mask = np.where(
    bitmap_rotated.data > 32,
    1,
    0
)

# 5. Extract AIA intensity
intensity = aia_map.data * bit_mask

# 6. Calculate total intensity
total_intensity = np.nansum(intensity)

print("Total intensity:", total_intensity)

# 7. Calculate coverage
selected_pixels = np.count_nonzero(bit_mask)

valid_pixels = np.count_nonzero(
    (bit_mask == 1) & np.isfinite(aia_map.data)
)

coverage = (
    valid_pixels / selected_pixels
    if selected_pixels > 0
    else 0
)

print("Selected pixels:", selected_pixels)
print("Valid pixels:", valid_pixels)
print("Coverage:", coverage)

# 8. Display extracted intensity
plt.figure(figsize=(10, 8))
plt.imshow(intensity, cmap="hot", origin="lower")
plt.colorbar(label="AIA 1600 Å intensity")
plt.title("AIA 1600 Å Intensity over HMI Bitmap Mask")
plt.show()

# 9. Save intensity FITS
intensity_map = sunpy.map.Map(
    intensity,
    aia_map.meta
)

intensity_map.meta["TOTINT"] = float(total_intensity)

intensity_map.save(
    r"C:\Users\Priyansh\Downloads\intensity_map.fits",
    overwrite=True
)

print("Intensity FITS saved successfully.")

