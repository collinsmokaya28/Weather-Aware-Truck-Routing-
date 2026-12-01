# System Architecture

## End-to-End Request Flow

```text
React UI (Vite + Leaflet + Canvas)
   │
   │  POST /api/routes/analyze/
   ▼
Django REST Framework (routing/views.py)
   ├── 1. Geocoding (Nominatim primary -> Photon fallback -> direct lat,lng)
   ├── 2. OSRM Driving API (3 native alternatives or perpendicular via-detours)
   ├── 3. Geodesic Sampling (Haversine cumulative miles + proportional ETA)
   ├── 4. Unified Open-Meteo Batch (0.05 deg snapped cache, 50 coords/request)
   │      ├── Checkpoint weather at exact interpolated arrival ETA
   │      └── Corridor grid weather across 0..48h slider frames
   ├── 5. Risk & Load Engine (wind, rain, snow, >30k lb & >40k lb escalations)
   └── 6. 4-Tier Route Ranker (No Travel -> Severe mi -> High mi -> Avg Risk -> Duration)
```

---

## Engineering Decisions

### 1. Spatial Distance Conservation via Voronoi Checkpoint Spans
Instead of naively multiplying each checkpoint by a fixed interval (which overcounts short trailing segments), each checkpoint `i` at mile marker $d_i$ owns the span between midpoint boundaries:
- Origin (`i = 0`): $[0, (d_0 + d_1)/2]$
- Interior checkpoints: $[(d_{i-1} + d_i)/2, (d_i + d_{i+1})/2]$
- Destination (`i = k`): $[(d_{k-1} + d_k)/2, d_k]$

The sum of `segment_miles` across all checkpoints equals total route mileage cleanly for any route length and any `10 / 25 / 50` mile interval.

### 2. Upstream Fan-Out Reduction & Rate-Limit Resilience
- **Batched Weather Fetching**: Checkpoints across all 3 routes plus the corridor heatmap grid are snapped to `0.05°` (~3.5 miles), deduplicated, checked against Django `LocMemCache` (10-minute TTL), and fetched from Open-Meteo in batches of up to 50 coordinates per HTTP request.
- **Dual Geocoder Fallback**: Primary Nominatim lookups fall back transparently to Photon if shared cloud egress IPs encounter transient rate limits, with a 30-minute cache TTL.

### 3. Smooth 60fps Canvas Heatmap Rendering
Rather than recreating Leaflet DOM markers on every slider tick across `0..48` hours, `CorridorCanvasHeatmapLayer` attaches a single `<canvas>` inside Leaflet's `overlayPane` and redraws radial gradient corridor cells inside `requestAnimationFrame`. Moving the `0–48h` slider or toggling Play/Pause updates the canvas in place with zero DOM churn.

### 4. Stateless Serverless Deployment on Vercel
`vercel.json` builds `frontend/` into `frontend/dist` and routes `/api/*` requests to `api/index.py`, which exposes Django's WSGI application via `@vercel/python`. Django uses an in-memory SQLite configuration and `LocMemCache` so the backend runs cleanly in Vercel's read-only serverless filesystem.
