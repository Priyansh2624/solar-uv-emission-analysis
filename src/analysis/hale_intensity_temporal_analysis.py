"""
Create Hale-classification-coloured scatter plots of AIA 1600 Å intensity
for solar active-region observations from 2014 through 2024.

Inputs
------
1. Year-wise diagnostic CSVs:
   D:\\Minor_project\\data\\diagnostics_2014_2024\\<YEAR>\\<YEAR>_pair_diagnostics.csv

   The script also searches for any CSV containing "pair_diagnostics" in
   each year's folder, so filenames with suffixes are accepted.

2. Mapped CSV:
   D:\\Minor_project\\Disc_Centre_CSV\\mapped\\all_years_mapped.csv

Outputs
-------
Only two PNG files are created:
   Mean_Intensity_vs_Year.png
   Median_Intensity_vs_Year.png

Matching key: Date + NOAA Number + HARP.
Each plotted point is one observation. There is no annual averaging and
no connecting line.
"""

from pathlib import Path
import calendar
import re
import warnings

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from matplotlib.ticker import MaxNLocator


# ---------------------------------------------------------------------
# USER SETTINGS
# ---------------------------------------------------------------------

DIAGNOSTICS_ROOT = Path(
    r"D:\Minor_project\data\diagnostics_2014_2024"
)

MAPPED_CSV = Path(
    r"D:\Minor_project\Disc_Centre_CSV\mapped\all_years_mapped.csv"
)

OUTPUT_DIR = Path(
    r"D:\Minor_project\data\yearwise_intensity\plots_2014_2024"
)

START_YEAR = 2014
END_YEAR = 2024

# Minimum valid AIA coverage for an observation to be plotted.
# Set to 0 to disable this coverage filter.
MIN_COVERAGE_PERCENT = 90.0

# Diagnostic rows with no target bitmap pixels cannot produce a meaningful
# target-region intensity and are excluded.
EXCLUDE_NO_TARGET_PIXELS = True

FIGURE_SIZE = (13, 7)
DPI = 300


# ---------------------------------------------------------------------
# DATE / KEY NORMALIZATION
# ---------------------------------------------------------------------

def parse_dates(series):
    """Parse mixed DD-MM-YYYY and YYYY-MM-DD date strings."""
    values = series.astype("string").str.strip()

    parsed = pd.to_datetime(values, format="%d-%m-%Y", errors="coerce")
    missing = parsed.isna()

    parsed.loc[missing] = pd.to_datetime(
        values.loc[missing], format="%Y-%m-%d", errors="coerce"
    )

    # Fallback for any other valid date representation.
    missing = parsed.isna()
    if missing.any():
        parsed.loc[missing] = pd.to_datetime(
            values.loc[missing], errors="coerce", dayfirst=True
        )

    return parsed.dt.normalize()


def normalize_noaa(series):
    """Normalize NOAA identifiers such as 1937 or 11937 to the same key."""
    numeric = pd.to_numeric(series, errors="coerce")
    result = numeric.round().astype("Int64")
    result = result.map(
        lambda x: str(int(x))[-4:] if pd.notna(x) else pd.NA
    )
    return result.astype("string")


def normalize_harp(series):
    """Normalize HARP values without treating 3542 and 3542.0 differently."""
    numeric = pd.to_numeric(series, errors="coerce")
    return numeric.round().astype("Int64").astype("string")


def add_match_keys(df, date_col, noaa_col, harp_col):
    out = df.copy()
    out["_date_key"] = parse_dates(out[date_col])
    out["_noaa_key"] = normalize_noaa(out[noaa_col])
    out["_harp_key"] = normalize_harp(out[harp_col])
    return out


# ---------------------------------------------------------------------
# FIND AND LOAD YEAR-WISE DIAGNOSTICS
# ---------------------------------------------------------------------

def find_diagnostic_file(year):
    year_folder = DIAGNOSTICS_ROOT / str(year)

    if not year_folder.exists():
        warnings.warn(f"{year}: diagnostics folder not found: {year_folder}")
        return None

    # Prefer the expected exact filename.
    preferred = year_folder / f"{year}_pair_diagnostics.csv"
    if preferred.exists():
        return preferred

    # Accept suffixes such as "(2)" or other descriptive filename endings.
    candidates = sorted(
        p for p in year_folder.glob("*.csv")
        if "pair_diagnostics" in p.name.lower()
    )

    if not candidates:
        warnings.warn(f"{year}: no pair_diagnostics CSV found in {year_folder}")
        return None

    if len(candidates) > 1:
        print(f"{year}: multiple diagnostic files found; using {candidates[0].name}")

    return candidates[0]


def load_all_diagnostics():
    frames = []

    for year in range(START_YEAR, END_YEAR + 1):
        path = find_diagnostic_file(year)
        if path is None:
            continue

        try:
            df = pd.read_csv(path)
        except Exception as exc:
            warnings.warn(f"Could not read {path}: {exc}")
            continue

        required = {
            "Date", "NOAA_Number", "HARP",
            "Mean_selected_intensity", "Median_selected_intensity"
        }
        missing = required.difference(df.columns)

        if missing:
            warnings.warn(
                f"{path.name}: missing required columns {sorted(missing)}; skipping."
            )
            continue

        df["_source_year"] = year
        frames.append(df)
        print(f"{year}: loaded {len(df)} diagnostic rows from {path.name}")

    if not frames:
        raise RuntimeError(
            "No diagnostic files were loaded. Check DIAGNOSTICS_ROOT and filenames."
        )

    return pd.concat(frames, ignore_index=True)


# ---------------------------------------------------------------------
# LOAD MAPPED CSV AND JOIN HALE CLASSIFICATIONS
# ---------------------------------------------------------------------

def load_mapped_data():
    if not MAPPED_CSV.exists():
        raise FileNotFoundError(f"Mapped CSV not found: {MAPPED_CSV}")

    mapped = pd.read_csv(MAPPED_CSV)

    required = {"Date", "NOAA Number", "HARP", "Hale Classification"}
    missing = required.difference(mapped.columns)

    if missing:
        raise ValueError(
            f"Mapped CSV is missing required columns: {sorted(missing)}"
        )

    mapped = add_match_keys(
        mapped, "Date", "NOAA Number", "HARP"
    )

    mapped["Hale Classification"] = (
        mapped["Hale Classification"]
        .astype("string")
        .str.strip()
    )

    mapped = mapped.dropna(
        subset=["_date_key", "_noaa_key", "_harp_key", "Hale Classification"]
    )

    mapped = mapped[
        mapped["Hale Classification"].ne("")
    ]

    # If duplicate rows exist for the same matching key, retain one
    # classification. Conflicting classifications are reported.
    conflicts = (
        mapped.groupby(["_date_key", "_noaa_key", "_harp_key"])
        ["Hale Classification"].nunique()
    )
    conflict_count = int((conflicts > 1).sum())

    if conflict_count:
        warnings.warn(
            f"{conflict_count} mapping keys have conflicting Hale classifications. "
            "The first classification in the mapped CSV will be used."
        )

    mapped = mapped.drop_duplicates(
        subset=["_date_key", "_noaa_key", "_harp_key"],
        keep="first"
    )

    return mapped[
        ["_date_key", "_noaa_key", "_harp_key", "Hale Classification"]
    ]


# ---------------------------------------------------------------------
# PREPARE OBSERVATION-LEVEL DATA
# ---------------------------------------------------------------------

def prepare_plot_data():
    diagnostics = load_all_diagnostics()

    diagnostics = add_match_keys(
        diagnostics, "Date", "NOAA_Number", "HARP"
    )

    diagnostics["Mean_selected_intensity"] = pd.to_numeric(
        diagnostics["Mean_selected_intensity"], errors="coerce"
    )
    diagnostics["Median_selected_intensity"] = pd.to_numeric(
        diagnostics["Median_selected_intensity"], errors="coerce"
    )

    if "Coverage_percent" in diagnostics.columns:
        diagnostics["Coverage_percent"] = pd.to_numeric(
            diagnostics["Coverage_percent"], errors="coerce"
        )

    # Keep only observations dated within the requested interval.
    diagnostics = diagnostics[
        diagnostics["_date_key"].between(
            pd.Timestamp(f"{START_YEAR}-01-01"),
            pd.Timestamp(f"{END_YEAR}-12-31")
        )
    ].copy()

    # Require successful reprojection when this diagnostic column exists.
    if "Reprojection_success" in diagnostics.columns:
        success = diagnostics["Reprojection_success"].astype("string").str.lower()
        diagnostics = diagnostics[success.isin(["true", "1", "yes"])].copy()

    # Exclude rows explicitly flagged as having no target bitmap pixels.
    if EXCLUDE_NO_TARGET_PIXELS and "Diagnostic_flags" in diagnostics.columns:
        flags = diagnostics["Diagnostic_flags"].fillna("").astype(str)
        diagnostics = diagnostics[
            ~flags.str.contains("NO_TARGET_BITMAP_PIXELS", case=False, na=False)
        ].copy()

    # Require finite mean and median values.
    diagnostics = diagnostics[
        np.isfinite(diagnostics["Mean_selected_intensity"])
        & np.isfinite(diagnostics["Median_selected_intensity"])
    ].copy()

    if "Coverage_percent" in diagnostics.columns and MIN_COVERAGE_PERCENT > 0:
        diagnostics = diagnostics[
            diagnostics["Coverage_percent"] >= MIN_COVERAGE_PERCENT
        ].copy()

    mapped = load_mapped_data()

    merged = diagnostics.merge(
        mapped,
        on=["_date_key", "_noaa_key", "_harp_key"],
        how="left",
        validate="many_to_one"
    )

    before_classification_filter = len(merged)
    merged = merged.dropna(subset=["Hale Classification"]).copy()

    print("\n---------------- MATCHING SUMMARY ----------------")
    print(f"Diagnostic observations after validity filters: {before_classification_filter}")
    print(f"Observations matched to a Hale classification: {len(merged)}")
    print(f"Observations without a Hale-classification match: "
          f"{before_classification_filter - len(merged)}")
    print("Hale classifications:")
    print(merged["Hale Classification"].value_counts().to_string())
    print("---------------------------------------------------\n")

    if merged.empty:
        raise RuntimeError(
            "No observations matched. Check date formats and Date + NOAA + HARP keys."
        )

    # Fractional year places observations according to their actual date
    # while the displayed x-axis remains labelled by calendar year.
    date = merged["_date_key"]
    year_start = pd.to_datetime(date.dt.year.astype(str) + "-01-01")
    next_year_start = pd.to_datetime((date.dt.year + 1).astype(str) + "-01-01")
    fraction = (date - year_start).dt.total_seconds() / (
        next_year_start - year_start
    ).dt.total_seconds()

    merged["Year_x"] = date.dt.year + fraction

    return merged


# ---------------------------------------------------------------------
# PLOT
# ---------------------------------------------------------------------

def plot_intensity(data, intensity_column, y_label, title, output_path):
    classifications = sorted(
        data["Hale Classification"].dropna().unique().tolist()
    )

    # Generate enough distinct colours for every classification.
    cmap = plt.get_cmap("turbo", max(len(classifications), 1))
    colour_map = {
        classification: cmap(i)
        for i, classification in enumerate(classifications)
    }

    fig, ax = plt.subplots(figsize=FIGURE_SIZE)

    for classification in classifications:
        subset = data[data["Hale Classification"] == classification]

        ax.scatter(
            subset["Year_x"],
            subset[intensity_column],
            label=classification,
            color=colour_map[classification],
            s=30,
            alpha=0.78,
            edgecolors="none"
        )

    ax.set_xlabel("Year", fontsize=12)
    ax.set_ylabel(y_label, fontsize=12)
    ax.set_title(title, fontsize=14)
    ax.set_xlim(START_YEAR - 0.15, END_YEAR + 1.0)
    ax.set_xticks(range(START_YEAR, END_YEAR + 1))
    ax.xaxis.set_major_locator(MaxNLocator(integer=True))
    ax.grid(True, linestyle="--", alpha=0.3)

    ax.legend(
        title="Hale Classification",
        bbox_to_anchor=(1.02, 1),
        loc="upper left",
        borderaxespad=0,
        fontsize=9
    )

    fig.tight_layout()
    fig.savefig(output_path, dpi=DPI, bbox_inches="tight")
    plt.close(fig)

    print(f"Saved: {output_path}")


# ---------------------------------------------------------------------
# MAIN
# ---------------------------------------------------------------------

def main():
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    data = prepare_plot_data()

    mean_plot = OUTPUT_DIR / "Mean_Intensity_vs_Year.png"
    median_plot = OUTPUT_DIR / "Median_Intensity_vs_Year.png"

    plot_intensity(
        data=data,
        intensity_column="Mean_selected_intensity",
        y_label="Mean AIA 1600 Å Intensity (DN/s)",
        title="Mean AIA 1600 Å Intensity vs Year (2014–2024)",
        output_path=mean_plot
    )

    plot_intensity(
        data=data,
        intensity_column="Median_selected_intensity",
        y_label="Median AIA 1600 Å Intensity (DN/s)",
        title="Median AIA 1600 Å Intensity vs Year (2014–2024)",
        output_path=median_plot
    )

    print("\nPlot generation complete.")
    print(f"Total observations plotted: {len(data)}")
    print(f"Output directory: {OUTPUT_DIR}")


if __name__ == "__main__":
    main()
