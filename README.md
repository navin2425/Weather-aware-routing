# Weather-Aware Truck Routing

## 1. Project Overview
**Weather-Aware Truck Routing** is a production-oriented full-stack web application built with **React + TypeScript** and **Django + Django REST Framework**. It helps commercial truck drivers and dispatchers compare up to 3 real driving route alternatives between an origin and destination by evaluating **ETA-aligned hourly weather forecasts**, **commercial truck load wind rules**, **lexicographic safety ranking**, and a **0–48 hour interactive weather risk corridor heatmap**.

All routing, checkpoint interpolation, weather lookup, load risk adjustments, and route ranking calculations are executed authoritatively on the Django backend. The React frontend focuses on clean interaction, Mapbox GL visualization, and accessible risk inspection.

---

## 2. Architecture

```text
+-----------------------+        POST /api/routes/analyze/        +-------------------------------+
|  React + Vite Client  | --------------------------------------> |   Django + DRF Backend API    |
|  - RouteForm          |                                         |   - RouteAnalyzeSerializer    |
|  - RouteMap (Mapbox)  | <-------------------------------------- |   - analyze_truck_routes()    |
|  - RouteComparison    |     JSON (routes, checkpoints, heatmap) +-------------------------------+
|  - CheckpointTable    |                                             |             |             |
+-----------------------+                                             v             v             v
                                                             Mapbox Geocoding  Mapbox Dir.   Open-Meteo
                                                               (v5 places)    (v5 driving)   (hourly API)
```

### Design Principles
- **Backend as Single Source of Truth**: Risk scoring, load rules, and route recommendations are never computed on the client.
- **No Fabricated Data**: If Mapbox returns only 1 or 2 routes, only those routes are shown with an explicit notice. If Open-Meteo lacks forecast coverage for the selected departure date, the API returns a clear error instead of substituting current weather.
- **Performance & Caching**: Nearby weather coordinates (`0.01°` grid ~ 1.1 km) are deduplicated and batched into multi-location Open-Meteo requests (up to 50 coordinates per call) and cached via Django's cache backend. On the frontend, dragging the 0–48 hour heatmap slider recomputes only the memoized GeoJSON point array without recreating the Mapbox instance or route layers.

---

## 3. Tech Stack

| Layer | Technologies |
| --- | --- |
| **Frontend** | React 18, TypeScript, Vite, Tailwind CSS v4, Mapbox GL JS (`react-map-gl`), Recharts, Axios, TanStack React Query, Lucide Icons, Vitest + Testing Library |
| **Backend** | Python 3.12, Django 5.1, Django REST Framework, `httpx`, `django-cors-headers`, `python-dotenv`, WhiteNoise, Gunicorn, `pytest` + `pytest-django` |
| **External APIs** | Mapbox Geocoding API v5, Mapbox Directions API v5, Open-Meteo Hourly Forecast API |
| **Deployment** | Vercel (Frontend), Render (Backend) |

---

## 4. External APIs
1. **Mapbox Geocoding API v5** (`https://api.mapbox.com/geocoding/v5/mapbox.places/{query}.json`)
   - Converts user-entered origin and destination strings into `[longitude, latitude]` coordinates and resolved place names.
2. **Mapbox Directions API v5** (`https://api.mapbox.com/directions/v5/mapbox/driving/{coords}`)
   - Requests `alternatives=true`, `overview=full`, `geometries=geojson`, `annotations=distance,duration`, `steps=true`.
   - Converts returned meters to statute miles (`meters / 1609.344`) and seconds to minutes (`seconds / 60`).
3. **Open-Meteo Forecast API** (`https://api.open-meteo.com/v1/forecast`)
   - Fetches hourly `wind_speed_10m` (km/h → mph), `precipitation` (mm/hr → in/hr), and `snowfall` (cm/hr → in/hr) in UTC.

---

## 5. Environment Variables

Create `backend/.env` and `frontend/.env` from the provided `.env.example` files (never commit `.env` files).

### Backend (`backend/.env`)
| Variable | Required | Default / Example | Purpose |
| --- | --- | --- | --- |
| `DJANGO_SECRET_KEY` | Yes | `replace-with-random-key` | Django cryptographic secret |
| `DJANGO_DEBUG` | No | `True` (set `False` in prod) | Debug mode |
| `DJANGO_ALLOWED_HOSTS` | No | `localhost,127.0.0.1` | Comma-separated host allowlist |
| `CORS_ALLOWED_ORIGINS` | Yes | `http://localhost:5173` | Allowed frontend origins |
| `MAPBOX_ACCESS_TOKEN` | Yes | `pk....` | Mapbox server token for Geocoding & Directions |
| `OPEN_METEO_BASE_URL` | No | `https://api.open-meteo.com/v1/forecast` | Open-Meteo endpoint |

### Frontend (`frontend/.env`)
| Variable | Required | Default / Example | Purpose |
| --- | --- | --- | --- |
| `VITE_API_BASE_URL` | Yes | `http://localhost:8000` | Django backend base URL |
| `VITE_MAPBOX_ACCESS_TOKEN` | Yes | `pk....` | Mapbox GL JS map rendering token |

---

## 6. Local Setup

```powershell
# 1. Clone repository and navigate to project root
cd "d:\fullstack navin"

# 2. Backend virtual environment and dependencies
python -m venv backend\.venv
backend\.venv\Scripts\pip.exe install -r backend\requirements.txt

# 3. Copy environment templates and insert your Mapbox token
Copy-Item backend\.env.example backend\.env
Copy-Item frontend\.env.example frontend\.env

# 4. Initialize SQLite database (for Django sessions/admin if needed)
cd backend
.venv\Scripts\python.exe manage.py migrate

# 5. Install frontend dependencies
cd ..\frontend
npm install
```

---

## 7. Running Frontend

```powershell
cd frontend
npm run dev
```
The Vite dev server runs at `http://localhost:5173`.

---

## 8. Running Backend

```powershell
cd backend
.venv\Scripts\python.exe manage.py runserver 8000
```
The Django API runs at `http://localhost:8000`.

---

## 9. API Endpoints

### `GET /api/health/`
Returns service readiness:
```json
{
  "status": "ok"
}
```

### `POST /api/routes/analyze/`
Analyzes up to 3 routes, generates ETA-based checkpoints, applies weather and load risk rules, ranks routes, and builds the 0–48 hour corridor heatmap.

**Request:**
```json
{
  "origin": "Chicago, IL",
  "destination": "Des Moines, IA",
  "departure_datetime": "2026-12-16T10:00:00Z",
  "load_weight_lbs": 42000,
  "checkpoint_interval_miles": 25
}
```

**Success Response (`200 OK`):**
```json
{
  "request": { ... },
  "recommended_route_id": "route-1",
  "recommendation_reason": "Recommended because it has the fewest severe-risk miles, followed by fewer high-risk miles and lower average risk.",
  "routes": [ ... ],
  "heatmap": {
    "label": "Forecast weather risk corridor",
    "base_datetime": "2026-12-16T10:00:00+00:00",
    "max_hour_offset": 48,
    "available_hours": 49,
    "points": [ ... ]
  },
  "metadata": {
    "routes_returned": 3,
    "routes_requested": 3,
    "fewer_alternatives_notice": null,
    "segment_attribution_method": "voronoi_midpoint",
    "weather_provider": "Open-Meteo",
    "routing_provider": "Mapbox Directions"
  }
}
```

**Structured Error Response (`4xx` / `5xx`):**
```json
{
  "error": {
    "code": "FORECAST_OUT_OF_RANGE",
    "message": "Weather forecast is not available for the selected departure date."
  }
}
```

---

## 10. Risk Calculation Methodology

Normalized risk scale: `Low = 1`, `Moderate = 2`, `High = 3`, `Severe = 4`, `No Travel = 5`.

### Boundary Interpretation (Deterministic Half-Open / Exact Intervals)
All comparisons are gap-free for floating-point measurements:

| Factor | Low (1) | Moderate (2) | High (3) | Severe (4) | No Travel (5) |
| --- | --- | --- | --- | --- | --- |
| **Wind (mph)** | `< 25` | `25 <= w < 35` *(25–34)* | `35 <= w < 45` *(35–44)* | `45 <= w < 55` *(45–54)* | `>= 55` |
| **Rain (in/hr)** | `< 0.10` | `0.10 <= r <= 0.25` | `0.25 < r <= 0.50` | `0.50 < r <= 1.00` | `> 1.00` |
| **Snow (in/hr)** | `< 0.5` | `0.5 <= s <= 1.0` | `1.0 < s <= 2.0` | `2.0 < s <= 3.0` | `> 3.0` |

*Wind Note*: Half-open intervals (`[25, 35)`, `[35, 45)`, `[45, 55)`, `[55, ∞)`) ensure decimal speeds such as `34.6 mph` map deterministically to `Moderate` (25–34 mph tier) without falling into gaps.

### Combined Base Weather Severity
```text
weather_risk = max(wind_risk, rain_risk, snow_risk)
```

---

## 11. Load Rules
Implemented exclusively in `backend/routing/services/risk.py` (`apply_load_rules`) and executed **after** base `weather_risk` is determined:
1. **Wind `>= 55 mph`** → `No Travel (5)` for any load (`"Wind >= 55 mph"`).
2. **Wind `45–54 mph` (`45 <= w < 55`) AND `load_weight_lbs > 30,000`** → `No Travel (5)` (`"Wind 45–54 mph with load > 30,000 lb"`).
3. **Wind `35–44 mph` (`35 <= w < 45`) AND `load_weight_lbs > 40,000`** → `Severe (4)` (`"Wind 35–44 mph with load > 40,000 lb"`), while never downgrading higher rain/snow severity.
4. For lower loads, the weather-based severity is preserved (`final_risk = max(weather_risk, load_adjusted_risk)`).

---

## 12. Route Recommendation Algorithm
Routes are ranked lexicographically in `backend/routing/services/ranking.py` (`route_rank_key`):
1. Fewest `No Travel` miles (ensures impassable corridors never outrank passable routes)
2. Fewest `Severe` miles
3. Fewest `High` miles
4. Lowest average checkpoint risk score (unrounded exact mean)
5. Shortest total travel time (minutes) as final tie-breaker

### Segment Mileage Attribution Approximation
Because weather risk is evaluated at discrete checkpoints along each route (`d_0 = 0, d_1, ..., d_k = total_distance`), each checkpoint `i` is attributed its surrounding **Voronoi midpoint corridor segment**:
- Origin (`i = 0`): `[0, (d_0 + d_1) / 2]`
- Intermediate (`0 < i < k`): `[(d_{i-1} + d_i) / 2, (d_i + d_{i+1}) / 2]`
- Destination (`i = k`): `[(d_{k-1} + d_k) / 2, total_distance]`

This guarantees `miles_low + miles_moderate + miles_high + miles_severe + miles_no_travel == total_distance_miles` for every route.

---

## 13. Checkpoint Methodology
Implemented in `backend/routing/services/checkpoints.py`:
- Uses the actual `GeoJSON LineString` coordinates from Mapbox Directions.
- Uses Mapbox `legs[].annotation.distance` and `legs[].annotation.duration` when aligned 1:1 with geometry vertices (reflecting realistic highway vs local speeds), with a Haversine cumulative distance + proportional travel time fallback.
- Places checkpoints at `0`, multiples of `10 / 25 / 50` miles strictly before the tail gap, and `total_distance_miles` (destination).
- Computes `ETA = departure_datetime + elapsed_travel_duration`.

---

## 14. Weather Forecast Methodology
Implemented in `backend/routing/services/weather.py`:
- Requests hourly `wind_speed_10m`, `precipitation`, and `snowfall` in UTC (`forecast_days=9`).
- Converts units explicitly (`km/h -> mph`, `mm -> in/hr`, `cm -> in/hr`).
- Selects the hourly forecast entry closest to each checkpoint's exact ETA.
- Validates that `departure_datetime` and every checkpoint ETA lie within Open-Meteo's returned forecast window; otherwise returns `FORECAST_OUT_OF_RANGE`: `"Weather forecast is not available for the selected departure date."`

---

## 15. Heatmap Methodology
Implemented in `backend/routing/services/heatmap.py` and rendered in `frontend/src/components/RouteMap.tsx`:
- Samples corridor points every ~8 miles along each returned route geometry.
- Computes load-adjusted risk (`1..5`) for each hour offset `0..48` starting at `departure_datetime` using the already-cached Open-Meteo hourly arrays (zero additional API calls).
- Rendered via a Mapbox GL `heatmap` layer clearly labeled **"Forecast weather risk corridor"** with an explicit notice that values represent modeled corridor interpolation rather than roadside sensors.

---

## 16. Testing

### Backend (`pytest`)
```powershell
cd backend
.venv\Scripts\pytest.exe -v
```
Covers all wind/rain/snow thresholds, load rules, combined severity, Voronoi segment sums, lexicographic ranking tie-breakers, ETA calculation, unit conversions, out-of-range forecast errors, and DRF endpoint integration tests.

### Frontend (`vitest`)
```powershell
cd frontend
npm test
npm run build
```

---

## 17. Deployment

### Backend on Render
- Connect repository to Render using the root `render.yaml` Blueprint (or create a Web Service with `rootDir: backend`, build command `./build.sh`, start command `gunicorn config.wsgi:application --bind 0.0.0.0:$PORT --workers 2 --timeout 60`).
- Set environment variables in Render Dashboard: `MAPBOX_ACCESS_TOKEN`, `CORS_ALLOWED_ORIGINS` (your Vercel URL), `DJANGO_DEBUG=False`, `DJANGO_ALLOWED_HOSTS`.

### Frontend on Vercel
- Import repository in Vercel with Root Directory set to `frontend` (uses `frontend/vercel.json`).
- Set Environment Variables in Vercel:
  - `VITE_API_BASE_URL=https://<your-render-service>.onrender.com`
  - `VITE_MAPBOX_ACCESS_TOKEN=<your-mapbox-token>`

---

## 18. Known Limitations
- **Forecast Horizon**: Open-Meteo provides hourly forecasts up to ~7–9 days ahead (no historical archive lookup for past dates). Departure dates outside the returned forecast window return an explicit validation error.
- **Mapbox Alternative Count**: Mapbox Directions returns up to 3 alternatives depending on corridor road topology; remote corridors may return only 1 or 2 routes.
- **Precipitation Partitioning**: Open-Meteo's `precipitation` variable represents total liquid-equivalent precipitation (mm/hr), and `snowfall` represents snow accumulation (cm/hr). Both are evaluated against the assessment thresholds independently.
- **Cache Scope**: Default cache uses Django's `LocMemCache` per worker process (sufficient for single-instance assessment deployments; switchable to Redis for multi-worker scaling).

---

## 19. Assessment Requirement → Implementation

| Assessment Requirement | Implementation |
| --- | --- |
| Origin, destination, departure date/time, load weight, 10/25/50 mi interval | `frontend/src/components/RouteForm.tsx`, `backend/routing/serializers.py` |
| Mapbox Geocoding API & error handling | `backend/routing/services/geocoding.py` |
| Mapbox Directions up to 3 routes, meters→miles, seconds→minutes | `backend/routing/services/directions.py` |
| Fewer than 3 routes notice (no fabrication) | `backend/routing/services/analyze.py`, `frontend/src/components/RouteComparisonPanel.tsx` |
| Checkpoints along actual route geometry & ETA from elapsed travel time | `backend/routing/services/checkpoints.py` |
| Open-Meteo hourly `wind_speed_10m`, `precipitation`, `snowfall` at checkpoint ETA + caching/batching | `backend/routing/services/weather.py` |
| Forecast date out-of-window error | `backend/routing/services/weather.py` (`lookup_weather_at_eta`) |
| Exact wind/rain/snow thresholds & truck load rules | `backend/routing/services/risk.py` |
| Route summary & lexicographic ranking | `backend/routing/services/ranking.py` |
| Interactive Mapbox map, route selection, checkpoint popups, `fitBounds` | `frontend/src/components/RouteMap.tsx` |
| 0–48 hour weather heatmap slider & corridor legend | `backend/routing/services/heatmap.py`, `frontend/src/components/RouteMap.tsx` |
| Sortable/filterable checkpoint table with High+/Severe/No Travel filters & map focus | `frontend/src/components/CheckpointTable.tsx` |
| `POST /api/routes/analyze/` & `GET /api/health/` with structured errors | `backend/routing/views.py`, `backend/routing/exceptions.py` |
| Automated unit & API tests | `backend/routing/tests/*.py`, `frontend/src/components/__tests__/Dashboard.test.tsx` |
| Deployment configuration (Render + Vercel) | `render.yaml`, `backend/build.sh`, `frontend/vercel.json` |
