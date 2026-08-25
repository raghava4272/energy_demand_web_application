# Demo inputs

These inputs are selected from the measured North America/Europe validation
cases. Weather should remain on automatic mode so the API supplies correctly
unit-converted current conditions and the building's IANA timezone.

## Recommended Transformer demo: Berkeley university campus

Select `Enter Coords`, then use:

| UI field | Value |
|---|---:|
| Latitude | `37.871903` |
| Longitude | `-122.260729` |
| Primary type | `Education` |
| Sub type | `College` |
| Floor area | `14279.2` m² |
| Floors | `7` |
| Year built | `1990` |
| Tariff | `0.19` USD/kWh |
| 1-hour lag | `659` kWh |
| 24-hour lag | `700` kWh |
| 168-hour lag | `680` kWh |

After entering the building and lag values, expand `Transformer History
(optional)` inside `Recent Meter Readings`.

For a quick demo:

1. Confirm the automatically supplied timezone is `America/Los_Angeles`.
2. Upload `demo input/berkeley-campus-transformer-336.csv` or select
   `Generate demo history`.
3. Select `Load Transformer history`.
4. Wait for `PatchTST ready: 336 aligned hourly readings loaded.`
5. Select `Forecast next hour` and confirm the model label contains
   `XGBoost + PatchTST v3`.

The same panel is available on `Next Month`. Open that tab before generating or
loading history so the UI aligns the 336 readings to the monthly forecast's
start timestamp. Switching between forecast tabs resets the panel deliberately
because the two target timestamps can differ.

For real data, upload a CSV/JSON file or paste exactly 336 rows. A value-only
file can contain one non-negative kWh value per line; the UI assigns those
values to the 336 hours immediately preceding the current target. Timestamped
CSV uses:

```csv
timestamp,electricity_consumption_kwh
2026-08-11T14:00:00Z,650.04
2026-08-11T15:00:00Z,655.20
```

Timestamped input must have an exact one-hour cadence and end one hour before
the target displayed by the current weather response. JSON may be an array of
reading objects or this object shape:

```json
{
  "site_timezone": "America/Los_Angeles",
  "readings": [
    {
      "timestamp": "2026-08-11T14:00:00Z",
      "electricity_consumption_kwh": 650.04
    }
  ]
}
```

The existing command-line loader remains available as an alternative while
the backend is running:

```bash
python scripts/load_demo_transformer_history.py berkeley-campus
```

The script obtains the target hour from the application's weather API,
generates exactly 336 continuous hourly readings ending one hour before that
target, and uploads them under the same coordinate-derived building ID used by
the UI. Its summary must show `"patchtst_ready": true`. The backend replaces
the three visible lag fields with lags from this complete history and the
result card should identify `Bayesian Fusion (XGBoost + PatchTST v3)`.

The generated data are plausible demo data, not measured ground truth. A
prediction inside or near the generated recent-load range is a useful
plausibility check, but the measured accuracy evidence remains the separate
four-building audit in `validation.md`.

The packaged Berkeley CSV contains exactly 336 value-only readings. Its range
is 626.93–833.43 kWh/hour with a mean of 714.14 kWh/hour. Since it intentionally
contains no fixed timestamps, the UI aligns it to the current next-hour or
monthly target at upload time, making the same file reusable for later demos.

## Other validated building inputs

### Washington municipal library

| UI field | Value |
|---|---:|
| Latitude / longitude | `38.903504`, `-77.005349` |
| Primary / sub type | `Public services`, `Library` |
| Floor area / floors | `1994.8` m², `2` floors |
| Year built | `2011` |
| Tariff | `0.15` USD/kWh |
| Lags: 1h / 24h / 168h | `56`, `60`, `52` kWh |

Transformer loader:

```bash
python scripts/load_demo_transformer_history.py washington-library
```

### London university laboratory

| UI field | Value |
|---|---:|
| Latitude / longitude | `51.518790`, `-0.134556` |
| Primary / sub type | `Education`, `Laboratory` |
| Floor area / floors | `5295` m², `6` floors |
| Year built | `1953` |
| Tariff | `0.27` USD/kWh |
| Lags: 1h / 24h / 168h | `296`, `310`, `285` kWh |

Transformer loader:

```bash
python scripts/load_demo_transformer_history.py london-laboratory
```

### Cardiff municipal school

| UI field | Value |
|---|---:|
| Latitude / longitude | `51.497838`, `-3.186246` |
| Primary / sub type | `Education`, `Preschool` |
| Floor area / floors | `14474.9` m², `2` floors |
| Year built | `2013` |
| Tariff | `0.25` USD/kWh |
| Lags: 1h / 24h / 168h | `60`, `64`, `58` kWh |

Transformer loader:

```bash
python scripts/load_demo_transformer_history.py cardiff-school
```

Meter history is process-local, so reload it through the UI or command-line
loader after each backend restart. Load only the profile you plan to
demonstrate; neither path changes the model files.
