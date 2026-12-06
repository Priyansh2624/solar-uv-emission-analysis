# HARP–NOAA Mapping

## Overview

This directory contains year-wise mapping datasets that establish the correspondence between NOAA Active Region (AR) numbers and HMI Active Region Patch (HARP) numbers for the period **2014–2024**.

The mapping serves as an essential link between active-region information obtained from NOAA Solar Region Summary (SRS) records and magnetic field observations obtained from the Helioseismic and Magnetic Imager (HMI) onboard the Solar Dynamics Observatory (SDO).

## Background

Solar active regions are identified using two different numbering systems:

- **NOAA AR Number:** A unique identifier assigned by NOAA to observed solar active regions, associated with their location, sunspot area and Hale magnetic classification.
- **HARP Number:** An identifier assigned by the HMI data-processing pipeline to automatically detected magnetic active-region patches.

Since NOAA and HMI use different identification systems, a mapping is required to associate NOAA magnetic classifications with the corresponding HMI SHARP observations.

A single HARP may also contain multiple NOAA active regions, making the mapping not necessarily one-to-one.

## Data Sources

- **NOAA Solar Region Summary (SRS):** Active-region identification, heliographic coordinates and magnetic classification.
- **SDO/HMI SHARP:** Space-weather HMI Active Region Patch observations.
- **Joint Science Operations Center (JSOC):** HARP identification and associated NOAA active-region metadata.

## Dataset Coverage

The mapping datasets are organized year-wise, covering:

| Parameter | Description |
|---|---|
| Start year | 2014 |
| End year | 2024 |
| Total period | 11 years |
| File format | CSV |
| Primary identifiers | NOAA AR and HARP numbers |

## Mapping Methodology

1. Obtain NOAA active-region records from the Solar Region Summary.
2. Identify active regions satisfying the required disc-centre selection criteria.
3. Retrieve the corresponding HARP–NOAA associations from HMI metadata.
4. Match NOAA active-region numbers with their associated HARP identifiers.
5. Organize the resulting mappings into year-wise CSV datasets.
6. Use the mapped HARP identifiers to retrieve the corresponding HMI SHARP bitmap observations.

## Role in the Research Workflow

```text
NOAA Solar Region Summary
          |
          v
Disc-Centre Active Region Selection
          |
          v
HARP–NOAA Mapping
          |
          v
HMI SHARP Bitmap Retrieval
          |
          v
Spatial Alignment with AIA 1600 Å Observations
          |
          v
Active Region UV Intensity Extraction
          |
          v
UV Emission vs. Magnetic Complexity Analysis
```

## Applications

The mapping datasets are used for:

- Cross-referencing NOAA and HMI active-region identifiers.
- Retrieving relevant HMI SHARP bitmap observations.
- Associating magnetic classifications with observational data.
- Supporting spatial alignment between HMI and AIA observations.
- Linking extracted ultraviolet intensities with Hale magnetic classifications.
- Maintaining consistency across the multi-year analysis.

## Important Considerations

- NOAA active-region numbers and HARP numbers are independent identifiers.
- A single HARP may correspond to multiple NOAA active regions.
- Some HARPs may not have an associated NOAA active-region number.
- Observation timestamps should be considered when matching datasets.
- Mapping information alone does not guarantee spatial correspondence between HMI and AIA observations.

## References

- NOAA Space Weather Prediction Center (SWPC)
- NASA Solar Dynamics Observatory (SDO)
- Joint Science Operations Center (JSOC)
- HMI Space-weather HMI Active Region Patches (SHARP)

## Project Context

This directory forms an intermediate data-processing component of the **Solar UV Emission from Active Regions** research project, which investigates the relationship between ultraviolet emission at 1600 Å and the magnetic complexity of solar active regions over the period 2014–2024.
