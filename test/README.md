# Automated Testing

## Overview

This directory is reserved for future automated unit and integration tests for the Solar UV Emission Analysis project.

## Current Status

Automated software tests have not yet been implemented. Scientific data validation and observational verification are performed using the scripts available in [`src/verification/`](../src/verification/).

## Planned Test Coverage

- HARP–NOAA mapping
- Disc-centre active-region selection
- HMI bitmap masking
- AIA calibration
- Spatial reprojection
- UV intensity calculations
- Dataset merging and aggregation
- FITS metadata validation

## Scientific Verification

The existing scientific verification and diagnostic utilities are available in:

- [`src/verification/`](../src/verification/)
- [`src/diagnostics/`](../src/diagnostics/)

These utilities support observational consistency checks, data quality assessment and validation of the research processing workflow.
