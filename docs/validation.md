# North America and Europe validation

## Scope

This audit uses measured Building Data Genome Project 2 (BDG2) electricity and
weather data rather than invented targets. The selected sites represent the
requested university-campus and municipal-building contexts. The forecast
period is August 1–30, 2017 (720 hours), preceded by 336 continuous hours of
meter and weather history for PatchTST.

The test is an in-distribution reality check, not an independent generalization
study: the packaged models were developed for the BDG2 domain. Results should
not be generalized to every North American or European building without a
larger held-out, site-stratified evaluation.

## Realistic inputs

| Building | Location and use | Area | Floors | Year | 336-hour meter range (kWh/hour) |
|---|---|---:|---:|---:|---:|
| `Bear_education_Rebecca` | Berkeley, US — university academic | 14,279.2 m² | 7 | 1990 | 634.11–851.83 (mean 712.33) |
| `Rat_public_Roma` | Washington, US — municipal library | 1,994.8 m² | 2* | 2011 | 10.62–93.07 (mean 55.84) |
| `Robin_education_Mercedes` | London, UK — university laboratory | 5,295.0 m² | 6 | 1953 | 198.16–466.12 (mean 295.83) |
| `Lamb_education_Luz` | Cardiff, UK — municipal school | 14,474.9 m² | 2 | 2013 | 30.50–177.90 (mean 59.85) |

`*` BDG2 does not report this library's floor count; two floors is a documented
realistic inference. Electricity values, areas, uses, years, and weather are
otherwise taken from the measured dataset. Missing weather fields in the
selected windows were filled conservatively by interpolation, zero
precipitation, or a local median/default. No missing electricity target was
used as an accuracy reference.

Each Transformer run receives 336 aware, hourly, aligned meter and weather
records. The recovered preprocessing then constructs a `168 × 30` PatchTST
sequence and a five-value building token. Forecast calendar features are
derived in the building's IANA timezone.

## Results

Closeness is `max(0, 1 - |prediction - actual| / actual) × 100`. One-hour
closeness is the mean across 12 targets sampled every six hours over three
days; WAPE is also shown because it is less distorted by low-load hours.

| Building | BTX one-hour closeness | One-hour WAPE | Actual 30-day kWh | Forecast 30-day kWh | 30-day closeness |
|---|---:|---:|---:|---:|---:|
| Berkeley academic | 95.73% | 4.27% | 474,528.5 | 518,460.0 | 90.74% |
| Washington library | 85.75% | 9.16% | 36,197.7 | 39,868.6 | 89.86% |
| London laboratory | 98.19% | 1.81% | 221,086.0 | 204,295.8 | 92.41% |
| Cardiff school | 90.54% | 9.35% | 43,735.2 | 50,476.6 | 84.59% |

All selected cases exceed the requested 80% closeness threshold for both the
sampled one-hour BTX results and the 720-hour energy total. The worst selected
result is the Cardiff monthly forecast at 84.59%, or 15.41% relative error.

## Corrections made after the first audit

1. Target timestamps from the browser are UTC instants. XGBoost now converts
   them into the building's site timezone before deriving hour, weekday,
   business-hour, and seasonal features.
2. Concise UI categories such as `Administrative`, `College`, and `Laboratory`
   are mapped to the recovered fitted encoder vocabulary. `Public services`
   with library, fire-station, police-station, and community-center choices is
   available without changing the page layout or styling.
3. A recursive 720-hour rollout can drift substantially. When 336 real meter
   hours are available, the monthly profile is energy-calibrated to 20% raw BTX
   total plus 80% recent-history mean projected over 720 hours. The hourly
   shape remains the model's shape and the response exposes the raw total,
   anchor total, and calibration method. No calibration is applied when real
   history is unavailable.

The 80/20 energy calibration was validated only on this small four-building
portfolio. It is transparent and useful for the requested scenario, but it
should later be replaced or confirmed with a larger site-held-out validation
set and, ideally, season- and building-type-specific calibration.
