# SightLine

Driver-assistance and blind-spot telemetry **simulation** built with YOLOv8, ByteTrack, optical flow, and monocular relative depth. This is an educational computer-vision prototype, not a certified safety system: a single forward-facing camera cannot observe physical blind spots, so left/right zone telemetry is simulated from image-plane coordinates.

Coding-agent conventions are documented in [AGENTS.md](AGENTS.md).

## Architecture and data flow

```text
Webcam / uploaded MP4 / synthetic ADAS scenario
   -> FastAPI runner thread (resize, frame skip)
   -> YOLOv8 detection              cv/detector.py          (or deterministic demo scenario feed)
   -> ByteTrack IDs + history       cv/tracker.py           (tracks survive brief occlusion)
   -> Optical flow (LK + Farneback) cv/optical_flow.py
   -> Relative depth                cv/depth_estimation.py  (MiDaS-small + flat-road perspective)
   -> Risk score (0-100), TTC       cv/collision_risk.py
   -> Simulated left/right zones    cv/blind_spot.py
   -> Cooldown-gated alerts         services/alerts.py
   -> SQLite persistence + WebSocket /ws/state + MJPEG /api/stream
   -> React dashboard (video overlay, 2D spatial radar, motion table, analytics, PDF/CSV export)
```

## Setup and running locally

Requires Python 3.12 (with PyTorch) and Node.js 18+.

**Backend (`backend/`):**

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate          # Windows PowerShell: .\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
# Install CUDA or CPU PyTorch matching your environment, then:
python -m pip install -r requirements.txt
cp .env.example .env                # PowerShell: Copy-Item .env.example .env
uvicorn app.main:app --reload
```

Run backend tests from the repo root (configured via [pytest.ini](pytest.ini)):

```bash
pytest -q                           # unit/API tests under backend/tests/
```

**Frontend (`frontend/`):**

```bash
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173`. If upgrading from an earlier schema, remove `backend/road_safety.db` so SQLite recreates the current tables.

**Docker (uploaded videos only; webcam passthrough is simpler natively):**

```bash
docker compose up --build
```

## Detection and depth models

- **Road-adapted YOLOv8n (`backend/models/roadsafety-yolov8n.pt`)**: Default application detector initialized from 80-class COCO YOLOv8n and fine-tuned on two public CC BY 4.0 traffic datasets with labels mapped back to COCO IDs. Tracks `person`, `bicycle`, `car`, `motorcycle`, `bus`, `truck`, and `traffic light`.
- **MiDaS-small**: Downloaded via `torch.hub` on first run and cached locally. When unavailable offline, the backend falls back to flat-road perspective proximity and flags `depth: perspective` in the UI.

## Retraining the detector

`scripts/prepare_training_data.py` downloads two CC BY 4.0 Hugging Face datasets ([Road Objects Detection Dataset](https://huggingface.co/datasets/SobanHM/Road-Objects-Detection-Dataset) and [Roboflow 100 Road Traffic](https://huggingface.co/datasets/LibreYOLO/road-traffic)) into gitignored `datasets/raw/` and builds a merged YOLO dataset under `datasets/road_safety_mixed/` while retaining the 80-class COCO head. See [datasets/README.md](datasets/README.md) for attribution and class mappings.

```bash
cd backend
python -m scripts.prepare_training_data
python -m scripts.train_detector --epochs 8 --imgsz 416 --batch 2 --device 0
```

Training defaults (FP16, `imgsz=416`, `batch=2`, `workers=0`) target a 4 GB RTX 3050, copy the best weights to `backend/models/roadsafety-yolov8n.pt`, and write evaluation metrics to `backend/models/training_metrics.json`.

Current classroom checkpoint (8 epochs, 229 held-out test images): precision 70.5%, recall 37.8%, mAP@0.50 39.9%, mAP@0.50:0.95 26.4%. This is a small mixed-source adaptation run rather than a road-safety benchmark.

## Input clips

Video files are excluded from Git; upload any short forward-facing MP4 dashcam clip through the UI, or use the built-in synthetic ADAS scenarios. See [sample_videos/README.md](sample_videos/README.md) for clip attribution notes.

## Metric definitions and limits

- **Depth / proximity (`0..1`)**: Relative score averaging MiDaS inverse depth with a flat-road bounding-box bottom-edge heuristic (horizon assumed at 42% frame height); never metric distance.
- **Motion classification**: Approaching/receding inferred from bounding-box growth and Lucas-Kanade feature expansion; lateral/stationary from translation. Host vehicle ego-motion is not compensated.
- **Time-to-collision (TTC)**: `1 / growth_rate_per_second`, assuming constant closing velocity.
- **Risk score (`0..100`)**: Weighted sum of proximity (35), approach rate (25), TTC (25), and in-path position (15), attenuated for receding or stationary objects. Thresholds can be adjusted live in the UI.

## Configuration (`backend/.env`)

- `CONF_THRESHOLD`, `FRAME_WIDTH`, `FRAME_SKIP` (set to `2` or `3` on lower-power CPUs), `LOST_TRACK_BUFFER`, `TRACK_MIN_HITS`.
- Alert thresholds, cooldowns, blind-spot zone widths, and overlay modes (detection / optical flow / depth) update live from the dashboard.

## API summary

`POST /api/videos` · `POST /api/analysis/start|demo|stop|pause|resume` · `GET /api/analysis/demos|state` · `GET /api/stream` · `WS /ws/state` · `GET /api/alerts` · `GET /api/detections?session_id=<id>&limit=100&offset=0` · `PATCH /api/alerts/{id}/ack` · `GET /api/analytics` · `GET /api/sessions` · `DELETE /api/sessions/{id}` · `GET /api/sessions/{id}/report.pdf|report.json|export.csv` · `GET|PUT /api/settings`

Interactive OpenAPI schema is served at `http://localhost:8000/docs`.
