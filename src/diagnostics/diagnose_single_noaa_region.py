import drms
import pandas as pd

EMAIL_ID = "YOUR_REGISTERED_JSOC_EMAIL"

# Date for NOAA 12152 from your 2014 CSV
DATE = "2014-09-02"   # <-- CHANGE THIS if your CSV has a different date for 12152

client = drms.Client(email=EMAIL_ID)

start_time = f"{DATE}_00:00:00_TAI"
end_time   = f"{DATE}_23:59:59_TAI"

print("=" * 70)
print(f"DIAGNOSTIC FOR NOAA 12152")
print(f"Date: {DATE}")
print(f"Query: {start_time} - {end_time}")
print("=" * 70)

# ---------------------------------------------------------
# Query ALL SHARP records for this day
# ---------------------------------------------------------

query = f"hmi.sharp_720s[][{start_time}-{end_time}]"

print("\nSending JSOC query:")
print(query)
print("\nPlease wait...\n")

try:
    records, header = client.query(
        query,
        key=[
            "T_REC",
            "HARPNUM",
            "NOAA_AR",
            "NOAA_ARS"
        ],
        seg=[],
        rec_index=False
    )

except Exception as e:
    print("\nJSOC QUERY FAILED")
    print(type(e).__name__)
    print(e)
    raise SystemExit

print("=" * 70)
print("QUERY RESULT")
print("=" * 70)

print(f"\nNumber of records returned: {len(records)}")

if records.empty:
    print("\nNO RECORDS RETURNED AT ALL.")
    print("\nThis means the problem is not NOAA matching.")
    print("JSOC returned no SHARP records for this time range.")
    raise SystemExit


# ---------------------------------------------------------
# Print column names
# ---------------------------------------------------------

print("\nColumns returned:")
print(records.columns.tolist())


# ---------------------------------------------------------
# Print every returned record
# ---------------------------------------------------------

print("\n" + "=" * 70)
print("ALL RETURNED RECORDS")
print("=" * 70)

pd.set_option("display.max_rows", None)
pd.set_option("display.max_columns", None)
pd.set_option("display.width", 200)

print(records.to_string(index=False))


# ---------------------------------------------------------
# Search manually for NOAA 12152
# ---------------------------------------------------------

print("\n" + "=" * 70)
print("SEARCHING FOR NOAA 12152")
print("=" * 70)

target = "12152"

matches = []

for _, row in records.iterrows():

    noaa_ar = str(row.get("NOAA_AR", "")).strip()
    noaa_ars = str(row.get("NOAA_ARS", "")).strip()

    if target == noaa_ar:
        matches.append(row)

    elif target in [
        x.strip()
        for x in noaa_ars.split(",")
    ]:
        matches.append(row)


if matches:

    print(f"\nFOUND {len(matches)} MATCH(ES) FOR NOAA 12152:\n")

    for row in matches:
        print(
            f"T_REC={row['T_REC']}  "
            f"HARPNUM={row['HARPNUM']}  "
            f"NOAA_AR={row['NOAA_AR']}  "
            f"NOAA_ARS={row['NOAA_ARS']}"
        )

else:

    print("\nNO DIRECT NOAA 12152 MATCH FOUND.")

    print("\nHowever, the records returned by JSOC are printed above.")

    print(
        "\nLook carefully at NOAA_AR / NOAA_ARS and HARPNUM. "
        "This will tell us how JSOC is associating these regions."
    )

print("\n" + "=" * 70)
print("DIAGNOSTIC COMPLETE")
print("=" * 70)