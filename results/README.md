# Solar UV results

This gallery shows how AIA 1600 Å emission varies with Hale magnetic class, unsigned magnetic flux, and observation year. Total UV intensity is the sum over valid selected pixels (DN/s). Mean UV intensity is the brightness per valid selected pixel (DN/s/pixel).

[Download the measurement table (CSV)](./intensity_magnetic_flux_2014_2024_hale.csv). It contains 1,243 UV observations, including 1,242 with magnetic flux.

## UV intensity by Hale class

### 01. Total UV intensity by Hale class

![Total UV intensity by Hale class](./figures/01_total_intensity_hale_boxplot.webp)

The median total signal is highest in Beta–Gamma–Delta regions. The boxes show the middle half of the observations in each class.

File: `01_total_intensity_hale_boxplot.webp`

### 02. Mean UV intensity by Hale class

![Mean UV intensity by Hale class](./figures/02_mean_intensity_hale_boxplot.webp)

Median brightness per selected pixel ranges from about 91 to 101 DN/s/pixel across the five classes.

File: `02_mean_intensity_hale_boxplot.webp`

### 03. Individual total UV measurements by class

![Individual total UV measurements by class](./figures/03_total_intensity_hale_scatter.webp)

Each point represents one observation. The vertical spread shows how much total UV signal varies within each class.

File: `03_total_intensity_hale_scatter.webp`

### 04. Individual mean UV measurements by class

![Individual mean UV measurements by class](./figures/04_mean_intensity_hale_scatter.webp)

Two brightness bands are visible within several classes.

File: `04_mean_intensity_hale_scatter.webp`

### 05. Total UV intensity distributions by class

![Total UV intensity distributions by class](./figures/05_uv_histograms_by_hale.webp)

The horizontal axis shows the base-10 logarithm of total UV intensity. Density normalization makes it easier to compare classes with unequal sample sizes.

File: `05_uv_histograms_by_hale.webp`

## Magnetic flux and UV intensity

### 06. Unsigned magnetic flux versus total UV intensity

![Unsigned magnetic flux versus total UV intensity](./figures/06_magnetic_flux_vs_total_intensity.webp)

Regions with greater unsigned magnetic flux generally have higher total UV signal. Across 1,242 paired observations, the Spearman rank correlation is 0.820.

File: `06_magnetic_flux_vs_total_intensity.webp`

### 07. Unsigned magnetic flux versus mean UV intensity

![Unsigned magnetic flux versus mean UV intensity](./figures/07_magnetic_flux_vs_mean_intensity.webp)

Both brightness bands span a broad range of magnetic flux. The pooled Spearman rank correlation is −0.226.

File: `07_magnetic_flux_vs_mean_intensity.webp`

## Distributions across all observations

### 08. Distribution of unsigned magnetic flux

![Distribution of unsigned magnetic flux](./figures/08_magnetic_flux_histogram.webp)

The horizontal axis shows the base-10 logarithm of unsigned magnetic flux in maxwells (Mx).

File: `08_magnetic_flux_histogram.webp`

### 09. Distribution of total UV intensity

![Distribution of total UV intensity](./figures/09_total_intensity_histogram.webp)

The histogram counts observations by their region-integrated 1600 Å signal on a base-10 logarithmic scale.

File: `09_total_intensity_histogram.webp`

### 10. Distribution of mean UV intensity

![Distribution of mean UV intensity](./figures/10_mean_intensity_histogram.webp)

A narrow concentration near 90 DN/s/pixel and a broader group at higher brightness are visible in the pooled sample.

File: `10_mean_intensity_histogram.webp`

## Changes from 2014 to 2024

### 11. Median per-pixel UV intensity by year

![Median per-pixel UV intensity by year](./figures/11_mean_intensity_vs_year.webp)

The annual median falls from 210.36 DN/s/pixel in 2014 to 82.44 in 2024. Physical interpretation requires checking the time-dependent AIA calibration.

File: `11_mean_intensity_vs_year.webp`

### 12. Median total UV intensity by year

![Median total UV intensity by year](./figures/12_total_intensity_vs_year.webp)

The lowest annual median occurs in 2018, when the sample contains 17 observations.

File: `12_total_intensity_vs_year.webp`

### 13. Median per-pixel UV intensity by year and Hale class

![Median per-pixel UV intensity by year and Hale class](./figures/13_mean_intensity_year_hale.webp)

Markers show the available class–year medians. Lines can connect observations across years in which a class was absent.

File: `13_mean_intensity_year_hale.webp`

### 14. Median unsigned magnetic flux by year

![Median unsigned magnetic flux by year](./figures/14_magnetic_flux_vs_year.webp)

The sampled regions have their lowest annual median flux in 2018 and their highest in 2024.

File: `14_magnetic_flux_vs_year.webp`
