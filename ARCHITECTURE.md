# EnergyAI architecture

## Processes

The application runs as two local processes:

1. FastAPI backend on port 8000.
2. React/Vite frontend on port 5173.

The frontend keeps the existing three-part desktop shell: a fixed left form sidebar, the Mapbox map, and a fixed right results panel.

## Backend boundaries

- `app/api/routes/` owns HTTP routing only.
- `app/schemas/` owns request and response contracts.
- `app/services/` owns weather, tariff, solar, and reporting calculations.
- `app/services/weather.py` is the only active Open-Meteo adapter. It normalizes
  provider units, rejects incomplete rows, and tags climatology extensions.
- `app/services/solar.py` is the shared PV calculation boundary for standalone,
  next-hour, and monthly results.
- `app/services/meter_history.py` validates and aligns process-local 336-hour
  meter histories. The boundary is ready for a persistent adapter later.
- `app/ml/btx/` owns the 36-feature XGBoost, PatchTST, fusion, and recursive forecasting path.
- `models/` is outside application source and contains versioned artifacts.

## Frontend boundaries

- `src/app/` owns the application shell and entry point.
- `src/features/location/` owns Mapbox and coordinate selection.
- `src/features/forecast/` owns next-hour and next-month forms/results.
- `src/features/solar/` owns the solar-planning form.
- `src/components/` contains reusable charts and common UI.
- `src/services/` contains browser-side API and weather helpers.

## Current runtime status

The existing next-hour UI now submits to `/api/forecast/live`; its layout and
styles are unchanged. A stable location-derived building ID connects that
request to process-local meter history. The route always returns the real BTX
XGBoost prediction and derives its lag inputs from stored history when
available. With 336 aligned meter hours, aligned weather, and the recovered
runtime artifacts, it also executes PatchTST and applies the size-stratified
fusion weights. Otherwise the response includes an explicit XGBoost fallback
reason. The next-month UI now calls the backend for a 720-hour autoregressive
rollout through the same one-hour predictor. With aligned stored history it can
rebuild and fuse PatchTST inputs at every recursive hour; without history it
explicitly reports an XGBoost three-lag-seeded approximation. Model A is
excluded, and `/predict` remains only as an HTTP 410 compatibility route.

The frontend no longer calls Open-Meteo or computes PV physics in the browser.
It consumes normalized current, monthly, and solar weather from FastAPI, and all
three solar experiences use the shared backend calculator. The tariff service
returns an explicitly non-live regional estimate with source-year metadata;
manual tariff input overrides it without changing the UI structure.
