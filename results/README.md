# Solar UV Emission from Active Regions

How does ultraviolet emission from solar active regions vary with their Hale magnetic classification and total unsigned magnetic flux? This project combines NOAA active-region records with observations from the Solar Dynamics Observatory (SDO) to study the **AIA 1600 Å channel** from **2014 to 2024**.

Across **1,243 active-region observations**, the median **total** UV signal was higher in all three compound Hale classes than in Alpha or Beta. Total UV intensity also rose with total unsigned magnetic flux (**Spearman ρ = 0.820**, 1,242 paired observations). The measured total combines brightness per pixel and the number of pixels selected by the mask.

## Data sources

| Source | Role |
| --- | --- |
| [NOAA Solar Region Summary](https://www.swpc.noaa.gov/products/solar-region-summary) | NOAA region number, heliographic location, sunspot area and Hale magnetic classification |
| [SDO/HMI SHARP](http://jsoc.stanford.edu/) | HMI Active Region Patch (HARP) identifier, magnetic bitmap and magnetic flux measurements |
| [SDO/AIA 1600 Å](https://umbra.nascom.nasa.gov/dev/sdo/index.html) | UV images from the `aia.lev1_uv_24s` series |

## Methodology

1. Identify active regions from NOAA Solar Region Summary records and select those within approximately ±10° of the solar central meridian.
2. Match NOAA active-region numbers to HARP numbers and pair HMI SHARP bitmaps with AIA 1600 Å images taken close in time.
3. Reproject the AIA observations onto the HMI bitmap grid using world coordinate system (WCS) information.
4. Extract the AIA values at pixels with HMI bitmap values 33 or 34. **Total UV intensity** (DN/s) is the sum over selected pixels. **Mean UV intensity** (DN/s/pixel) is the corresponding per-pixel average.
5. Join the measurement and Hale mapping tables on **date, NOAA region number and HARP number**. All 1,243 measurement rows matched one mapping row. Retain the observation with missing flux in the total-UV summaries and omit it from analyses that require flux.

## Results

### Total UV intensity by Hale class

| Hale class | Observations | Median total UV (DN/s) | Middle 50% (DN/s) |
| --- | ---: | ---: | ---: |
| Alpha | 330 | 1.27 × 10⁷ | 5.76 × 10⁶ to 2.59 × 10⁷ |
| Beta | 706 | 1.48 × 10⁷ | 6.96 × 10⁶ to 3.24 × 10⁷ |
| Beta-Gamma | 137 | 2.89 × 10⁷ | 1.68 × 10⁷ to 4.91 × 10⁷ |
| Beta-Delta | 19 | 3.09 × 10⁷ | 2.27 × 10⁷ to 5.08 × 10⁷ |
| Beta-Gamma-Delta | 51 | 3.58 × 10⁷ | 2.27 × 10⁷ to 5.49 × 10⁷ |

The Beta–Gamma–Delta median was about **2.8 times** the Alpha median. The distributions overlap, and the Beta–Delta estimate comes from only **19** observations.

![Boxplots of total UV intensity across five Hale classes](results/figures/01_total_intensity_hale_boxplot.webp)

### Total UV intensity and magnetic flux

The same 1,242 positive, paired measurements gave **Pearson r = 0.823** after a base-10 log transformation of both variables. Because UV intensity and unsigned magnetic flux are both integrated quantities, larger regions can raise both measurements. Estimating an independent association would require accounting for region size and Hale class.

![Total UV intensity versus total unsigned magnetic flux on logarithmic axes, colored by Hale class](results/figures/06_magnetic_flux_vs_total_intensity.webp)

### Year-to-year variation

Median total UV intensity and median unsigned magnetic flux both reached their lowest values in **2018**, when the sample included **17 observations**. Both were higher by 2024. The measurement table spans **2014-01-01 to 2024-11-10**, and annual sample sizes range from **10 to 248**.

![Annual median total UV intensity, with a minimum in 2018](results/figures/12_total_intensity_vs_year.webp)

<details>
<summary>Annual counts and medians</summary>

| Year | UV observations | Flux observations | Median total UV (DN/s) | Median flux (Mx) |
| --- | ---: | ---: | ---: | ---: |
| 2014 | 191 | 191 | 3.24 × 10⁷ | 9.49 × 10²¹ |
| 2015 | 158 | 157 | 1.85 × 10⁷ | 4.42 × 10²¹ |
| 2016 | 86 | 86 | 1.34 × 10⁷ | 4.24 × 10²¹ |
| 2017 | 46 | 46 | 1.36 × 10⁷ | 5.51 × 10²¹ |
| 2018 | 17 | 17 | 5.08 × 10⁶ | 1.03 × 10²¹ |
| 2019 | 10 | 10 | 6.27 × 10⁶ | 2.74 × 10²¹ |
| 2020 | 18 | 18 | 8.85 × 10⁶ | 4.87 × 10²¹ |
| 2021 | 68 | 68 | 8.04 × 10⁶ | 4.52 × 10²¹ |
| 2022 | 154 | 154 | 1.27 × 10⁷ | 9.40 × 10²¹ |
| 2023 | 248 | 248 | 1.71 × 10⁷ | 1.58 × 10²² |
| 2024 | 247 | 247 | 2.23 × 10⁷ | 2.46 × 10²² |

</details>

### Mean UV intensity

The supplied mean-intensity figures show two visible bands across several Hale classes. Class medians cluster around **90–101 DN/s/pixel**, and the plotted annual median falls from approximately **210 DN/s/pixel in 2014** to **82 DN/s/pixel in 2024**. These values are read from the figures. The measurement table contains total UV intensity and magnetic flux. Reproducing the mean-intensity figures requires per-observation mean intensities or the valid pixel counts used to calculate them.

![Distribution of mean UV intensity, with a narrow lower band and a broader upper band](results/figures/10_mean_intensity_histogram.webp)

Before interpreting the yearly decline as solar variability, verify which AIA sensitivity corrections were applied and check the mean-intensity extraction and valid pixel counts across years.

## Results files

[Joined measurement CSV](results/intensity_magnetic_flux_2014_2024_hale.csv) contains the 1,243 matched observations. It preserves the measurement values, adds the Hale classification and retains the HMI FITS basename for provenance. A blank flux denotes a missing measurement. The class and annual medians above were calculated from this table.

<details>
<summary>All 14 figures</summary>

| Topic | Figures |
| --- | --- |
| Hale classification | [Total UV boxplot](results/figures/01_total_intensity_hale_boxplot.webp) · [Mean UV boxplot](results/figures/02_mean_intensity_hale_boxplot.webp) · [Individual total UV observations](results/figures/03_total_intensity_hale_scatter.webp) · [Individual mean UV observations](results/figures/04_mean_intensity_hale_scatter.webp) · [Total UV distributions by class](results/figures/05_uv_histograms_by_hale.webp) |
| Magnetic flux and UV | [Flux versus total UV](results/figures/06_magnetic_flux_vs_total_intensity.webp) · [Flux versus mean UV](results/figures/07_magnetic_flux_vs_mean_intensity.webp) |
| Overall distributions | [Magnetic flux](results/figures/08_magnetic_flux_histogram.webp) · [Total UV](results/figures/09_total_intensity_histogram.webp) · [Mean UV](results/figures/10_mean_intensity_histogram.webp) |
| Annual variation | [Mean UV](results/figures/11_mean_intensity_vs_year.webp) · [Total UV](results/figures/12_total_intensity_vs_year.webp) · [Mean UV by class](results/figures/13_mean_intensity_year_hale.webp) · [Magnetic flux](results/figures/14_magnetic_flux_vs_year.webp) |

</details>

## Project status

The total-intensity comparisons and flux correlations are descriptive results. The dataset contains 958 distinct HARPs across 1,243 rows, so multiple observations can refer to the same patch. Tests of class differences would need to account for repeated patches, unequal class sizes, observation year and region size. The mean-intensity plots are included pending a row-level check.

## Repository structure

- `data/` — data and associated metadata
- `src/` — project source code
- `notebooks/` — exploratory work and analysis
- `docs/` — project documentation
- `theory/` — scientific background
- `results/` — figures and derived measurements
- `test/` — project tests
- `requirements.txt` — Python dependencies

## Installation

Clone the repository.

```bash
git clone https://github.com/Priyansh2624/solar-uv-emission-analysis.git
cd solar-uv-emission-analysis
```

Create and activate a Python virtual environment, then install the dependencies.

```bash
python -m pip install -r requirements.txt
```

Refer to the project files for individual script and data-access instructions. Large FITS observations may need to be obtained separately from the original archives.
