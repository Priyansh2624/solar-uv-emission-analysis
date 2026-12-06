# Research Notebooks

Exploratory notebooks for the 2014–2024 solar UV emission study. Some retain individual years or 2025 examples.

| Notebook | Purpose |
|---|---|
| `01_srs_download.ipynb` | Download and inspect NOAA SRS reports. |
| `02_srs_processing.ipynb` | Parse SRS reports into CSV datasets. |
| `03_disc_centre_selection.ipynb` | Select regions within ±10° of the central meridian. |
| `04_noaa_uniqueness_check.ipynb` | Check duplicate NOAA identifiers. |
| `05_hmi_sharp_download.ipynb` | Explore HARP lookup and HMI bitmap/continuum acquisition. |
| `06_aia_observation_request.ipynb` | Explore AIA observation requests. |
| `07_sunpy_image_processing.ipynb` | Explore FITS visualization, rotation and cropping. |

## Research workflow

NOAA SRS → structured CSV → disc-centre selection → uniqueness check → HARP mapping → HMI/AIA acquisition → source-code processing.

For each NOAA region, the disc-centre selection retains the observation closest to the central meridian. The notebooks explore SunPy maps, helioprojective coordinates and image processing.

## Execution

Install `requirements.txt` from the repository root and launch `jupyter notebook`. Update original Windows paths, observation years and registered JSOC email before running. Remote acquisition requires internet access. These are exploratory notebooks, not an automated pipeline.

See [`src/`](../src/), [`data/`](../data/), [`results/`](../results/) and [`docs/`](../docs/).
