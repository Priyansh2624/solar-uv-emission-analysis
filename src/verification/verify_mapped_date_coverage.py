import pandas as pd

CSV_FILE = r"D:\Minor_project\Disc_Centre_CSV\mapped\all_years_mapped.csv"

df = pd.read_csv(CSV_FILE)

# Parse using the exact date format in your CSV
parsed = pd.to_datetime(
    df["Date"],
    format="%d-%m-%Y",
    errors="coerce"
)

print("Total rows:", len(df))
print("Unparseable dates:", parsed.isna().sum())

print("\nDate range:")
print("First:", parsed.min())
print("Last:", parsed.max())

print("\nNumber of rows per year:")
print(parsed.dt.year.value_counts().sort_index().to_string())

print("\nRows from 2015 to 2025:")
print(parsed.dt.year.between(2015, 2025).sum())

print("\nRows with HARP from 2015 to 2025:")
mask = parsed.dt.year.between(2015, 2025)
print(df.loc[mask, "HARP"].notna().sum())