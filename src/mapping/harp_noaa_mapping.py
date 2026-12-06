from pathlib import Path
import pandas as pd
from pathlib import Path
import re

# ============================================================
# PATHS
# ============================================================

from pathlib import Path

CSV_DIR = Path(r"D:\Minor_project\Disc_Centre_CSV")

MAPPING_FILE = Path(r"D:\Minor_project\all_harps_with_noaa_ars.txt")

OUTPUT_DIR = CSV_DIR / "mapped"

OUTPUT_DIR.mkdir(exist_ok=True)


# ============================================================
# NOAA NORMALIZATION
# ============================================================

def normalize_noaa(noaa):
    """
    Convert NOAA AR numbers into the full JSOC format.

    Example:
        1938  -> 11938
        11938 -> 11938
    """

    if pd.isna(noaa):
        return None

    # Convert values such as 1938.0 -> 1938
    try:
        noaa = int(float(noaa))
    except:
        noaa = int(str(noaa).strip())

    # Disc Centre CSVs may contain shortened NOAA numbers
    if noaa < 10000:
        noaa += 10000

    return noaa


# ============================================================
# LOAD HARP → NOAA MAPPING
# ============================================================

def load_harp_mapping(mapping_file):

    noaa_to_harp = {}

    with open(mapping_file, "r") as f:

        for line in f:

            line = line.strip()

            if not line:
                continue

            # Skip header
            if line.startswith("HARPNUM"):
                continue

            parts = line.split()

            if len(parts) < 2:
                continue

            try:
                harp = int(parts[0])
            except ValueError:
                continue

            noaa_list = parts[1].split(",")

            for noaa in noaa_list:

                try:
                    noaa = normalize_noaa(noaa)
                except:
                    continue

                if noaa is not None:
                    noaa_to_harp[noaa] = harp

    return noaa_to_harp


# ============================================================
# LOAD MAPPING
# ============================================================

print("\nLoading HARP ↔ NOAA mapping...")

noaa_to_harp = load_harp_mapping(MAPPING_FILE)

print(f"Loaded mappings for {len(noaa_to_harp)} NOAA ARs.")


# ============================================================
# PROCESS EACH YEAR
# ============================================================

csv_files = sorted(
    CSV_DIR.glob("*.csv")
)

# Don't accidentally process generated output files
csv_files = [
    f for f in csv_files
    if f.parent != OUTPUT_DIR
]

all_results = []

total_rows = 0
mapped_rows = 0
unmapped_rows = 0

unmapped_records = []


for csv_file in csv_files:

    print("\n" + "=" * 60)
    print(f"Processing: {csv_file.name}")
    print("=" * 60)

    try:
        df = pd.read_csv(csv_file)
    except Exception as e:
        print(f"ERROR reading {csv_file.name}: {e}")
        continue

    print(f"Rows: {len(df)}")
    print(f"Columns: {list(df.columns)}")

    # --------------------------------------------------------
    # Find NOAA column
    # --------------------------------------------------------

    noaa_col = None

    for col in df.columns:

        if col.strip().lower() in [
            "noaa number",
            "noaa_number",
            "noaa",
            "noaa ar",
            "noaa_ar"
        ]:
            noaa_col = col
            break

    if noaa_col is None:
        print("ERROR: NOAA column not found.")
        continue

    # --------------------------------------------------------
    # Map NOAA → HARP
    # --------------------------------------------------------

    df["NOAA_Normalized"] = df[noaa_col].apply(normalize_noaa)

    df["HARP"] = df["NOAA_Normalized"].map(noaa_to_harp)

    # --------------------------------------------------------
    # Statistics
    # --------------------------------------------------------

    mapped = df["HARP"].notna().sum()
    unmapped = df["HARP"].isna().sum()

    total_rows += len(df)
    mapped_rows += mapped
    unmapped_rows += unmapped

    print(f"Mapped:   {mapped}")
    print(f"Unmapped: {unmapped}")

    # --------------------------------------------------------
    # Store unmapped records
    # --------------------------------------------------------

    for _, row in df[df["HARP"].isna()].iterrows():

        unmapped_records.append({
            "Year": csv_file.stem,
            "Date": row.get("Date", ""),
            "NOAA": row[noaa_col],
            "NOAA_Normalized": row["NOAA_Normalized"],
            "Location": row.get("Location", ""),
            "Hale Classification": row.get(
                "Hale Classification", ""
            )
        })

    # --------------------------------------------------------
    # Save yearly mapped CSV
    # --------------------------------------------------------

    output_file = OUTPUT_DIR / f"{csv_file.stem}_mapped.csv"

    df.to_csv(
        output_file,
        index=False
    )

    print(f"Saved: {output_file}")

    all_results.append(df)


# ============================================================
# COMBINED CSV
# ============================================================

if all_results:

    combined = pd.concat(
        all_results,
        ignore_index=True
    )

    combined_file = OUTPUT_DIR / "all_years_mapped.csv"

    combined.to_csv(
        combined_file,
        index=False
    )

    print("\nCombined file:")
    print(combined_file)


# ============================================================
# UNMAPPED CSV
# ============================================================

if unmapped_records:

    unmapped_df = pd.DataFrame(unmapped_records)

    unmapped_file = OUTPUT_DIR / "unmapped_noaa.csv"

    unmapped_df.to_csv(
        unmapped_file,
        index=False
    )

    print("\nUnmapped NOAA records:")
    print(unmapped_file)

else:

    print("\nAll NOAA ARs were successfully mapped!")


# ============================================================
# FINAL SUMMARY
# ============================================================

print("\n")
print("=" * 60)
print("FINAL SUMMARY")
print("=" * 60)

print(f"Total CSV rows : {total_rows}")
print(f"Mapped rows    : {mapped_rows}")
print(f"Unmapped rows  : {unmapped_rows}")

if total_rows > 0:

    percentage = (
        mapped_rows / total_rows
    ) * 100

    print(f"Mapping success: {percentage:.2f}%")

print("=" * 60)