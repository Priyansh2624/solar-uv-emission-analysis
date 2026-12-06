import traceback
from pathlib import Path

import numpy as np
import pandas as pd
import astropy.units as u
import sunpy.map

from aiapy.calibrate import correct_degradation
from aiapy.calibrate.util import get_correction_table


# ============================================================
# CONFIGURATION
# ============================================================

BASE_DIR = Path(r"D:\Minor_project\data")

INPUT_DIR = BASE_DIR / "aia_1600"

OUTPUT_DIR = BASE_DIR / "aia_1600_calibrated"

REPORT_DIR = BASE_DIR / "AIA_calibration_report"

REPORT_FILE = REPORT_DIR / "AIA_calibration_report_2014_2024.csv"

YEARS = range(2014, 2025)

FITS_EXTENSIONS = {".fits", ".fit", ".fts"}

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
REPORT_DIR.mkdir(parents=True, exist_ok=True)


# ============================================================
# LOAD DEGRADATION CORRECTION TABLE
# ============================================================

print("=" * 60)
print("LOADING AIA DEGRADATION CORRECTION TABLE")
print("=" * 60)

try:

    correction_table = get_correction_table("JSOC")

    print("Correction table loaded successfully.")

except Exception as error:

    print("Could not load correction table.")
    print(repr(error))

    raise SystemExit(
        "Check internet connection and try again."
    )


# ============================================================
# HELPER FUNCTIONS
# ============================================================

def get_bunit(aia_map):

    bunit = aia_map.meta.get("bunit", "")

    return str(bunit).lower().replace(" ", "")


def check_wavelength(aia_map):

    wavelength = aia_map.meta.get("wavelnth")

    if wavelength is None:

        raise ValueError("WAVELNTH missing from FITS header.")

    if not np.isclose(float(wavelength), 1600, atol=1):

        raise ValueError(
            f"Incorrect wavelength: {wavelength}"
        )


def check_observation_year(aia_map, expected_year):

    if aia_map.date is None:

        raise ValueError("Observation date missing.")

    actual_year = aia_map.date.datetime.year

    if actual_year != expected_year:

        raise ValueError(
            f"Year mismatch: expected {expected_year}, "
            f"found {actual_year}"
        )


def normalize_to_dn_per_second(aia_map):

    """
    Convert DN to DN/s if required.

    If the image is already DN/s, do not normalize again.
    """

    bunit = get_bunit(aia_map)

    # Already normalized
    if bunit in {
        "dn/s",
        "dnsec-1",
        "dn/s-1",
        "dns-1",
        "dn*s-1"
    }:

        print("Image already in DN/s.")
        print("Skipping exposure normalization.")

        return aia_map

    # Original data in DN
    elif bunit == "dn":

        print("Image is in DN.")
        print("Converting to DN/s.")

        exposure_time = aia_map.exposure_time

        if exposure_time is None:

            raise ValueError("Exposure time unavailable.")

        if not np.isfinite(exposure_time.value):

            raise ValueError("Invalid exposure time.")

        if exposure_time <= 0 * u.s:

            raise ValueError("Exposure time must be positive.")

        normalized_map = aia_map / exposure_time

        print(
            f"Exposure normalization applied: {exposure_time}"
        )

        return normalized_map

    else:

        raise ValueError(
            f"Unsupported BUNIT: {bunit}. "
            "Inspect the original FITS header."
        )


def validate_corrected_map(corrected_map):

    data = np.asarray(corrected_map.data)

    if data.size == 0:

        raise ValueError("Empty corrected image.")

    if not np.any(np.isfinite(data)):

        raise ValueError("No finite image values.")

    return {

        "Image_shape": str(data.shape),

        "Minimum_value": float(np.nanmin(data)),

        "Maximum_value": float(np.nanmax(data)),

        "Mean_value": float(np.nanmean(data)),

        "BUNIT": get_bunit(corrected_map)

    }


# ============================================================
# PROCESS ONE AIA FITS FILE
# ============================================================

def process_aia_file(input_path, output_path, year):

    try:

        print("\n" + "-" * 60)

        print(f"Processing: {input_path.name}")

        # ----------------------------------------------------
        # STEP 1: READ FITS FILE
        # ----------------------------------------------------

        aia_map = sunpy.map.Map(str(input_path))

        # ----------------------------------------------------
        # STEP 2: CHECK WAVELENGTH
        # ----------------------------------------------------

        check_wavelength(aia_map)

        # ----------------------------------------------------
        # STEP 3: CHECK OBSERVATION YEAR
        # ----------------------------------------------------

        check_observation_year(aia_map, year)

        # ----------------------------------------------------
        # STEP 4: EXPOSURE NORMALIZATION
        # ----------------------------------------------------

        aia_map = normalize_to_dn_per_second(aia_map)

        # ----------------------------------------------------
        # STEP 5: DEGRADATION CORRECTION
        # ----------------------------------------------------

        print("Applying AIA degradation correction...")

        corrected_map = correct_degradation(
            aia_map,
            correction_table=correction_table
        )

        # ----------------------------------------------------
        # STEP 6: VALIDATE
        # ----------------------------------------------------

        validation = validate_corrected_map(corrected_map)

        # ----------------------------------------------------
        # STEP 7: SAVE CORRECTED FITS
        # ----------------------------------------------------

        output_path.parent.mkdir(
            parents=True,
            exist_ok=True
        )

        corrected_map.save(
            str(output_path),
            filetype="fits",
            overwrite=False
        )

        print("SUCCESS")

        print(f"Saved: {output_path}")

        print(f"Image shape: {validation['Image_shape']}")

        print(f"BUNIT: {validation['BUNIT']}")

        return {

            "Year": year,

            "Input_file": str(input_path),

            "Output_file": str(output_path),

            "Status": "SUCCESS",

            "Observation_date": str(corrected_map.date),

            "Wavelength": 1600,

            **validation,

            "Error": ""

        }

    except Exception as error:

        print("\nFAILED")

        print(repr(error))

        traceback.print_exc()

        return {

            "Year": year,

            "Input_file": str(input_path),

            "Output_file": str(output_path),

            "Status": "FAILED",

            "Observation_date": "",

            "Wavelength": 1600,

            "Image_shape": "",

            "Minimum_value": np.nan,

            "Maximum_value": np.nan,

            "Mean_value": np.nan,

            "BUNIT": "",

            "Error": repr(error)

        }


# ============================================================
# MAIN PIPELINE
# ============================================================

print("\n")

print("=" * 60)

print("AIA 1600 ANGSTROM CALIBRATION PIPELINE")

print("PROCESSING YEARS: 2014–2024")

print("=" * 60)


results = []

total_files = 0

successful_files = 0

failed_files = 0

skipped_files = 0


for year in YEARS:

    print("\n")

    print("=" * 60)

    print(f"PROCESSING YEAR: {year}")

    print("=" * 60)

    year_input_dir = INPUT_DIR / str(year)

    year_output_dir = OUTPUT_DIR / str(year)

    if not year_input_dir.exists():

        print(f"Directory not found: {year_input_dir}")

        continue

    year_output_dir.mkdir(
        parents=True,
        exist_ok=True
    )

    fits_files = sorted(

        path for path in year_input_dir.rglob("*")

        if path.is_file()

        and path.suffix.lower() in FITS_EXTENSIONS

    )

    print(f"Found {len(fits_files)} FITS files.")

    for input_path in fits_files:

        total_files += 1

        relative_path = input_path.relative_to(
            year_input_dir
        )

        output_path = year_output_dir / relative_path

        # ----------------------------------------------------
        # SKIP EXISTING OUTPUT FILES
        # ----------------------------------------------------

        if output_path.exists():

            print(f"Skipping existing: {output_path.name}")

            skipped_files += 1

            results.append({

                "Year": year,

                "Input_file": str(input_path),

                "Output_file": str(output_path),

                "Status": "SKIPPED_EXISTING",

                "Observation_date": "",

                "Wavelength": 1600,

                "Image_shape": "",

                "Minimum_value": np.nan,

                "Maximum_value": np.nan,

                "Mean_value": np.nan,

                "BUNIT": "",

                "Error": ""

            })

            continue

        # ----------------------------------------------------
        # PROCESS FILE
        # ----------------------------------------------------

        result = process_aia_file(
            input_path,
            output_path,
            year
        )

        results.append(result)

        if result["Status"] == "SUCCESS":

            successful_files += 1

        else:

            failed_files += 1

        # Save progress after every file

        pd.DataFrame(results).to_csv(
            REPORT_FILE,
            index=False
        )


# ============================================================
# FINAL REPORT
# ============================================================

report = pd.DataFrame(results)

report.to_csv(
    REPORT_FILE,
    index=False
)


print("\n")

print("=" * 60)

print("CALIBRATION PIPELINE COMPLETED")

print("=" * 60)

print(f"Total files encountered: {total_files}")

print(f"Successfully calibrated: {successful_files}")

print(f"Failed: {failed_files}")

print(f"Skipped existing: {skipped_files}")

print("\nCorrected FITS directory:")

print(OUTPUT_DIR)

print("\nCalibration report:")

print(REPORT_FILE)


if not report.empty:

    print("\nSTATUS SUMMARY:")

    print(report["Status"].value_counts())

    print("\nYEAR-WISE SUMMARY:")

    print(

        report.groupby(
            ["Year", "Status"]
        ).size().unstack(fill_value=0)

    )


print("\nPIPELINE FINISHED.")