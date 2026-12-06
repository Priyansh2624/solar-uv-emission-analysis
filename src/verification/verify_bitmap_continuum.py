import os
import re
import glob
import pandas as pd
from astropy.io import fits
from datetime import datetime


# ============================================================
# USER SETTINGS
# ============================================================

YEAR = 2014

CSV_FILE = rf"D:\Minor_project\Disc_Centre_CSV\2014_disc_centre.csv"

BITMAP_DIR = rf"D:\Minor_project\data\2014\2014_bitmap"
CONTINUUM_DIR = rf"D:\Minor_project\data\2014\2014_continuum"

OUTPUT_DIR = rf"D:\Minor_project\data\2014\verification"

os.makedirs(OUTPUT_DIR, exist_ok=True)


# ============================================================
# FUNCTIONS
# ============================================================

def normalize_noaa(value):
    """
    Convert NOAA AR numbers into a common 4-digit form.

    Examples:
        1937  -> 1937
        11937 -> 1937
    """

    if value is None:
        return None

    try:
        value = int(float(value))
    except:
        return None

    # JSOC FITS headers may contain 11937
    # while Disc Centre CSV may contain 1937
    if value >= 10000:
        value = value % 10000

    return value


def extract_noaa_from_header(header):
    """
    Extract NOAA active-region numbers from FITS header.

    Prefer NOAA_ARS because a HARP can contain multiple NOAA ARs.
    Fall back to NOAA_AR.
    """

    values = []

    # --------------------------------------------------------
    # NOAA_ARS
    # --------------------------------------------------------

    noaa_ars = header.get("NOAA_ARS")

    if noaa_ars is not None:

        # Example:
        # "11937,11938"
        # "11937, 11938"
        # "1937"
        text = str(noaa_ars)

        for item in re.split(r"[,\s;]+", text):

            item = item.strip()

            if not item:
                continue

            # Remove possible brackets/quotes
            item = item.strip("[]()'\"")

            n = normalize_noaa(item)

            if n is not None:
                values.append(n)

    # --------------------------------------------------------
    # NOAA_AR fallback
    # --------------------------------------------------------

    if not values:

        noaa_ar = header.get("NOAA_AR")

        if noaa_ar is not None:

            text = str(noaa_ar)

            for item in re.split(r"[,\s;]+", text):

                item = item.strip()

                if not item:
                    continue

                item = item.strip("[]()'\"")

                n = normalize_noaa(item)

                if n is not None:
                    values.append(n)

    return sorted(set(values))


def extract_file_info(filepath):

    filename = os.path.basename(filepath)

    # --------------------------------------------------------
    # Extract date/time from filename
    #
    # Example:
    # hmi.sharp_720s.3542.20140101_000000_TAI.bitmap.fits
    # --------------------------------------------------------

    match = re.search(
        r"\.(\d{8})_(\d{6})_TAI\.",
        filename
    )

    filename_date = None
    filename_time = None

    if match:

        filename_date = datetime.strptime(
            match.group(1),
            "%Y%m%d"
        ).date()

        filename_time = match.group(2)

    # --------------------------------------------------------
    # Read FITS header
    # --------------------------------------------------------

    try:

        with fits.open(filepath, memmap=False) as hdul:

            header = hdul[0].header

            noaa_numbers = extract_noaa_from_header(header)

            # T_REC is useful as an additional check
            t_rec = header.get("T_REC")

            harp_num = header.get("HARPNUM")

            if harp_num is None:
                harp_num = header.get("HARPNUM")

    except Exception as e:

        return {
            "file": filepath,
            "date": filename_date,
            "time": filename_time,
            "noaa": [],
            "harp": None,
            "error": str(e)
        }

    return {
        "file": filepath,
        "date": filename_date,
        "time": filename_time,
        "noaa": noaa_numbers,
        "harp": harp_num,
        "error": None
    }


# ============================================================
# 1. READ DISC CENTRE CSV
# ============================================================

print("=" * 70)
print(f"READING DISC CENTRE CSV: {YEAR}")
print("=" * 70)

df = pd.read_csv(CSV_FILE)

print(f"CSV rows found: {len(df)}")


# ------------------------------------------------------------
# Identify columns
# ------------------------------------------------------------

date_col = None
noaa_col = None

for col in df.columns:

    col_clean = str(col).strip().lower()

    if col_clean == "date":
        date_col = col

    if "noaa" in col_clean:
        noaa_col = col


if date_col is None:
    raise ValueError(
        f"Could not find Date column.\nColumns: {list(df.columns)}"
    )

if noaa_col is None:
    raise ValueError(
        f"Could not find NOAA column.\nColumns: {list(df.columns)}"
    )


print(f"Date column: {date_col}")
print(f"NOAA column: {noaa_col}")


# ============================================================
# 2. BUILD REQUIRED DATASET
# ============================================================

required = []

for _, row in df.iterrows():

    try:

        date_value = pd.to_datetime(
            row[date_col]
        ).date()

    except:

        continue

    noaa = normalize_noaa(row[noaa_col])

    if noaa is None:
        continue

    required.append({
        "date": date_value,
        "noaa": noaa
    })


required_df = pd.DataFrame(required)

required_df = required_df.drop_duplicates()

required_df = required_df.sort_values(
    ["date", "noaa"]
).reset_index(drop=True)


print()
print(f"Unique required NOAA/date pairs: {len(required_df)}")


# ============================================================
# 3. SCAN BITMAP FILES
# ============================================================

print()
print("=" * 70)
print("SCANNING BITMAP FILES")
print("=" * 70)

bitmap_files = glob.glob(
    os.path.join(BITMAP_DIR, "**", "*.fits*"),
    recursive=True
)

print(f"Bitmap FITS files found: {len(bitmap_files)}")


bitmap_records = []

for i, filepath in enumerate(bitmap_files, 1):

    info = extract_file_info(filepath)

    if info["error"]:

        print(
            f"WARNING: Could not read {filepath}\n"
            f"        {info['error']}"
        )

        continue

    for noaa in info["noaa"]:

        bitmap_records.append({
            "date": info["date"],
            "noaa": noaa,
            "file": info["file"],
            "time": info["time"],
            "harp": info["harp"]
        })


bitmap_df = pd.DataFrame(bitmap_records)


# ============================================================
# 4. SCAN CONTINUUM FILES
# ============================================================

print()
print("=" * 70)
print("SCANNING CONTINUUM FILES")
print("=" * 70)

continuum_files = glob.glob(
    os.path.join(CONTINUUM_DIR, "**", "*.fits*"),
    recursive=True
)

print(f"Continuum FITS files found: {len(continuum_files)}")


continuum_records = []

for i, filepath in enumerate(continuum_files, 1):

    info = extract_file_info(filepath)

    if info["error"]:

        print(
            f"WARNING: Could not read {filepath}\n"
            f"        {info['error']}"
        )

        continue

    for noaa in info["noaa"]:

        continuum_records.append({
            "date": info["date"],
            "noaa": noaa,
            "file": info["file"],
            "time": info["time"],
            "harp": info["harp"]
        })


continuum_df = pd.DataFrame(continuum_records)


# ============================================================
# 5. CREATE LOOKUP SETS
# ============================================================

if len(bitmap_df) > 0:

    bitmap_keys = set(
        zip(
            bitmap_df["date"],
            bitmap_df["noaa"]
        )
    )

else:

    bitmap_keys = set()


if len(continuum_df) > 0:

    continuum_keys = set(
        zip(
            continuum_df["date"],
            continuum_df["noaa"]
        )
    )

else:

    continuum_keys = set()


# ============================================================
# 6. VERIFY EVERY CSV ENTRY
# ============================================================

print()
print("=" * 70)
print("VERIFYING DISC CENTRE DATASET")
print("=" * 70)

results = []

for _, row in required_df.iterrows():

    date_value = row["date"]
    noaa = row["noaa"]

    key = (date_value, noaa)

    bitmap_found = key in bitmap_keys
    continuum_found = key in continuum_keys

    if bitmap_found and continuum_found:

        status = "COMPLETE"

    elif bitmap_found:

        status = "CONTINUUM MISSING"

    elif continuum_found:

        status = "BITMAP MISSING"

    else:

        status = "BOTH MISSING"

    results.append({
        "Date": date_value,
        "NOAA": noaa,
        "Bitmap": "YES" if bitmap_found else "NO",
        "Continuum": "YES" if continuum_found else "NO",
        "Status": status
    })


result_df = pd.DataFrame(results)


# ============================================================
# 7. SAVE FULL VERIFICATION
# ============================================================

verification_file = os.path.join(
    OUTPUT_DIR,
    f"{YEAR}_VERIFICATION.csv"
)

result_df.to_csv(
    verification_file,
    index=False
)


# ============================================================
# 8. PRINT SUMMARY
# ============================================================

total = len(result_df)

complete = (
    result_df["Status"] == "COMPLETE"
).sum()

bitmap_missing = (
    result_df["Status"] == "BITMAP MISSING"
).sum()

continuum_missing = (
    result_df["Status"] == "CONTINUUM MISSING"
).sum()

both_missing = (
    result_df["Status"] == "BOTH MISSING"
).sum()


print()
print("=" * 70)
print("FINAL VERIFICATION RESULT")
print("=" * 70)

print(f"Total required NOAA/date pairs : {total}")
print(f"Complete                       : {complete}")
print(f"Bitmap missing                 : {bitmap_missing}")
print(f"Continuum missing              : {continuum_missing}")
print(f"Both missing                   : {both_missing}")


# ============================================================
# 9. SAVE ONLY PROBLEMATIC ENTRIES
# ============================================================

problems_df = result_df[
    result_df["Status"] != "COMPLETE"
]

problems_file = os.path.join(
    OUTPUT_DIR,
    f"{YEAR}_MISSING_DATA.csv"
)

problems_df.to_csv(
    problems_file,
    index=False
)


# ============================================================
# 10. PRINT PROBLEMS
# ============================================================

if len(problems_df) > 0:

    print()
    print("=" * 70)
    print("MISSING DATA")
    print("=" * 70)

    print(
        problems_df.to_string(index=False)
    )

else:

    print()
    print("=" * 70)
    print("🎉 ALL REQUIRED DATA IS PRESENT")
    print("=" * 70)


print()
print("Output files:")
print(verification_file)
print(problems_file)

print()
print("=" * 70)
print("VERIFICATION COMPLETE")
print("=" * 70)