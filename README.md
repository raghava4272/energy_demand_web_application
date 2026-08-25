# EnergyAI — Smart Building Energy Platform

EnergyAI is a React and FastAPI application for building energy-demand forecasting and physics-based solar planning. The active demand package is BTX v3: a live XGBoost model with an optional PatchTST fusion path. Model A is retired and is not packaged or loaded.

## Repository layout

- `backend/` — FastAPI routes, services, schemas, and ML inference code.
- `frontend/` — React, Vite, Tailwind, and Mapbox user interface.
- `models/` — versioned runtime and legacy model artifacts.
- `docs/` — architecture, API, model, and thesis-alignment documentation.
- `scripts/` — local run, verification, and smoke-test helpers.
- `data/` — local raw and processed datasets (ignored except for placeholders).
- `archive/` — code retained for review but excluded from the active application.

## Run locally

Create local environment files from the examples:

```bash
cp backend/.env.example backend/.env
cp frontend/.env.example frontend/.env
```

Install backend dependencies and start FastAPI:

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

Install frontend dependencies and start Vite:

```bash
cd frontend
npm ci
npm run dev
```

Open `http://localhost:5173`.

## Main API endpoints

| Method | Path | Purpose |
|---|---|---|
| GET | `/health` | Service and active BTX-model health |
| GET | `/weather` | Legacy weather summary |
| GET | `/api/weather/current` | Current forecast weather in model/display units |
| GET | `/api/weather/monthly` | 720-hour forecast-plus-climatology weather |
| GET | `/api/weather/solar` | Hourly and daily solar weather with GHI/DNI/DHI |
| GET | `/api/energy-price` | Coordinate-derived regional tariff estimate |
| PUT | `/api/meter-history/{building_id}` | Replace validated hourly meter history |
| GET | `/api/meter-history/{building_id}/status` | Check 336-hour PatchTST readiness |
| POST | `/predict` | Retired compatibility route (HTTP 410) |
| POST | `/api/forecast/live` | Live XGBoost/fusion wrapper |
| POST | `/api/forecast/monthly` | Shared-predictor 720-hour recursive forecast |
| POST | `/api/solar/predict` | Physics-based PV estimate |
| POST | `/api/solar/hourly` | Target-hour PV and net-grid impact |
| POST | `/api/solar/monthly-impact` | Thirty-day PV and net-grid impact |

PatchTST is enabled by default (`ENABLE_PATCHTST=1`). A new location receives
an immediate XGBoost forecast. When the same stable building ID has 336
continuous meter hours, the live route builds the recovered PatchTST input from
that history and aligned weather, then applies the size-stratified fusion
weights. See `ARCHITECTURE.md` and `docs/model-card.md` for the full contract.
The measured North America/Europe input audit and exact accuracy results are in
`docs/validation.md`.
Ready-to-enter UI values and the 336-hour Transformer demo loader are described
in `docs/demo-inputs.md`.

Weather is fetched server-side from Open-Meteo with explicit units. Its live
hourly horizon is extended to 720 hours with tagged hour-of-day climatology.
The tariff endpoint is deliberately labelled as a regional estimate, not as a
live utility rate; a user-entered tariff remains authoritative.

## Verify the migration

From the repository root:

```bash
python scripts/verify_models.py
cd backend && pip install -r requirements-dev.txt && pytest
ENABLE_PATCHTST=1 pytest tests/unit/test_patchtst_golden.py tests/integration/test_live_forecast_api.py tests/integration/test_monthly_forecast_api.py
cd ../frontend && npm ci && npm run build
```
