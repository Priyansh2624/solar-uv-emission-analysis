import os
import re
import pandas as pd
from astropy.io import fits


# ============================================================
# PATHS
# ============================================================

DISC_CENTRE_CSV = r"D:\Minor_project\Disc_Centre_CSV\2014_disc_centre.csv"

BITMAP_DIR = r"D:\Minor_project\data\2014\2014_bitmap"
CONTINUUM_DIR = r"D:\Minor_project\data\2014\2014_continuum"

OUTPUT_DIR = r"D:\Minor_project\data"


# ============================================================
# OUTPUT
# ============================================================

VERIFICATION_CSV = os.path.join(
    OUTPUT_DIR, "2014_FINAL_VERIFICATION.csv"
)

UNEXPECTED_CSV = os.path.join(
    OUTPUT_DIR, "2014_UNEXPECTED_DOWNLOADS.csv"
)

INVENTORY_CSV = os.path.join(
    OUTPUT_DIR, "2014_FITS_INVENTORY.csv"
)


# ============================================================
# FILENAME PATTERN
# ============================================================

PATTERN = re.compile(
    r"hmi\.sharp_720s\.(\d+)\.(\d{8})_(\d{6})_TAI\."
    r"(bitmap|continuum)\.fits.*",
    re.IGNORECASE
)


# ============================================================
# NORMALIZE NOAA
# ============================================================

def normalize_noaa(value):

    if pd.isna(value):
        return ""

    value = str(value).strip()

    numbers = re.findall(r"\d+", value)

    if not numbers:
        return ""

    number = numbers[0]

    # FITS NOAA numbers may be 11937 while
    # Disc Centre CSV contains 1937.
    if len(number) > 4:
        number = number[-4:]

    return number.zfill(4)


# ============================================================
# EXTRACT ALL NOAA NUMBERS
# ============================================================

def extract_noaa_numbers(value):

    if pd.isna(value):
        return []

    text = str(value)

    numbers = re.findall(r"\d+", text)

    result = []

    for number in numbers:

        number = normalize_noaa(number)

        if number and number not in result:
            result.append(number)

    return result


# ============================================================
# READ DISC CENTRE CSV
# ============================================================

print("\nReading Disc Centre CSV...")

disc = pd.read_csv(DISC_CENTRE_CSV)

disc["Date"] = pd.to_datetime(
    disc["Date"],
    errors="coerce"
).dt.strftime("%Y-%m-%d")

disc["NOAA"] = disc["NOAA Number"].apply(
    normalize_noaa
)

disc = disc[
    disc["Date"].notna()
    & (disc["NOAA"] != "")
].copy()

print(
    f"Disc Centre regions: {len(disc)}"
)


# ============================================================
# EXPECTED NOAA + DATE
# ============================================================

expected = set(
    zip(
        disc["NOAA"],
        disc["Date"]
    )
)


# ============================================================
# SCAN FITS FOLDER
# ============================================================

inventory = []


def scan_folder(folder):

    print("\n" + "=" * 65)
    print("Scanning:")
    print(folder)
    print("=" * 65)

    if not os.path.isdir(folder):

        print("❌ ERROR: FOLDER DOES NOT EXIST")
        print(folder)

        return

    files = os.listdir(folder)

    fits_files = [
        f for f in files
        if (
            f.lower().endswith(".fits")
            or ".fits." in f.lower()
        )
    ]

    print(
        f"FITS files found: {len(fits_files)}"
    )

    for filename in fits_files:

        filepath = os.path.join(
            folder,
            filename
        )

        match = PATTERN.match(filename)

        if not match:

            print(
                "⚠️ Filename pattern not recognized:",
                filename
            )

            continue

        harp_filename = match.group(1)

        date_raw = match.group(2)
        time_raw = match.group(3)

        product = match.group(4).lower()

        date = (
            f"{date_raw[:4]}-"
            f"{date_raw[4:6]}-"
            f"{date_raw[6:8]}"
        )

        time = (
            f"{time_raw[:2]}:"
            f"{time_raw[2:4]}:"
            f"{time_raw[4:6]}"
        )

        harp = ""
        noaa_ar = ""
        noaa_ars = ""
        t_rec = ""

        try:

            with fits.open(
                filepath,
                memmap=False
            ) as hdul:

                for hdu in hdul:

                    header = hdu.header

                    if not harp:

                        if "HARPNUM" in header:
                            harp = str(
                                header["HARPNUM"]
                            ).strip()

                    if not noaa_ar:

                        if "NOAA_AR" in header:
                            noaa_ar = str(
                                header["NOAA_AR"]
                            ).strip()

                    if not noaa_ars:

                        if "NOAA_ARS" in header:
                            noaa_ars = str(
                                header["NOAA_ARS"]
                            ).strip()

                    if not t_rec:

                        if "T_REC" in header:
                            t_rec = str(
                                header["T_REC"]
                            ).strip()

        except Exception as e:

            print(
                f"❌ FITS error: {filename}"
            )

            print(e)

            continue


        # ----------------------------------------------------
        # NOAA LIST
        # ----------------------------------------------------

        if noaa_ars:

            noaa_list = extract_noaa_numbers(
                noaa_ars
            )

        else:

            noaa_list = extract_noaa_numbers(
                noaa_ar
            )


        # ----------------------------------------------------
        # MATCH AGAINST DISC CENTRE
        # ----------------------------------------------------

        matching_noaa = []

        for noaa in noaa_list:

            if (noaa, date) in expected:

                matching_noaa.append(noaa)


        inventory.append({

            "Product": product,

            "HARP": harp if harp else harp_filename,

            "NOAA_AR": noaa_ar,

            "NOAA_ARS": noaa_ars,

            "NOAA_List": ",".join(
                noaa_list
            ),

            "Matching_NOAA": ",".join(
                matching_noaa
            ),

            "Date": date,

            "Time": time,

            "T_REC": t_rec,

            "Expected": (
                "YES"
                if matching_noaa
                else "NO"
            ),

            "Filename": filename,

            "Folder": folder

        })


# ============================================================
# SCAN BOTH FOLDERS
# ============================================================

scan_folder(BITMAP_DIR)

scan_folder(CONTINUUM_DIR)


# ============================================================
# IMPORTANT SAFETY CHECK
# ============================================================

if len(inventory) == 0:

    print("\n")
    print("=" * 65)
    print("❌ NO FITS FILES WERE PROCESSED")
    print("=" * 65)

    print("\nCheck these paths:")

    print("\nBITMAP:")
    print(BITMAP_DIR)

    print("\nCONTINUUM:")
    print(CONTINUUM_DIR)

    print(
        "\nThe script stopped because there is "
        "nothing to verify."
    )

    raise SystemExit


# ============================================================
# CREATE INVENTORY
# ============================================================

inventory_df = pd.DataFrame(inventory)

inventory_df.to_csv(
    INVENTORY_CSV,
    index=False
)


# ============================================================
# DOWNLOADED SETS
# ============================================================

downloaded_bitmap = set()
downloaded_continuum = set()


for _, row in inventory_df.iterrows():

    product = str(
        row["Product"]
    ).lower()

    date = row["Date"]

    noaa_list = extract_noaa_numbers(
        row["NOAA_ARS"]
    )

    if not noaa_list:

        noaa_list = extract_noaa_numbers(
            row["NOAA_AR"]
        )

    for noaa in noaa_list:

        key = (noaa, date)

        if product == "bitmap":
            downloaded_bitmap.add(key)

        elif product == "continuum":
            downloaded_continuum.add(key)


# ============================================================
# VERIFY EVERY DISC CENTRE REGION
# ============================================================

results = []


for _, row in disc.iterrows():

    noaa = row["NOAA"]
    date = row["Date"]

    bitmap = (
        (noaa, date)
        in downloaded_bitmap
    )

    continuum = (
        (noaa, date)
        in downloaded_continuum
    )


    if bitmap and continuum:

        status = "COMPLETE"

    elif bitmap:

        status = "CONTINUUM MISSING"

    elif continuum:

        status = "BITMAP MISSING"

    else:

        status = "BOTH MISSING"


    # Find HARP
    harps = []

    for _, inv in inventory_df.iterrows():

        if inv["Date"] != date:
            continue

        inv_noaa = extract_noaa_numbers(
            inv["NOAA_ARS"]
        )

        if not inv_noaa:

            inv_noaa = extract_noaa_numbers(
                inv["NOAA_AR"]
            )

        if noaa in inv_noaa:

            harps.append(
                str(inv["HARP"])
            )


    results.append({

        "NOAA": noaa,

        "Date": date,

        "Location": row.get(
            "Location", ""
        ),

        "Hale Classification": row.get(
            "Hale Classification", ""
        ),

        "HARP": ",".join(
            sorted(set(harps))
        ),

        "Bitmap": (
            "YES"
            if bitmap
            else "NO"
        ),

        "Continuum": (
            "YES"
            if continuum
            else "NO"
        ),

        "Status": status

    })


# ============================================================
# SAVE VERIFICATION
# ============================================================

verification_df = pd.DataFrame(
    results
)

verification_df.to_csv(
    VERIFICATION_CSV,
    index=False
)


# ============================================================
# FIND UNEXPECTED FILES
# ============================================================

unexpected = inventory_df[
    inventory_df["Matching_NOAA"] == ""
].copy()

unexpected.to_csv(
    UNEXPECTED_CSV,
    index=False
)


# ============================================================
# FINAL SUMMARY
# ============================================================

complete = (
    verification_df["Status"]
    == "COMPLETE"
).sum()

bitmap_missing = (
    verification_df["Status"]
    == "BITMAP MISSING"
).sum()

continuum_missing = (
    verification_df["Status"]
    == "CONTINUUM MISSING"
).sum()

both_missing = (
    verification_df["Status"]
    == "BOTH MISSING"
).sum()


print("\n")
print("=" * 65)
print("                 FINAL RESULT")
print("=" * 65)

print(
    f"Disc Centre regions : {len(verification_df)}"
)

print(
    f"FITS files scanned  : {len(inventory_df)}"
)

print(
    f"Bitmap files        : "
    f"{(inventory_df['Product'] == 'bitmap').sum()}"
)

print(
    f"Continuum files     : "
    f"{(inventory_df['Product'] == 'continuum').sum()}"
)

print("\nEXPECTED REGIONS")
print("-" * 65)

print(
    f"COMPLETE            : {complete}"
)

print(
    f"BITMAP MISSING      : {bitmap_missing}"
)

print(
    f"CONTINUUM MISSING   : {continuum_missing}"
)

print(
    f"BOTH MISSING        : {both_missing}"
)

print("\nUNEXPECTED FILES")
print("-" * 65)

print(
    f"Unexpected          : {len(unexpected)}"
)

print("\nFILES CREATED")
print("-" * 65)

print(
    "Verification:"
)

print(
    VERIFICATION_CSV
)

print(
    "\nUnexpected:"
)

print(
    UNEXPECTED_CSV
)

print(
    "\nInventory:"
)

print(
    INVENTORY_CSV
)

print("\n" + "=" * 65)
print("DONE")
print("=" * 65)