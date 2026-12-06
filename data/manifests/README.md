# Observation manifest

[Observation manifest, 2014–2024](./observation_manifest_2014_2024.csv) indexes the 1,245 dated NOAA region and HARP combinations in the project's annual AIA–HMI diagnostics. Of these, 1,243 entered the UV results and 1,242 also have a magnetic flux measurement. The two records with zero valid selected pixels are retained here to document their exclusion.

## How to find an observation

1. Find the row by date, NOAA region number and HARP number.
2. Open the ZIP at the repository-relative path in `diagnostics_archive`. Inside it, open the CSV named in `diagnostics_member`.
3. Match the same date, NOAA number and HARP. Use this key to find the observation in the [results table](../../results/intensity_magnetic_flux_2014_2024_hale.csv) when `in_UV_results` equals 1.

For example, NOAA 1937 on 2014-01-01 matches HARP 3542. Its diagnostics are in `data/aia_reprojected/2014.zip`, inside `2014/2014_pair_diagnostics.csv`.

## Columns

| Column | Meaning |
| --- | --- |
| `Date`, `NOAA_Number`, `HARP` | Observation date (YYYY-MM-DD), NOAA region number as recorded in the project, and HMI Active Region Patch number. Together these identify a row. |
| `HMI_T_REC`, `AIA_T_REC` | HMI and AIA record times copied from the diagnostic tables in their original formats. |
| `AIA_wavelength_A` | AIA observing wavelength in ångströms. |
| `HMI_bitmap_filename` | FITS basename recorded in the measurement table. Blank where no filename was recorded. |
| `diagnostics_archive`, `diagnostics_member` | Repository path to the annual ZIP and path of the diagnostic CSV inside it. |
| `valid_AIA_pixels` | Selected HMI bitmap pixels with valid AIA data. |
| `in_UV_results` | 1 if the dated observation appears in the UV results table, otherwise 0. |
| `has_flux_in_results` | 1 if the results table contains a magnetic flux measurement for the observation, otherwise 0. |
| `diagnostic_flags` | Original flags from the processing diagnostics. A blank means no flag text was recorded. |
