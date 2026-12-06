import os
import re
import drms
import pandas as pd


# =========================================================
# SETTINGS
# =========================================================

CSV_FILE = r"D:\Minor_project\Disc_Centre_CSV\2014_disc_centre.csv"

BITMAP_DIR = r"D:\Minor_project\data\2014_bitmap"

CONTINUUM_DIR = r"D:\Minor_project\data\2014_continuum"

EMAIL_ID = "YOUR_REGISTERED_JSOC_EMAIL"


# These are the 30 NOAA regions that previously failed
FAILED_NOAA = [
    12152,
    12154,
    12161,
    12162,
    12155,
    12137,
    12157,
    12158,
    12159,
    12135,
    12163,
    12164,
    12139,
    12145,
    12165,
    12166,
    12143,
    12141,
    12168,
    12146,
    12147,
    12169,
    12170,
    12148,
    12171,
    12172,
    12173,
    12149,
    12150,
    12151
]


os.makedirs(BITMAP_DIR, exist_ok=True)
os.makedirs(CONTINUUM_DIR, exist_ok=True)


# =========================================================
# DRMS CLIENT
# =========================================================

client = drms.Client(email=EMAIL_ID)


# =========================================================
# NOAA NORMALIZATION
# =========================================================

def normalize_noaa(value):

    try:
        value = int(value)
    except (ValueError, TypeError):
        return None

    if value < 10000:
        value += 10000

    return value


# =========================================================
# CSV DATE PARSER
# =========================================================

def parse_csv_date(value):

    value = str(value).strip()

    formats = [
        "%d-%m-%Y",
        "%Y-%m-%d"
    ]

    for fmt in formats:

        try:
            return pd.to_datetime(
                value,
                format=fmt
            )

        except ValueError:
            pass

    return pd.NaT


# =========================================================
# LOCATION PARSER
# =========================================================

def parse_location(location):

    match = re.match(
        r"([NS])(\d+)([EW])(\d+)",
        str(location).strip()
    )

    if not match:
        return None, None

    lat = float(match.group(2))
    lon = float(match.group(4))

    if match.group(1) == "S":
        lat = -lat

    if match.group(3) == "W":
        lon = -lon

    return lat, lon


# =========================================================
# JSOC TIME PARSER
# =========================================================

def parse_jsoc_time(value):

    if pd.isna(value):
        return pd.NaT

    value = str(value).strip()

    value = value.replace(
        "_TAI",
        ""
    )

    return pd.to_datetime(
        value,
        format="%Y.%m.%d_%H:%M:%S",
        errors="coerce"
    )


# =========================================================
# CHECK WHETHER FILE ALREADY EXISTS
# =========================================================

def product_exists(directory, harpnum, trec, product):

    trec_clean = str(trec).replace(
        ":",
        ""
    )

    base = (
        f"hmi.sharp_720s."
        f"{harpnum}."
        f"{trec_clean}."
        f"{product}.fits"
    )

    for filename in os.listdir(directory):

        if filename == base:
            return True

        if filename.startswith(base + "."):
            return True

    return False


# =========================================================
# FIND BEST HARP FOR NOAA REGION
# =========================================================

def find_best_harp(noaa_ar, date, location):

    target_lat, target_lon = parse_location(
        location
    )

    if target_lat is None or target_lon is None:

        print(
            f"[FAILED] Could not parse location "
            f"{location}"
        )

        return None


    date_string = date.strftime(
        "%Y-%m-%d"
    )

    start = (
        f"{date_string}_"
        f"00:00:00_TAI"
    )

    end = (
        f"{date_string}_"
        f"23:59:59_TAI"
    )


    query = (
        f"hmi.sharp_720s[]"
        f"[{start}-{end}]"
    )


    keys = [
        "T_REC",
        "HARPNUM",
        "NOAA_AR",
        "NOAA_ARS",
        "LAT_MIN",
        "LAT_MAX",
        "LON_MIN",
        "LON_MAX",
        "LAT_FWT",
        "LON_FWT"
    ]


    try:

        records, header = client.query(
            query,
            key=keys,
            seg=[],
            rec_index=False
        )

    except Exception as e:

        print(
            f"[FAILED] JSOC query for NOAA "
            f"{noaa_ar}: {e}"
        )

        return None


    if records.empty:

        print(
            f"[FAILED] No SHARP records for "
            f"NOAA {noaa_ar}"
        )

        return None


    # -----------------------------------------------------
    # Parse T_REC
    # -----------------------------------------------------

    records["T_REC_DT"] = records[
        "T_REC"
    ].apply(parse_jsoc_time)


    target_time = pd.Timestamp(
        date.strftime("%Y-%m-%d")
        + " 00:00:00"
    )


    records["TIME_DIFF"] = (
        records["T_REC_DT"]
        -
        target_time
    ).abs()


    # -----------------------------------------------------
    # Get closest record for each HARP
    # -----------------------------------------------------

    best_records = []


    for harp, group in records.groupby(
        "HARPNUM"
    ):

        group = group.dropna(
            subset=["T_REC_DT"]
        )

        if group.empty:
            continue

        best = group.sort_values(
            "TIME_DIFF"
        ).iloc[0]

        best_records.append(best)


    if not best_records:

        return None


    best_records = pd.DataFrame(
        best_records
    )


    # -----------------------------------------------------
    # Convert positional values
    # -----------------------------------------------------

    position_columns = [
        "LAT_MIN",
        "LAT_MAX",
        "LON_MIN",
        "LON_MAX",
        "LAT_FWT",
        "LON_FWT"
    ]


    for col in position_columns:

        best_records[col] = pd.to_numeric(
            best_records[col],
            errors="coerce"
        )


    # -----------------------------------------------------
    # Check whether CSV position is inside HARP
    # -----------------------------------------------------

    def inside_harp(row):

        try:

            lat_inside = (
                row["LAT_MIN"]
                <= target_lat
                <= row["LAT_MAX"]
            )

            lon_inside = (
                row["LON_MIN"]
                <= target_lon
                <= row["LON_MAX"]
            )

            return (
                lat_inside
                and
                lon_inside
            )

        except Exception:

            return False


    best_records[
        "LOCATION_INSIDE"
    ] = best_records.apply(
        inside_harp,
        axis=1
    )


    # -----------------------------------------------------
    # Distance from CSV location
    # -----------------------------------------------------

    best_records[
        "LAT_DISTANCE"
    ] = (
        best_records["LAT_FWT"]
        -
        target_lat
    ).abs()


    best_records[
        "LON_DISTANCE"
    ] = (
        best_records["LON_FWT"]
        -
        target_lon
    ).abs()


    best_records[
        "POSITION_DISTANCE"
    ] = (
        best_records["LAT_DISTANCE"]
        +
        best_records["LON_DISTANCE"]
    )


    # -----------------------------------------------------
    # Only use HARPs with valid positions
    # -----------------------------------------------------

    valid = best_records.dropna(
        subset=[
            "LAT_FWT",
            "LON_FWT"
        ]
    ).copy()


    if valid.empty:

        print(
            f"[FAILED] No usable positional "
            f"metadata for NOAA {noaa_ar}"
        )

        return None


    # -----------------------------------------------------
    # PRIORITY:
    #
    # 1. CSV location inside HARP
    # 2. Closest weighted position
    # 3. Closest T_REC
    # 4. Lowest HARP number
    # -----------------------------------------------------

    valid = valid.sort_values(
        by=[
            "LOCATION_INSIDE",
            "POSITION_DISTANCE",
            "TIME_DIFF",
            "HARPNUM"
        ],
        ascending=[
            False,
            True,
            True,
            True
        ]
    )


    selected = valid.iloc[0]


    harpnum = int(
        selected["HARPNUM"]
    )

    trec = str(
        selected["T_REC"]
    )


    print(
        f"    HARP selected : {harpnum}"
    )

    print(
        f"    T_REC         : {trec}"
    )

    print(
        f"    CSV location  : {location}"
    )

    print(
        f"    HARP LAT_FWT  : "
        f"{selected['LAT_FWT']:.4f}"
    )

    print(
        f"    HARP LON_FWT  : "
        f"{selected['LON_FWT']:.4f}"
    )

    print(
        f"    Inside HARP   : "
        f"{selected['LOCATION_INSIDE']}"
    )

    print(
        f"    Position diff : "
        f"{selected['POSITION_DISTANCE']:.4f}"
    )


    return harpnum, trec


# =========================================================
# DOWNLOAD PRODUCT
# =========================================================

def download_product(
    harpnum,
    trec,
    product,
    output_dir
):

    if product_exists(
        output_dir,
        harpnum,
        trec,
        product
    ):

        print(
            f"    [SKIP] {product} already exists"
        )

        return True


    query = (
        f"hmi.sharp_720s"
        f"[{harpnum}]"
        f"[{trec}]"
        f"{{{product}}}"
    )


    print(
        f"    Exporting {product}..."
    )

    print(
        f"    Query: {query}"
    )


    try:

        export_request = client.export(
            query,
            method="url",
            protocol="fits",
            email=EMAIL_ID
        )


        print(
            f"    Waiting for {product} export..."
        )

        export_request.wait()


        print(
            f"    {product} export finished."
        )


        print(
            f"    Export status: "
            f"{export_request.status}"
        )


        if export_request.status != 0:

            print(
                f"    [FAILED] {product} export"
            )

            return False


        export_request.download(
            output_dir
        )


        if product_exists(
            output_dir,
            harpnum,
            trec,
            product
        ):

            print(
                f"    [SUCCESS] "
                f"{product} downloaded."
            )

            return True


        print(
            f"    [FAILED] "
            f"{product} file not found after download."
        )

        return False


    except Exception as e:

        print(
            f"    [FAILED] {product}: "
            f"{type(e).__name__}: {e}"
        )

        return False


# =========================================================
# READ CSV
# =========================================================

print("=" * 80)
print("LOADING CSV")
print("=" * 80)

df = pd.read_csv(
    CSV_FILE
)


df["_NOAA"] = df[
    "NOAA Number"
].apply(
    normalize_noaa
)


print(
    f"Total CSV rows: {len(df)}"
)


# =========================================================
# PROCESS FAILED NOAA REGIONS
# =========================================================

successful = []
failed = []


print("\n")
print("=" * 80)
print("STARTING HARP RECOVERY")
print("=" * 80)


for index, noaa_ar in enumerate(
    FAILED_NOAA,
    start=1
):

    print("\n")
    print("=" * 80)

    print(
        f"RECOVERY {index}/{len(FAILED_NOAA)}"
    )

    print(
        f"NOAA AR: {noaa_ar}"
    )

    print("=" * 80)


    matches = df[
        df["_NOAA"] == noaa_ar
    ]


    if matches.empty:

        print(
            f"[FAILED] NOAA {noaa_ar} "
            f"not found in CSV."
        )

        failed.append(
            (noaa_ar, "Not found in CSV")
        )

        continue


    for _, row in matches.iterrows():

        date = parse_csv_date(
            row["Date"]
        )

        location = str(
            row["Location"]
        ).strip()


        if pd.isna(date):

            print(
                f"[FAILED] Invalid date: "
                f"{row['Date']}"
            )

            failed.append(
                (
                    noaa_ar,
                    "Invalid date"
                )
            )

            continue


        print(
            f"Date     : "
            f"{date.strftime('%Y-%m-%d')}"
        )

        print(
            f"Location : {location}"
        )

        print(
            f"Hale     : "
            f"{row['Hale Classification']}"
        )


        # -------------------------------------------------
        # FIND HARP
        # -------------------------------------------------

        result = find_best_harp(
            noaa_ar,
            date,
            location
        )


        if result is None:

            failed.append(
                (
                    noaa_ar,
                    "Could not identify HARP"
                )
            )

            continue


        harpnum, trec = result


        # -------------------------------------------------
        # BITMAP
        # -------------------------------------------------

        bitmap_ok = download_product(
            harpnum,
            trec,
            "bitmap",
            BITMAP_DIR
        )


        # -------------------------------------------------
        # CONTINUUM
        # -------------------------------------------------

        continuum_ok = download_product(
            harpnum,
            trec,
            "continuum",
            CONTINUUM_DIR
        )


        # -------------------------------------------------
        # RESULT
        # -------------------------------------------------

        if bitmap_ok and continuum_ok:

            successful.append(
                (
                    noaa_ar,
                    harpnum,
                    trec
                )
            )

            print(
                "\n[SUCCESS] "
                f"NOAA {noaa_ar} completed."
            )

        else:

            failed.append(
                (
                    noaa_ar,
                    "Bitmap or continuum failed"
                )
            )

            print(
                "\n[FAILED] "
                f"NOAA {noaa_ar}."
            )


# =========================================================
# FINAL SUMMARY
# =========================================================

print("\n")
print("=" * 80)
print("RECOVERY SUMMARY")
print("=" * 80)


print(
    f"Total NOAA regions attempted : "
    f"{len(FAILED_NOAA)}"
)

print(
    f"Successfully recovered        : "
    f"{len(successful)}"
)

print(
    f"Failed                         : "
    f"{len(failed)}"
)


print("\n")
print("=" * 80)
print("SUCCESSFUL REGIONS")
print("=" * 80)


for noaa_ar, harpnum, trec in successful:

    print(
        f"NOAA {noaa_ar} "
        f"-> HARP {harpnum} "
        f"-> {trec}"
    )


print("\n")
print("=" * 80)
print("FAILED REGIONS")
print("=" * 80)


for item in failed:

    print(item)


print("\n")
print("=" * 80)
print("RECOVERY COMPLETE")
print("=" * 80) 