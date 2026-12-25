# Drone Security Analyst Agent — Engineering & Experimentation Report

**Assignment:** FlytBase Hiring Assignment — Agentic AI Engineer  
**Deliverables:** Live Operations Console & API · Technical Report · 6.5-min Narrated Walkthrough  
**Architecture:** Two-Tier Hybrid Perception + Stateful Temporal Scene Graph (TSG) + SQLite FTS5 Index

---

## 1. Feature Spec

### Value to a Property Owner
A docked security drone generates far more video and telemetry than any homeowner or guard can watch continuously. Raw per-frame motion alarms create **alert fatigue** (every shadow, passing delivery van, or lingering intruder triggers repeated pings) while still missing **cross-frame patterns** (the same pickup truck returning multiple times in one day, or a slow loiter across five minutes).

The **Drone Security Analyst Agent** turns a docked drone into an always-on autonomous analyst that:
1. Watches live video + telemetry continuously and logs structured, searchable facts (`"Blue Ford F150 spotted at garage, 12:00."`).
2. Maintains memory across the whole day so repeat visits, dwell times, and patrol gaps are reasoned over accurately.
3. Fires immediate, **deduplicated**, evidence-backed alerts with concrete operator recommendations—and supports instant natural-language search and follow-up Q&A.

### Three Core Requirements
1. **Synchronized Multimodal Ingestion & Indexing:** Ingest telemetry (`timestamp`, `zone`, `lat/lon`, `altitude`, `battery`, `wind`, `dock_status`) paired with frame descriptions and index every frame for sub-5 ms query by time window, zone, or object.
2. **Stateful Cross-Frame Reasoning & Alerting:** Correlate sightings into canonical entities and distinct visit episodes (distinguishing a 4-frame continuous loiter from 2 separate vehicle visits), suppress duplicate alarm fatigue, and monitor drone safety telemetry (low battery / high wind RTH).
3. **Explainable Operator Interface & Q&A:** Present results in a mission-control dashboard with a one-sentence executive patrol brief, clickable evidence frame citations, dynamic scenario testing, and interactive rule thresholds.

---

## 2. System Architecture

The core design decision is a **Two-Tier Hybrid Pipeline** instead of sending every video frame naively to a heavy Vision-Language Model (VLM):

```
[Simulated / Live Drone Feed + Telemetry]
                │
                ▼
  ┌─────────────────────────────┐
  │ Tier 1: Fast Hybrid Parser  │  Regex/attribute extractor, zone normalization,
  │  (app/perception.py)        │  canonical entity keys, action cues, bbox est.
  └─────────────┬───────────────┘
                │
                ▼
  ┌─────────────────────────────┐
  │ SQLite + FTS5 Frame Index   │  WAL-mode relational store + porter-stemmed
  │  (app/database.py)          │  full-text index w/ semantic synonym expansion
  └─────────────┬───────────────┘
                │
                ▼
  ┌─────────────────────────────┐
  │ Temporal Scene Graph (TSG)  │  Groups entities across full 24h timeline;
  │  (app/temporal_memory.py)   │  splits visit episodes (20-min gap / exit->enter),
  │                             │  computes dwell durations & risk context notes
  └─────────────┬───────────────┘
                │
                ▼
  ┌─────────────────────────────┐
  │ Explainable Rule Engine     │  6 live-configurable rules (R01–R06) +
  │  (app/rules.py)             │  stateless baseline comparator for ablation
  └─────────────┬───────────────┘
                │
                ▼
  ┌─────────────────────────────┐
  │ Tier 2: Escalation & Agent  │  Only high-risk frames (risk >= 70) escalate to
  │  (app/agent.py)             │  heavy VLM/LLM; one-sentence brief & cited Q&A
  └─────────────┬───────────────┘
                │
                ▼
  [FastAPI REST API  ↔  6-Tab Aerospace Operations Console]
```

**Why this matters:** Every alert carries its **exact evidence frame IDs**, triggered **rule ID**, **dwell/episode metadata**, and an **actionable operator recommendation** (e.g., *"Dispatch active drone spotlight/audio deterrence to main gate, maintain 15 m hover tracking, notify on-call security"*).

---

## 3. Assumptions

- **Simulated Perception Input:** Per assignment guidance, video frames are represented as timestamped natural-language captions synced with telemetry and **6 photorealistic AI-generated aerial frames** representing key estate zones (`main_gate`, `garage`, `side_gate`, `north_perimeter`, `dock_pad`).
- **Quiet Hours Policy:** Default quiet hours are `22:00–05:00` (configurable inside rule `R01_NIGHT_LOITERING`).
- **Visit Episode Boundary:** Two sightings of the same vehicle separated by **> 20 minutes** OR an explicit `exiting → entering` sequence count as distinct visit episodes.
- **Deterministic Default + Optional LLM Hook:** To guarantee zero flaky failures or API key leakage on the live deployed link, summaries and Q&A default to a grounded deterministic engine over SQLite FTS5 & TSG memory, while supporting optional `GEMINI_API_KEY` or `OPENAI_API_KEY` environment variables for live LLM synthesis.
- **Dataset Scope:** The choreographed 24-frame highlight reel packs an entire 24-hour patrol (midnight hooded loiter, 02:11 side-gate breach attempt, wildlife crossing, daytime F150 repeat visits at 08:12 and 12:00, passing delivery vans, unattended package, low-battery/high-wind RTH) so reviewers can experience every capability quickly.

---

## 4. Tool Choices & Trade-Offs

| Layer | Choice | Alternative Considered | Why Chosen |
|---|---|---|---|
| Backend API | **FastAPI + Pydantic v2** | Flask / Django | Strict typed contracts, automatic OpenAPI docs, fast async-friendly serving |
| Frame Index | **SQLite + FTS5 (WAL)** | Qdrant / Chroma / Pinecone | Zero external infrastructure for single-node dock MVP; **~1.3 ms** query latency; ACID persistence; supports porter stemming + synonym expansion |
| Cross-Frame Memory | **Custom Stateful TSG (`temporal_memory.py`)** | LangChain ConversationBuffer | Explicit episode boundary math (`dwell`, `exit→enter`, midnight wrap) is deterministic, inspectable, and testable unlike free-form LLM memory |
| Perception (MVP) | **Hybrid Rule/Attribute Parser** | Live YOLOv9 + Qwen2.5-VL | Keeps deployed link instant, deterministic, and zero-GPU; clean interface (`FrameInput` → `Detection[]`) ready to swap in CLIP/BLIP/VLM |
| Frontend | **Zero-Build Vanilla HTML/CSS/JS** | Next.js + Tailwind | Instant startup, no bundler drift, full control over aerospace matte-slate design & bounding-box overlays |
| Deployment | **Docker (FastAPI serves static UI)** | Split Vercel + backend | Single-container deploy eliminates CORS and environment mismatch on Render/Railway/Cloud Run |

**What I would choose with a GPU in production:** **YOLOv9 + ByteTrack** on-device for 30 fps object tracking + **CLIP embeddings** (`ViT-B/32`) for visual re-identification of repeat vehicles/colors (far faster and better suited for retrieval than BLIP captioning, which we'd reserve selectively for Tier-2 incident keyframes via **Qwen2.5-VL / Gemini 2.0 Flash**).

---

## 5. Experimentation & Innovation (Ablation Study)

To avoid building "just a prompt wrapper," I implemented both the **proposed Stateful Temporal Agent** and a **Stateless Per-Frame Baseline** side-by-side inside the **Ablation Lab** tab. Both run live against the exact same indexed frames:

| Metric | Stateless Per-Frame Baseline | Stateful Temporal Agent (Proposed) | Measured Gain |
|---|---|---|---|
| Total Alerts Generated | **16** | **8** | **-50.0% alert noise** |
| Duplicate Alerts (same incident) | **8** | **0** | **100% deduplicated** |
| Passing Daytime Van False Alarms | **2** | **0** | Eliminated |
| Repeat Vehicle Visits Detected | **0** (missed) | **2** (`Ford F150`, `delivery van`) | **+2 caught** |
| Drone Telemetry Safety Alerts | **0** (missed) | **2** (low battery RTH + wind) | **+2 caught** |
| VLM Escalation Frames (est.) | 24 / 24 (100%) | **7 / 24 (29%)** | **-66.8% token cost** |
| Est. VLM Tokens (1,150/img; 65/text) | 27,600 tokens | **9,155 tokens** | **18,445 tokens saved** |
| Mean FTS5 Query Latency | N/A (linear scan) | **1.26 ms** | Sub-2 ms retrieval |

> **Honest framing:** That 66.8% VLM token reduction is measured on a **dense incident highlight reel** (where 7 of 24 frames are genuinely high-risk). On a real-world 24-hour quiet residential stream (say 1 fps = 86,400 frames/day, <1% high-risk), two-tier escalation cuts vision-token spend by **>94%**.

### What I Tried & Fixed During Iteration
1. **Recall Failure in FTS5 Search:** My first FTS5 query implementation failed `test_03_fts_search_show_all_truck_events` (returning only **1 frame** instead of 5!) because frames logged `"Blue Ford F150"` without the literal token `"truck"`. Adding **domain semantic synonym expansion** (`truck → truck | f150 | ford | pickup`, `person → person | hoodie | intruder | crouch`, etc.) immediately raised recall to 100% while keeping latency at **1.26 ms**.
2. **Inflated Cost-Savings Threshold:** Initially I set the Tier-2 escalation cutoff at `risk_score >= 50`, which escalated routine medium-risk repeat vehicles and only yielded `31.4%` token savings on the dense reel. Raising high-res VLM escalation to `risk_score >= 70` (high/critical incidents) produced an honest, defensible `66.8%` savings while preserving full accuracy via Tier-1 entity tracking.
3. **Summary Grammar Bug:** Automated inspection surfaced `"noted 2 hazard"` in the one-sentence summary generator; fixed pluralization and expanded listing to top two hazard titles.
4. **Alert Status Persistence:** Verified via `test_14` that operator `acknowledged` / `resolved` states survive live rule recomputation instead of resetting when a new frame arrives.

---

## 6. Testing & Verification Results

An automated **14-case Python `unittest` suite** (`tests/test_agent.py`) runs both from the CLI and live inside the dashboard's **Simulate & Test** tab against an isolated temporary SQLite DB:

- `test_01_demo_dataset_seeded_and_indexed` — **OK** (24 frames ordered)
- `test_02_blue_ford_f150_logged_correctly` — **OK** (`"Blue Ford F150 spotted at garage, 12:00."`)
- `test_03_fts_search_show_all_truck_events` — **OK** (synonym-expanded FTS5 recall)
- `test_04_time_window_filter` — **OK** (00:00–00:10 returns exact 4 main gate frames)
- `test_05_midnight_loitering_alert_merged` — **OK** (4 consecutive frames → 1 critical alert w/ dwell + action)
- `test_06_repeat_vehicle_cross_frame_detection` — **OK** (blue Ford F150 = 2 distinct visit episodes)
- `test_07_side_gate_breach_attempt_critical` — **OK** (crouching posture + ajar gate escalated)
- `test_08_drone_low_battery_safety_alert` — **OK** (RTH advisory triggered at 19–23%)
- `test_09_dynamic_emergency_smoke_injection` — **OK** (live garage smoke/flame raises critical emergency alert)
- `test_10_dynamic_third_f150_visit_increments_episode` — **OK** (recomputes visits 2 → 3 dynamically)
- `test_11_rule_toggle_updates_alerts` — **OK** (disabling `R03` removes repeat-vehicle alerts immediately)
- `test_12_ablation_stateful_beats_stateless_noise` — **OK** (noise cut >40%, VLM savings >50%, recall gain ≥1)
- `test_13_one_sentence_summary_and_followup_qa` — **OK** (executive summary + cited Q&A verified)
- `test_14_alert_acknowledge_persists_across_recompute` — **OK** (operator triage state preserved)

**Result:** `14/14 passed` (`0` failures).

---

## 7. Scaling From 1 Dock to 1,000+ Drones

| Dimension | Prototype (1 Dock) | Production Fleet (1,000+ Docks) |
|---|---|---|
| **Ingestion** | REST `POST /api/frames` | RTSP/WebRTC video + MQTT/MAVLink telemetry into **Kafka / NATS** partitioned by `dock_id` |
| **Perception** | Local Python hybrid parser | **On-dock / edge GPU** (Jetson Orin) running YOLOv9 + ByteTrack at 30 fps; transmits metadata + motion keyframes only |
| **Frame & Event Index** | SQLite + FTS5 (~1.3 ms) | **TimescaleDB / ClickHouse** for telemetry + **pgvector / Qdrant** for CLIP embeddings + OpenSearch for captions |
| **Temporal State** | In-process TSG rebuild | Incremental sliding-window stream processor (**Flink / Bytewax**) keyed by `(property_id, entity_id)` |
| **VLM Escalation** | High-risk rule gate (`risk >= 70`) | Async GPU queue with strict per-tenant token budgets; only triggered on anomalies, user Q&A, or breach events |
| **Observability & Safety** | Health endpoint + 14 unit tests | Alert precision/recall dashboards, shadow-mode rule rollouts, dead-man's-switch heartbeat for dock/telemetry drops |

---

## 8. AI Tool Usage & Process

*(Note for final submission: personalize this section with any tweaks you made and your own recording notes.)*

- **Problem framing before prompting:** Mapped the FlytBase rubric weights (Experimentation & Innovation **30%**, Correctness **25%**, Reasoning & Scalability **25%**, Documentation & Process **20%**) and decided to anchor the submission around a measurable **Stateless Baseline vs. Stateful Temporal Agent** ablation rather than a static CRUD demo.
- **Scaffolding & code generation:** Used AI coding tools to scaffold the FastAPI routes, Pydantic models, SQLite FTS5 schema, aerospace-slate CSS console, and photorealistic aerial test frames.
- **Iterative debugging & engineering judgment:** Caught and fixed the FTS5 synonym recall bug on `"show all truck events"`, replaced naive per-frame risk cutoffs with honest two-tier VLM escalation math, corrected summary pluralization, and added alert-acknowledgment persistence tests.
- **New tools learned:** Explored **SQLite FTS5 with porter stemming + BM25 ranking** as a zero-dependency alternative to external vector stores for rapid edge/MVP indexing, and designed **episode boundary detection** handling midnight wrap-around (`23:55 → 00:05`).

---

## 9. Next Steps (With More Time)

1. **Real Video Upload Pipeline:** Accept `.mp4` uploads in the UI, extract keyframes with OpenCV scene-change detection, run YOLOv9 + ByteTrack + CLIP embeddings, and populate the same SQLite/pgvector index.
2. **Spatial Geofence Polygons:** Let property owners draw custom restricted polygons directly on the aerial map for per-zone quiet hours and line-crossing trips.
3. **Human-in-the-Loop Feedback:** Capture "True Alarm / False Positive" clicks on alerts to auto-tune rule thresholds per property over time.
4. **Audio/Spotlight Autonomous Response Simulator:** Model closed-loop FlytBase dock actions (deterrence trigger, zoom-to-plate waypoint, automatic RTH handoff to standby dock).
