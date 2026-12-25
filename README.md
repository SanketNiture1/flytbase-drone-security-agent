# FlytBase Drone Security Analyst Agent

[![Live Demo](https://img.shields.io/badge/Live%20Demo-Cloud%20Run-4285F4?logo=googlecloud&logoColor=white)](https://flytbase-drone-agent-153565875753.asia-south1.run.app)
[![CI](https://github.com/SanketNiture1/flytbase-drone-security-agent/actions/workflows/ci.yml/badge.svg)](https://github.com/SanketNiture1/flytbase-drone-security-agent/actions/workflows/ci.yml)
![Python 3.12](https://img.shields.io/badge/python-3.12-blue.svg)
![FastAPI](https://img.shields.io/badge/FastAPI-WebSocket%20%2B%20SSE-009688.svg)
![License: MIT](https://img.shields.io/badge/license-MIT-green.svg)

> **Live Hosted App:** https://flytbase-drone-agent-153565875753.asia-south1.run.app

A **real-time, Python-first** autonomous docked-drone security analyst agent that ingests synchronized drone **telemetry** and **video frame streams**, performs **hybrid entity extraction**, annotates aerial frames on the fly with **Pillow HUD overlays**, indexes every frame in **SQLite FTS5** with semantic synonym expansion, maintains a **Stateful Temporal Scene Graph (TSG)** across the full timeline, raises **explainable real-time alerts** over **WebSockets & Server-Sent Events (SSE)**, and serves an interactive **Operations Console**, **CLI terminal stream**, and **citation-grounded Q&A agent**.

---

## Architecture

```mermaid
flowchart LR
    SIM["Drone Telemetry & Frame Stream<br/>(Live Simulator / POST /api/frames)"] --> PERC["Tier-1 Hybrid Perception<br/>(app/perception.py)"]
    SIM --> VIS["Pillow Frame Analyzer & HUD<br/>(app/vision.py)"]
    PERC --> DB["SQLite + FTS5 Index<br/>(app/database.py)"]
    DB --> TSG["Temporal Scene Graph Memory<br/>(app/temporal_memory.py)"]
    TSG --> RULES["Explainable Rule Engine<br/>Stateful vs Stateless Baseline<br/>(app/rules.py)"]
    RULES --> RT["Real-Time Broker<br/>WebSocket /ws/live • SSE • Webhook<br/>(app/realtime.py)"]
    DB --> QA["Summary & Citation-Grounded Q&A<br/>(app/agent.py)"]
    RT --> UI["Operations Console UI<br/>(FastAPI + static/)"]
    RT --> CLI["Python CLI & WS Client<br/>(app/cli.py, scripts/)"]
```

---

## Key Features

- **Real-Time Telemetry & Event Streaming (`app/realtime.py`)** — Asyncio patrol simulator broadcasts 1 Hz telemetry ticks (GPS drift, battery drain, altitude, wind gusts, signal dBm), live frame ingestions, and instant critical alert notifications over **WebSocket (`/ws/live`)**, **SSE (`/api/stream/sse`)**, and optional **HTTP webhooks (`ALERT_WEBHOOK_URL`)**.
- **Pure-Python Vision & HUD Annotation (`app/vision.py`)** — Uses Pillow to compute real pixel luminance, contrast, dominant RGB, and low-light/thermal recommendations, and renders live annotated JPEGs (`/api/frames/{frame_id}/annotated.jpg`) with bounding boxes, crosshair reticle, telemetry bar, and risk badge.
- **Frame-by-Frame Searchable Index (SQLite FTS5)** — Porter-stemmed full-text search with semantic synonym expansion (e.g., `"show all truck events"` recalls `"Blue Ford F150"` frames in ~1–4 ms), plus zone, object class, and time-window filtering and CSV export.
- **Stateful Temporal Scene Graph (Cross-Frame Memory)** — Groups sightings into canonical entities, distinguishes continuous presence from separate return visits (`blue Ford F150`: 2 separate visits), computes loitering dwell duration, and prevents duplicate alert spam.
- **Explainable Rule Engine & Live Threshold Controls** — 6 configurable rules (after-hours loitering, breach/tampering, repeat vehicle entry, hazards/unsecured gate, after-hours vehicle, drone battery/wind safety) with concrete operator recommendations and Acknowledge/Resolve workflow.
- **Experimentation / Ablation Lab** — Side-by-side comparison of **Stateless Per-Frame Baseline** vs **Stateful Temporal Agent (TSG)**:
  - **50.0%** alert noise reduction (16 raw baseline alerts → 8 deduplicated alerts)
  - **66.8%** estimated VLM token savings via two-tier high-risk escalation
  - **+4** cross-frame / telemetry safety events caught that stateless baselines miss
- **Full Python CLI + WebSocket Stream Client** — Run the real-time stream, FTS5 search, ablation benchmark, Q&A agent, and test suite directly from your terminal.
- **Brownie Points Included** — One-sentence AI patrol summary, citation-grounded follow-up Q&A (optional `GEMINI_API_KEY` / `OPENAI_API_KEY` hook with deterministic local fallback), 6 prebuilt emergency scenarios, and in-app live verification runner.

---

## Quick Start

### 1. Install dependencies

```bash
python3 -m pip install -r requirements-dev.txt
```

### 2. Start the Real-Time WebSocket Server & Operations Console

```bash
python3 -m app.cli serve --host 0.0.0.0 --port 8080
```

Open `http://localhost:8080` in your browser, confirm the green **`LIVE WS`** indicator in the top bar, and click **Live Stream** to watch telemetry ticks and events stream in real time.

### 3. Run the Real-Time Python Terminal Stream (no browser needed)

```bash
# Stream patrol telemetry + FTS5 latency + live TSG notes + inject a garage fire scenario
python3 -m app.cli live --speed 4 --scenario garage_fire
```

### 4. Subscribe via Real-Time WebSocket Client

```bash
python3 scripts/stream_client.py --url ws://localhost:8080/ws/live --start --speed 2 --inject fence_breach
```

### 5. Other CLI Commands

```bash
python3 -m app.cli summary
python3 -m app.cli search "show all truck events"
python3 -m app.cli ask "How many times did the blue Ford F150 enter?"
python3 -m app.cli ablation
python3 -m pytest -v
```

---

## Docker & Live Deployment

### Docker Compose

```bash
docker compose up --build
```

### Render / Railway / Cloud Run

This repository includes a production non-root `Dockerfile` (with healthcheck) and `render.yaml`:
- **Render:** New → Blueprint → select `SanketNiture1/flytbase-drone-security-agent`.
- **Cloud Run:**
  ```bash
  gcloud run deploy flytbase-drone-agent --source . --region us-central1 --allow-unauthenticated
  ```

---

## REST, WebSocket & SSE API

| Protocol | Endpoint | Purpose |
|---|---|---|
| `WS` | `/ws/live` | Bidirectional live stream (`start`, `pause`, `step`, `speed`, `inject`, `ping`) |
| `SSE` | `/api/stream/sse` | Server-Sent Events stream for live telemetry & alerts |
| `GET` | `/api/health` | Service health, version, LLM mode, stream status |
| `GET` | `/api/overview` | Summary, KPIs, rules, ablation metrics, stream status |
| `GET` | `/api/frames` | FTS5 search (`q`, `zone`, `object_type`, `time_from`, `time_to`, `min_risk`) |
| `POST` | `/api/frames` | Ingest frame + telemetry, recompute TSG, broadcast live |
| `GET` | `/api/frames/{id}/annotated.jpg` | Python/Pillow annotated frame with HUD & bounding boxes |
| `GET` | `/api/frames/{id}/metrics` | Pixel luminance, contrast, RGB, and sensor recommendation |
| `GET` | `/api/entities` | Cross-frame Temporal Scene Graph entity memory |
| `GET`/`PATCH` | `/api/alerts` | List (`mode=stateful\|stateless`) or acknowledge/resolve alerts |
| `GET`/`PATCH` | `/api/rules` | Inspect or toggle live security rules & thresholds |
| `GET` | `/api/scenarios` | List prebuilt live emergency scenarios |
| `POST` | `/api/stream/start` \| `pause` \| `step` \| `speed` | Control real-time patrol simulator |
| `POST` | `/api/stream/scenario/{name}` | Inject emergency scenario & push live alerts |
| `GET` | `/api/summary` | One-sentence AI patrol summary |
| `POST` | `/api/chat` | Citation-grounded follow-up Q&A |
| `GET` | `/api/ablation` | Baseline vs. Stateful benchmark metrics |
| `GET` | `/api/export/frames.csv` | Export indexed frames as CSV |
| `POST` | `/api/tests/run` | Execute automated test suite live |
| `POST` | `/api/reset` | Reset database to default 24-hour patrol |

---

## Project Layout

```text
flytbase-drone-security-agent/
├── app/
│   ├── main.py              # FastAPI server, REST API, WebSocket /ws/live & SSE hub
│   ├── realtime.py          # Asyncio telemetry streamer, scenarios & webhook dispatcher
│   ├── vision.py            # Pure-Python Pillow frame analyzer & HUD annotator
│   ├── cli.py               # Python CLI (serve, live, search, ask, summary, ablation, test)
│   ├── agent.py             # Orchestrator, summary, Q&A, ablation comparator
│   ├── database.py          # SQLite + FTS5 index with semantic synonym expansion
│   ├── perception.py        # Tier-1 hybrid frame caption parser & bbox estimator
│   ├── temporal_memory.py   # Stateful Temporal Scene Graph (episodes, dwell time)
│   ├── rules.py             # Explainable stateful + stateless baseline rule engines
│   ├── models.py            # Pydantic schemas
│   └── dataset.py           # 24-frame choreographed 24-hour estate patrol
├── scripts/
│   └── stream_client.py     # Real-time WebSocket stream listener client
├── static/
│   ├── index.html           # 6-tab Aerospace Operations Console (live WS wired)
│   ├── styles.css           # Matte-slate theme
│   ├── app.js               # Live WebSocket client, playback, FTS5 search, ablation lab
│   └── frames/              # Photorealistic aerial drone imagery
├── tests/
│   ├── test_agent.py        # 14 core agent, FTS5, TSG, rule & ablation tests
│   └── test_realtime.py     # 7 WebSocket, SSE, Pillow vision, API & CLI tests
├── report/
│   ├── REPORT.md
│   ├── FlytBase_Drone_Security_Agent_Report.pdf
│   └── VIDEO_WALKTHROUGH_SCRIPT.md
├── .github/workflows/ci.yml # GitHub Actions CI (ruff + pytest + CLI checks)
├── pyproject.toml           # PEP 621 packaging, console script & tool config
├── requirements.txt
├── requirements-dev.txt
├── Dockerfile
├── docker-compose.yml
├── render.yaml
├── Makefile
├── .env.example
└── LICENSE
```

---

## Optional Live LLM Integration

By default, summaries and Q&A use the deterministic citation-grounded **local TSG + FTS5** engine so the app runs offline with zero API costs or rate limits. To enable live LLM phrasing, copy `.env.example` to `.env` and set `GEMINI_API_KEY` or `OPENAI_API_KEY`.

## License

MIT — see [LICENSE](LICENSE).
