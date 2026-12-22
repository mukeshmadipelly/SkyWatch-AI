# SkyeWatch — Drone Security Analyst

A full-stack Drone Security Analyst prototype built for the **Atlas Logistics Hub (`ATLAS-01`)** monitoring scenario. It ingests asynchronous drone telemetry and video frames (simulated or offline-preprocessed recorded MP4 clips), indexes every frame in SQLite, evaluates a deterministic 17-rule policy engine (`atlas-policy-v1`), surfaces actionable incidents with full evidence chains, and pairs it with a hardened read-only AI analyst.

> **Core design principle:** Store what was *observed* separately from what the system *concluded*. Deterministic code computes counts, durations, crossings, and critical alerts. The LLM helps operators investigate committed records and summarize activity — never as the only path to an alert.

---

## Key Features

- **17 Deterministic Security, Safety & Health Rules (`atlas-policy-v1`)**
  - **Suspicious:** `S01` after-hours gate dwell (≥ 90 s), `S03` repeat verified vehicle entry (≥ 3 in 2 h), `S04` unverified restricted-zone presence, `S05` after-hours vehicle entry, `S06` visitor overstay (past 15-min grace), `S09` out-of-scope restricted entry, `S10` perimeter wall/fence jump.
  - **Hazardous & Emergency:** `H01` exit-lane obstruction (≥ 15 s), `H04` drone dock pad obstacle, `H05` unattended bag/package (≥ 10 s), `E01` flame-like cue, `E02` smoke-like cue, `E03` weapon-like object detected (`knife`, `crowbar`, `blade`).
  - **Operational:** `O01` low battery (< 20%), `O02` critical battery (< 10%), `O03` telemetry outage (> 10 s), `O04` video feed outage (> 5 s).
- **9 Launchable Scenarios (via Scenario Lab)**
  - `warehouse_day`: 24-hour showcase patrol.
  - `warehouse_week`: **7-day multi-scenario week** spanning routine ops, repeat trucks with make/model/cargo, wall jump, weapon, unattended bag, fire/smoke, and link outages.
  - `recorded_gate_demo` & `recorded_perimeter_crime`: **H.264 MP4 recorded replay** with HTTP `206` Range seeking, toggleable SVG bounding-box overlays, and explicit *offline-preprocessed* disclosure.
  - Targeted labs: `gate_wait`, `vehicle_visits`, `service_visit`, `safety`, `drone_health`.
- **Frame-by-Frame SQLite Index & Evidence Explorer**
  - Every frame (including empty frames) is indexed with UTC/IST timestamps, non-future telemetry association (`valid` ≤ 2 s, `stale` > 2 s, `missing`), and switchable **Frames / Events / Entries** views.
- **Daily / Weekly Reports & Simulated Notifications**
  - Grouped daily/weekly security report with vehicle make/model/cargo highlights, cited frame IDs, and one-click Markdown (`.md`) export.
  - Live dashboard toast notifications + **Alerts outbox** (`dashboard_toast`, `simulated_email`, `simulated_sms` — clearly labeled simulated; no real SMS/email sent).
- **Hardened Read-Only AI Analyst**
  - Works offline in deterministic `template` mode or live in `ai` mode via any OpenAI-compatible endpoint (default: `https://api.experientiallabs.ai/v1`, model `gpt-6-luna`) or optional `GEMINI_API_KEY`.
  - Input guard blocks prompt injections, secret/env extraction, SQL injection, cross-session probes, and write attempts before touching the DB or LLM. Output redaction strips key-like tokens.
- **Single-Origin Operator Console**
  - Dark-navy React/TypeScript/Tailwind console served by FastAPI. Select a zone on the Z01–Z09 schematic or in the zone list to inspect its records. Review incident evidence in a keyboard-accessible drawer with conflict-safe acknowledgement (`409` on stale escalation).
  - Explore Frames, Events, Entries and Tracks, page through matches, and filter by site time (IST). An active incident and an unreviewed alert are separate states.

---

## Architecture

```text
Simulated Source / Offline Video Manifest (M02)
        │
        ▼
Observation Adapter & Non-Future Telemetry Joiner (M03)
        │
        ▼
Track Continuity, Gate Crossings & Access Context (M04)
        │
        ▼
Deterministic Policy Engine — atlas-policy-v1 (M05)
        │
        ▼
Atomic SQLite WAL Storage & Checkpoints (M06)
        ├──► SSE Revision Hub ──► React Operator Console (M10)
        └──► Run-Scoped Query & Evidence Service (M08)
                    ├──► FastAPI /api/v1 & HTTP Range Media (M09)
                    └──► Hardened Read-Only AI Analyst (M11)
```

- **Backend:** Python 3.12, FastAPI, Pydantic, SQLite (WAL + foreign keys), `httpx`.
- **Frontend:** React 18, TypeScript, Vite, Tailwind CSS, `lucide-react`.
- **Serving image:** Lightweight CPU-only Docker container (`Dockerfile`) with **no** OpenCV, PyTorch, or FFmpeg required at runtime.

---

## Local Development

### 1. Backend & built UI (single origin)

```bash
cd backend
python -m pip install -r requirements.txt
cp .env.example .env   # Optional: set EXPLABS_API_KEY for live LLM answers
```

Build the frontend once:

```bash
cd ../frontend
npm ci
npm run build
```

Start FastAPI (serves both `/api/v1` and the built React SPA):

```bash
cd ..
# PowerShell
$env:PYTHONPATH="backend"; python -m uvicorn sentinel.api:app --host 127.0.0.1 --port 8000

# macOS / Linux
PYTHONPATH=backend uvicorn sentinel.api:app --host 127.0.0.1 --port 8000
```

Open **http://127.0.0.1:8000**.

### 2. Optional Vite hot-reload dev server

```bash
cd frontend
npm run dev
```

Runs on `http://localhost:5173` and proxies `/api` and `/health` to port `8000`.

### 3. Run tests

```bash
# PowerShell
$env:PYTHONPATH="backend"; python -m pytest backend/tests/test_sentinel.py -v

# macOS / Linux
PYTHONPATH=backend pytest backend/tests/test_sentinel.py -v
```

The 17 tests include telemetry joining, short gaps, alerts and escalation, review persistence, historical search, retry after a failed write, recorded media, reports and session isolation. The suite clears model credentials for each test.

Run the six synthetic report comparisons with `PYTHONPATH` set to `backend` as above.

```bash
python backend/scripts/compare_patrols.py
```

This uses an isolated temporary SQLite database. It prints paired results for continuous versus interrupted gate dwell, a visit with and without check-in, and repeat entries by the same versus different verified assets.

---

## Using Your Own Recorded MP4 Clip (Offline Preprocessing)

To swap in a real local `.mp4` before deploying:

```bash
python backend/scripts/preprocess_video.py path/to/your_clip.mp4 --asset-id my_clip --sample-hz 1
```

Copy `your_clip.mp4` into `backend/media/my_clip.mp4` alongside the generated `my_clip.manifest.json`. It uses OpenCV (and optional local `ultralytics` YOLO if installed) offline — keeping the production container lightweight.

---

## Environment Variables

| Variable | Required | Default | Description |
| --- | --- | --- | --- |
| `EXPLABS_API_KEY` | No | *(empty)* | OpenAI-compatible API key. Without it, the analyst runs safely in `template` mode. |
| `LLM_BASE_URL` | No | `https://api.experientiallabs.ai/v1` | OpenAI-compatible base URL. |
| `LLM_MODEL` | No | `gpt-6-luna` | Model name sent to `/chat/completions`. |
| `GEMINI_API_KEY` | No | *(empty)* | Alternative Gemini API key fallback if `EXPLABS_API_KEY` is unset. |
| `SENTINEL_DB_PATH` | No | `backend/data/sentinel.db` | Path to SQLite database file. |
| `SENTINEL_SECURE_COOKIES` | No | `0` (`1` on Render) | Forces `Secure` flag on session cookies over HTTPS. |

---

## Free Deployment (Render Blueprint)

This repository includes a ready-to-use `Dockerfile`, `.dockerignore`, and `render.yaml`.

1. Push this repository to GitHub (`.gitignore` already excludes `.env`, `backend/data/`, `node_modules/`, and assignment PDFs).
2. Sign in to [Render](https://render.com) → **New +** → **Blueprint**.
3. Select your GitHub repository — Render reads `render.yaml` and builds the multi-stage Docker image automatically.
4. Under **Environment Variables**, add your `EXPLABS_API_KEY` (optional — app works without it in `template` mode).
5. Deploy. Render verifies health at `/health/ready` and serves the live public HTTPS URL.

---

## Known Limitations & Disclosures

- **Offline-preprocessed video** uses sampled manifests. The index contains one row per accepted sample. Independent video preview hides overlays away from the selected sample.
- **Image sharing** is limited to the two synthetic bundled clips for automatic analyst requests. Real replay thumbnails stay available for operator review. The separate upload analyzer sends user-selected samples to the server and may send them to the configured provider. Use only approved media. The public upload route remains outside the frozen architecture's scope.
- **Simulated delivery & telemetry:** Alert email/SMS channels are queued in the in-app **Alerts outbox** (no external emails/SMS sent). Telemetry in recorded demos is simulated alongside the clip.
- **Free-tier ephemeral storage:** On Render's free plan, SQLite guest run history resets on container restart/redeploy. Bundled MP4 assets and manifests remain intact inside the image.
- **No real-world intervention:** Prototype excludes drone flight control, real emergency dispatch, facial recognition, license-plate identification, and multi-tenant RBAC authentication.
