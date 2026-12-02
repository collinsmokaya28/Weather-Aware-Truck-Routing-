# Weather-Aware Truck Routing

**Live Application:** https://weather-aware-truck-routing-gold-iota.vercel.app

A full-stack **React + Django** dispatch application that evaluates **3 drivable truck corridors** between an origin and destination, samples forecast weather along each route at the truck's **estimated arrival time (ETA)** every **10 / 25 / 50 miles**, applies **weather and cargo-load risk rules**, recommends the safest corridor, and renders an interactive **Leaflet map** with a **0–48 hour corridor weather heatmap slider**.

---

## Key Capabilities

- **3 Comparable Truck Routes**: Fetches up to 3 native OSRM driving routes and falls back to perpendicular corridor via-points when OSRM returns fewer than 3 alternatives, summarizing primary highway corridors (`I 80`, `I 70`, `I 76`, etc.).
- **ETA-Synchronized Checkpoint Sampling (10 / 25 / 50 mi)**: Computes cumulative Haversine mileage along each route polyline, interpolates `(lat, lng)` coordinates at exact mile intervals, and projects each checkpoint's arrival timestamp proportionally from departure time and route duration.
- **Batched Forecast Fetching & Temporal Interpolation**: Queries Open-Meteo in batched multi-coordinate requests (imperial units: `mph`, `in/hr`) and linearly interpolates wind speed, gusts, rain, and snowfall to each checkpoint's exact arrival minute.
- **Weather & Load-Weight Risk Engine**: Classifies every checkpoint against wind, rain, snow, and cargo weight escalation rules, attributing Voronoi segment distances so risk miles sum accurately to total route mileage.
- **4-Tier Route Recommendation**: Ranks corridors by avoiding `No Travel` exposure, then minimizing `Severe` miles, `High` miles, average risk score, and travel duration.
- **60fps Canvas Corridor Heatmap + 0–48h Forecast Slider**: Custom Leaflet HTML5 `<canvas>` overlay renders precomputed hourly corridor snapshots across `0..48h` with instant scrubbing, Play/Pause animation, and `Combined Risk / Wind / Rain / Snow` layer toggles.

---

## Risk & Load Rules

### Checkpoint Thresholds

| Condition | Low | Moderate | High | Severe | No Travel |
|---|---|---|---|---|---|
| **Wind (mph)** | `< 25` | `25–34.9` | `35–44.9` | `45–54.9` | `>= 55` |
| **Rain (in/hr)** | `< 0.10` | `0.10–0.24` | `0.25–0.49` | `0.50–1.00` | `> 1.00` |
| **Snow (in/hr)** | `< 0.50` | `0.50–0.99` | `1.00–1.99` | `2.00–3.00` | `> 3.00` |

### Load-Weight Escalations

- **Wind >= 55 mph** -> `No Travel` for any load
- **Wind 45–54 mph + Load > 30,000 lb** -> escalated to `No Travel`
- **Wind 35–44 mph + Load > 40,000 lb** -> escalated to `Severe`

### Route Recommendation Priority

1. Avoid `No Travel` segments (`no_travel_miles = 0`)
2. Fewest `Severe` miles
3. Fewest `High` miles
4. Lowest distance-weighted average risk score
5. Shortest travel duration

---

## Project Structure

```text
weather-aware-truck-routing/
├── api/
│   └── index.py                  # Vercel Python WSGI handler
├── backend/
│   ├── manage.py
│   ├── config/                   # Django 5 settings, URLs, WSGI
│   └── routing/
│       ├── serializers.py        # Request validation
│       ├── views.py              # /api/health/, /api/geocode/, /api/routes/analyze/
│       ├── services/
│       │   ├── geocoding.py      # Nominatim + Photon fallback + coordinate parser
│       │   ├── osrm.py           # 3-route OSRM client & corridor via-point fallback
│       │   ├── sampling.py       # Haversine distance & ETA checkpoint interpolation
│       │   ├── weather.py        # Batched Open-Meteo client & temporal interpolation
│       │   ├── risk.py           # Weather threshold & load-weight escalation engine
│       │   ├── recommender.py    # Segment aggregation & 4-tier route ranking
│       │   └── corridor.py       # 0-48h corridor heatmap grid builder
│       └── tests/                # Unit & API contract tests
├── frontend/
│   ├── package.json
│   ├── vite.config.ts
│   └── src/
│       ├── api/routingClient.ts
│       ├── types/routing.ts
│       ├── utils/riskStyles.ts
│       └── components/
│           ├── TripPlannerForm.tsx
│           ├── RouteComparisonCards.tsx
│           ├── CheckpointTable.tsx
│           ├── RouteMap.tsx
│           ├── CanvasHeatmapLayer.ts
│           └── ForecastSlider.tsx
├── docs/
│   └── ARCHITECTURE.md
├── requirements.txt
└── vercel.json
```

---

## Local Development & Testing

### Backend (Django 5 + DRF)

```bash
cd backend
python -m venv .venv
# Windows: .venv\Scripts\activate  |  macOS/Linux: source .venv/bin/activate
pip install -r ../requirements.txt
python manage.py test routing -v 2
python manage.py runserver 8000
```

### Frontend (React + Vite + TypeScript + Leaflet)

```bash
cd frontend
npm install
npm run dev
```

Vite proxies `/api/*` requests to `http://127.0.0.1:8000` during local development.

---

## API Reference

| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/api/health/` | Service health check |
| `GET` | `/api/geocode/?q=<query>` | Location autocomplete suggestions |
| `POST` | `/api/routes/analyze/` | Analyze 3 routes, checkpoints, risk, recommendation, and 48h heatmap |

### `POST /api/routes/analyze/` Request Body

```json
{
  "origin": "Chicago, IL",
  "destination": "Denver, CO",
  "departure_time": "2026-12-02T12:00:00Z",
  "load_weight_lbs": 42000,
  "checkpoint_interval_miles": 25
}
```

