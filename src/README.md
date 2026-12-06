# Source Code

Python scripts for NOAA–HARP mapping, SDO/HMI and AIA acquisition, calibration, reprojection, UV intensity extraction and Hale classification analysis (2014–2024).

## Directory guide

### `acquisition/`

- [`download_aia_hmi_multi_year.py`](acquisition/download_aia_hmi_multi_year.py) — Download aia hmi multi year.
- [`download_aia_hmi_single_year.py`](acquisition/download_aia_hmi_single_year.py) — Download aia hmi single year.

### `analysis/`

- [`extract_magnetic_flux.py`](analysis/extract_magnetic_flux.py) — Extract magnetic flux.
- [`hale_classification_analysis.py`](analysis/hale_classification_analysis.py) — Hale classification analysis.
- [`hale_intensity_temporal_analysis.py`](analysis/hale_intensity_temporal_analysis.py) — Hale intensity temporal analysis.
- [`merge_intensity_magnetic_flux.py`](analysis/merge_intensity_magnetic_flux.py) — Merge intensity magnetic flux.

### `calibration/`

- [`aia_radiometric_calibration.py`](calibration/aia_radiometric_calibration.py) — Aia radiometric calibration.

### `diagnostics/`

- [`diagnose_failed_active_regions.py`](diagnostics/diagnose_failed_active_regions.py) — Diagnose failed active regions.
- [`diagnose_single_noaa_region.py`](diagnostics/diagnose_single_noaa_region.py) — Diagnose single noaa region.
- [`inspect_magnetic_field_fits.py`](diagnostics/inspect_magnetic_field_fits.py) — Inspect magnetic field fits.

### `intensity/`

- [`batch_intensity_extraction.py`](intensity/batch_intensity_extraction.py) — Batch intensity extraction.
- [`combine_yearwise_intensity.py`](intensity/combine_yearwise_intensity.py) — Combine yearwise intensity.
- [`single_region_intensity_extraction.py`](intensity/single_region_intensity_extraction.py) — Single region intensity extraction.

### `legacy/`

- [`download_aia_hmi_initial.py`](legacy/download_aia_hmi_initial.py) — Download aia hmi initial.
- [`hale_classification_analysis_initial.py`](legacy/hale_classification_analysis_initial.py) — Hale classification analysis initial.
- [`historical_subset_intensity_verification.py`](legacy/historical_subset_intensity_verification.py) — Historical subset intensity verification.

### `mapping/`

- [`harp_noaa_mapping.py`](mapping/harp_noaa_mapping.py) — Harp noaa mapping.
- [`merge_recovered_harp.py`](mapping/merge_recovered_harp.py) — Merge recovered harp.
- [`recover_missing_harp.py`](mapping/recover_missing_harp.py) — Recover missing harp.
- [`verify_recovered_harp.py`](mapping/verify_recovered_harp.py) — Verify recovered harp.

### `verification/`

- [`verify_aia_hmi_pairs.py`](verification/verify_aia_hmi_pairs.py) — Verify aia hmi pairs.
- [`verify_bitmap_continuum.py`](verification/verify_bitmap_continuum.py) — Verify bitmap continuum.
- [`verify_download_inventory.py`](verification/verify_download_inventory.py) — Verify download inventory.
- [`verify_harp_file_matching.py`](verification/verify_harp_file_matching.py) — Verify harp file matching.
- [`verify_harp_noaa_headers.py`](verification/verify_harp_noaa_headers.py) — Verify harp noaa headers.
- [`verify_intensity_fits.py`](verification/verify_intensity_fits.py) — Verify intensity fits.
- [`verify_mapped_date_coverage.py`](verification/verify_mapped_date_coverage.py) — Verify mapped date coverage.

## Full-dataset workflow

1. Process SRS and select disc-centre regions using the notebooks.
2. Map NOAA identifiers, recover missing HARPs and verify them.
3. Merge verified recoveries using the new merge utility (accepts STRONG and NOAA_MATCH only).
4. Download HMI bitmaps and AIA 1600 Å observations; calibrate AIA if required.
5. Run the new batch intensity script on the complete mapped CSV and FITS directories. It discovers pairs from the original downloader filename convention, with no fixed observation count. It saves reprojected FITS, binary masks, annual and combined intensity CSVs, and an audit. Use the calibrated AIA directory if calibrated intensities are desired; filenames must preserve the downloader identifiers and timestamps.
6. Optionally query SHARP CEA USFLUX and merge with intensity measurements.
7. Configure and run the original Hale analysis scripts.

```bash
python src/mapping/merge_recovered_harp.py mapped.csv recovered_verified.csv final_mapped.csv
python src/intensity/batch_intensity_extraction.py final_mapped.csv path/to/aia path/to/bitmap output
python src/analysis/extract_magnetic_flux.py output/all_years_intensity.csv output/flux.csv
python src/analysis/merge_intensity_magnetic_flux.py output/all_years_intensity.csv output/flux.csv output/intensity_magnetic_flux_2014_2024.csv
python src/intensity/combine_yearwise_intensity.py output output/combined.csv
```

Use `--dayfirst` for day-first input dates. The new batch uses nearest filename timestamps (TAI converted to UTC), a 720-second maximum separation, AIA quality zero, HARP header matching, nearest-neighbor bitmap rotation by 180°, mask values 33/34 and 99% finite coverage by default. These are proposed defaults based on the supplied verification implementation, not a validated reproduction of the historical full sample. Review header timestamps, NOAA associations, orientation, calibration units, duplicate records and failed rows before scientific use. The audit is not an input restriction. The full sample size is determined by the actual inputs and checks; approximately 1,200 is not verified.

## Legacy and verification

All original scripts are retained, including the historical restricted-subset intensity verification under `legacy/`. It is not used by the full-dataset workflow. Verification scripts are scientific checks, not unit tests. Original scripts still require local path and year configuration; the original analysis scripts may require column/path adaptation for new outputs. The new utilities are reconstructed additions, not recovered original research code. No live JSOC queries or FITS processing were run during packaging.

## Setup

Install `requirements.txt` at repository root. Replace `YOUR_REGISTERED_JSOC_EMAIL` with your registered address where needed. Keep raw and calibrated data separate. USFLUX is a patch-level measurement and may cover multiple NOAA regions; do not interpret it as isolated NOAA-region flux without further validation.
