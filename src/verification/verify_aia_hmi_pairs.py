
"""
AIA 1600 A + HMI SHARP BITMAP POST-DOWNLOAD VERIFICATION
========================================================

PERIOD: 2014-2024

INPUT:
D:\\Minor_project\\data\\verification\\YEAR_download_status.csv

HMI:
D:\\Minor_project\\data\\bitmap\\YEAR\\

AIA:
D:\\Minor_project\\data\\aia_1600\\YEAR\\

OUTPUT:
D:\\Minor_project\\data\\diagnostics_2014_2024\\YEAR\\

SCIENTIFIC METHOD:
1. Rotate HMI bitmap by 180 degrees.
2. Reproject AIA onto rotated HMI WCS.
3. Select bitmap values >32 (33 and 34).
4. Calculate finite AIA coverage inside selected bitmap.
5. Calculate total, mean and median intensity.
6. Save diagnostic plots.

DIAGNOSTIC WARNINGS:
- HMI-AIA time difference >720 seconds.
- Target-region AIA coverage <99%.
- Unexpected AIA wavelength.
- Missing or inconsistent metadata.
- Zero selected bitmap pixels.
- Reprojection or FITS errors.

Original FITS files are never modified or deleted.
"""

import re
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt

import astropy.units as u
from astropy.io import fits
from astropy.time import Time

import sunpy.map


# ============================================================
# 1. USER SETTINGS
# ============================================================

BASE_DIR = Path(r"D:\Minor_project\data")

FIRST_YEAR = 2014
LAST_YEAR = 2024

VERIFICATION_DIR = BASE_DIR / "verification"

OUTPUT_ROOT = BASE_DIR / "diagnostics_2014_2024"

BITMAP_ROTATION_DEG = 180

BITMAP_MASK_THRESHOLD = 32

WARN_IF_TIME_DIFF_ABOVE_SECONDS = 720.0

WARN_IF_COVERAGE_BELOW_PERCENT = 99.0

SAVE_DIAGNOSTIC_PLOTS = True

# Do not overwrite or modify downloaded FITS files.


# ============================================================
# 2. TIME PARSING
# ============================================================

def parse_time(value, default_scale="utc"):

    if value is None or pd.isna(value):
        return None

    s = str(value).strip()

    if not s:
        return None

    scale = default_scale

    if s.endswith("_TAI"):

        scale = "tai"
        s = s[:-4]

    elif s.endswith("_UTC"):

        scale = "utc"
        s = s[:-4]

    elif s.endswith("Z"):

        scale = "utc"
        s = s[:-1]

    s = s.replace("_", "T")

    # Convert JSOC dotted date.
    s = re.sub(
        r"^(\d{4})\.(\d{2})\.(\d{2})",
        r"\1-\2-\3",
        s
    )

    try:

        return Time(
            s,
            format="isot",
            scale=scale
        )

    except Exception:

        try:

            return Time(
                s,
                scale=scale
            )

        except Exception:

            return None


# ============================================================
# 3. GENERAL HELPERS
# ============================================================

def clean_path(value):

    if value is None or pd.isna(value):
        return None

    s = str(value).strip().strip('"')

    if not s:
        return None

    return Path(s)


def header_value(header, *keys):

    for key in keys:

        value = header.get(key)

        if value is not None:
            return value

    return None


def safe_float(value):

    try:

        if value is None or pd.isna(value):
            return np.nan

        x = float(value)

        return x if np.isfinite(x) else np.nan

    except Exception:

        return np.nan


def first_fits_header(path):

    """
    Read the first image-bearing HDU header.
    Fall back to the primary HDU if necessary.
    """

    with fits.open(
        path,
        memmap=False
    ) as hdul:

        for hdu in hdul:

            if (
                getattr(hdu, "data", None) is not None
                and getattr(hdu.data, "ndim", 0) >= 2
            ):

                return (
                    hdu.header.copy(),
                    tuple(hdu.data.shape)
                )

        return (
            hdul[0].header.copy(),
            None
        )


# ============================================================
# 4. CREATE DIAGNOSTIC PLOT
# ============================================================

def make_pair_plot(
    noaa,
    harp,
    bitmap_rotated,
    aia_reprojected,
    mask,
    coverage,
    plot_dir
):

    bitmap_data = np.asarray(
        bitmap_rotated.data
    )

    aia_data = np.asarray(
        aia_reprojected.data,
        dtype=float
    )

    fig, axes = plt.subplots(
        1,
        3,
        figsize=(16, 5),
        constrained_layout=True
    )

    # --------------------------------------------------------
    # PANEL 1: ROTATED HMI BITMAP
    # --------------------------------------------------------

    axes[0].imshow(
        bitmap_data,
        origin="lower",
        cmap="gray"
    )

    axes[0].set_title(
        "Rotated HMI Bitmap"
    )

    # --------------------------------------------------------
    # PANEL 2: REPROJECTED AIA
    # --------------------------------------------------------

    axes[1].imshow(
        aia_data,
        origin="lower",
        cmap="gray"
    )

    axes[1].set_title(
        "AIA 1600 A Reprojected to HMI"
    )

    # --------------------------------------------------------
    # PANEL 3: AIA WITH TARGET BITMAP CONTOUR
    # --------------------------------------------------------

    axes[2].imshow(
        aia_data,
        origin="lower",
        cmap="gray"
    )

    axes[2].contour(
        mask.astype(float),
        levels=[0.5],
        colors="red",
        linewidths=0.6
    )

    axes[2].set_title(
        f"AIA + Bitmap >32 Contour\n"
        f"Coverage: {coverage:.3f}%"
    )

    for ax in axes:

        ax.set_xlabel("Pixel X")
        ax.set_ylabel("Pixel Y")

    fig.suptitle(
        f"NOAA {noaa} | HARP {harp}"
    )

    label = f"NOAA{noaa}_HARP{harp}"

    output_path = (
        plot_dir
        / f"{label}_verification.png"
    )

    fig.savefig(
        output_path,
        dpi=160
    )

    plt.close(fig)

    return str(output_path)


# ============================================================
# 5. DIAGNOSE ONE HMI-AIA PAIR
# ============================================================

def diagnose_pair(row, plot_dir):

    result = {

        "Date": row.get("Date", ""),

        "NOAA_Number": row.get("NOAA Number", ""),

        "HARP": row.get("HARP", ""),

        "HMI_file_exists": False,

        "AIA_file_exists": False,

        "HMI_FITS_opens": False,

        "AIA_FITS_opens": False,

        "HMI_shape": "",

        "AIA_shape": "",

        "HMI_T_REC": "",

        "AIA_T_REC": "",

        "HMI_HARPNUM_header": "",

        "AIA_WAVELNTH": np.nan,

        "AIA_QUALITY": "",

        "AIA_EXPTIME": np.nan,

        "Bitmap_unique_values": "",

        "Bitmap_selected_value_counts": "",

        "AIA_HMI_time_difference_s": np.nan,

        "Reprojection_success": False,

        "Reprojected_shape": "",

        "Selected_bitmap_pixels": 0,

        "Valid_selected_AIA_pixels": 0,

        "Coverage_percent": np.nan,

        "Total_intensity": np.nan,

        "Mean_selected_intensity": np.nan,

        "Median_selected_intensity": np.nan,

        "Min_selected_intensity": np.nan,

        "Max_selected_intensity": np.nan,

        "Negative_selected_pixels": 0,

        "Zero_selected_pixels": 0,

        "NaN_selected_pixels": 0,

        "Diagnostic_flags": "",

        "Plot_path": "",

        "Error": "",

    }

    flags = []

    # --------------------------------------------------------
    # GET FITS PATHS
    # --------------------------------------------------------

    hmi_path = clean_path(
        row.get("HMI_Bitmap_Path")
    )

    aia_path = clean_path(
        row.get("AIA_Path")
    )

    if hmi_path is None or not hmi_path.is_file():

        result["Error"] = (
            "HMI bitmap path missing or file not found"
        )

        return result

    if aia_path is None or not aia_path.is_file():

        result["Error"] = (
            "AIA path missing or file not found"
        )

        return result

    result["HMI_file_exists"] = True

    result["AIA_file_exists"] = True

    # --------------------------------------------------------
    # READ HMI FITS
    # --------------------------------------------------------

    try:

        hmi_header, hmi_shape = first_fits_header(
            hmi_path
        )

        result["HMI_FITS_opens"] = True

        result["HMI_shape"] = str(
            hmi_shape
        )

        result["HMI_T_REC"] = str(
            header_value(
                hmi_header,
                "T_REC"
            ) or ""
        )

        result["HMI_HARPNUM_header"] = str(
            header_value(
                hmi_header,
                "HARPNUM"
            ) or ""
        )

    except Exception as exc:

        result["Error"] = (
            f"HMI FITS read error: {exc}"
        )

        return result

    # --------------------------------------------------------
    # READ AIA FITS
    # --------------------------------------------------------

    try:

        aia_header, aia_shape = first_fits_header(
            aia_path
        )

        result["AIA_FITS_opens"] = True

        result["AIA_shape"] = str(
            aia_shape
        )

        result["AIA_T_REC"] = str(
            header_value(
                aia_header,
                "T_REC",
                "DATE-OBS"
            ) or ""
        )

        result["AIA_WAVELNTH"] = safe_float(
            header_value(
                aia_header,
                "WAVELNTH",
                "WAVE_LEN"
            )
        )

        result["AIA_QUALITY"] = str(
            header_value(
                aia_header,
                "QUALITY"
            ) or ""
        )

        result["AIA_EXPTIME"] = safe_float(
            header_value(
                aia_header,
                "EXPTIME"
            )
        )

    except Exception as exc:

        result["Error"] = (
            f"AIA FITS read error: {exc}"
        )

        return result

    # --------------------------------------------------------
    # CHECK AIA WAVELENGTH
    # --------------------------------------------------------

    wavelength = result["AIA_WAVELNTH"]

    if (
        np.isfinite(wavelength)
        and abs(wavelength - 1600.0) > 0.1
    ):

        flags.append(
            f"Unexpected AIA wavelength: {wavelength}"
        )

    if not np.isfinite(wavelength):

        flags.append(
            "AIA wavelength missing"
        )

    # --------------------------------------------------------
    # CHECK AIA QUALITY
    # --------------------------------------------------------

    if not result["AIA_QUALITY"]:

        flags.append(
            "AIA QUALITY missing"
        )

    # --------------------------------------------------------
    # CHECK AIA EXPOSURE
    # --------------------------------------------------------

    if (
        np.isfinite(result["AIA_EXPTIME"])
        and result["AIA_EXPTIME"] <= 0
    ):

        flags.append(
            "AIA exposure time is not positive"
        )

    if not np.isfinite(result["AIA_EXPTIME"]):

        flags.append(
            "AIA exposure time missing"
        )

    # --------------------------------------------------------
    # CHECK TIMESTAMPS
    # --------------------------------------------------------

    if not result["HMI_T_REC"]:

        flags.append(
            "HMI FITS has no T_REC keyword"
        )

    if not result["AIA_T_REC"]:

        flags.append(
            "AIA FITS has no observation time"
        )

    hmi_time = parse_time(
        result["HMI_T_REC"],
        "tai"
    )

    aia_time = parse_time(
        result["AIA_T_REC"],
        "utc"
    )

    if (
        hmi_time is not None
        and aia_time is not None
    ):

        difference = abs(
            (
                hmi_time.tai
                - aia_time.tai
            ).to_value(u.s)
        )

        result["AIA_HMI_time_difference_s"] = round(
            float(difference),
            3
        )

        if difference > WARN_IF_TIME_DIFF_ABOVE_SECONDS:

            flags.append(
                "AIA-HMI time separation exceeds "
                f"{WARN_IF_TIME_DIFF_ABOVE_SECONDS} seconds"
            )

    else:

        flags.append(
            "Could not parse one or both FITS timestamps"
        )

    # --------------------------------------------------------
    # CHECK HMI HARPNUM
    # --------------------------------------------------------

    actual_harp = result["HMI_HARPNUM_header"]

    expected_harp = str(
        row.get("HARP", "")
    ).strip()

    if actual_harp:

        try:

            if int(float(actual_harp)) != int(float(expected_harp)):

                flags.append(
                    f"HARP header mismatch: "
                    f"expected {expected_harp}, "
                    f"FITS says {actual_harp}"
                )

        except Exception:

            flags.append(
                "Could not interpret HMI HARPNUM"
            )

    else:

        flags.append(
            "HMI HARPNUM missing"
        )

    # --------------------------------------------------------
    # SUNPY MAPS AND REPROJECTION
    # --------------------------------------------------------

    try:

        bitmap_map = sunpy.map.Map(
            str(hmi_path)
        )

        aia_map = sunpy.map.Map(
            str(aia_path)
        )

        # Rotate bitmap by 180 degrees.
        with warnings.catch_warnings():

            warnings.simplefilter("ignore")

            bitmap_rotated = bitmap_map.rotate(
                angle=BITMAP_ROTATION_DEG * u.deg,
                missing=0
            )

        bitmap_data = np.asarray(
            bitmap_rotated.data
        )

        # Reproject AIA onto the rotated HMI WCS.
        with warnings.catch_warnings():

            warnings.simplefilter("ignore")

            aia_reprojected = aia_map.reproject_to(
                bitmap_rotated.wcs
            )

        aia_data = np.asarray(
            aia_reprojected.data,
            dtype=float
        )

        if bitmap_data.shape != aia_data.shape:

            flags.append(
                "Reprojected AIA shape differs "
                "from rotated bitmap shape"
            )

        # ----------------------------------------------------
        # BITMAP MASK: VALUES 33 AND 34
        # ----------------------------------------------------

        mask = (
            bitmap_data > BITMAP_MASK_THRESHOLD
        )

        unique_values, unique_counts = np.unique(
            bitmap_data,
            return_counts=True
        )

        result["Bitmap_unique_values"] = ", ".join(
            str(v)
            for v in unique_values.tolist()
        )

        selected_counts = {

            "33": int(
                np.count_nonzero(bitmap_data == 33)
            ),

            "34": int(
                np.count_nonzero(bitmap_data == 34)
            ),

        }

        result["Bitmap_selected_value_counts"] = str(
            selected_counts
        )

        selected_pixels = int(
            np.count_nonzero(mask)
        )

        # ----------------------------------------------------
        # VALID AIA PIXELS INSIDE MASK
        # ----------------------------------------------------

        valid_mask = (
            mask
            & np.isfinite(aia_data)
        )

        valid_pixels = int(
            np.count_nonzero(valid_mask)
        )

        coverage = (

            100.0 * valid_pixels / selected_pixels

            if selected_pixels > 0

            else 0.0

        )

        # ----------------------------------------------------
        # INTENSITY STATISTICS
        # ----------------------------------------------------

        # Preserve the original total-intensity method.
        total_intensity = float(
            np.nansum(
                aia_data * mask
            )
        )

        selected_values = aia_data[
            valid_mask
        ]

        result["Reprojection_success"] = True

        result["Reprojected_shape"] = str(
            aia_data.shape
        )

        result["Selected_bitmap_pixels"] = (
            selected_pixels
        )

        result["Valid_selected_AIA_pixels"] = (
            valid_pixels
        )

        result["Coverage_percent"] = round(
            coverage,
            6
        )

        result["Total_intensity"] = (
            total_intensity
        )

        if selected_values.size > 0:

            result["Mean_selected_intensity"] = float(
                np.mean(selected_values)
            )

            result["Median_selected_intensity"] = float(
                np.median(selected_values)
            )

            result["Min_selected_intensity"] = float(
                np.min(selected_values)
            )

            result["Max_selected_intensity"] = float(
                np.max(selected_values)
            )

            result["Negative_selected_pixels"] = int(
                np.count_nonzero(
                    selected_values < 0
                )
            )

            result["Zero_selected_pixels"] = int(
                np.count_nonzero(
                    selected_values == 0
                )
            )

        result["NaN_selected_pixels"] = (
            selected_pixels - valid_pixels
        )

        # ----------------------------------------------------
        # DIAGNOSTIC FLAGS
        # ----------------------------------------------------

        if selected_pixels == 0:

            flags.append(
                "NO_TARGET_BITMAP_PIXELS_GT32"
            )

        if coverage < WARN_IF_COVERAGE_BELOW_PERCENT:

            flags.append(
                "TARGET_REGION_COVERAGE_BELOW_99_PERCENT"
            )

        if total_intensity < 0:

            flags.append(
                "NEGATIVE_TOTAL_INTENSITY"
            )

        if (
            selected_values.size > 0
            and np.all(selected_values == 0)
        ):

            flags.append(
                "ALL_SELECTED_AIA_PIXELS_ZERO"
            )

        # ----------------------------------------------------
        # SAVE VISUAL VERIFICATION
        # ----------------------------------------------------

        if SAVE_DIAGNOSTIC_PLOTS:

            try:

                result["Plot_path"] = make_pair_plot(

                    row.get("NOAA Number", ""),

                    row.get("HARP", ""),

                    bitmap_rotated,

                    aia_reprojected,

                    mask,

                    coverage,

                    plot_dir

                )

            except Exception as exc:

                flags.append(
                    f"Plot generation failed: {exc}"
                )

    except Exception as exc:

        result["Error"] = (
            f"SunPy/reprojection/intensity error: {exc}"
        )

    result["Diagnostic_flags"] = (
        " | ".join(flags)
    )

    return result


# ============================================================
# 6. PROCESS ONE YEAR
# ============================================================

def process_year(year):

    print("\n==========================================")
    print(f"STARTING VERIFICATION: {year}")
    print("==========================================")

    status_csv = (
        VERIFICATION_DIR
        / f"{year}_download_status.csv"
    )

    output_dir = (
        OUTPUT_ROOT
        / str(year)
    )

    plot_dir = (
        output_dir
        / "plots"
    )

    output_dir.mkdir(
        parents=True,
        exist_ok=True
    )

    if SAVE_DIAGNOSTIC_PLOTS:

        plot_dir.mkdir(
            parents=True,
            exist_ok=True
        )

    # --------------------------------------------------------
    # CHECK STATUS CSV
    # --------------------------------------------------------

    if not status_csv.is_file():

        print(
            f"WARNING: Status CSV not found for {year}:"
        )

        print(status_csv)

        return None

    df = pd.read_csv(
        status_csv
    )

    print(
        f"Rows in download status CSV: {len(df)}"
    )

    required = [

        "Date",

        "NOAA Number",

        "HARP",

        "HMI_Status",

        "AIA_Status",

        "HMI_Bitmap_Path",

        "AIA_Path",

    ]

    missing = [
        col for col in required
        if col not in df.columns
    ]

    if missing:

        raise ValueError(
            f"{year} status CSV missing columns: {missing}"
        )

    # --------------------------------------------------------
    # FILTER SUCCESSFUL DOWNLOADS
    # --------------------------------------------------------

    hmi_success = (
        df["HMI_Status"]
        .astype(str)
        .str.upper()
        .eq("SUCCESS")
    )

    aia_success = (
        df["AIA_Status"]
        .astype(str)
        .str.upper()
        .eq("SUCCESS")
    )

    successful = df[
        hmi_success & aia_success
    ].copy()

    print(
        f"HMI successful: {int(hmi_success.sum())}"
    )

    print(
        f"AIA successful: {int(aia_success.sum())}"
    )

    print(
        f"Both successful: {len(successful)}"
    )

    print(
        f"HMI failed: {int((~hmi_success).sum())}"
    )

    print(
        f"AIA failed: {int((~aia_success).sum())}"
    )

    # --------------------------------------------------------
    # DIAGNOSE EACH PAIR
    # --------------------------------------------------------

    records = []

    for n, (_, row) in enumerate(
        successful.iterrows(),
        start=1
    ):

        print(
            f"\n[{n}/{len(successful)}] "
            f"NOAA {row.get('NOAA Number')} | "
            f"HARP {row.get('HARP')} | "
            f"{row.get('Date')}"
        )

        result = diagnose_pair(
            row,
            plot_dir
        )

        records.append(result)

        if result["Diagnostic_flags"]:

            print(
                "  FLAGS:",
                result["Diagnostic_flags"]
            )

        elif result["Error"]:

            print(
                "  ERROR:",
                result["Error"]
            )

        else:

            print(
                "  PASS"
            )

    # --------------------------------------------------------
    # SAVE DETAILED CSV
    # --------------------------------------------------------

    diagnostics = pd.DataFrame(
        records
    )

    detail_csv = (
        output_dir
        / f"{year}_pair_diagnostics.csv"
    )

    diagnostics.to_csv(
        detail_csv,
        index=False
    )

    # --------------------------------------------------------
    # SUMMARY STATISTICS
    # --------------------------------------------------------

    if not diagnostics.empty:

        good = (

            diagnostics["HMI_file_exists"]

            & diagnostics["AIA_file_exists"]

            & diagnostics["HMI_FITS_opens"]

            & diagnostics["AIA_FITS_opens"]

            & diagnostics["Reprojection_success"]

            & diagnostics["Diagnostic_flags"]
                .fillna("")
                .eq("")

            & diagnostics["Error"]
                .fillna("")
                .eq("")

        )

        summary = {

            "Year": year,

            "Verification rows": len(df),

            "Rows successful for both": len(successful),

            "Pairs diagnosed": len(diagnostics),

            "Pairs with no diagnostic flags/errors": int(
                good.sum()
            ),

            "Pairs with flags/errors": int(
                (~good).sum()
            ),

            "Reprojection successes": int(
                diagnostics["Reprojection_success"].sum()
            ),

            "Mean coverage percent": diagnostics[
                "Coverage_percent"
            ].mean(),

            "Minimum coverage percent": diagnostics[
                "Coverage_percent"
            ].min(),

            "Maximum coverage percent": diagnostics[
                "Coverage_percent"
            ].max(),

            "Zero selected-pixel count": int(
                (
                    diagnostics["Selected_bitmap_pixels"] == 0
                ).sum()
            ),

            "Negative total intensity count": int(
                (
                    diagnostics["Total_intensity"] < 0
                ).sum()
            ),

        }

    else:

        summary = {

            "Year": year,

            "Verification rows": len(df),

            "Rows successful for both": 0,

            "Pairs diagnosed": 0,

            "Pairs with no diagnostic flags/errors": 0,

            "Pairs with flags/errors": 0,

            "Reprojection successes": 0,

            "Mean coverage percent": np.nan,

            "Minimum coverage percent": np.nan,

            "Maximum coverage percent": np.nan,

            "Zero selected-pixel count": 0,

            "Negative total intensity count": 0,

        }

    # --------------------------------------------------------
    # SAVE TEXT SUMMARY
    # --------------------------------------------------------

    summary_txt = (
        output_dir
        / f"{year}_diagnostic_summary.txt"
    )

    with open(
        summary_txt,
        "w",
        encoding="utf-8"
    ) as f:

        f.write(
            f"{year} AIA + HMI POST-DOWNLOAD DIAGNOSTICS\n"
        )

        f.write(
            "=" * 60 + "\n"
        )

        for key, value in summary.items():

            f.write(
                f"{key}: {value}\n"
            )

        f.write(
            "\nROWS REQUIRING INSPECTION:\n"
        )

        if not diagnostics.empty:

            flagged = diagnostics[

                diagnostics["Diagnostic_flags"]
                    .fillna("")
                    .ne("")

                | diagnostics["Error"]
                    .fillna("")
                    .ne("")

            ]

            if flagged.empty:

                f.write(
                    "None based on configured diagnostic checks.\n"
                )

            else:

                for _, r in flagged.iterrows():

                    f.write(

                        f"NOAA {r['NOAA_Number']} | "

                        f"HARP {r['HARP']} | "

                        f"{r['Date']} | "

                        f"Flags: {r['Diagnostic_flags']} | "

                        f"Error: {r['Error']}\n"

                    )

    print("\n------------------------------------------")

    print(
        f"YEAR {year} COMPLETED"
    )

    print(
        f"Diagnosed pairs: {len(diagnostics)}"
    )

    print(
        f"Detailed report: {detail_csv}"
    )

    print(
        f"Summary: {summary_txt}"
    )

    if SAVE_DIAGNOSTIC_PLOTS:

        print(
            f"Plots: {plot_dir}"
        )

    print("------------------------------------------")

    return summary


# ============================================================
# 7. MAIN PROGRAM
# ============================================================

def main():

    OUTPUT_ROOT.mkdir(
        parents=True,
        exist_ok=True
    )

    print("\n")
    print("=" * 65)

    print(
        "SOLAR AIA 1600 A + HMI FITS VERIFICATION"
    )

    print(
        f"PERIOD: {FIRST_YEAR}-{LAST_YEAR}"
    )

    print("=" * 65)

    summaries = []

    for year in range(
        FIRST_YEAR,
        LAST_YEAR + 1
    ):

        try:

            summary = process_year(
                year
            )

            if summary is not None:

                summaries.append(
                    summary
                )

        except Exception as exc:

            print(
                f"\nERROR PROCESSING YEAR {year}: {exc}"
            )

            summaries.append({

                "Year": year,

                "Verification rows": np.nan,

                "Rows successful for both": np.nan,

                "Pairs diagnosed": np.nan,

                "Pairs with no diagnostic flags/errors": np.nan,

                "Pairs with flags/errors": np.nan,

                "Reprojection successes": np.nan,

                "Mean coverage percent": np.nan,

                "Minimum coverage percent": np.nan,

                "Maximum coverage percent": np.nan,

                "Zero selected-pixel count": np.nan,

                "Negative total intensity count": np.nan,

                "Processing_Error": str(exc),

            })

    # --------------------------------------------------------
    # SAVE COMBINED SUMMARY
    # --------------------------------------------------------

    if summaries:

        combined = pd.DataFrame(
            summaries
        )

        combined_csv = (
            OUTPUT_ROOT
            / "combined_verification_summary_2014_2024.csv"
        )

        combined.to_csv(
            combined_csv,
            index=False
        )

        print("\n")
        print("=" * 65)

        print(
            "ALL-YEAR VERIFICATION COMPLETED"
        )

        print("=" * 65)

        print(
            combined.to_string(index=False)
        )

        print("\nCombined summary:")

        print(
            combined_csv
        )

    print("\nOriginal FITS files were not modified.")


# ============================================================
# RUN
# ============================================================

if __name__ == "__main__":

    main()
