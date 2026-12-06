import os
import re
import pandas as pd
from astropy.io import fits


# ============================================================
# SETTINGS
# ============================================================

BITMAP_DIR = r"D:\Minor_project\data\2014\2014_bitmap"
CONTINUUM_DIR = r"D:\Minor_project\data\2014_continuum"

OUTPUT_CSV = r"D:\Minor_project\data\2014_harp_noaa_inventory.csv"


# ============================================================
# FILENAME PATTERN
# ============================================================

pattern = re.compile(
    r"hmi\.sharp_720s\.(\d+)\.(\d{8})_(\d{6})_TAI\.(bitmap|continuum)\.fits.*"
)


# ============================================================
# FUNCTION TO FIND HEADER VALUE
# Searches all HDUs because the keyword may not be in PRIMARY
# ============================================================

def find_header_value(hdul, keywords):

    for hdu in hdul:

        header = hdu.header

        for keyword in keywords:

            if keyword in header:

                value = header[keyword]

                if value is not None:
                    return str(value).strip()

    return ""


# ============================================================
# PROCESS ONE FOLDER
# ============================================================

records = []


def process_folder(folder):

    if not os.path.isdir(folder):
        print(f"WARNING: Folder does not exist:")
        print(folder)
        return

    print(f"\nScanning:")
    print(folder)

    files = os.listdir(folder)

    fits_files = [
        f for f in files
        if f.lower().endswith(".fits")
        or ".fits." in f.lower()
    ]

    print(f"FITS files found: {len(fits_files)}")

    for i, filename in enumerate(fits_files, 1):

        filepath = os.path.join(folder, filename)

        # ----------------------------------------------------
        # Extract HARP/date/time/product from filename
        # ----------------------------------------------------

        match = pattern.match(filename)

        if match:

            harp_from_filename = match.group(1)
            date_raw = match.group(2)
            time_raw = match.group(3)
            product = match.group(4)

            date = (
                f"{date_raw[0:4]}-"
                f"{date_raw[4:6]}-"
                f"{date_raw[6:8]}"
            )

            time = (
                f"{time_raw[0:2]}:"
                f"{time_raw[2:4]}:"
                f"{time_raw[4:6]}"
            )

        else:

            harp_from_filename = ""
            date = ""
            time = ""
            product = ""


        # ----------------------------------------------------
        # Read FITS header
        # ----------------------------------------------------

        harp_header = ""
        noaa_ar = ""
        noaa_num = ""
        noaa_ars = ""
        t_rec = ""

        try:

            with fits.open(
                filepath,
                memmap=False
            ) as hdul:

                # HARP number
                harp_header = find_header_value(
                    hdul,
                    [
                        "HARPNUM",
                        "HARP_NUM"
                    ]
                )

                # NOAA active region
                noaa_ar = find_header_value(
                    hdul,
                    [
                        "NOAA_AR",
                        "NOAA_NUM"
                    ]
                )

                # NOAA AR list
                noaa_ars = find_header_value(
                    hdul,
                    [
                        "NOAA_ARS"
                    ]
                )

                # Record time
                t_rec = find_header_value(
                    hdul,
                    [
                        "T_REC"
                    ]
                )

        except Exception as e:

            print(f"\nERROR reading:")
            print(filename)
            print(e)

            records.append({
                "Product": product,
                "HARP_filename": harp_from_filename,
                "HARP_header": "",
                "NOAA_AR": "",
                "NOAA_NUM": "",
                "NOAA_ARS": "",
                "Date": date,
                "Time": time,
                "T_REC": "",
                "Filename": filename,
                "Folder": folder,
                "Header_Status": "ERROR"
            })

            continue


        # ----------------------------------------------------
        # Store result
        # ----------------------------------------------------

        records.append({
            "Product": product,
            "HARP_filename": harp_from_filename,
            "HARP_header": harp_header,
            "NOAA_AR": noaa_ar,
            "NOAA_NUM": noaa_num,
            "NOAA_ARS": noaa_ars,
            "Date": date,
            "Time": time,
            "T_REC": t_rec,
            "Filename": filename,
            "Folder": folder,
            "Header_Status": "OK"
        })

        if i % 50 == 0:
            print(f"Processed {i}/{len(fits_files)}")


# ============================================================
# SCAN BOTH FOLDERS
# ============================================================

process_folder(BITMAP_DIR)
process_folder(CONTINUUM_DIR)


# ============================================================
# CREATE DATAFRAME
# ============================================================

df = pd.DataFrame(records)


# ============================================================
# SORT
# ============================================================

if not df.empty:

    df = df.sort_values(
        by=[
            "Date",
            "Time",
            "HARP_filename",
            "Product"
        ]
    )


# ============================================================
# SAVE
# ============================================================

df.to_csv(
    OUTPUT_CSV,
    index=False
)


# ============================================================
# SUMMARY
# ============================================================

print("\n")
print("=" * 60)
print("HARP / NOAA EXTRACTION COMPLETE")
print("=" * 60)

print(f"Total files scanned : {len(df)}")

if not df.empty:

    print(
        "Bitmap files        :",
        (df["Product"] == "bitmap").sum()
    )

    print(
        "Continuum files     :",
        (df["Product"] == "continuum").sum()
    )

    print(
        "Files with HARP     :",
        (
            df["HARP_header"].astype(str).str.strip() != ""
        ).sum()
    )

    print(
        "Files with NOAA     :",
        (
            df["NOAA_AR"].astype(str).str.strip() != ""
        ).sum()
    )

print("\nCSV saved to:")
print(OUTPUT_CSV)