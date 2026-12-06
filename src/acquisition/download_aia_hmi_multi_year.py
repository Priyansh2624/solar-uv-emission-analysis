import os
import re
import time
import pandas as pd
import drms
import sunpy
import astropy.units as u
from astropy.coordinates import SkyCoord
from astropy.time import Time
from astropy.io import fits
import numpy as np
import sunpy.map

from sunpy.net import Fido
from sunpy.net import attrs as a


# ============================================================
# SETTINGS
# ============================================================

CSV_FILE = r"D:\Minor_project\Disc_Centre_CSV\mapped\all_years_mapped.csv"

BASE_DIR = r"D:\Minor_project\data"

BITMAP_DIR = os.path.join(BASE_DIR, "bitmap")
AIA_DIR = os.path.join(BASE_DIR, "aia_1600")
VERIFICATION_DIR = os.path.join(BASE_DIR, "verification")

JSOC_EMAIL = "YOUR_REGISTERED_JSOC_EMAIL"


# ============================================================
# DOWNLOAD SETTINGS
# ============================================================

# Process 2015 through 2025 inclusive.
# The already completed 2014 data is left untouched.
TARGET_YEARS = set(range(2015, 2026))

# True = process only the first eligible row.
# Keep False for the full download.
TEST_MODE = False   

HMI_QUERY_RETRIES = 3
HMI_RETRY_DELAY = 20

# AIA selection settings
# Search the entire CSV date, then choose the closest-to-midnight
# observation that passes the completeness and exposure-time filters.
AIA_MIN_COMPLETENESS_PERCENT = 99.0
AIA_MIN_EXPTIME_SECONDS = 0.0  # Require EXPTIME strictly greater than this value.


# ============================================================
# CREATE DIRECTORIES
# ============================================================

os.makedirs(BITMAP_DIR, exist_ok=True)
os.makedirs(AIA_DIR, exist_ok=True)
os.makedirs(VERIFICATION_DIR, exist_ok=True)


# ============================================================
# DRMS CLIENT
# ============================================================

client = drms.Client()

# Cache AIA selection and its metadata by date. Multiple NOAA/HARP
# rows on the same date reuse the same selected AIA observation.
AIA_TIME_CACHE = {}
AIA_SELECTION_CACHE = {}


# ============================================================
# DATE PARSER
# ============================================================

def parse_csv_date(date_value):

    if pd.isna(date_value):
        raise ValueError("Date is missing")

    date_string = str(date_value).strip()

    supported_formats = (
        "%d-%m-%Y",  # Example: 01-01-2014
        "%Y-%m-%d",  # Example: 2019-01-01
    )

    for date_format in supported_formats:
        try:
            return pd.to_datetime(
                date_string,
                format=date_format,
                errors="raise"
            )
        except (ValueError, TypeError):
            continue

    raise ValueError(
        f"Unsupported date format: {date_string!r}. "
        "Expected DD-MM-YYYY or YYYY-MM-DD."
    )


# ============================================================
# PARSE JSOC TIMESTAMP
# ============================================================

def parse_jsoc_time(value, default_scale="utc"):

    value = str(value).strip()

    if value.endswith("Z"):

        scale = "utc"
        value = value[:-1]

    elif value.endswith("_TAI"):

        scale = "tai"
        value = value[:-4]

    elif value.endswith("_UTC"):

        scale = "utc"
        value = value[:-4]

    else:

        scale = default_scale

    # JSOC format:
    # 2014.10.03_23:36:00
    #
    # Astropy isot format:
    # 2014-10-03T23:36:00

    match = re.fullmatch(
        r"(\d{4})\.(\d{2})\.(\d{2})[T_](\d{2}:\d{2}:\d{2}(?:\.\d+)?)",
        value
    )

    if match:

        year, month, day, clock = match.groups()

        value = f"{year}-{month}-{day}T{clock}"

    else:

        value = value.replace("_", "T")

    return Time(
        value,
        format="isot",
        scale=scale
    )


# ============================================================
# EXTRACT JSOC REQUEST ID
# ============================================================

def extract_request_id(error_message):

    match = re.search(
        r"JSOC_\d{8}_\d+",
        str(error_message)
    )

    if match:

        return match.group(0)

    return None


# ============================================================
# RECOVER EXISTING JSOC REQUEST
# ============================================================

def recover_existing_request(
    request_id,
    output_dir
):

    print()
    print("=" * 70)
    print("RECOVERING EXISTING JSOC REQUEST")
    print("=" * 70)

    print("Request ID:", request_id)

    request = client.export_from_id(request_id)

    print("Initial status:", request.status)

    while True:

        status = request.status

        print("Current JSOC status:", status)

        if status == 0:

            break

        if status in (1, 2):

            print("Request still processing.")
            print("Waiting 15 seconds...")

            time.sleep(15)

            request = client.export_from_id(request_id)

            continue

        raise RuntimeError(
            f"Existing JSOC request {request_id} "
            f"ended with status {status}"
        )

    print("JSOC request completed.")

    os.makedirs(
        output_dir,
        exist_ok=True
    )

    result = request.download(output_dir)

    print("Recovered download result:")
    print(result)

    return result


# ============================================================
# SUBMIT JSOC EXPORT
# ============================================================

def submit_jsoc_export(
    export_query,
    output_dir,
    label
):

    print()
    print("=" * 70)
    print(label)
    print("=" * 70)

    print("Export query:")
    print(export_query)

    try:

        request = client.export(
            export_query,
            method="url",
            protocol="fits",
            email=JSOC_EMAIL
        )

        print("Initial export status:", request.status)

        request.wait(sleep=15)

        print("Final export status:", request.status)

        if not request.has_succeeded():

            raise RuntimeError(
                f"{label} export failed "
                f"with status {request.status}"
            )

        result = request.download(output_dir)

        print(f"{label} download result:")
        print(result)

        return result

    except Exception as e:

        error_message = str(e)

        print(f"{label} export error:")
        print(error_message)

        if "pending export requests" in error_message:

            request_id = extract_request_id(error_message)

            if request_id is None:

                raise RuntimeError(
                    "JSOC reported a pending request "
                    "but its request ID could not be identified."
                )

            print("Existing pending request found:")
            print(request_id)

            return recover_existing_request(
                request_id,
                output_dir
            )

        raise


# ============================================================
# GET FILES FROM DRMS DOWNLOAD RESULT
# ============================================================

def get_downloaded_files(result):

    files = []

    try:

        if hasattr(result, "columns"):

            if "download" in result.columns:

                for path in result["download"]:

                    path = str(path)

                    if os.path.isfile(path):

                        files.append(path)

    except Exception:

        pass

    if not files:

        try:

            for item in result:

                item = str(item)

                if os.path.isfile(item):

                    files.append(item)

        except Exception:

            pass

    return files


# ============================================================
# FIND NEAREST HMI RECORD
# ============================================================

def find_nearest_hmi_record(
    harpnum,
    dt,
    window_min=30
):

    """
    Find the HMI SHARP record for this HARP closest
    to the selected AIA observation.

    dt must represent the selected AIA timestamp
    converted to TAI.
    """

    t0 = (
        dt - pd.Timedelta(minutes=window_min)
    ).strftime("%Y.%m.%d_%H:%M:%S_TAI")

    t1 = (
        dt + pd.Timedelta(minutes=window_min)
    ).strftime("%Y.%m.%d_%H:%M:%S_TAI")

    query = (
        f"hmi.sharp_720s"
        f"[{harpnum}]"
        f"[{t0}-{t1}]"
    )

    print()
    print("HMI query:")
    print(query)

    keys = None

    for attempt in range(
        1,
        HMI_QUERY_RETRIES + 1
    ):

        try:

            print(
                f"HMI query attempt "
                f"{attempt}/{HMI_QUERY_RETRIES}"
            )

            keys = client.query(
                query,
                key="T_REC"
            )

            break

        except Exception as e:

            print("HMI query failed:")
            print(str(e))

            if attempt < HMI_QUERY_RETRIES:

                print(
                    f"Retrying in {HMI_RETRY_DELAY} seconds..."
                )

                time.sleep(HMI_RETRY_DELAY)

            else:

                raise RuntimeError(
                    "HMI query failed after "
                    f"{HMI_QUERY_RETRIES} attempts: {e}"
                )

    if keys is None or keys.empty:

        return None

    # Correctly parse JSOC T_REC timestamps.
    hmi_times = []

    for value in keys["T_REC"].astype(str):

        hmi_times.append(
            parse_jsoc_time(
                value,
                default_scale="tai"
            ).tai
        )

    target_time = Time(
        dt,
        scale="tai"
    )

    differences = [

        abs(
            (candidate - target_time).to_value(u.s)
        )

        for candidate in hmi_times
    ]

    best_index = min(
        range(len(differences)),
        key=differences.__getitem__
    )

    nearest_trec = keys.iloc[best_index]["T_REC"]

    print()
    print("Selected HMI T_REC:", nearest_trec)

    print(
        "Difference from selected AIA time:",
        f"{differences[best_index]:.2f} seconds"
    )

    return nearest_trec


# ============================================================
# FIND EXISTING HMI BITMAP
# ============================================================

def find_existing_bitmap(
    year,
    harpnum,
    nearest_trec=None
):

    """
    Find only the bitmap matching this exact HARP and T_REC.
    """

    if nearest_trec is None:

        return None

    year_dir = os.path.join(
        BITMAP_DIR,
        str(year)
    )

    if not os.path.isdir(year_dir):

        return None

    match = re.fullmatch(
        r"(\d{4})\.(\d{2})\.(\d{2})_(\d{2}):(\d{2}):(\d{2})_TAI",
        str(nearest_trec)
    )

    if not match:

        return None

    y, month, day, hour, minute, second = match.groups()

    expected_prefix = (
        f"hmi.sharp_720s.{int(harpnum)}."
        f"{y}{month}{day}_{hour}{minute}{second}_TAI.bitmap.fits"
    ).lower()

    for filename in os.listdir(year_dir):

        lower = filename.lower()

        if lower == expected_prefix or lower.startswith(expected_prefix + "."):

            path = os.path.join(
                year_dir,
                filename
            )

            if os.path.isfile(path) and os.path.getsize(path) > 0:

                return path

    return None


# ============================================================
# DOWNLOAD HMI BITMAP ONLY
# ============================================================

def download_hmi_bitmap(
    harpnum,
    dt,
    year
):

    year_dir = os.path.join(
        BITMAP_DIR,
        str(year)
    )

    os.makedirs(
        year_dir,
        exist_ok=True
    )

    # Find nearest HMI record to selected AIA timestamp.
    nearest_trec = find_nearest_hmi_record(
        harpnum,
        dt,
        window_min=30
    )

    if nearest_trec is None:

        raise RuntimeError(
            f"No HMI SHARP record found for HARP {harpnum}"
        )

    print()
    print("HMI bitmap record:")
    print(
        f"hmi.sharp_720s[{harpnum}][{nearest_trec}]"
    )

    existing = find_existing_bitmap(
        year,
        harpnum,
        nearest_trec
    )

    if existing is not None:

        print("Existing HMI bitmap found:")
        print(existing)

        return (
            existing,
            nearest_trec
        )

    record = (
        f"hmi.sharp_720s"
        f"[{harpnum}]"
        f"[{nearest_trec}]"
    )

    try:

        keys, segments = client.query(
            record,
            key="T_REC",
            seg="bitmap"
        )

    except Exception as e:

        raise RuntimeError(
            "Failed to query HMI bitmap segment: " + str(e)
        )

    if segments.empty:

        raise RuntimeError(
            "No bitmap segment found."
        )

    bitmap_segment = segments["bitmap"].iloc[0]

    if pd.isna(bitmap_segment):

        raise RuntimeError(
            "Bitmap segment is empty."
        )

    export_query = (
        f"hmi.sharp_720s"
        f"[{harpnum}]"
        f"[{nearest_trec}]"
        "{bitmap}"
    )

    result = submit_jsoc_export(
        export_query,
        year_dir,
        "HMI BITMAP EXPORT"
    )

    files = get_downloaded_files(result)

    if not files:

        raise RuntimeError(
            "HMI export succeeded but no bitmap FITS was downloaded."
        )

    bitmap_file = None

    for f in files:

        if "bitmap" in os.path.basename(f).lower():

            bitmap_file = f
            break

    if bitmap_file is None:

        for f in files:

            if f.lower().endswith(".fits"):

                bitmap_file = f
                break

    if bitmap_file is None:

        raise RuntimeError(
            "Could not identify HMI bitmap."
        )

    print()
    print("HMI BITMAP SUCCESS:")
    print(bitmap_file)

    return (
        bitmap_file,
        nearest_trec
    )
# ============================================================
# FIND NEAREST AIA 1600 ANGSTROM OBSERVATION
# ============================================================

def find_nearest_aia_time(date_value):

    """
    Query AIA 1600 metadata for the entire CSV date.

    Select the observation closest to 00:00 UTC among those
    with positive exposure time and sufficient full-disk completeness.

    No FITS images are downloaded by this function.
    """

    date_key = pd.Timestamp(date_value).strftime("%Y-%m-%d")

    if date_key in AIA_TIME_CACHE:
        cached = AIA_TIME_CACHE[date_key]
        print(
            f"Using cached AIA selection for {date_key}: "
            f"{cached.isot} UTC"
        )
        return cached

    day_start = pd.Timestamp(date_key).strftime("%Y.%m.%d")

    recordset = (
        f"aia.lev1_uv_24s"
        f"[{day_start}_00:00:00_UTC/1d]"
        f"[? WAVELNTH = 1600 ?]"
    )

    print()
    print("AIA metadata query (no image download):")
    print(recordset)

    keys = [
        "T_REC", "WAVELNTH", "TOTVALS", "DATAVALS", "MISSVALS",
        "PERCENTD", "EXPTIME", "QUALITY", "DATAMIN", "DATAMAX",
        "NSATPIX", "NSPIKES"
    ]

    metadata = None
    last_error = None

    for attempt in range(1, HMI_QUERY_RETRIES + 1):
        try:
            metadata = client.query(recordset, key=",".join(keys))
            break
        except Exception as e:
            last_error = e
            print(f"AIA metadata query attempt {attempt} failed: {e}")
            if attempt < HMI_QUERY_RETRIES:
                time.sleep(HMI_RETRY_DELAY)

    if metadata is None:
        raise RuntimeError(
            f"AIA metadata query failed for {date_key}: {last_error}"
        )

    if metadata.empty:
        raise RuntimeError(
            f"No AIA 1600 Angstrom observations found for {date_key}."
        )

    midnight = Time(
        f"{date_key}T00:00:00", format="isot", scale="utc"
    )

    candidates = []
    rejected_zero_or_invalid_exptime = 0
    rejected_incomplete = 0
    rejected_other = 0

    for _, record in metadata.iterrows():
        try:
            wavelength = pd.to_numeric(record.get("WAVELNTH"), errors="coerce")
            if pd.notna(wavelength) and int(float(wavelength)) != 1600:
                continue

            exptime = pd.to_numeric(record.get("EXPTIME"), errors="coerce")
            if (
                pd.isna(exptime)
                or not np.isfinite(float(exptime))
                or float(exptime) <= AIA_MIN_EXPTIME_SECONDS
            ):
                rejected_zero_or_invalid_exptime += 1
                continue

            total_values = pd.to_numeric(record.get("TOTVALS"), errors="coerce")
            data_values = pd.to_numeric(record.get("DATAVALS"), errors="coerce")
            missing_values = pd.to_numeric(record.get("MISSVALS"), errors="coerce")

            if pd.isna(total_values) or pd.isna(data_values) or float(total_values) <= 0:
                rejected_other += 1
                continue

            completeness = 100.0 * float(data_values) / float(total_values)
            missing_percent = 100.0 - completeness

            observation_time = parse_jsoc_time(
                record["T_REC"], default_scale="utc"
            ).utc

            if observation_time.strftime("%Y-%m-%d") != date_key:
                continue

            time_difference = abs(
                (observation_time - midnight).to_value(u.s)
            )

            row_metadata = {
                "AIA_Time_UTC": observation_time.isot,
                "AIA_Time_Difference_From_Midnight_seconds": round(time_difference, 3),
                "AIA_Full_Disk_Completeness_Percent": round(completeness, 6),
                "AIA_Full_Disk_Missing_Percent": round(missing_percent, 6),
                "AIA_TOTVALS": int(float(total_values)),
                "AIA_DATAVALS": int(float(data_values)),
                "AIA_MISSVALS": (
                    int(float(missing_values)) if pd.notna(missing_values) else ""
                ),
                "AIA_EXPTIME": float(exptime),
                "AIA_QUALITY_JSOC": record.get("QUALITY", ""),
                "AIA_DATAMIN": record.get("DATAMIN", ""),
                "AIA_DATAMAX": record.get("DATAMAX", ""),
                "AIA_NSATPIX": record.get("NSATPIX", ""),
                "AIA_NSPIKES": record.get("NSPIKES", "")
            }

            if completeness >= AIA_MIN_COMPLETENESS_PERCENT:
                candidates.append((time_difference, observation_time, row_metadata))
            else:
                rejected_incomplete += 1

        except Exception as e:
            rejected_other += 1
            print(
                f"Skipping AIA metadata record {record.get('T_REC')}: {e}"
            )

    print("\\nAIA metadata filtering summary:")
    print("Rejected: missing/zero/invalid exposure time:", rejected_zero_or_invalid_exptime)
    print("Rejected: below completeness threshold:", rejected_incomplete)
    print("Rejected: other metadata problems:", rejected_other)
    print("Accepted candidates:", len(candidates))

    if not candidates:
        raise RuntimeError(
            f"No AIA 1600 observation on {date_key} met both filters: "
            f"EXPTIME > {AIA_MIN_EXPTIME_SECONDS} seconds and "
            f"full-disk completeness >= {AIA_MIN_COMPLETENESS_PERCENT:.2f}%. "
            "No AIA/HMI files were downloaded for this row."
        )

    candidates.sort(key=lambda item: item[0])
    best_delta, best_time, best_metadata = candidates[0]

    print("\nAIA observations passing completeness threshold:", len(candidates))
    print("Selected AIA timestamp:", best_time.isot, "UTC")
    print(f"Distance from midnight: {best_delta:.2f} seconds")
    print("Selected exposure time:", best_metadata["AIA_EXPTIME"], "seconds")
    print(
        "Full-disk completeness:",
        f"{best_metadata['AIA_Full_Disk_Completeness_Percent']:.4f}%"
    )
    print(
        "Missing pixels:",
        best_metadata["AIA_MISSVALS"],
        "/",
        best_metadata["AIA_TOTVALS"]
    )

    AIA_TIME_CACHE[date_key] = best_time
    AIA_SELECTION_CACHE[date_key] = best_metadata

    return best_time


# ============================================================
# DOWNLOAD AIA 1600 ANGSTROM CUTOUT
# ============================================================

def download_aia_1600(
    hmi_bitmap_path,
    aia_time,
    year,
    noaa_number,
    harpnum
):

    """
    Download exactly one selected AIA 1600 Angstrom cutout.

    The HMI bitmap defines the spatial FOV.

    The selected AIA timestamp is determined separately
    using the CSV date.
    """

    year_dir = os.path.join(
        AIA_DIR,
        str(year)
    )

    os.makedirs(
        year_dir,
        exist_ok=True
    )

    stamp = aia_time.utc.strftime(
        "%Y%m%dT%H%M%S"
    )

    output_path = os.path.join(
        year_dir,
        f"AIA1600_NOAA{int(noaa_number)}_"
        f"HARP{int(harpnum)}_{stamp}UTC.fits"
    )

    # --------------------------------------------------------
    # EXISTING FILE CHECK
    # --------------------------------------------------------

    if (
        os.path.isfile(output_path)
        and os.path.getsize(output_path) > 0
    ):

        print("Existing selected AIA cutout found:")
        print(output_path)

        return output_path

    print()
    print("=" * 70)
    print("AIA 1600 ANGSTROM CUTOUT")
    print("=" * 70)

    print("HMI bitmap used for FOV:")
    print(hmi_bitmap_path)

    print("Selected AIA timestamp:")
    print(aia_time.utc.isot)

    # ========================================================
    # READ HMI BITMAP MAP
    # ========================================================

    hmi_map = sunpy.map.Map(
        hmi_bitmap_path
    )

    print("HMI map date:")
    print(hmi_map.date)

    # ============================================================
    # ============================================================
    # GET ALL FOUR HMI IMAGE CORNERS
    # ============================================================

    ny, nx = hmi_map.data.shape

    x_pixels = np.array([
        0,
        nx - 1,
        nx - 1,
        0
    ]) * u.pixel

    y_pixels = np.array([
        0,
        0,
        ny - 1,
        ny - 1
    ]) * u.pixel

    pixel_corners = hmi_map.pixel_to_world(
        x_pixels,
        y_pixels
    )

    tx = pixel_corners.Tx
    ty = pixel_corners.Ty

    tx_min = tx.min()
    tx_max = tx.max()

    ty_min = ty.min()
    ty_max = ty.max()

    if not (
        tx_min < tx_max
        and ty_min < ty_max
    ):

        raise RuntimeError(
            "Invalid HMI bitmap FOV."
        )

    # ========================================================
    # CREATE CUTOUT COORDINATES
    # ========================================================

    bottom_left = SkyCoord(
        Tx=tx_min,
        Ty=ty_min,
        frame=pixel_corners.frame
    )

    top_right = SkyCoord(
        Tx=tx_max,
        Ty=ty_max,
        frame=pixel_corners.frame
    )

    print()
    print("AIA cutout bottom-left:")
    print(bottom_left)

    print("AIA cutout top-right:")
    print(top_right)

    # ========================================================
    # JSOC CUTOUT ATTRIBUTE
    # ========================================================

    cutout = a.jsoc.Cutout(
        bottom_left,
        top_right=top_right,
        tracking=True
    )

    # ========================================================
    # SEARCH ONLY THE SELECTED AIA TIME
    # ========================================================

    narrow_start = (
        aia_time - 0.75 * u.s
    )

    narrow_end = (
        aia_time + 0.75 * u.s
    )

    print()
    print("Searching selected AIA observation...")

    query = Fido.search(

        a.Time(
            narrow_start,
            narrow_end
        ),

        a.Wavelength(
            1600 * u.angstrom
        ),

        a.jsoc.Series(
            "aia.lev1_uv_24s"
        ),

        a.jsoc.Notify(
            JSOC_EMAIL
        ),

        a.jsoc.Segment(
            "image"
        ),

        cutout
    )

    record_count = len(query)

    print(
        "Exact AIA Fido query returned records:",
        record_count
    )

    # --------------------------------------------------------
    # STRICT RECORD COUNT CHECK
    # --------------------------------------------------------

    if record_count != 1:

        raise RuntimeError(
            "Refusing AIA download because the selected-time "
            f"query returned {record_count} records. "
            "Expected exactly one. No AIA files were fetched."
        )

    # ========================================================
    # FETCH ONLY ONE SELECTED AIA CUTOUT
    # ========================================================

    print()
    print("Fetching the single selected AIA cutout...")

    try:

        fetched = Fido.fetch(
            query,
            path=year_dir,
            overwrite=False
        )

    except Exception as e:

        error_message = str(e)

        print("AIA fetch error:")
        print(error_message)

        if "pending export requests" in error_message:

            request_id = extract_request_id(
                error_message
            )

            if request_id is None:

                raise RuntimeError(
                    "AIA has a pending JSOC request "
                    "but its ID could not be identified."
                )

            print(
                "Recovering pending AIA request:",
                request_id
            )

            fetched = recover_existing_request(
                request_id,
                year_dir
            )

        else:

            raise

    # ========================================================
    # IDENTIFY FETCHED FITS
    # ========================================================

    fetched_paths = []

    for item in fetched:

        path = str(item)

        if (
            os.path.isfile(path)
            and path.lower().endswith(
                (".fits", ".fit", ".fts")
            )
        ):

            fetched_paths.append(path)

    if len(fetched_paths) != 1:

        raise RuntimeError(
            "AIA fetch did not produce exactly one FITS file. "
            f"Found {len(fetched_paths)} files: {fetched_paths}"
        )

    downloaded_path = fetched_paths[0]

    # ========================================================
    # VALIDATE AIA FITS
    # ========================================================

    aia_map = sunpy.map.Map(
        downloaded_path
    )

    wavelength = aia_map.meta.get(
        "wavelnth"
    )

    if (
        wavelength is None
        or int(float(wavelength)) != 1600
    ):

        raise RuntimeError(
            f"Downloaded AIA file is not 1600 Angstrom: "
            f"{downloaded_path}"
        )

    # Use FITS T_REC as the record timestamp. DATE-OBS / SunPy map.date
    # can differ from T_REC by several seconds for AIA records.
    with fits.open(downloaded_path, memmap=False) as hdul:
        header = hdul[1].header if len(hdul) > 1 else hdul[0].header
        actual_trec = header.get("T_REC")

    if actual_trec is None:
        raise RuntimeError(
            "Downloaded AIA FITS has no T_REC keyword; cannot verify record time."
        )

    actual_time = parse_jsoc_time(actual_trec, default_scale="utc").utc

    # Reject a downloaded cutout whose own FITS header reports an invalid
    # exposure time, even if the metadata query selected a valid record.
    with fits.open(downloaded_path, memmap=False) as hdul:
        header = hdul[1].header if len(hdul) > 1 else hdul[0].header
        fits_exptime = pd.to_numeric(header.get("EXPTIME"), errors="coerce")

    if (
        pd.isna(fits_exptime)
        or not np.isfinite(float(fits_exptime))
        or float(fits_exptime) <= AIA_MIN_EXPTIME_SECONDS
    ):
        raise RuntimeError(
            "Downloaded AIA FITS has missing, zero, or invalid EXPTIME: "
            f"{fits_exptime}. Refusing this cutout."
        )

    time_difference = abs(
        (actual_time - aia_time.utc).to_value(u.s)
    )

    if time_difference > 2.0:

        raise RuntimeError(
            "Downloaded AIA FITS timestamp does not match "
            "the selected record. "
            f"Difference: {time_difference:.3f} seconds."
        )

    # ========================================================
    # RENAME TO DETERMINISTIC FILENAME
    # ========================================================

    if (
        os.path.abspath(downloaded_path)
        != os.path.abspath(output_path)
    ):

        if os.path.exists(output_path):

            os.remove(output_path)

        os.replace(
            downloaded_path,
            output_path
        )

    print()
    print("=" * 70)
    print("AIA 1600 ANGSTROM DOWNLOAD SUCCESS")
    print("=" * 70)

    print("AIA file:")
    print(output_path)

    print(
        f"AIA timestamp difference: "
        f"{time_difference:.3f} seconds"
    )

    return output_path


# ============================================================
# PROCESS ONE CSV ROW
# ============================================================

def process_row(row):

    date_string = str(
        row["Date"]
    ).strip()

    dt = parse_csv_date(
        date_string
    )

    year = dt.year

    noaa_number = int(
        row["NOAA Number"]
    )

    noaa_normalized = int(
        row["NOAA_Normalized"]
    )

    location = str(
        row["Location"]
    )

    hale = str(
        row["Hale Classification"]
    )

    # --------------------------------------------------------
    # CHECK HARP
    # --------------------------------------------------------

    if pd.isna(row["HARP"]):

        print("HARP missing -> skipping.")

        return None

    harpnum = int(
        float(row["HARP"])
    )

    print()
    print("#" * 70)

    print(
        f"PROCESSING: "
        f"{date_string} | "
        f"NOAA {noaa_number} | "
        f"HARP {harpnum}"
    )

    print("#" * 70)

    # ========================================================
    # RESULT DICTIONARY
    # ========================================================

    result = {

        "Date": date_string,

        "NOAA Number": noaa_number,

        "NOAA_Normalized": noaa_normalized,

        "Location": location,

        "Hale Classification": hale,

        "HARP": harpnum,

        "AIA_Time_UTC": "",

        "AIA_Time_Difference_From_Midnight_seconds": "",

        "AIA_Full_Disk_Completeness_Percent": "",

        "AIA_Full_Disk_Missing_Percent": "",

        "AIA_TOTVALS": "",

        "AIA_DATAVALS": "",

        "AIA_MISSVALS": "",

        "AIA_EXPTIME": "",

        "AIA_QUALITY_JSOC": "",

        "AIA_DATAMIN": "",

        "AIA_DATAMAX": "",

        "AIA_NSATPIX": "",

        "AIA_NSPIKES": "",

        "HMI_Time_TAI": "",

        "AIA_HMI_Time_Difference_seconds": "",

        "HMI_Status": "NOT_ATTEMPTED",

        "HMI_Bitmap_Path": "",

        "AIA_Status": "NOT_ATTEMPTED",

        "AIA_Path": "",

        "Error": ""
    }

    # ========================================================
    # 1. SELECT AIA OBSERVATION
    # ========================================================

    try:

        aia_time = find_nearest_aia_time(
            dt
        )

        result["AIA_Time_UTC"] = aia_time.utc.isot

        selection_metadata = AIA_SELECTION_CACHE.get(
            pd.Timestamp(dt).strftime("%Y-%m-%d"), {}
        )
        result.update(selection_metadata)

    except Exception as e:

        result["AIA_Status"] = "FAILED"

        result["Error"] = (
            "AIA metadata selection: " + str(e)
        )

        print(
            "AIA metadata selection failed:",
            e
        )

        return result

    # ========================================================
    # 2. SELECT AND DOWNLOAD HMI BITMAP
    # ========================================================

    try:

        # Convert selected AIA UTC time to TAI.
        hmi_target_tai = (
            aia_time.tai.to_datetime()
        )

        bitmap_path, hmi_time = (
            download_hmi_bitmap(
                harpnum,
                hmi_target_tai,
                year
            )
        )

        result["HMI_Status"] = "SUCCESS"

        result["HMI_Bitmap_Path"] = bitmap_path

        result["HMI_Time_TAI"] = str(
            hmi_time
        )

        # Calculate actual HMI-AIA time difference.
        hmi_observation_time = parse_jsoc_time(
            hmi_time,
            default_scale="tai"
        ).tai

        time_difference = abs(
            (
                hmi_observation_time
                - aia_time.tai
            ).to_value(u.s)
        )

        result[
            "AIA_HMI_Time_Difference_seconds"
        ] = round(
            time_difference,
            3
        )

    except Exception as e:

        result["HMI_Status"] = "FAILED"

        result["Error"] = (
            "HMI: " + str(e)
        )

        print()
        print("HMI FAILED:")
        print(str(e))

        return result

    # ========================================================
    # 3. DOWNLOAD AIA CUTOUT
    # ========================================================

    try:

        aia_path = download_aia_1600(
            bitmap_path,
            aia_time,
            year,
            noaa_number,
            harpnum
        )

        result["AIA_Status"] = "SUCCESS"

        result["AIA_Path"] = aia_path

    except Exception as e:

        result["AIA_Status"] = "FAILED"

        previous = result["Error"]

        result["Error"] = (
            (previous + " | ") if previous else ""
        ) + "AIA: " + str(e)

        print()
        print("AIA FAILED:")
        print(str(e))

    return result

# ============================================================
# SAVE VERIFICATION CSV
# ============================================================

def save_verification(results, year):

    output_file = os.path.join(
        VERIFICATION_DIR,
        f"{year}_download_status.csv"
    )

    current = pd.DataFrame(results)

    # Preserve results from previous interrupted runs.
    if os.path.isfile(output_file) and not current.empty:

        try:

            previous = pd.read_csv(output_file)

            combined = pd.concat(
                [previous, current],
                ignore_index=True
            )

            key_columns = [
                "Date",
                "NOAA Number",
                "HARP"
            ]

            combined = combined.drop_duplicates(
                subset=key_columns,
                keep="last"
            )

            combined.to_csv(
                output_file,
                index=False
            )

        except Exception as e:

            print(
                f"Could not merge previous verification CSV: {e}"
            )

            current.to_csv(
                output_file,
                index=False
            )

    else:

        current.to_csv(
            output_file,
            index=False
        )

    print()
    print("Verification CSV:")
    print(output_file)


# ============================================================
# MAIN
# ============================================================

def main():

    print()
    print("=" * 70)

    print(
        "MAPPED CSV: AIA 1600 + HMI SHARP BITMAP DOWNLOADER"
    )

    print("=" * 70)

    print()
    print("CSV:", CSV_FILE)

    print()
    print(
        "TARGET YEARS:",
        "ALL" if TARGET_YEARS is None else ", ".join(map(str, sorted(TARGET_YEARS)))
    )

    print()
    print("TEST MODE:", TEST_MODE)

    # ========================================================
    # READ CSV
    # ========================================================

    df = pd.read_csv(CSV_FILE)

    print()
    print("Total rows:", len(df))

    # ========================================================
    # REQUIRED COLUMNS
    # ========================================================

    required_columns = [

        "Date",
        "NOAA Number",
        "Location",
        "Hale Classification",
        "NOAA_Normalized",
        "HARP"
    ]

    for column in required_columns:

        if column not in df.columns:

            raise RuntimeError(
                f"Missing column: {column}"
            )

    # ========================================================
    # COUNT HARP
    # ========================================================

    eligible = df[
        df["HARP"].notna()
    ]

    print()
    print("Rows with HARP:", len(eligible))

    print(
        "Rows without HARP:",
        len(df) - len(eligible)
    )

    # ========================================================
    # PARSE DATES
    # ========================================================

    parsed_dates = df["Date"].apply(
        lambda value: (
            parse_csv_date(value)
            if pd.notna(value)
            else pd.NaT
        )
    )

    print()
    print("Unparseable/missing dates:", int(parsed_dates.isna().sum()))

    print("Rows by parsed year:")
    print(
        parsed_dates.dt.year.value_counts()
        .sort_index()
        .to_string()
    )

    # ========================================================
    # TARGET YEAR FILTER
    # ========================================================

    if TARGET_YEARS is None:

        target_rows = df.copy()

        target_label = "all years"

    else:

        target_rows = df[
            parsed_dates.dt.year.isin(TARGET_YEARS)
        ]

        target_label = f"{min(TARGET_YEARS)}-{max(TARGET_YEARS)}"

    target_eligible = target_rows[
        target_rows["HARP"].notna()
    ]

    print(
        f"Rows in {target_label}:",
        len(target_rows)
    )

    print(
        f"Eligible rows in {target_label} "
        "(HARP present):",
        len(target_eligible)
    )

    if target_rows.empty:

        raise RuntimeError(
            f"No rows found for {target_label}."
        )

    # ========================================================
    # RESULTS BY YEAR
    # ========================================================

    results_by_year = {}

    processed = 0

    # ========================================================
    # LOOP THROUGH CSV
    # ========================================================

    for index, row in df.iterrows():

        # ----------------------------------------------------
        # PARSE DATE
        # ----------------------------------------------------

        date_string = str(
            row["Date"]
        ).strip()

        try:

            row_date = parse_csv_date(
                date_string
            )

        except Exception as e:

            print()
            print(
                f"Row {index}: invalid date "
                f"'{date_string}' -> SKIPPED"
            )

            print("Reason:", str(e))

            continue

        row_year = row_date.year

        # ----------------------------------------------------
        # TARGET YEAR FILTER
        # ----------------------------------------------------

        if (
            TARGET_YEARS is not None
            and row_year not in TARGET_YEARS
        ):

            continue

        # ----------------------------------------------------
        # SKIP MISSING HARP
        # ----------------------------------------------------

        if pd.isna(row["HARP"]):

            print()
            print(
                f"Row {index}: HARP missing -> SKIPPED"
            )

            continue

        # ----------------------------------------------------
        # TEST MODE
        # ----------------------------------------------------

        if (
            TEST_MODE
            and processed >= 1
        ):

            break

        # ----------------------------------------------------
        # PROCESS ROW
        # ----------------------------------------------------

        try:

            result = process_row(row)

        except Exception as e:

            print()
            print(f"Row {index} crashed:")
            print(str(e))

            continue

        if result is None:

            continue

        # ----------------------------------------------------
        # STORE RESULT
        # ----------------------------------------------------

        if row_year not in results_by_year:

            results_by_year[row_year] = []

        results_by_year[row_year].append(
            result
        )

        # ----------------------------------------------------
        # SAVE VERIFICATION AFTER EVERY ROW
        # ----------------------------------------------------

        save_verification(
            results_by_year[row_year],
            row_year
        )

        processed += 1

    # ========================================================
    # FINAL SUMMARY
    # ========================================================

    print()
    print()
    print("=" * 70)

    print("FINAL SUMMARY")

    print("=" * 70)

    total = 0

    hmi_success = 0
    hmi_failed = 0

    aia_success = 0
    aia_failed = 0

    # ========================================================
    # COUNT RESULTS
    # ========================================================

    for year, results in results_by_year.items():

        print()
        print(f"YEAR {year}")

        print("-" * 50)

        print("Rows:", len(results))

        year_hmi_success = 0
        year_hmi_failed = 0

        year_aia_success = 0
        year_aia_failed = 0

        for result in results:

            total += 1

            # ----------------------------------------------
            # HMI
            # ----------------------------------------------

            if result["HMI_Status"] == "SUCCESS":

                hmi_success += 1
                year_hmi_success += 1

            elif result["HMI_Status"] == "FAILED":

                hmi_failed += 1
                year_hmi_failed += 1

            # ----------------------------------------------
            # AIA
            # ----------------------------------------------

            if result["AIA_Status"] == "SUCCESS":

                aia_success += 1
                year_aia_success += 1

            elif result["AIA_Status"] == "FAILED":

                aia_failed += 1
                year_aia_failed += 1

        print(
            "HMI successful:",
            year_hmi_success
        )

        print(
            "HMI failed:",
            year_hmi_failed
        )

        print(
            "AIA successful:",
            year_aia_success
        )

        print(
            "AIA failed:",
            year_aia_failed
        )

    # ========================================================
    # OVERALL
    # ========================================================

    print()
    print("=" * 70)

    print("OVERALL")

    print("=" * 70)

    print("Rows processed:", total)

    print("HMI bitmap successful:", hmi_success)

    print("HMI bitmap failed:", hmi_failed)

    print("AIA 1600 successful:", aia_success)

    print("AIA 1600 failed:", aia_failed)

    # ========================================================
    # DIRECTORIES
    # ========================================================

    print()
    print("HMI bitmap directory:")
    print(BITMAP_DIR)

    print()
    print("AIA 1600 directory:")
    print(AIA_DIR)

    print()
    print("Verification directory:")
    print(VERIFICATION_DIR)

    # ========================================================
    # TEST MODE MESSAGE
    # ========================================================

    if TEST_MODE:

        print()
        print("=" * 70)

        print("TEST MODE WAS USED")

        print("=" * 70)

        print(
            "Only one eligible row was processed."
        )

        print()
        print("For full processing, change:")

        print("TEST_MODE = False")


# ============================================================
# RUN
# ============================================================

if __name__ == "__main__":

    main()