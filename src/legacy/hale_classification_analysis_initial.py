

from pathlib import Path
import re
import warnings

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt


# ---------------------------------------------------------------------
# PATHS
# ---------------------------------------------------------------------
INTENSITY_CSV = Path(
    r"D:\Minor_project\data\yearwise_intensity\intensity_magnetic_flux_2014_2024.csv"
)
HALE_CSV = Path(
    r"D:\Minor_project\Disc_Centre_CSV\mapped\all_years_mapped.csv"
)
DIAGNOSTICS_DIR = Path(
    r"D:\Minor_project\data\diagnostics_2014_2024"
)
OUTPUT_DIR = Path(
    r"D:\Minor_project\data\yearwise_intensity\hale_analysis_2014_2024"
)

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

# If the diagnostics directory is unavailable, the total-intensity plots
# will still be generated. Mean-intensity plots require diagnostics data.


# ---------------------------------------------------------------------
# GENERAL HELPERS
# ---------------------------------------------------------------------
def find_column(df, aliases, required=True):
    """Find a column using case/space/underscore-insensitive aliases."""
    normalized = {
        re.sub(r"[^a-z0-9]", "", str(col).lower()): col
        for col in df.columns
    }
    for alias in aliases:
        key = re.sub(r"[^a-z0-9]", "", alias.lower())
        if key in normalized:
            return normalized[key]
    if required:
        raise KeyError(
            f"Could not find any of these columns: {aliases}\n"
            f"Available columns: {list(df.columns)}"
        )
    return None


def normalize_date(series, dayfirst=False):
    """Convert mixed date strings to YYYY-MM-DD timestamps."""
    return pd.to_datetime(
        series.astype(str).str.strip(),
        errors="coerce",
        dayfirst=dayfirst
    ).dt.normalize()


def normalize_noaa(series):
    """Convert NOAA identifiers to integer values without changing their IDs."""
    values = pd.to_numeric(series, errors="coerce")
    return values.round().astype("Int64")


def normalize_harp(series):
    return pd.to_numeric(series, errors="coerce").round().astype("Int64")


def normalize_hale(value):
    if pd.isna(value):
        return np.nan

    text = str(value).strip().upper()
    text = text.replace(" ", "").replace("_", "").replace("–", "-").replace("—", "-")

    # Standardize common spellings/representations.
    aliases = {
        "ALPHA": "Alpha",
        "A": "Alpha",
        "BETA": "Beta",
        "B": "Beta",
        "BETA-GAMMA": "Beta-Gamma",
        "BETAGAMMA": "Beta-Gamma",
        "BG": "Beta-Gamma",
        "BETA-DELTA": "Beta-Delta",
        "BETADELTA": "Beta-Delta",
        "BD": "Beta-Delta",
        "BETA-GAMMA-DELTA": "Beta-Gamma-Delta",
        "BETAGAMMADELTA": "Beta-Gamma-Delta",
        "BGD": "Beta-Gamma-Delta",
        "GAMMA": "Gamma",
        "G": "Gamma",
    }
    return aliases.get(text, text.title())


def add_keys(df, date_col, noaa_col, harp_col, date_dayfirst=False):
    out = df.copy()
    out["DATE_KEY"] = normalize_date(out[date_col], dayfirst=date_dayfirst)
    out["NOAA_KEY"] = normalize_noaa(out[noaa_col])
    out["HARP_KEY"] = normalize_harp(out[harp_col])
    return out


def save_box_and_points(data, category_col, value_col, title, ylabel, filename,
                        category_order=None):
    """Save a boxplot with the individual observations overlaid."""
    plot_data = data[[category_col, value_col]].dropna().copy()

    if category_order is None:
        category_order = sorted(plot_data[category_col].unique())

    groups = [
        plot_data.loc[plot_data[category_col] == category, value_col].to_numpy()
        for category in category_order
    ]
    nonempty = [
        (category, values)
        for category, values in zip(category_order, groups)
        if len(values) > 0
    ]

    if not nonempty:
        print(f"SKIPPED: no valid data for {title}")
        return

    labels = [item[0] for item in nonempty]
    values_list = [item[1] for item in nonempty]

    fig, ax = plt.subplots(figsize=(11, 6.5))
    ax.boxplot(values_list, labels=labels, showfliers=False, patch_artist=False)

    rng = np.random.default_rng(42)
    for position, values in enumerate(values_list, start=1):
        jitter = rng.uniform(-0.12, 0.12, size=len(values))
        ax.scatter(
            position + jitter,
            values,
            alpha=0.38,
            s=18,
            edgecolors="none"
        )

    ax.set_title(title)
    ax.set_xlabel("Hale classification")
    ax.set_ylabel(ylabel)
    ax.grid(axis="y", alpha=0.25)
    fig.tight_layout()
    fig.savefig(OUTPUT_DIR / filename, dpi=300, bbox_inches="tight")
    plt.close(fig)
    print(f"Saved: {OUTPUT_DIR / filename}")


# ---------------------------------------------------------------------
# LOAD INTENSITY DATA
# ---------------------------------------------------------------------
if not INTENSITY_CSV.exists():
    raise FileNotFoundError(f"Intensity CSV not found: {INTENSITY_CSV}")

intensity_raw = pd.read_csv(INTENSITY_CSV)

date_col_i = find_column(intensity_raw, ["Date"])
noaa_col_i = find_column(intensity_raw, ["NOAA_Number", "NOAA Number", "NOAA"])
harp_col_i = find_column(intensity_raw, ["HARP"])
total_col = find_column(
    intensity_raw,
    ["Total_intensity", "Total Intensity", "Intensity"]
)

intensity = add_keys(
    intensity_raw,
    date_col_i,
    noaa_col_i,
    harp_col_i,
    date_dayfirst=False
)
intensity["Total_intensity"] = pd.to_numeric(
    intensity_raw[total_col], errors="coerce"
)
intensity["Year"] = intensity["DATE_KEY"].dt.year

# Keep only the requested study period.
intensity = intensity[
    intensity["Year"].between(2014, 2024)
].copy()

# ---------------------------------------------------------------------
# LOAD HALE TABLE
# IMPORTANT: use "NOAA Number", NOT "NOAA_Normalized".
# NOAA_Normalized may contain values such as 11937 for NOAA 1937.
# ---------------------------------------------------------------------
if not HALE_CSV.exists():
    raise FileNotFoundError(f"Hale CSV not found: {HALE_CSV}")

hale_raw = pd.read_csv(HALE_CSV)

date_col_h = find_column(hale_raw, ["Date"])
# The actual NOAA Number column is deliberately listed first.
noaa_col_h = find_column(
    hale_raw,
    ["NOAA Number", "NOAA_Number", "NOAA"]
)
harp_col_h = find_column(hale_raw, ["HARP"])
hale_col = find_column(
    hale_raw,
    ["Hale Classification", "Hale_Classification", "Hale"]
)

hale = add_keys(
    hale_raw,
    date_col_h,
    noaa_col_h,
    harp_col_h,
    date_dayfirst=True
)
hale["Hale"] = hale_raw[hale_col].map(normalize_hale)
hale = hale.dropna(subset=["DATE_KEY", "NOAA_KEY", "HARP_KEY", "Hale"])

# One Hale label per date + NOAA + HARP key. If repeated rows exist,
# retain the first non-null classification and report the duplicates.
key_cols = ["DATE_KEY", "NOAA_KEY", "HARP_KEY"]
duplicate_hale_keys = int(hale.duplicated(key_cols, keep=False).sum())
if duplicate_hale_keys:
    print(
        f"WARNING: {duplicate_hale_keys} Hale-table rows have duplicate "
        "date/NOAA/HARP keys. Keeping the first row for each key."
    )
hale = hale.drop_duplicates(key_cols, keep="first")


# ---------------------------------------------------------------------
# MERGE USING ALL THREE KEYS
# ---------------------------------------------------------------------
merged = intensity.merge(
    hale[key_cols + ["Hale"]],
    on=key_cols,
    how="left",
    validate="many_to_one",
    indicator=True
)

matched = merged[merged["_merge"] == "both"].copy()
unmatched = merged[merged["_merge"] != "both"].copy()

print("\n" + "=" * 68)
print("HALE MATCHING SUMMARY")
print("=" * 68)
print(f"Intensity records in 2014–2024: {len(intensity)}")
print(f"Matched to Hale classification: {len(matched)}")
print(f"Unmatched: {len(unmatched)}")
if len(intensity):
    print(f"Matching percentage: {100 * len(matched) / len(intensity):.2f}%")

if not unmatched.empty:
    unmatched[key_cols].to_csv(
        OUTPUT_DIR / "unmatched_intensity_records.csv", index=False
    )
    print(f"Unmatched keys saved to: {OUTPUT_DIR / 'unmatched_intensity_records.csv'}")

if matched.empty:
    raise RuntimeError(
        "No intensity records matched. Check the date, NOAA Number and HARP columns."
    )

# Save the matched working dataset.
matched.drop(columns=["_merge"]).to_csv(
    OUTPUT_DIR / "intensity_with_hale_classification.csv",
    index=False
)


# ---------------------------------------------------------------------
# PLOT 1: TOTAL INTENSITY VS HALE — BOXPLOT + OBSERVATIONS
# ---------------------------------------------------------------------
hale_order = [
    "Alpha",
    "Beta",
    "Beta-Gamma",
    "Beta-Delta",
    "Beta-Gamma-Delta",
    "Gamma",
]
present_hale = [h for h in hale_order if h in set(matched["Hale"].dropna())]
present_hale += sorted(
    set(matched["Hale"].dropna()) - set(present_hale)
)

save_box_and_points(
    matched,
    "Hale",
    "Total_intensity",
    "Total AIA 1600 Å intensity by Hale classification",
    "Total AIA 1600 Å intensity (DN/s summed over selected pixels)",
    "01_total_intensity_vs_hale_boxplot.png",
    present_hale
)


# ---------------------------------------------------------------------
# PLOT 2: TOTAL INTENSITY VS HALE — INDIVIDUAL OBSERVATIONS
# ---------------------------------------------------------------------
plot_total = matched.dropna(subset=["Hale", "Total_intensity"]).copy()
fig, ax = plt.subplots(figsize=(11, 6.5))
rng = np.random.default_rng(43)

for position, category in enumerate(present_hale):
    values = plot_total.loc[
        plot_total["Hale"] == category, "Total_intensity"
    ].to_numpy()
    if len(values):
        jitter = rng.uniform(-0.16, 0.16, size=len(values))
        ax.scatter(position + jitter, values, alpha=0.55, s=24, label=None)

ax.set_xticks(range(len(present_hale)))
ax.set_xticklabels(present_hale, rotation=20, ha="right")
ax.set_title("Individual total AIA 1600 Å intensity observations by Hale class")
ax.set_xlabel("Hale classification")
ax.set_ylabel("Total AIA 1600 Å intensity (DN/s summed over selected pixels)")
ax.grid(axis="y", alpha=0.25)
fig.tight_layout()
fig.savefig(
    OUTPUT_DIR / "02_total_intensity_vs_hale_individual.png",
    dpi=300,
    bbox_inches="tight"
)
plt.close(fig)
print(f"Saved: {OUTPUT_DIR / '02_total_intensity_vs_hale_individual.png'}")


# ---------------------------------------------------------------------
# LOAD MEAN INTENSITY FROM YEARWISE PAIR DIAGNOSTICS
# ---------------------------------------------------------------------
diagnostic_frames = []

if DIAGNOSTICS_DIR.exists():
    diagnostic_files = sorted(DIAGNOSTICS_DIR.rglob("*_pair_diagnostics.csv"))

    for diagnostic_file in diagnostic_files:
        try:
            raw = pd.read_csv(diagnostic_file)

            d_date = find_column(raw, ["Date"], required=False)
            d_noaa = find_column(
                raw, ["NOAA_Number", "NOAA Number", "NOAA"], required=False
            )
            d_harp = find_column(raw, ["HARP"], required=False)
            d_mean = find_column(
                raw,
                [
                    "Mean_selected_intensity",
                    "Mean Selected Intensity",
                    "Mean_intensity",
                    "Mean Intensity",
                ],
                required=False
            )

            if not all([d_date, d_noaa, d_harp, d_mean]):
                print(
                    f"WARNING: required key/mean column not found in "
                    f"{diagnostic_file.name}; skipped."
                )
                continue

            temp = add_keys(
                raw, d_date, d_noaa, d_harp, date_dayfirst=False
            )
            temp["Mean_selected_intensity"] = pd.to_numeric(
                raw[d_mean], errors="coerce"
            )
            temp = temp.dropna(
                subset=key_cols + ["Mean_selected_intensity"]
            )
            diagnostic_frames.append(
                temp[key_cols + ["Mean_selected_intensity"]]
            )

        except Exception as exc:
            print(f"WARNING: could not read {diagnostic_file}: {exc}")

else:
    print(
        f"WARNING: diagnostics directory not found: {DIAGNOSTICS_DIR}\n"
        "Mean-intensity plots cannot be generated without the diagnostics CSVs."
    )

mean_data = None
if diagnostic_frames:
    diagnostics = pd.concat(diagnostic_frames, ignore_index=True)
    diagnostics = diagnostics.drop_duplicates(key_cols, keep="first")

    mean_data = matched.merge(
        diagnostics,
        on=key_cols,
        how="left",
        validate="one_to_one"
    )
    mean_data["Mean_selected_intensity"] = pd.to_numeric(
        mean_data["Mean_selected_intensity"], errors="coerce"
    )
    mean_valid = mean_data.dropna(
        subset=["Hale", "Mean_selected_intensity"]
    ).copy()

    print("\nMEAN-INTENSITY DIAGNOSTICS")
    print(f"Matched Hale observations: {len(matched)}")
    print(f"Records with mean intensity: {len(mean_valid)}")
    print(
        "Records without mean intensity: "
        f"{len(mean_data) - len(mean_valid)}"
    )

    mean_data.drop(columns=["_merge"], errors="ignore").to_csv(
        OUTPUT_DIR / "intensity_with_hale_and_mean_intensity.csv",
        index=False
    )

    # PLOT 3: MEAN INTENSITY VS HALE — BOXPLOT + OBSERVATIONS
    save_box_and_points(
        mean_valid,
        "Hale",
        "Mean_selected_intensity",
        "Mean AIA 1600 Å intensity by Hale classification",
        "Mean AIA 1600 Å intensity (DN/s per selected pixel)",
        "03_mean_intensity_vs_hale_boxplot.png",
        present_hale
    )

    # PLOT 4: MEAN INTENSITY VS HALE — INDIVIDUAL OBSERVATIONS
    fig, ax = plt.subplots(figsize=(11, 6.5))
    rng = np.random.default_rng(44)

    for position, category in enumerate(present_hale):
        values = mean_valid.loc[
            mean_valid["Hale"] == category,
            "Mean_selected_intensity"
        ].to_numpy()
        if len(values):
            jitter = rng.uniform(-0.16, 0.16, size=len(values))
            ax.scatter(position + jitter, values, alpha=0.55, s=24)

    ax.set_xticks(range(len(present_hale)))
    ax.set_xticklabels(present_hale, rotation=20, ha="right")
    ax.set_title("Individual mean AIA 1600 Å intensity observations by Hale class")
    ax.set_xlabel("Hale classification")
    ax.set_ylabel("Mean AIA 1600 Å intensity (DN/s per selected pixel)")
    ax.grid(axis="y", alpha=0.25)
    fig.tight_layout()
    fig.savefig(
        OUTPUT_DIR / "04_mean_intensity_vs_hale_individual.png",
        dpi=300,
        bbox_inches="tight"
    )
    plt.close(fig)
    print(f"Saved: {OUTPUT_DIR / '04_mean_intensity_vs_hale_individual.png'}")

    # PLOT 5: YEARLY MEDIAN MEAN INTENSITY BY HALE CLASS
    # Median is used to reduce sensitivity to extreme observations.
    yearly = (
        mean_valid.groupby(["Year", "Hale"], observed=True)
        ["Mean_selected_intensity"]
        .agg(median="median", mean="mean", count="count")
        .reset_index()
    )
    yearly.to_csv(
        OUTPUT_DIR / "yearly_mean_intensity_by_hale.csv",
        index=False
    )

    fig, ax = plt.subplots(figsize=(12, 7))
    for category in present_hale:
        subset = yearly[yearly["Hale"] == category].sort_values("Year")
        if not subset.empty:
            ax.plot(
                subset["Year"],
                subset["median"],
                marker="o",
                linewidth=1.8,
                label=category
            )

    ax.set_title(
        "Yearly median mean AIA 1600 Å intensity by Hale classification"
    )
    ax.set_xlabel("Year")
    ax.set_ylabel("Median mean AIA 1600 Å intensity (DN/s per selected pixel)")
    ax.set_xticks(range(2014, 2025))
    ax.grid(alpha=0.25)
    ax.legend(title="Hale classification", fontsize=9)
    fig.tight_layout()
    fig.savefig(
        OUTPUT_DIR / "05_mean_intensity_vs_year_by_hale.png",
        dpi=300,
        bbox_inches="tight"
    )
    plt.close(fig)
    print(f"Saved: {OUTPUT_DIR / '05_mean_intensity_vs_year_by_hale.png'}")

else:
    print(
        "\nMean-intensity plots 3–5 were not generated because no usable "
        "yearwise diagnostic CSVs were found."
    )


# ---------------------------------------------------------------------
# SUMMARY TABLES
# ---------------------------------------------------------------------
counts = (
    matched.groupby("Hale", observed=True)
    .agg(
        observations=("Total_intensity", "count"),
        median_total_intensity=("Total_intensity", "median"),
        mean_total_intensity=("Total_intensity", "mean"),
        std_total_intensity=("Total_intensity", "std"),
    )
    .reset_index()
)
counts.to_csv(OUTPUT_DIR / "total_intensity_summary_by_hale.csv", index=False)

print("\n" + "=" * 68)
print("OBSERVATION COUNTS BY HALE CLASS")
print("=" * 68)
print(counts.to_string(index=False))

print("\n" + "=" * 68)
print("COMPLETED")
print("=" * 68)
print(f"Output directory: {OUTPUT_DIR}")
print("Input files were not modified.")
path = Path("/mnt/data/hale_classification_plots_2014_2024.py")
path.write_text(script, encoding="utf-8")
print(path)
