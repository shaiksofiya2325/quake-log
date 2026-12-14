# quake-log

Automated seismic telemetry logger using GitHub Actions, zero-dependency Python, bounding-box geocoding cache, and IST (`Asia/Kolkata`) CSV commits.

## How to Run
1. Go to **Actions -> Seismic Activity Snapshot Logger -> Run workflow**.
2. Enter **state_input** (for example `Andhra Pradesh, India`, `California, United States`, or `Bavaria, Germany`).
3. Set **days_back** (default `30`; increase to `90` or `180` for low-seismicity regions).
4. Inspect the new bot commit updating `quakes_log.csv` and `state_bbox_cache.json`.
