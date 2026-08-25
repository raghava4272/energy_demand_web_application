# Source-to-target file map

This map was produced from the original working tree at
`/Users/ananyanarayani/Downloads/energy demand/app/energy-platform` and the
adjacent `models/` folder before restructuring either location.

## Active model artifacts

| Original file | Identified content | Evidence | Target |
|---|---|---|---|
| `backend/model_a_xgb_calendar_demand_no_service_v2.json` | Retired Model A planning XGBoost | 46 named features; 1,000 trees | Excluded by user request; retained only in the pre-migration backup |
| `backend/models/xgb_bdg2_no_location_light_v2.json` | BTX live XGBoost | Referenced by `main.py`; 36 named features including 1/24/168-hour lags; 1,000 trees | `models/btx-v3/xgboost.json` |
| `backend/patchtst_v3_best (13).pt` | PatchTST v3 state dictionary | Referenced by `fusion_predictor.py`; PyTorch ZIP checkpoint with 69 members | `models/btx-v3/patchtst.pt` |
| `backend/scaler_v3.pkl` | PatchTST input scaler | `StandardScaler` fitted for 30 features | `models/btx-v3/scaler.pkl` |
| `backend/fusion_weights.pkl` | Bayesian inverse-variance weights | Dictionary containing raw/normalized XGBoost and PatchTST weights plus a 5,000 m² threshold | Original retained as `models/btx-v3/fusion_weights.pkl`; transparent JSON copy at `models/btx-v3/fusion_weights.json`; provenance copy under `models/legacy/source-artifacts/` |

The original files contain no fitted categorical encoder. The backend instead
constructs an `OrdinalEncoder` from handwritten category lists. A runtime-equivalent
`category_encoder.pkl` may therefore be generated from those lists, but its manifest
must label it `runtime_reconstructed`, not claim that it came from training.

## Recovered production package

The later `btx_production_package` resolved the missing training contract. Its
27-input scaler, fitted category encoder, size-stratified weights, exact feature
orders, unit/timezone contract, and golden fixtures now live under
`models/btx-v3/`. Superseded reconstructed artifacts are retained only under
`models/legacy/source-artifacts/`.

## Excluded Model A artifacts

| Original file | Identified content | Target |
|---|---|---|
| `models/model a/model_a_xgb_calendar_demand.json` | 33-feature XGBoost variant including service flags | Excluded; backup only |
| `models/model a/model_a_xgb_calendar_demand_no_service.json` | 31-feature XGBoost variant without service flags | Excluded; backup only |
| `models/model a/model_a_xgb_calendar_demand_no_service_noSubprimary.json` | 30-feature XGBoost variant without service flags or subcategory | Excluded; backup only |
| `models/model a/model_a_ann_best.keras` | Keras 3.13.2 neural-network archive | Excluded; backup only |

These variants are not referenced by the running application and must not be
silently substituted for either active XGBoost artifact.

## Backend source mapping

| Original | Target |
|---|---|
| `backend/main.py` | `backend/app/main.py`, `api/routes/*.py`, `schemas/*.py`, `ml/btx/xgboost_predictor.py`, and `ml/btx/monthly.py` |
| `backend/predictor.py` | Excluded with retired Model A; `/predict` now returns HTTP 410 |
| `backend/fusion_predictor.py` | `backend/app/ml/btx/loader.py`, `patchtst.py`, `sequence_builder.py`, and `fusion.py` |
| `backend/weather.py` | `backend/app/services/weather.py` |
| `backend/energy_price.py` | `backend/app/services/tariff.py` |
| `backend/solar_calculator.py` | `backend/app/services/solar.py` |
| `backend/output_layer.py` | `backend/app/services/reporting.py` |
| No original meter-history adapter | `backend/app/services/meter_history.py` interface and validation only |

## Frontend source mapping

| Original | Target |
|---|---|
| `src/App.jsx`, `src/main.jsx`, `src/index.css` | `src/app/` and `src/styles/` |
| Location components | `src/features/location/` |
| Forecast page/components | `src/features/forecast/` |
| `SolarPredictor.jsx` | `src/features/solar/` |
| Reusable charts/loading overlay | `src/components/charts/` and `src/components/common/` |
| Inline error boundary in `App.jsx` | `src/components/common/ErrorBoundary.jsx` |
| Four `src/utils/*.js` helpers | Consolidated into `src/services/weather.js`; API transport centralized in `src/services/apiClient.js` |
| Unreferenced `BuildingPanel`, `ResultsDashboard`, `WeatherWidget` | `archive/legacy-ui/` |

## Repository support files

- Local `.env` files are excluded and replaced by `.env.example` templates.
- Tracked `venv/`, `node_modules/`, `dist/`, caches, logs, and `.DS_Store` files are removed from the repository layout.
- Screenshots move to `docs/screenshots/`; browser capture scripts move to `scripts/visual-regression/`.
- GitHub Actions workflows are new support files; there are no originals to map.
