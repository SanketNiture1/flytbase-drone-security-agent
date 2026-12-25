# Video Walkthrough Script (6 min 30 sec — Record in Your Own Voice)

> **FlytBase Rule:** One screen recording, **5 to 8 minutes**, **in your own voice** (no voiceover = automatic rejection).  
> **Target Split:** **~80% Demo (5:10)** · **~20% Process & Prompts (1:20)**.

---

## Segment 1 — Hook & Live Ops Demo (0:00 – 1:45)
- **Screen:** Open the live deployed dashboard on **Live Ops**.
- **Say:**
  > "Hi everyone, this is my Drone Security Analyst Agent built for FlytBase. A docked drone watches a property 24/7, but raw frame alerts cause massive fatigue while missing cross-frame patterns like repeat vehicles. Here is the Operations Console: at the top you get a one-sentence AI summary of the entire patrol and key KPIs—24 indexed frames, tracked entities, 50% alert noise reduction, 66.8% estimated VLM token savings, and ~1.3 millisecond FTS5 search latency."
- **Action:** Click **Play Patrol** briefly, pause on **FRM-001** (midnight hooded person loitering at main gate), point out the thermal/HUD telemetry, bounding box, and **1 merged critical alert** covering 4 consecutive frames with an actionable deterrence recommendation.
- **Action:** Jump on the risk timeline bar to **FRM-017** (blue Ford F150 at garage, 12:00) and highlight the **Temporal Context note**: *"Repeat visit #2 for blue Ford F150 (first seen 08:12)."*

## Segment 2 — Frame-by-Frame Index & Entity Memory (1:45 – 2:55)
- **Screen:** Switch to **Frame Index** tab.
- **Say:**
  > "Instead of setting up a heavy vector DB for an MVP, I indexed every frame in SQLite FTS5 with porter stemming and domain synonym expansion."
- **Action:** Click preset **"show all truck events"**. Point out how it recalls all **Ford F150** frames even without the literal word *truck*, in ~1 ms. Show the **Export CSV** button and time-window filter.
- **Screen:** Switch to **Entity Memory** tab.
- **Say:**
  > "Here is the Stateful Temporal Scene Graph. It groups sightings into canonical entities and separates continuous presence from distinct return visits using a 20-minute gap or exit-to-enter rule. You can click any evidence chip to jump straight back to that frame."

## Segment 3 — Ablation Lab & Explainable Rules (2:55 – 4:10)
- **Screen:** Switch to **Ablation Lab** tab.
- **Say:**
  > "The core experiment I ran was comparing a naive stateless per-frame baseline against my stateful temporal agent on the exact same frames."
- **Action:** Toggle **Stateless Baseline** — show the 16 noisy alerts (8 duplicates, daytime passing delivery van noise, zero repeat-vehicle detection, zero battery safety alerts). Toggle back to **Stateful Agent** — 8 clean deduplicated alerts, 0 dupes, +4 missed cross-frame events caught, and 66.8% fewer VLM tokens via two-tier high-risk escalation.
- **Action:** Briefly toggle `R03_REPEAT_VEHICLE` off and back on to show live rule recomputation.

## Segment 4 — Ask Agent & Dynamic Emergency Test (4:10 – 5:15)
- **Screen:** Switch to **Ask Agent** tab.
- **Action:** Click **"What objects were in the video?"** and **"How many times did the blue Ford F150 enter?"**. Point out the transparent reasoning trace and clickable evidence frame chips.
- **Screen:** Switch to **Simulate & Test** tab.
- **Action:** Click **Preset: Garage Smoke/Fire** → click **Ingest & Analyze Frame** → show the instant critical emergency alert and updated patrol summary. Then click **Run Tests Now** to run the real **14-case Python `unittest` suite** live and show `14/14 ALL PASSED`.

## Segment 5 — My Process, Prompts & Iterations (5:15 – 6:30) *(~20% Process)*
- **Screen:** Briefly show your IDE / `app/database.py` / `tests/test_agent.py` / `report/REPORT.md`.
- **Say:**
  > "Quickly on how I worked: before writing any code, I broke down the FlytBase rubric—especially the 30% weight on experimentation—and designed the Two-Tier Hybrid + Temporal Scene Graph architecture so I could prove why stateful context beats stateless prompting."
  > "I used AI tools to scaffold the FastAPI server, Pydantic models, UI layout, and generated aerial frames, then directed the testing and iteration myself. Two real bugs caught by my test suite: first, 'show all truck events' initially returned only 1 frame because the caption said 'Ford F150'—so I added semantic synonym expansion to FTS5. Second, I tuned the VLM escalation threshold to risk >= 70 so token savings reflect honest two-tier routing rather than inflating numbers. You can also see my scaling plan for 1,000+ drones—edge Jetson YOLOv9/ByteTrack, Kafka, TimescaleDB, and pgvector—inside the report."
  > "Thanks for watching!"

---

## Pre-Recording Checklist
- [ ] Run `Reset Demo` before starting so the patrol starts clean at 24 frames.
- [ ] Zoom browser to 100% (1440×900 or 1920×1080 looks sharpest).
- [ ] Test mic volume and confirm voiceover is clear.
- [ ] Upload video as **Unlisted YouTube / Google Drive (Anyone with link) / Loom**.
- [ ] Verify all **3 links** work in an Incognito window: **Deployed URL**, **Report PDF Drive link**, **Video link**.
