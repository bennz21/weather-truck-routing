# Weather-Aware Truck Routing

A full-stack **Weather-Aware Truck Routing** web application built with **React (Vite + TypeScript + Tailwind CSS + MapLibre GL JS)** and **Django (Django REST Framework)** that helps truck drivers evaluate up to 3 route alternatives using 48-hour hourly weather forecasts, checkpoint risk scoring, and load-weight rules.

---

## Architecture Overview

```
weather-truck-routing/
├── backend/
│   ├── config/              # Django settings, CORS, LocMemCache, root URLs
│   ├── routing/
│   │   ├── services/        # Clean domain/API layer
│   │   │   ├── geocoding.py      # Photon + Nominatim fallback autocomplete (30m cache)
│   │   │   ├── routing.py        # OSRM driving routes with alternatives=3 (15m cache)
│   │   │   ├── checkpoints.py    # 10 / 25 / 50 mi sampling, ETA & Voronoi segment miles
│   │   │   ├── weather.py        # Batched Open-Meteo /v1/forecast (20m cache, cm->in snow)
│   │   │   ├── risk.py           # Exact Wind/Rain/Snow thresholds + Load Weight rules
│   │   │   ├── recommendation.py # Strict 5-step priority route ranking
│   │   │   └── heatmap.py        # 48h corridor grid weather payload
│   │   ├── serializers.py   # DRF request validation (48h window, interval, load weight)
│   │   ├── views.py         # /api/health/, /api/geocode/, /api/routes/plan/
│   │   ├── urls.py
│   │   └── tests.py         # 18 unit & API tests
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── api/client.ts    # Typed API client
│   │   ├── components/
│   │   │   ├── LocationAutocomplete.tsx
│   │   │   ├── TripForm.tsx
│   │   │   ├── RouteSummaryCard.tsx
│   │   │   ├── RoutingMap.tsx           # MapLibre GL JS + WebGL heatmap + popups
│   │   │   └── WeatherHeatmapControls.tsx # 0-48h slider, Play/Pause, Legend
│   │   ├── types/routing.ts
│   │   ├── utils/riskColors.ts
│   │   └── App.tsx
│   └── package.json
└── .env.example
```

---

## External API Choices (No API Keys Required)

- **Geocoding:** [Photon](https://photon.komoot.io/) for fast autocomplete with automatic fallback to [Nominatim](https://nominatim.openstreetmap.org/), cached on the Django backend.
- **Routing:** [OSRM](https://router.project-osrm.org/) (`alternatives=3`, `overview=full`, `geometries=geojson`) for up to 3 driving route alternatives.
- **Weather:** [Open-Meteo](https://open-meteo.com/) (`/v1/forecast`, `wind_speed_unit=mph`, `precipitation_unit=inch`) batched in chunks of up to 50 coordinates and cached in `LocMemCache`. Snowfall (`cm/hr`) is converted to `in/hr` (`snowfall / 2.54`).
- **Map Tiles:** [OpenFreeMap](https://openfreemap.org/) vector style (`positron`) rendered with **MapLibre GL JS** WebGL.

---

## Risk Classification & Load Rules

Each checkpoint is classified into **Low (0)**, **Moderate (1)**, **High (2)**, **Severe (3)**, or **No Travel (4)** by taking the highest risk across Wind, Rain, and Snow:

| Metric | Low (0) | Moderate (1) | High (2) | Severe (3) | No Travel (4) |
| --- | --- | --- | --- | --- | --- |
| **Wind (mph)** | `< 25` | `25 – 34` | `35 – 44` | `45 – 54` | `>= 55` |
| **Rain (in/hr)** | `< 0.10` | `0.10 – 0.25` | `0.25 – 0.50` | `0.50 – 1.00` | `> 1.00` |
| **Snow (in/hr)** | `< 0.5` | `0.5 – 1.0` | `1.0 – 2.0` | `2.0 – 3.0` | `> 3.0` |

**Load Rules (applied on top of Wind + Load Weight):**
- `wind >= 55 mph` → **No Travel** (any load)
- `45 <= wind < 55 mph` AND `load_weight > 30,000 lb` → **No Travel**
- `35 <= wind < 44.99 mph` AND `load_weight > 40,000 lb` → **Severe** (upgraded if `< Severe`)

**Route Recommendation Priority:**
1. Avoid `No Travel` miles if any route without `No Travel` exists (warns clearly if all routes have `No Travel` segments)
2. Fewest **Severe** miles
3. Fewest **High** miles
4. Lowest distance-weighted **average risk**
5. Shortest **travel time**

---

## Local Setup

### 1. Backend (Django + DRF)

```bash
cd backend
# Activate virtual environment (Windows PowerShell)
.\venv\Scripts\Activate.ps1
# Or create one: python -m venv venv && .\venv\Scripts\Activate.ps1
pip install -r requirements.txt
python manage.py migrate
python manage.py runserver
```

The API will run at `http://127.0.0.1:8000`.

### 2. Frontend (React + Vite)

```bash
cd frontend
npm install
npm run dev
```

The app will open at `http://localhost:5173`. Copy `.env.example` to `.env` if you need to customize `VITE_API_BASE_URL` or Django CORS/hosts.

---

## Running Tests & Verification

**Backend (Django):**
```bash
cd backend
python manage.py check
python manage.py test routing -v 2
```

**Frontend (TypeScript + Vite + Oxlint):**
```bash
cd frontend
npm run lint
npm run build
```

---

## Deploying to Render

This repository includes a [`render.yaml`](./render.yaml) Render Blueprint that provisions both services:
1. **`weather-truck-routing-api`** — Django + Gunicorn + WhiteNoise web service (`/api/health/` health check, `DJANGO_DEBUG=False`, auto-generated `DJANGO_SECRET_KEY`, and automatic `RENDER_EXTERNAL_HOSTNAME` / `FRONTEND_HOST` CORS wiring).
2. **`weather-truck-routing-web`** — Vite static site (`npm ci && npm run build`, `dist` publish directory, SPA rewrite, and automatic `VITE_API_BASE_URL` pointing to the API service).

To deploy:
1. Push this repository to GitHub.
2. In the [Render Dashboard](https://dashboard.render.com/), click **New + → Blueprint**, connect `bennz21/weather-truck-routing`, and click **Apply**.
