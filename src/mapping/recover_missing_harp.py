import pandas as pd
import drms
import re
from pathlib import Path
from datetime import datetime


# ============================================================
# PATHS
# ============================================================

INPUT_FILE = Path(
    r"D:\Minor_project\Disc_Centre_CSV\mapped\unmapped_noaa.csv"
)

OUTPUT_FILE = Path(
    r"D:\Minor_project\Disc_Centre_CSV\mapped\recovered_harp.csv"
)


# ============================================================
# JSOC CLIENT
# ============================================================

client = drms.Client()


# ============================================================
# NOAA NORMALIZATION
# ============================================================

def normalize_noaa(noaa):
    """
    Convert short NOAA AR numbers to the full NOAA format.

    Example:
        2141  -> 12141
        12141 -> 12141
    """

    if pd.isna(noaa):
        return None

    try:
        noaa = int(float(noaa))
    except Exception:
        noaa = int(str(noaa).strip())

    if noaa < 10000:
        noaa += 10000

    return noaa


# ============================================================
# DATE PARSING
# ============================================================

def parse_date(date_string):
    """
    Accept both date formats:

        DD-MM-YYYY
        YYYY-MM-DD

    Returns a Python datetime object.
    """

    if pd.isna(date_string):
        return None

    date_string = str(date_string).strip()

    formats = [
        "%d-%m-%Y",
        "%Y-%m-%d",
    ]

    for fmt in formats:

        try:
            return datetime.strptime(
                date_string,
                fmt
            )

        except ValueError:
            pass

    return None


# ============================================================
# SOLAR LOCATION PARSER
# ============================================================

def parse_location(location):
    """
    Convert locations such as:

        N16W05
        S22E04
        N07W00

    into:

        latitude, longitude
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

    lat_direction = match.group(1)
    lat_value = float(match.group(2))

    lon_direction = match.group(3)
    lon_value = float(match.group(4))

    if lat_direction == "S":
        lat_value = -lat_value

    if lon_direction == "W":
        lon_value = -lon_value

    return lat_value, lon_value


# ============================================================
# EXTRACT NOAA NUMBERS FROM JSOC VALUES
# ============================================================

def extract_noaa_values(value):

    values = set()

    if pd.isna(value):
        return values

    text = str(value)

    numbers = re.findall(
        r"\d+",
        text
    )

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
# PARSE JSOC T_REC
# ============================================================

def parse_trec(value):

    if pd.isna(value):
        return None

    text = str(value).strip()

    # Remove TAI suffix for parsing
    text_without_tai = text.replace(
        "_TAI",
        ""
    )

    formats = [
        "%Y.%m.%d_%H:%M:%S",
        "%Y-%m-%dT%H:%M:%S",
        "%Y-%m-%d %H:%M:%S",
    ]

    for fmt in formats:

        try:

            return datetime.strptime(
                text_without_tai,
                fmt
            )

        except ValueError:
            pass

    try:

        return pd.to_datetime(
            text
        ).to_pydatetime()

    except Exception:

        return None


# ============================================================
# QUERY ONE DAY FROM JSOC
# ============================================================

def query_day(date_obj):
    """
    Query all HMI SHARP 720s records for one calendar day.
    """

    day = date_obj.strftime(
        "%Y.%m.%d"
    )

    start = f"{day}_00:00:00_TAI"
    end = f"{day}_23:59:59_TAI"

    recordset = (
        f"hmi.sharp_720s[]["
        f"{start}-{end}"
        f"]"
    )

    print(
        f"    JSOC query: {recordset}"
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
        "LON_FWT",
    ]

    try:

        data = client.query(
            recordset,
            key=",".join(keys)
        )

        return data

    except Exception as e:

        print(
            f"    JSOC query failed: {e}"
        )

        return None


# ============================================================
# METHOD 1:
# FIND HARP USING NOAA NUMBER
# ============================================================

def find_harp_by_noaa(
    data,
    target_noaa,
    target_datetime
):

    if data is None or len(data) == 0:
        return None

    candidates = []

    for _, row in data.iterrows():

        harp = row.get(
            "HARPNUM"
        )

        if pd.isna(harp):
            continue

        try:

            harp = int(harp)

        except Exception:

            continue

        # ----------------------------------------------------
        # Collect NOAA_AR and NOAA_ARS
        # ----------------------------------------------------

        noaa_values = set()

        noaa_values.update(
            extract_noaa_values(
                row.get("NOAA_AR")
            )
        )

        noaa_values.update(
            extract_noaa_values(
                row.get("NOAA_ARS")
            )
        )

        # ----------------------------------------------------
        # Check target NOAA
        # ----------------------------------------------------

        if target_noaa not in noaa_values:
            continue

        trec = parse_trec(
            row.get("T_REC")
        )

        if trec is None:
            continue

        time_difference = abs(
            (
                trec - target_datetime
            ).total_seconds()
        )

        candidates.append(
            (
                time_difference,
                harp,
                trec
            )
        )

    if not candidates:
        return None

    # Closest observation to midnight
    candidates.sort(
        key=lambda x: (
            x[0],
            x[1]
        )
    )

    best = candidates[0]

    return (
        best[1],
        best[2],
        "NOAA_MATCH"
    )


# ============================================================
# METHOD 2:
# FIND HARP USING SOLAR LOCATION
# ============================================================

def find_harp_by_location(
    data,
    target_lat,
    target_lon,
    target_datetime
):

    if data is None or len(data) == 0:
        return None

    if target_lat is None or target_lon is None:
        return None

    candidates = []

    for _, row in data.iterrows():

        harp = row.get(
            "HARPNUM"
        )

        if pd.isna(harp):
            continue

        try:

            harp = int(harp)

        except Exception:

            continue

        # ----------------------------------------------------
        # HARP bounding box
        # ----------------------------------------------------

        try:

            lat_min = float(
                row.get("LAT_MIN")
            )

            lat_max = float(
                row.get("LAT_MAX")
            )

            lon_min = float(
                row.get("LON_MIN")
            )

            lon_max = float(
                row.get("LON_MAX")
            )

        except Exception:

            continue

        trec = parse_trec(
            row.get("T_REC")
        )

        if trec is None:
            continue

        # ----------------------------------------------------
        # Check whether region is inside HARP bounds
        # ----------------------------------------------------

        inside_lat = (
            lat_min <= target_lat <= lat_max
        )

        inside_lon = (
            lon_min <= target_lon <= lon_max
        )

        inside = (
            inside_lat and inside_lon
        )

        # ----------------------------------------------------
        # HARP weighted centre
        # ----------------------------------------------------

        try:

            lat_fwt = float(
                row.get("LAT_FWT")
            )

            lon_fwt = float(
                row.get("LON_FWT")
            )

        except Exception:

            lat_fwt = (
                lat_min + lat_max
            ) / 2

            lon_fwt = (
                lon_min + lon_max
            ) / 2

        # ----------------------------------------------------
        # Distance from target location
        # ----------------------------------------------------

        position_distance = (
            (
                target_lat - lat_fwt
            ) ** 2
            +
            (
                target_lon - lon_fwt
            ) ** 2
        ) ** 0.5

        # ----------------------------------------------------
        # Time difference from midnight
        # ----------------------------------------------------

        time_difference = abs(
            (
                trec - target_datetime
            ).total_seconds()
        )

        candidates.append(
            (
                inside,
                position_distance,
                time_difference,
                harp,
                trec
            )
        )

    if not candidates:
        return None

    # --------------------------------------------------------
    # Priority:
    #
    # 1. Location inside HARP
    # 2. Closest weighted centre
    # 3. Closest T_REC to midnight
    # 4. Lowest HARP number
    # --------------------------------------------------------

    candidates.sort(
        key=lambda x: (
            not x[0],
            x[1],
            x[2],
            x[3]
        )
    )

    best = candidates[0]

    # We only accept a location match if the
    # target actually lies inside the HARP.
    if not best[0]:
        return None

    return (
        best[3],
        best[4],
        "LOCATION_MATCH"
    )


# ============================================================
# MAIN
# ============================================================

print("=" * 70)
print("HARP RECOVERY SCRIPT")
print("=" * 70)

print(
    f"Input : {INPUT_FILE}"
)

print(
    f"Output: {OUTPUT_FILE}"
)


# ============================================================
# READ UNMAPPED FILE
# ============================================================

df = pd.read_csv(
    INPUT_FILE
)

print(
    f"\nUnmapped entries found: {len(df)}"
)


# ============================================================
# RESULTS
# ============================================================

results = []

recovered_count = 0
unresolved_count = 0


# ============================================================
# PROCESS EACH ENTRY
# ============================================================

for index, row in df.iterrows():

    date_string = str(
        row["Date"]
    ).strip()

    original_noaa = row["NOAA"]

    normalized_noaa = normalize_noaa(
        original_noaa
    )

    location = row.get(
        "Location",
        ""
    )

    target_lat, target_lon = parse_location(
        location
    )

    print("\n" + "-" * 70)

    print(
        f"[{index + 1}/{len(df)}] "
        f"Date={date_string} "
        f"NOAA={original_noaa} "
        f"Normalized={normalized_noaa} "
        f"Location={location}"
    )


    # ========================================================
    # PARSE DATE
    # ========================================================

    target_datetime = parse_date(
        date_string
    )

    if target_datetime is None:

        print(
            f"    ✗ Invalid/unknown date format: "
            f"{date_string}"
        )

        results.append({
            **row.to_dict(),
            "HARP": None,
            "T_REC": None,
            "Recovery_Method": "INVALID_DATE",
            "Status": "UNRESOLVED"
        })

        unresolved_count += 1

        continue


    # ========================================================
    # QUERY JSOC
    # ========================================================

    data = query_day(
        target_datetime
    )

    if data is None or len(data) == 0:

        print(
            "    ✗ No JSOC records found."
        )

        results.append({
            **row.to_dict(),
            "HARP": None,
            "T_REC": None,
            "Recovery_Method": "NO_JSOC_DATA",
            "Status": "UNRESOLVED"
        })

        unresolved_count += 1

        continue


    print(
        f"    JSOC records found: "
        f"{len(data)}"
    )


    # ========================================================
    # METHOD 1: NOAA MATCH
    # ========================================================

    result = find_harp_by_noaa(
        data,
        normalized_noaa,
        target_datetime
    )

    if result is not None:

        harp, trec, method = result

        print(
            f"    ✓ HARP found by NOAA: "
            f"{harp}"
        )

        print(
            f"    T_REC: {trec}"
        )

        results.append({
            **row.to_dict(),
            "HARP": harp,
            "T_REC": trec.strftime(
                "%Y-%m-%d %H:%M:%S"
            ),
            "Recovery_Method": method,
            "Status": "RECOVERED"
        })

        recovered_count += 1

        continue


    # ========================================================
    # METHOD 2: LOCATION MATCH
    # ========================================================

    print(
        "    NOAA not found in SHARP metadata."
    )

    print(
        "    Trying location-based recovery..."
    )

    result = find_harp_by_location(
        data,
        target_lat,
        target_lon,
        target_datetime
    )

    if result is not None:

        harp, trec, method = result

        print(
            f"    ✓ HARP found by location: "
            f"{harp}"
        )

        print(
            f"    T_REC: {trec}"
        )

        results.append({
            **row.to_dict(),
            "HARP": harp,
            "T_REC": trec.strftime(
                "%Y-%m-%d %H:%M:%S"
            ),
            "Recovery_Method": method,
            "Status": "RECOVERED"
        })

        recovered_count += 1

    else:

        print(
            "    ✗ Could not recover HARP."
        )

        results.append({
            **row.to_dict(),
            "HARP": None,
            "T_REC": None,
            "Recovery_Method": "NOT_FOUND",
            "Status": "UNRESOLVED"
        })

        unresolved_count += 1


# ============================================================
# SAVE RESULTS
# ============================================================

result_df = pd.DataFrame(
    results
)

result_df.to_csv(
    OUTPUT_FILE,
    index=False
)


# ============================================================
# FINAL SUMMARY
# ============================================================

print("\n")
print("=" * 70)
print("RECOVERY COMPLETE")
print("=" * 70)

print(
    f"Total missing entries : "
    f"{len(df)}"
)

print(
    f"Successfully recovered: "
    f"{recovered_count}"
)

print(
    f"Still unresolved      : "
    f"{unresolved_count}"
)

print(
    f"\nSaved to:\n"
    f"{OUTPUT_FILE}"
)

print("=" * 70)