
"""
SOLAR AIA 1600 ANGSTROM INTENSITY EXTRACTION
============================================

PERIOD: 2014-2025

INPUT 1: Original mapped CSV
D:\\Minor_project\\Disc_Centre_CSV\\mapped\\all_years_mapped.csv

INPUT 2: Existing 739-row intensity manifest
D:\\Minor_project\\data\\Data1\\disc_centre_intensity_739_results\\intensity_input_manifest_739.csv

OUTPUT:
D:\\Minor_project\\data\\yearwise_intensity_739\\

YEARLY CSV COLUMNS:
    NOAA_Number
    HARP
    Intensity_Mean
    Intensity_Median

VERIFICATION BEFORE REPROJECTION:
1. Verify NOAA number, HARP and date against original mapped CSV.
2. Verify Mapped_Record_Match.
3. Verify Download_Log_Match.
4. Verify HMI_Identity_Check.
5. Verify AIA_Wavelength_Check.
6. Verify AIA_Quality_Check.
7. Verify AIA_Time_Check.
8. Verify AIA_Coverage_Check.
9. Verify AIA_Not_Reused_Check.
10. Verify Eligible_For_Single_NOAA_Intensity.
11. Verify actual HMI HARPNUM from FITS header.
12. Verify actual HMI T_REC date.
13. Verify actual AIA wavelength and quality.
14. Independently verify HMI-AIA time difference.

Only observations passing all checks are reprojected.

SCIENTIFIC METHOD:
- Rotate HMI bitmap by 180 degrees.
- Select bitmap values 33 and 34 only.
- Reproject AIA 1600 A onto the rotated HMI grid.
- Use finite AIA pixels within the target bitmap mask.
- Calculate mean and median.

Original FITS files are never modified.
No FITS files are downloaded.
"""

from pathlib import Path
from datetime import datetime
import re
import warnings
import sunpy
import numpy as np
import pandas as pd

import astropy.units as u
from astropy.time import Time
from astropy.io import fits

import sunpy.map


# ============================================================
# 1. PATHS AND SETTINGS
# ============================================================

MAPPED_CSV = Path(
    r"D:\Minor_project\Disc_Centre_CSV\mapped\all_years_mapped.csv"
)

MANIFEST_CSV = Path(
    r"D:\Minor_project\data\Data1\disc_centre_intensity_739_results\intensity_input_manifest_739.csv"
)

OUTPUT_ROOT = Path(
    r"D:\Minor_project\data\yearwise_intensity_739"
)

AUDIT_CSV = OUTPUT_ROOT / "verification_audit.csv"

FIRST_YEAR = 2014
LAST_YEAR = 2025

TARGET_BITMAP_VALUES = (33, 34)

MIN_AIA_MASK_COVERAGE = 0.90

MAX_TIME_DIFFERENCE_SECONDS = 180.0

REQUIRE_AIA_QUALITY_ZERO = True

REPROJECT_ALGORITHM = "interpolation"


# All checks recorded in the 739-row manifest must pass.
REQUIRED_MANIFEST_CHECKS = [
    "Mapped_Record_Match",
    "Download_Log_Match",
    "HMI_Identity_Check",
    "AIA_Wavelength_Check",
    "AIA_Quality_Check",
    "AIA_Time_Check",
    "AIA_Coverage_Check",
    "AIA_Not_Reused_Check",
    "Eligible_For_Single_NOAA_Intensity",
]


# ============================================================
# 2. GENERAL FUNCTIONS
# ============================================================

def clean_int(value):

    if pd.isna(value):
        return None

    s = str(value).strip()

    if s == "":
        return None

    if re.fullmatch(r"\d+\.0+", s):
        s = s.split(".")[0]

    if not re.fullmatch(r"\d+", s):
        raise ValueError(
            f"Invalid integer identifier: {value}"
        )

    return int(s)


def parse_date(value):

    s = str(value).strip()

    formats = [
        "%d-%m-%Y",
        "%Y-%m-%d",
        "%d/%m/%Y",
        "%Y/%m/%d",
    ]

    for fmt in formats:

        try:
            return datetime.strptime(s, fmt)

        except ValueError:
            pass

    raise ValueError(
        f"Cannot parse date: {value}"
    )


def manifest_bool(value):

    if isinstance(value, (bool, np.bool_)):
        return bool(value)

    if pd.isna(value):
        return False

    return str(value).strip().lower() in [
        "true",
        "1",
        "yes",
        "y",
    ]


# ============================================================
# 3. LOAD ORIGINAL MAPPED CSV
# ============================================================

def build_mapped_lookup():

    if not MAPPED_CSV.is_file():

        raise FileNotFoundError(
            f"Original mapped CSV not found:\n{MAPPED_CSV}"
        )

    df = pd.read_csv(
        MAPPED_CSV,
        dtype=str
    )

    required = [
        "Date",
        "NOAA Number",
        "HARP",
    ]

    for col in required:

        if col not in df.columns:

            raise ValueError(
                f"Column '{col}' missing from original mapped CSV"
            )

    lookup = set()

    normalized_lookup = {}

    for _, row in df.iterrows():

        try:

            date = parse_date(
                row["Date"]
            ).strftime("%Y-%m-%d")

            noaa = clean_int(
                row["NOAA Number"]
            )

            harp = clean_int(
                row["HARP"]
            )

            if noaa is None or harp is None:
                continue

            key = (date, noaa, harp)

            lookup.add(key)

            if "NOAA_Normalized" in df.columns:

                normalized = clean_int(
                    row["NOAA_Normalized"]
                )

                if normalized is not None:

                    normalized_lookup.setdefault(
                        key, set()
                    ).add(normalized)

        except Exception:
            continue

    print(
        f"Original mapped CSV records loaded: {len(lookup)}"
    )

    return lookup, normalized_lookup


# ============================================================
# 4. VERIFY MANIFEST ROW AGAINST ORIGINAL MAPPED CSV
# ============================================================

def verify_mapped_record(
    row,
    mapped_lookup,
    normalized_lookup
):

    date = parse_date(
        row["Date"]
    ).strftime("%Y-%m-%d")

    noaa = clean_int(
        row["NOAA Number"]
    )

    harp = clean_int(
        row["HARP_Number"]
    )

    if noaa is None or harp is None:

        raise ValueError(
            "Missing NOAA number or HARP"
        )

    key = (date, noaa, harp)

    if key not in mapped_lookup:

        raise ValueError(
            f"Record not found in original mapped CSV: {key}"
        )

    # Check NOAA_Normalized if available in both files.
    if (
        "NOAA_Normalized" in row.index
        and key in normalized_lookup
    ):

        manifest_normalized = clean_int(
            row["NOAA_Normalized"]
        )

        mapped_normalized = normalized_lookup[key]

        if (
            manifest_normalized is not None
            and manifest_normalized not in mapped_normalized
        ):

            raise ValueError(
                "NOAA_Normalized mismatch: "
                f"manifest={manifest_normalized}, "
                f"mapped CSV={mapped_normalized}"
            )

    return date, noaa, harp


# ============================================================
# 5. VERIFY ALL MANIFEST CHECKS
# ============================================================

def verify_manifest_checks(row):

    for check in REQUIRED_MANIFEST_CHECKS:

        if check not in row.index:

            raise ValueError(
                f"Missing manifest verification column: {check}"
            )

        if not manifest_bool(row[check]):

            raise ValueError(
                f"Manifest verification failed: {check}"
            )


# ============================================================
# 6. READ FITS HEADERS
# ============================================================

def read_fits_headers(path):

    headers = {}

    with fits.open(
        path,
        memmap=False
    ) as hdul:

        for hdu in hdul:

            for key, value in hdu.header.items():

                if (
                    key not in headers
                    or headers[key] in (None, "")
                ):

                    headers[key] = value

    return headers


# ============================================================
# 7. PARSE FITS OBSERVATION TIME
# ============================================================

def parse_fits_time(headers, instrument):

    if instrument == "HMI":

        keys = [
            ("T_REC", "tai"),
            ("T_OBS", "utc"),
            ("DATE-OBS", "utc"),
        ]

    else:

        keys = [
            ("DATE-OBS", "utc"),
            ("T_OBS", "utc"),
            ("T_REC", "tai"),
        ]

    for key, scale in keys:

        value = headers.get(key)

        if value is None:
            continue

        s = str(value).strip()

        # JSOC T_REC format.
        if s.endswith("_TAI"):

            s = s[:-4]

            for fmt in [
                "%Y.%m.%d_%H:%M:%S.%f",
                "%Y.%m.%d_%H:%M:%S",
            ]:

                try:

                    dt = datetime.strptime(
                        s,
                        fmt
                    )

                    return Time(
                        dt,
                        scale="tai"
                    ).utc

                except ValueError:
                    pass

        try:

            return Time(
                s,
                scale=scale
            ).utc

        except Exception:
            continue

    raise ValueError(
        f"Could not read {instrument} observation time"
    )


# ============================================================
# 8. RESOLVE FILE PATHS
# ============================================================

def resolve_file_path(value):

    if pd.isna(value):

        raise FileNotFoundError(
            "Empty FITS path in manifest"
        )

    path = Path(
        str(value).strip().strip('"')
    )

    if path.is_file():
        return path

    raise FileNotFoundError(
        f"FITS file not found: {path}"
    )


# ============================================================
# 9. INDEPENDENT FITS FILE VERIFICATION
# ============================================================

def verify_fits_pair(
    row,
    hmi_path,
    aia_path,
    expected_harp,
    expected_date
):

    hmi_headers = read_fits_headers(
        hmi_path
    )

    aia_headers = read_fits_headers(
        aia_path
    )

    # --------------------------------------------------------
    # HMI HARPNUM
    # --------------------------------------------------------

    actual_harp = hmi_headers.get(
        "HARPNUM"
    )

    if actual_harp is None:

        raise ValueError(
            "HMI HARPNUM missing from FITS header"
        )

    if clean_int(actual_harp) != expected_harp:

        raise ValueError(
            f"HMI HARPNUM mismatch: "
            f"expected={expected_harp}, "
            f"actual={actual_harp}"
        )

    # --------------------------------------------------------
    # HMI T_REC DATE
    # --------------------------------------------------------

    hmi_trec = str(
        hmi_headers.get("T_REC", "")
    ).strip()

    if not hmi_trec:

        raise ValueError(
            "HMI T_REC missing from FITS header"
        )

    expected_trec_date = expected_date.replace(
        "-", "."
    )

    if not hmi_trec.startswith(
        expected_trec_date + "_"
    ):

        raise ValueError(
            f"HMI T_REC date mismatch: "
            f"{hmi_trec} versus {expected_date}"
        )

    # --------------------------------------------------------
    # CHECK LOGGED HMI T_REC
    # --------------------------------------------------------

    logged_trec = row.get(
        "Logged_HMI_TREC"
    )

    if (
        pd.notna(logged_trec)
        and str(logged_trec).strip()
    ):

        logged = str(logged_trec).strip()

        # Compare the calendar date and clock time.
        # The manifest may use '-' and spaces while
        # the FITS header uses '.' and underscores.

        normalized_header = (
            hmi_trec
            .replace(".", "-")
            .replace("_", " ")
            .replace(" TAI", "")
        )

        normalized_logged = (
            logged
            .replace("T", " ")
            .replace("/", "-")
        )

        if normalized_header[:19] != normalized_logged[:19]:

            raise ValueError(
                "Logged_HMI_TREC does not match actual HMI T_REC: "
                f"FITS={hmi_trec}, "
                f"manifest={logged}"
            )

    # --------------------------------------------------------
    # CHECK AIA WAVELENGTH
    # --------------------------------------------------------

    wavelength = aia_headers.get(
        "WAVELNTH"
    )

    if wavelength is None:

        raise ValueError(
            "AIA WAVELNTH missing from FITS header"
        )

    if abs(float(wavelength) - 1600.0) > 0.1:

        raise ValueError(
            f"AIA wavelength is not 1600 A: {wavelength}"
        )

    # --------------------------------------------------------
    # CHECK AIA QUALITY
    # --------------------------------------------------------

    quality = aia_headers.get(
        "QUALITY"
    )

    if REQUIRE_AIA_QUALITY_ZERO:

        if quality is None:

            raise ValueError(
                "AIA QUALITY missing from FITS header"
            )

        if clean_int(quality) != 0:

            raise ValueError(
                f"AIA QUALITY is not zero: {quality}"
            )

    # --------------------------------------------------------
    # CHECK MANIFEST WAVELENGTH AND QUALITY
    # --------------------------------------------------------

    manifest_wavelength = row.get(
        "Wavelength"
    )

    if (
        pd.notna(manifest_wavelength)
        and abs(float(manifest_wavelength) - 1600.0) > 0.1
    ):

        raise ValueError(
            "Manifest wavelength is not 1600 A"
        )

    manifest_quality = row.get(
        "AIA_Quality"
    )

    if (
        REQUIRE_AIA_QUALITY_ZERO
        and pd.notna(manifest_quality)
        and clean_int(manifest_quality) != 0
    ):

        raise ValueError(
            "Manifest AIA quality is not zero"
        )

    # --------------------------------------------------------
    # CHECK HMI-AIA TIME DIFFERENCE
    # --------------------------------------------------------

    hmi_time = parse_fits_time(
        hmi_headers,
        "HMI"
    )

    aia_time = parse_fits_time(
        aia_headers,
        "AIA"
    )

    actual_difference = abs(
        (aia_time - hmi_time).to_value("sec")
    )

    if actual_difference > MAX_TIME_DIFFERENCE_SECONDS:

        raise ValueError(
            f"Actual HMI-AIA time difference is "
            f"{actual_difference:.2f} seconds"
        )

    # Compare actual time difference with manifest.
    manifest_difference = row.get(
        "Time_Difference_Seconds"
    )

    if pd.notna(manifest_difference):

        recorded_difference = float(
            manifest_difference
        )

        # Allow a small tolerance for rounded values.
        if abs(
            actual_difference - recorded_difference
        ) > 2.0:

            raise ValueError(
                "Actual HMI-AIA time difference "
                "does not agree with manifest: "
                f"actual={actual_difference:.3f}s, "
                f"manifest={recorded_difference:.3f}s"
            )

    return actual_difference


# ============================================================
# 10. CALCULATE INTENSITY
# ============================================================

def calculate_intensity(
    row,
    mapped_lookup,
    normalized_lookup
):

    # STEP 1: Verify original mapped CSV.

    date, noaa, harp = verify_mapped_record(
        row,
        mapped_lookup,
        normalized_lookup
    )

    # STEP 2: Verify all existing manifest checks.

    verify_manifest_checks(row)

    # STEP 3: Check the date recorded for the HMI pair.

    pair_hmi_date = row.get(
        "Pair_HMI_Date"
    )

    if pd.notna(pair_hmi_date):

        pair_date = parse_date(
            pair_hmi_date
        ).strftime("%Y-%m-%d")

        if pair_date != date:

            raise ValueError(
                f"Pair_HMI_Date mismatch: "
                f"{pair_date} versus {date}"
            )

    # STEP 4: Check FITS file paths.

    hmi_path = resolve_file_path(
        row["HMI_Bitmap_Path"]
    )

    aia_path = resolve_file_path(
        row["AIA_Path"]
    )

    # STEP 5: Independently verify FITS headers and timing.

    time_difference = verify_fits_pair(
        row,
        hmi_path,
        aia_path,
        harp,
        date
    )

    # ========================================================
    # ALL VERIFICATION PASSED.
    # REPROJECTION STARTS ONLY NOW.
    # ========================================================

    print(
        f"  Verification PASS | NOAA={noaa} "
        f"HARP={harp} Date={date}"
    )

    # Load SunPy maps.

    hmi_map = sunpy.map.Map(
        str(hmi_path)
    )

    aia_map = sunpy.map.Map(
        str(aia_path)
    )

    # --------------------------------------------------------
    # ROTATE HMI BITMAP BY 180 DEGREES
    # --------------------------------------------------------

    with warnings.catch_warnings():

        warnings.simplefilter("ignore")

        hmi_rotated = hmi_map.rotate(
            angle=180 * u.deg,
            order=0,
            missing=0
        )

    bitmap = np.asarray(
        hmi_rotated.data
    )

    # --------------------------------------------------------
    # SELECT BITMAP VALUES 33 AND 34 ONLY
    # --------------------------------------------------------

    target_mask = np.isin(
        bitmap,
        TARGET_BITMAP_VALUES
    )

    target_pixels = int(
        np.count_nonzero(target_mask)
    )

    if target_pixels == 0:

        raise ValueError(
            "No target pixels with bitmap values 33 or 34"
        )

    # --------------------------------------------------------
    # REPROJECT AIA ONTO HMI GRID
    # --------------------------------------------------------

    with warnings.catch_warnings():

        warnings.simplefilter("ignore")

        aia_reprojected = aia_map.reproject_to(
            hmi_rotated.wcs,
            algorithm=REPROJECT_ALGORITHM
        )

    aia_data = np.asarray(
        aia_reprojected.data,
        dtype=np.float64
    )

    if aia_data.shape != bitmap.shape:

        raise ValueError(
            f"Reprojected AIA shape {aia_data.shape} "
            f"does not match bitmap shape {bitmap.shape}"
        )

    # --------------------------------------------------------
    # SELECT VALID AIA PIXELS INSIDE TARGET MASK
    # --------------------------------------------------------

    valid_mask = (
        target_mask
        & np.isfinite(aia_data)
    )

    valid_pixels = int(
        np.count_nonzero(valid_mask)
    )

    if valid_pixels == 0:

        raise ValueError(
            "No finite AIA pixels inside target bitmap"
        )

    coverage = valid_pixels / target_pixels

    if coverage < MIN_AIA_MASK_COVERAGE:

        raise ValueError(
            f"Reprojected AIA coverage is "
            f"{coverage:.3%}, below required "
            f"{MIN_AIA_MASK_COVERAGE:.0%}"
        )

    # --------------------------------------------------------
    # CALCULATE MEAN AND MEDIAN
    # --------------------------------------------------------

    intensity_values = aia_data[
        valid_mask
    ]

    mean_intensity = float(
        np.mean(intensity_values)
    )

    median_intensity = float(
        np.median(intensity_values)
    )

    return {

        "year": parse_date(date).year,

        "NOAA_Number": noaa,

        "HARP": harp,

        "Intensity_Mean": mean_intensity,

        "Intensity_Median": median_intensity,

    }


# ============================================================
# 11. MAIN PROGRAM
# ============================================================

def main():

    print("\n==========================================")
    print("SOLAR AIA 1600 A INTENSITY EXTRACTION")
    print("==========================================")

    # --------------------------------------------------------
    # CHECK INPUT FILES
    # --------------------------------------------------------

    if not MAPPED_CSV.is_file():

        raise FileNotFoundError(
            f"Original mapped CSV not found:\n{MAPPED_CSV}"
        )

    if not MANIFEST_CSV.is_file():

        raise FileNotFoundError(
            f"739-row manifest not found:\n{MANIFEST_CSV}"
        )

    OUTPUT_ROOT.mkdir(
        parents=True,
        exist_ok=True
    )

    # --------------------------------------------------------
    # LOAD ORIGINAL MAPPED CSV
    # --------------------------------------------------------

    mapped_lookup, normalized_lookup = (
        build_mapped_lookup()
    )

    # --------------------------------------------------------
    # LOAD 739-ROW MANIFEST
    # --------------------------------------------------------

    manifest = pd.read_csv(
        MANIFEST_CSV
    )

    print(
        f"\nManifest rows: {len(manifest)}"
    )

    required_columns = [

        "Date",
        "NOAA Number",
        "NOAA_Normalized",
        "HARP_Number",
        "HMI_Bitmap_Path",
        "AIA_Path",
        "Pair_HMI_Date",
        "Logged_HMI_TREC",
        "Time_Difference_Seconds",
        "Coverage_Fraction",
        "Wavelength",
        "AIA_Quality",

        *REQUIRED_MANIFEST_CHECKS,

    ]

    missing_columns = [

        col for col in required_columns
        if col not in manifest.columns

    ]

    if missing_columns:

        raise ValueError(
            "Missing required manifest columns:\n"
            + "\n".join(missing_columns)
        )

    # --------------------------------------------------------
    # PARSE DATES
    # --------------------------------------------------------

    manifest["_parsed_date"] = manifest[
        "Date"
    ].apply(parse_date)

    manifest["_year"] = manifest[
        "_parsed_date"
    ].dt.year

    manifest = manifest[
        manifest["_year"].between(
            FIRST_YEAR,
            LAST_YEAR
        )
    ].copy()

    print(
        f"Rows in {FIRST_YEAR}-{LAST_YEAR}: "
        f"{len(manifest)}"
    )

    print(
        "Eligible rows according to manifest: "
        + str(
            manifest[
                "Eligible_For_Single_NOAA_Intensity"
            ].apply(manifest_bool).sum()
        )
    )

    # --------------------------------------------------------
    # START A NEW AUDIT FILE
    # --------------------------------------------------------

    if AUDIT_CSV.exists():

        AUDIT_CSV.unlink()

    total_success = 0
    total_failed = 0

    # ========================================================
    # PROCESS EACH YEAR
    # ========================================================

    for year in range(
        FIRST_YEAR,
        LAST_YEAR + 1
    ):

        year_rows = manifest[
            manifest["_year"] == year
        ].copy()

        print("\n------------------------------------------")
        print(f"PROCESSING YEAR: {year}")
        print("------------------------------------------")

        print(
            f"Input observations: {len(year_rows)}"
        )

        results = []
        audit_rows = []

        year_success = 0
        year_failed = 0

        # ----------------------------------------------------
        # PROCESS EACH ROW
        # ----------------------------------------------------

        for _, row in year_rows.iterrows():

            audit = {

                "Pair_ID": row.get("Pair_ID", ""),

                "Date": row.get("Date", ""),

                "NOAA_Number": row.get(
                    "NOAA Number", ""
                ),

                "HARP": row.get(
                    "HARP_Number", ""
                ),

                "HMI_Bitmap_Path": row.get(
                    "HMI_Bitmap_Path", ""
                ),

                "AIA_Path": row.get(
                    "AIA_Path", ""
                ),

                "Verification_Status": "FAILED",

                "Reason": "",

            }

            try:

                result = calculate_intensity(
                    row,
                    mapped_lookup,
                    normalized_lookup
                )

                results.append(result)

                audit["Verification_Status"] = (
                    "PASS_INTENSITY_CALCULATED"
                )

                year_success += 1
                total_success += 1

                print(
                    f"  INTENSITY PASS | "
                    f"NOAA={result['NOAA_Number']} "
                    f"HARP={result['HARP']} "
                    f"Mean={result['Intensity_Mean']:.4f} "
                    f"Median={result['Intensity_Median']:.4f}"
                )

            except Exception as exc:

                year_failed += 1
                total_failed += 1

                audit["Reason"] = (
                    f"{type(exc).__name__}: {exc}"
                )

                print(
                    f"  SKIPPED | "
                    f"NOAA={row.get('NOAA Number')} "
                    f"HARP={row.get('HARP_Number')} "
                    f"Date={row.get('Date')}"
                )

                print(
                    f"  REASON: {type(exc).__name__}: {exc}"
                )

            audit_rows.append(audit)

        # ----------------------------------------------------
        # SAVE AUDIT
        # ----------------------------------------------------

        if audit_rows:

            audit_df = pd.DataFrame(
                audit_rows
            )

            if AUDIT_CSV.exists():

                audit_df.to_csv(
                    AUDIT_CSV,
                    mode="a",
                    header=False,
                    index=False
                )

            else:

                audit_df.to_csv(
                    AUDIT_CSV,
                    index=False
                )

        # ----------------------------------------------------
        # SAVE YEAR-WISE INTENSITY CSV
        # ----------------------------------------------------

        output_file = (
            OUTPUT_ROOT
            / f"intensity_{year}.csv"
        )

        output_columns = [

            "NOAA_Number",
            "HARP",
            "Intensity_Mean",
            "Intensity_Median",

        ]

        output_df = pd.DataFrame(
            results,
            columns=[
                "year",
                "NOAA_Number",
                "HARP",
                "Intensity_Mean",
                "Intensity_Median",
            ]
        )

        output_df = output_df[
            output_columns
        ]

        if not output_df.empty:

            output_df.to_csv(
                output_file,
                index=False,
                float_format="%.10f"
            )

            print(
                f"\nSaved: {output_file}"
            )

        else:

            print(
                f"\nNo successful intensity observations for {year}."
            )

        print(
            f"Year {year} successful: {year_success}"
        )

        print(
            f"Year {year} failed/skipped: {year_failed}"
        )

    # ========================================================
    # FINAL SUMMARY
    # ========================================================

    print("\n==========================================")
    print("INTENSITY EXTRACTION COMPLETED")
    print("==========================================")

    print(
        f"Total successful observations: {total_success}"
    )

    print(
        f"Total failed/skipped observations: {total_failed}"
    )

    print("\nYear-wise output folder:")
    print(OUTPUT_ROOT)

    print("\nVerification audit:")
    print(AUDIT_CSV)

    print("\nYear-wise CSV columns:")
    print(
        "NOAA_Number, HARP, "
        "Intensity_Mean, Intensity_Median"
    )

    print("\n==========================================")


# ============================================================
# RUN
# ============================================================

if __name__ == "__main__":

    main()
