# Drone Security Analyst Agent

**FlytBase Hiring Assignment — Agentic AI Engineer**  
**Live App:** https://flytbase-drone-agent-153565875753.asia-south1.run.app  
**GitHub Code:** https://github.com/SanketNiture1/flytbase-drone-security-agent

---

## The Problem (In 2 Lines)

A docked security drone watches a property all day, creating way more video and sensor data than a person can check.  
Simple motion alarms spam you for every passing van, yet still miss big patterns — like the **same truck visiting twice** or a **person waiting at your gate at midnight**.

## What I Built

I built a **live, real-time Drone Security Analyst Agent** that works like a smart night guard:

- **Watches live:** Streams drone video frames and telemetry (`GPS`, `altitude`, `battery`, `wind`, `signal`) in real time.
- **Remembers the whole day:** Connects sightings across frames so it knows *"a blue Ford F150 entered twice"* instead of treating each frame separately.
- **Alerts only when it matters:** Merges duplicate alarms, explains *why* it alerted, and tells the owner *what to do next*.
- **Lets you search & ask questions:** Finds frames in **~1 ms** (like *"show all truck events"*) and answers follow-up questions with exact frame proof.

### Key Results at a Glance

| Metric | Result | Why It Matters |
|---|---|---|
| **Alert Noise Cut** | **50% fewer alerts** (16 → 8, 0 duplicates) | Owner stops ignoring constant spam |
| **AI Cost Saved** | **66.8% fewer vision tokens** | Runs fast and cheap (over 94% saved on a quiet day) |
| **Search Speed** | **~1 millisecond** | Instant lookup with SQLite FTS5 |
| **Automated Tests** | **21 / 21 passing** (CI + live app) | Proven to work, even on emergency inputs |

---

## How It Works (Simple Flow)

```text
1. Drone Feed + Telemetry  (live video frames, GPS, battery, wind)
            │
            ▼
2. Spot Objects & Label    (app/perception.py + Pillow HUD image overlay)
            │
            ▼
3. Save & Search Fast      (SQLite FTS5 index — finds "truck" → "Ford F150")
            │
            ▼
4. Remember Across Frames  (groups repeat visits & measures loitering time)
            │
            ▼
5. Decide & Alert          (6 live rules: loitering, breach, fire, repeat car, battery, wind)
            │
            ▼
6. Show Live to Owner      (real-time WebSocket dashboard, one-line summary & Q&A)
```

**Smart cost idea (Two-Tier AI):** Most frames are boring. A fast, lightweight step reads every frame first, and only **high-risk frames** (`risk >= 70`) would go to an expensive Vision-Language Model (VLM).

---

## Experiment: Simple Baseline vs. My Smart Agent

Instead of guessing if my design was better, I built **both versions** inside the app's **Ablation Lab** so you can toggle between them live:

| What We Tested (24-Frame Day) | Basic Frame-by-Frame | My Stateful Agent | Improvement |
|---|---|---|---|
| Total alerts raised | 16 | **8** | **50% less noise** |
| Duplicate alerts (same person) | 8 | **0** | **100% removed** |
| Daytime delivery van false alarms | 2 | **0** | **Gone** |
| Repeat vehicle visits caught | 0 (missed) | **2** (`Ford F150`, van) | **+2 caught** |
| Low battery / high wind warnings | 0 (missed) | **2** | **+2 caught** |
| Frames sent to heavy VLM | 24 / 24 (100%) | **7 / 24 (29%)** | **66.8% saved** |

---

## What It Catches (Example Outputs)

- **Log:** `"Blue Ford F150 spotted at garage, 12:00."` *(marked Visit #2 — first seen at 08:12)*
- **Alert:** `"Person in dark hoodie loitering at main gate, 00:01."` *(4 frames merged into 1 critical alert)*  
  *Recommended action:* Turn on spotlight deterrence, hold 15 m hover, notify security.
- **Search:** `"show all truck events"` → returns all **Ford F150** frames in ~1 ms.
- **One-line summary:** Automatically summarizes the whole 24-hour patrol in one clear sentence.
- **Follow-up Q&A:** Answers *"What objects were in the video?"* and links to proof frames.

---

## Key Tool Choices (And Why)

| Part | Tool I Used | Why I Picked It |
|---|---|---|
| Live server & stream | **FastAPI + WebSockets + SSE** | Fast Python backend with real-time updates |
| Searchable index | **SQLite + FTS5** | Zero extra servers needed, ~1 ms search speed |
| Image HUD overlay | **Pillow (pure Python)** | Draws bounding boxes & telemetry right on frames |
| Memory across time | **Custom Python tracker** | Predictable, easy to test (unlike vague chat memory) |
| Hosting | **Google Cloud Run** | Free HTTPS live link that supports WebSockets |
| Code checks | **GitHub Actions (Ruff + Pytest)** | Automatically checks all 21 tests on every push |

*On a real drone fleet with GPUs:* I would swap the text simulator for **YOLOv9 + ByteTrack** on-device, **CLIP** to match repeat vehicles, and **Gemini / Qwen-VL** only for high-risk snapshots.

---

## Testing & Real Bugs I Fixed

I wrote **21 automated Python tests** covering core logic (`tests/test_agent.py`, 14 tests) and real-time WebSockets, images, and CLI (`tests/test_realtime.py`, 7 tests). All **21/21 pass** locally, in GitHub CI, and live in the **Simulate & Test** tab.

**4 real problems I caught and solved:**

1. **Search missed the truck:** Asking `"show all truck events"` returned only 1 frame because the caption said `"Blue Ford F150"`. I added synonym matching so `"truck"` also finds `"F150"`, `"Ford"`, and `"pickup"`.
2. **Cloud Run crashed on startup:** Google's slim Python 3.13 image didn't include `libsqlite3.so.0`. I fixed it cleanly with a bundled `pysqlite3-binary` fallback in `app/database.py`.
3. **CI tests couldn't find `app`:** GitHub Actions failed importing `app`. I added `pythonpath = ["."]` to `pyproject.toml` and ran `python -m pytest`.
4. **Live visual & safety polish:** Checking the live site in a browser showed the `LIVE FEED` badge looked faint on bright trees, the top dock status stayed static, map labels overlapped the radar ring, and the live test button needed its own temporary database. All four are fixed and redeployed.

---

## Scaling From 1 Drone to 1,000+ Drones

| Part | This Prototype (1 Dock) | Full Fleet (1,000+ Docks) |
|---|---|---|
| Data stream | WebSocket + REST | Live video (RTSP) + **Kafka** queues by `dock_id` |
| Vision | Simulated + Pillow HUD | Edge GPU (**Jetson Orin**) running YOLOv9 + ByteTrack |
| Search & storage | SQLite + FTS5 | **TimescaleDB** (telemetry) + **pgvector / Qdrant** (images) |
| Time memory | In-memory Python | **Flink / Bytewax** sliding windows |
| Safety & quality | 21 tests + CI | Live accuracy monitoring + dock heartbeat watchdogs |

---

## How I Used AI Tools

- **Before prompting:** I read the grading rubric first and planned the **Baseline vs. Smart Agent** comparison so I could prove the system works with real numbers.
- **What AI helped with:** FastAPI/WebSocket boilerplate, Pillow HUD drawing, dashboard styling, and generating 10 realistic aerial test scenes.
- **What I directed & verified:** Architecture decisions, FTS5 synonym search fix, honest AI cost cutoff (`risk >= 70`), Cloud Run hosting fixes, live browser QA, and all 21 tests.
- **New things I learned:** SQLite FTS5 full-text ranking, FastAPI WebSocket streaming, Pillow HUD overlays, and serverless Cloud Run Python deployment.

---

## What I'd Build Next

1. Upload real **`.mp4` drone videos** and extract keyframes automatically with OpenCV + YOLOv9.
2. Let owners **draw no-go zones** directly on the property map.
3. Add **"True Alarm / False Alarm"** feedback buttons to auto-tune rules per property.
4. Connect alerts to simulated **FlytBase dock actions** (spotlight on, zoom plate, auto return-to-home).
