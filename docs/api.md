# API notes

FastAPI composes routes in `backend/app/api/router.py`. OpenAPI documentation
is available at `http://localhost:8000/docs` when the backend is running.

## Retired compatibility endpoint

`POST /predict` preserves the former planning request shape for API discovery,
but it is marked as deprecated and always returns HTTP `410 Gone` for a valid
legacy request. It does not import, load, or execute a Model A artifact.

Use one of the active BTX endpoints instead:

- `POST /api/forecast/live`
- `POST /api/forecast/monthly`

## Meter-history runtime input

`PUT /api/meter-history/{building_id}` replaces the process-local history for
one building. The body contains `site_timezone`, unit `kWh`, and one or more
timestamped `electricity_consumption_kwh` readings. Timestamps must include a
UTC offset and the complete series must have an exact one-hour cadence. The
site timezone must be an IANA timezone such as `Asia/Kolkata`.

The response reports `patchtst_ready: true` after 336 continuous hours are
available. A shorter valid series is retained and reports
`fallback_model: "xgboost"`; no history values are synthesized. Readiness can
also be checked with `GET /api/meter-history/{building_id}/status`.

The live UI exposes this endpoint under `Recent Meter Readings` as the optional
`Transformer History` panel. It accepts exactly 336 value-only rows,
timestamped CSV, or JSON. Value-only rows are assigned hourly timestamps ending
one hour before the current target; timestamped input is validated for cadence
and target alignment before upload. The explicitly labelled demo generator
creates synthetic history for demonstrations only.

This first adapter is intentionally process-local and resets when the backend
restarts. Its service interface can be replaced by database or utility-meter
storage without changing the HTTP contract.

## Live forecast

`POST /api/forecast/live` accepts the existing building, recent-lag, weather,
and target-hour fields. `target_timestamp` must include a UTC offset and align
to an exact hour. Clients should also send a stable `building_id`; the current
frontend derives `location:{latitude}:{longitude}` with coordinates rounded to
five decimal places. `site_timezone` should contain the IANA timezone returned
by the weather endpoint so model calendar features are local to the building.
When latitude and longitude are supplied, they must be supplied together.

For a building without a ready history, the route returns the real 36-feature
XGBoost forecast immediately and reports `patchtst_used: false` plus a specific
`patchtst_fallback_reason`. With a ready 336-hour history, the route derives the
1-, 24-, and 168-hour XGBoost lags from that same series. It obtains exactly 336
aligned weather rows in the recovered model units, builds the `168 × 30`
PatchTST tensor, runs the checkpoint, and returns the size-stratified fused
result with `patchtst_used: true`.

The optional `historical_weather` field accepts exactly 336 typed, hourly,
aligned records. It exists for controlled ingestion and deterministic tests;
normal browser requests omit it so the backend weather service supplies the
aligned history.

## Monthly forecast

`POST /api/forecast/monthly` requires seven finite weather arrays of exactly
720 hourly values and an aware, hour-aligned `start_timestamp`. The route rolls
the same one-hour BTX predictor forward 720 times, appending each prediction so
the 1-, 24-, and 168-hour lags transition at the correct recursive steps.

When 336 aligned meter and weather hours are available for the stable building
ID, every step rebuilds the recovered PatchTST input and performs
size-stratified fusion. Without complete history, the endpoint remains useful
through an explicitly labelled `three_lag_seeded_profile` XGBoost approximation;
it never labels that result as BTX. Response metadata includes `model_mode`,
`history_source`, `patchtst_hours_used`, weather provenance, and any fallback
reason. With complete meter history, the response also reports a transparent
recent-energy calibration through `raw_model_total_kwh`,
`history_anchor_total_kwh`, and `calibration_method`. Without real history,
`calibration_method` is `none`.

The browser requests up to 16 days of hourly Open-Meteo forecast data in the
location's automatically resolved timezone, mean-sea-level pressure, oktas,
and metres per second. Provider-local timestamps are converted to aware UTC
instants for transport while `site_timezone` is retained for model features.
Remaining hours use a tagged hour-of-day climatology instead of cyclically
repeating the live forecast.

## Weather

All active browser weather calls go through the backend:

- `GET /api/weather/current` returns the next target hour with temperature and
  dew point in Celsius, mean-sea-level pressure in hPa, precipitation in mm,
  cloud cover in oktas, display wind in km/h, and model wind in m/s.
- `GET /api/weather/monthly` returns seven arrays of exactly 720 values. The
  response states how many source hours were complete and identifies the
  extension as `open_meteo_forecast_plus_diurnal_climatology`.
- `GET /api/weather/solar` returns a target-hour radiation point and 30 daily
  weather points. Hourly Open-Meteo W/m² values are converted to hourly
  kWh/m²; daily values are sums of complete hourly periods. GHI, DNI, and DHI
  are kept as separate measured forecast components.

Incomplete null tails from the provider are excluded before any extension or
aggregation, so all reported source-hour counts refer to complete common rows.

## Solar impact

`POST /api/solar/predict`, `POST /api/solar/hourly`, and
`POST /api/solar/monthly-impact` share one backend calculation. The caller must
state whether irradiance represents an hour or a representative day; the API
never treats a daily radiation total as one hour. Responses include the
irradiance source, whether DNI/DHI were estimated, and a calculation version.

The returned `usable_roof_m2` and `solar_area_used_m2` are the actual panel
footprint after the 75% roof-suitability and 65% ground-coverage constraints.

## Tariff estimate

`GET /api/energy-price` uses Open-Meteo only to resolve a coordinate's timezone
to a regional zone, then returns a documented static 2024 USD/kWh estimate. A
response has `source: "regional_estimate"` (or `default_estimate`),
`is_live: false`, `as_of_year: 2024`, and `zone_source` metadata. The endpoint
does not claim to be a live retail-tariff provider.
