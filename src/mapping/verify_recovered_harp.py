import pandas as pd
import drms
import re
from pathlib import Path
from datetime import datetime

# ============================================================
# PATHS
# ============================================================

INPUT_FILE = Path(
    r"D:\Minor_project\Disc_Centre_CSV\mapped\recovered_harp.csv"
)

OUTPUT_FILE = Path(
    r"D:\Minor_project\Disc_Centre_CSV\mapped\recovered_harp_verification.csv"
)

client = drms.Client()


# ============================================================
# HELPER FUNCTIONS
# ============================================================

def normalize_noaa(noaa):
    """Convert short NOAA number to full NOAA number."""
    if pd.isna(noaa):
        return None

    try:
        n = int(float(noaa))
    except Exception:
        n = int(str(noaa).strip())

    if n < 10000:
        n += 10000

    return n


def parse_date(value):
    """Support both DD-MM-YYYY and YYYY-MM-DD."""
    if pd.isna(value):
        return None

    value = str(value).strip()

    for fmt in ("%d-%m-%Y", "%Y-%m-%d"):
        try:
            return datetime.strptime(value, fmt)
        except ValueError:
            pass

    return None


def parse_location(location):
    """
    Convert locations such as:
        S16E01
        N18W00
        S27E01
    into signed latitude/longitude.
    """

    if pd.isna(location):
        return None, None

    location = str(location).strip().upper()

    match = re.search(
        r"([NS])\s*(\d+)\s*([EW])\s*(\d+)",
        location
    )

    if not match:
        return None, None

    lat_dir = match.group(1)
    lat = float(match.group(2))

    lon_dir = match.group(3)
    lon = float(match.group(4))

    if lat_dir == "S":
        lat = -lat

    if lon_dir == "W":
        lon = -lon

    return lat, lon


def parse_trec(value):
    """Convert JSOC T_REC to Python datetime."""

    if pd.isna(value):
        return None

    text = str(value).strip()
    text = text.replace("_TAI", "")

    formats = [
        "%Y.%m.%d_%H:%M:%S",
        "%Y-%m-%dT%H:%M:%S",
        "%Y-%m-%d %H:%M:%S",
    ]

    for fmt in formats:
        try:
            return datetime.strptime(text, fmt)
        except ValueError:
            pass

    try:
        return pd.to_datetime(text).to_pydatetime()
    except Exception:
        return None


def extract_noaa_values(value):
    """
    Extract NOAA numbers from NOAA_AR / NOAA_ARS.
    """

    values = set()

    if pd.isna(value):
        return values

    text = str(value)

    numbers = re.findall(r"\d+", text)

    for number in numbers:

        try:
            n = int(number)

            if n < 10000:
                n += 10000

            values.add(n)

        except Exception:
            pass

    return values


# ============================================================
# QUERY JSOC
# ============================================================

def query_day(date_obj):

    day = date_obj.strftime("%Y.%m.%d")

    start = f"{day}_00:00:00_TAI"
    end = f"{day}_23:59:59_TAI"

    recordset = (
        f"hmi.sharp_720s[][{start}-{end}]"
    )

    print(f"    JSOC query:")
    print(f"    {recordset}")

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
        "LON_FWT",
    ]

    try:

        data = client.query(
            recordset,
            key=",".join(keys)
        )

        return data

    except Exception as e:

        print(f"    JSOC query failed: {e}")

        return None


# ============================================================
# GET RECORDS FOR THE RECOVERED HARP
# ============================================================

def get_harp_records(data, harp):

    if data is None or len(data) == 0:
        return pd.DataFrame()

    records = []

    for _, row in data.iterrows():

        try:
            row_harp = int(row["HARPNUM"])
        except Exception:
            continue

        if row_harp != harp:
            continue

        trec = parse_trec(row["T_REC"])

        if trec is None:
            continue

        records.append({
            "HARPNUM": row_harp,
            "T_REC": trec,
            "NOAA_AR": row["NOAA_AR"],
            "NOAA_ARS": row["NOAA_ARS"],
            "LAT_MIN": row["LAT_MIN"],
            "LAT_MAX": row["LAT_MAX"],
            "LON_MIN": row["LON_MIN"],
            "LON_MAX": row["LON_MAX"],
            "LAT_FWT": row["LAT_FWT"],
            "LON_FWT": row["LON_FWT"],
        })

    return pd.DataFrame(records)


# ============================================================
# VERIFY ONE RECOVERED ENTRY
# ============================================================

def verify_entry(row):

    date_obj = parse_date(row["Date"])

    if date_obj is None:

        return {
            "Verification": "INVALID_DATE",
            "NOAA_Metadata_Match": False,
            "Location_Inside_HARP": False,
            "Position_Distance_deg": None,
            "Nearest_T_REC": None,
            "Nearest_Time_Minutes": None,
        }

    harp = int(row["HARP"])

    target_noaa = normalize_noaa(row["NOAA"])

    target_lat, target_lon = parse_location(
        row["Location"]
    )

    print(
        f"\nChecking NOAA {target_noaa} "
        f"→ HARP {harp}"
    )

    data = query_day(date_obj)

    if data is None or len(data) == 0:

        return {
            "Verification": "NO_JSOC_DATA",
            "NOAA_Metadata_Match": False,
            "Location_Inside_HARP": False,
            "Position_Distance_deg": None,
            "Nearest_T_REC": None,
            "Nearest_Time_Minutes": None,
        }

    harp_data = get_harp_records(
        data,
        harp
    )

    print(
        f"    Records for HARP {harp}: "
        f"{len(harp_data)}"
    )

    if len(harp_data) == 0:

        return {
            "Verification": "HARP_NOT_PRESENT_ON_DATE",
            "NOAA_Metadata_Match": False,
            "Location_Inside_HARP": False,
            "Position_Distance_deg": None,
            "Nearest_T_REC": None,
            "Nearest_Time_Minutes": None,
        }

    # --------------------------------------------------------
    # NOAA METADATA CHECK
    # --------------------------------------------------------

    noaa_match = False

    for _, record in harp_data.iterrows():

        values = set()

        values.update(
            extract_noaa_values(
                record["NOAA_AR"]
            )
        )

        values.update(
            extract_noaa_values(
                record["NOAA_ARS"]
            )
        )

        if target_noaa in values:

            noaa_match = True
            break

    # --------------------------------------------------------
    # FIND CLOSEST RECORD TO MIDNIGHT
    # --------------------------------------------------------

    harp_data["time_difference"] = harp_data[
        "T_REC"
    ].apply(
        lambda x:
        abs(
            (
                x - date_obj
            ).total_seconds()
        )
    )

    nearest = harp_data.sort_values(
        "time_difference"
    ).iloc[0]

    nearest_trec = nearest["T_REC"]

    nearest_minutes = (
        nearest["time_difference"] / 60
    )

    # --------------------------------------------------------
    # LOCATION CHECK
    # --------------------------------------------------------

    inside = False
    position_distance = None

    try:

        lat_min = float(nearest["LAT_MIN"])
        lat_max = float(nearest["LAT_MAX"])

        lon_min = float(nearest["LON_MIN"])
        lon_max = float(nearest["LON_MAX"])

        if (
            target_lat is not None
            and target_lon is not None
        ):

            inside_lat = (
                lat_min
                <= target_lat
                <= lat_max
            )

            inside_lon = (
                lon_min
                <= target_lon
                <= lon_max
            )

            inside = (
                inside_lat
                and inside_lon
            )

            try:

                lat_fwt = float(
                    nearest["LAT_FWT"]
                )

                lon_fwt = float(
                    nearest["LON_FWT"]
                )

            except Exception:

                lat_fwt = (
                    lat_min + lat_max
                ) / 2

                lon_fwt = (
                    lon_min + lon_max
                ) / 2

            position_distance = (
                (
                    target_lat
                    - lat_fwt
                ) ** 2
                +
                (
                    target_lon
                    - lon_fwt
                ) ** 2
            ) ** 0.5

    except Exception:
        pass

    # --------------------------------------------------------
    # CLASSIFY
    # --------------------------------------------------------

    if noaa_match and inside:

        verification = "STRONG"

    elif noaa_match:

        verification = "NOAA_MATCH"

    elif inside:

        verification = "LOCATION_MATCH"

    else:

        verification = "WEAK"

    print(
        f"    NOAA metadata match : {noaa_match}"
    )

    print(
        f"    Location inside     : {inside}"
    )

    print(
        f"    Nearest T_REC       : {nearest_trec}"
    )

    print(
        f"    Time difference     : "
        f"{nearest_minutes:.1f} min"
    )

    print(
        f"    Position distance   : "
        f"{position_distance}"
    )

    print(
        f"    Verification       : "
        f"{verification}"
    )

    return {
        "Verification": verification,
        "NOAA_Metadata_Match": noaa_match,
        "Location_Inside_HARP": inside,
        "Position_Distance_deg": position_distance,
        "Nearest_T_REC": nearest_trec.strftime(
            "%Y-%m-%d %H:%M:%S"
        ),
        "Nearest_Time_Minutes": round(
            nearest_minutes,
            2
        ),
    }


# ============================================================
# MAIN
# ============================================================

print("=" * 70)
print("VERIFYING RECOVERED HARP MAPPINGS")
print("=" * 70)

print(f"\nInput:")
print(INPUT_FILE)

print(f"\nOutput:")
print(OUTPUT_FILE)

df = pd.read_csv(INPUT_FILE)

print(
    f"\nRows loaded: {len(df)}"
)

# Only verify recovered rows
df = df[
    df["Status"] == "RECOVERED"
].copy()

print(
    f"Recovered rows to verify: {len(df)}"
)

verification_results = []

for index, row in df.iterrows():

    print("\n" + "-" * 70)

    result = verify_entry(row)

    verification_results.append(result)


# ============================================================
# SAVE
# ============================================================

verification_df = pd.DataFrame(
    verification_results
)

final_df = pd.concat(
    [
        df.reset_index(drop=True),
        verification_df.reset_index(drop=True)
    ],
    axis=1
)

final_df.to_csv(
    OUTPUT_FILE,
    index=False
)

# ============================================================
# SUMMARY
# ============================================================

print("\n")
print("=" * 70)
print("VERIFICATION COMPLETE")
print("=" * 70)

print(
    f"Total recovered checked : {len(final_df)}"
)

print("\nVerification summary:")

print(
    final_df["Verification"]
    .value_counts()
)

print("\nSaved to:")

print(OUTPUT_FILE)

print("=" * 70)