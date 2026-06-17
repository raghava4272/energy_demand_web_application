# EnergyAI — Smart Building Energy Platform

AI-powered energy demand forecasting and solar planning for buildings, powered by two XGBoost models trained on the BDG-2 dataset (1,512 buildings).

## How to Run

Open two terminals from the `energy-platform/` folder.

### Terminal 1 — Backend

```bash
cd backend
source venv/bin/activate
arch -arm64 uvicorn main:app --reload --port 8000
```

### Terminal 2 — Frontend

```bash
cd frontend
npm run dev
```

Open **http://localhost:5173** in your browser.

---

## First-time Setup (only needed once)

### 1. Model files

Place both model files in their respective locations:

```
backend/model_a_xgb_calendar_demand_no_service_v2.json   ← Model A (planning)
backend/models/xgb_bdg2_no_location_light_v2.json        ← Model B (live forecast)
```

### 2. Python environment

```bash
cd backend
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

### 3. Frontend dependencies

```bash
cd frontend
npm install
```

### 4. Mapbox token

`frontend/.env` already contains the token. If you need to replace it:

```
VITE_MAPBOX_TOKEN=your_token_here
```

---

## Features

**Planning Tool (Model A)**
- Select any building location on the 3D map
- Predict energy demand for an hour, day, month, or full year
- Weather auto-fetched from Open-Meteo
- Cost estimation, solar analysis, AI recommendations

**Live Next-Hour Forecast (Model B)**
- Enter your last 3 meter readings (1h, 24h, 168h ago)
- Weather fetched automatically for your location
- Predicts next-hour kWh with confidence scoring
- Shows demand delta vs current reading

## API Endpoints

| Method | Path | Description |
|--------|------|-------------|
| POST | `/predict` | Model A — planning forecast |
| POST | `/api/forecast/live` | Model B — live next-hour forecast |
| GET | `/health` | Health check |
| GET | `/weather` | Weather summary for a date |
| GET | `/solar-potential` | Max installable PV capacity |
