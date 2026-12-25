# Video Walkthrough Script (6 min 30 sec — Record in Your Own Voice)

> **FlytBase Rule:** One screen recording, **5 to 8 minutes**, **in your own voice** (no voiceover = automatic rejection).  
> **Target Split:** **~80% Demo (5:10)** · **~20% Process & Prompts (1:20)**.  
> **Live App to Record:** https://flytbase-drone-agent-153565875753.asia-south1.run.app

---

## Segment 1 — Hook & Real-Time Live Ops Demo (0:00 – 1:50)
- **Screen:** Open the live Cloud Run URL on **Live Ops** (hard-refresh so the WebSocket auto-starts cleanly).
- **Say:**
  > "Hi everyone, this is my Drone Security Analyst Agent built for FlytBase. A docked drone watches a property 24/7, but raw per-frame alerts cause massive fatigue while missing cross-frame patterns like repeat vehicles. Here is my live Operations Console hosted on Google Cloud Run. The moment you open it, the WebSocket stream auto-connects—you can see the green `LIVE WS` pill, ticking IST clock, pulsing `LIVE FEED` badge, synced `DOCK-01` flight state, live uplink metrics, SVG sparklines, radar ping with flight trail, and a scrolling real-time event console."
- **Action:** Pause briefly on **FRM-001** (midnight hooded person loitering at main gate) to highlight **1 merged critical alert** covering 4 consecutive frames with an actionable deterrence recommendation.
- **Action:** Click **FRM-017** on the risk timeline (blue Ford F150 at garage, 12:00) and highlight the **Temporal Context note**: *"Repeat visit #2 for blue Ford F150 (first seen 08:12)."*
- **Action:** Click **`Annotated JPG`** to open the live Python/Pillow server-rendered HUD frame in a new tab, then switch back.

## Segment 2 — Frame-by-Frame Index & Entity Memory (1:50 – 2:55)
- **Screen:** Switch to **Frame Index** tab.
- **Say:**
  > "Every frame is indexed in SQLite FTS5 with porter stemming and domain synonym expansion—zero external vector DB needed for an edge MVP."
- **Action:** Click preset **"show all truck events"**. Point out how it recalls all **Ford F150** frames even without the literal word *truck*, in ~1 ms. Show **Export CSV** and time-window filtering.
- **Screen:** Switch to **Entity Memory** tab.
- **Say:**
  > "Here is the Stateful Temporal Scene Graph. It groups sightings into canonical entities and separates continuous presence from distinct return visits using a 20-minute gap or exit-to-enter rule. Every evidence chip jumps straight to the frame."

## Segment 3 — Ablation Lab & Explainable Rules (2:55 – 4:05)
- **Screen:** Switch to **Ablation Lab** tab.
- **Say:**
  > "To go beyond a prompt wrapper, I compared a naive stateless per-frame baseline against my stateful temporal agent on the exact same frames."
- **Action:** Toggle **Stateless Baseline** — show the 16 noisy alerts (8 duplicates, daytime passing van false alarms, zero repeat-vehicle detection, zero battery safety alerts). Toggle back to **Stateful Agent** — 8 clean deduplicated alerts, 0 dupes, +4 missed cross-frame events caught, and 66.8% fewer VLM tokens via two-tier high-risk escalation.
- **Action:** Briefly toggle `R03_REPEAT_VEHICLE` off and back on to show live rule recomputation synced over WebSocket.

## Segment 4 — Ask Agent, Live Emergency Scenes & 21 Tests (4:05 – 5:15)
- **Screen:** Switch to **Ask Agent** tab.
- **Action:** Click **"What objects were in the video?"** and **"How many times did the blue Ford F150 enter?"**. Point out the transparent reasoning trace and clickable evidence frame chips.
- **Screen:** Switch back to **Live Ops** and click **`Smoke / Fire`** (one-click live scenario trigger). Show the **photorealistic `garage_fire.jpg` aerial scene**, aligned bounding box, red viewport alert flash, toast, updated **AI Patrol Summary**, and live alert card pushed over WebSocket!
- **Screen:** Switch to **Simulate & Test** tab and click **`Run Tests Now`** to execute the **21-case Python test suite** live against an isolated temporary DB and show **`21/21 ALL PASSED`**.

## Segment 5 — My Process, Debugging & Next Steps (5:15 – 6:30) *(~20% Process)*
- **Screen:** Briefly show your GitHub repo (`https://github.com/SanketNiture1/flytbase-drone-security-agent`), `app/realtime.py`, `app/database.py`, `tests/test_realtime.py`, or run `python3 -m app.cli live --speed 4 --limit 6 --scenario garage_fire` in the terminal.
- **Say:**
  > "Quickly on how I worked: before prompting, I broke down the FlytBase rubric—especially the 30% weight on experimentation—and designed the Two-Tier Hybrid + Temporal Scene Graph architecture. I used AI tools to scaffold FastAPI/WebSockets, Pillow HUD annotation, the console UI, and 10 photorealistic aerial frames, then tested and debugged every piece myself. Four real issues I caught and fixed: first, FTS5 initially missed Ford F150 frames on 'show all truck events', so I added synonym expansion. Second, I tuned VLM escalation to risk >= 70 for honest cost math. Third, Cloud Run's slim Python 3.13 base lacked `libsqlite3.so.0` and had older glibc, so I switched to statically linked `pysqlite3-binary`. Fourth, I audited the live site in a browser and fixed daylight `LIVE FEED` badge contrast, synced the `DOCK-01` pill, fixed radar label overlap, and isolated the live test runner on a temp DB. You can also see the 1,000-drone scaling plan inside the PDF report. Thanks for watching!"

---

## Final 3-Link Submission Checklist (FlytBase Portal)
- [ ] Run **`Reset Demo`** right before recording so the stream starts cleanly at 24 frames.
- [ ] Record at 100% browser zoom (`1440×900` or `1920×1080`) with clear microphone voiceover (5–8 minutes).
- [ ] Upload **Report PDF** (`report/FlytBase_Drone_Security_Agent_Report.pdf`) to Google Drive → *Anyone with the link can view*.
- [ ] Upload **Video** to Google Drive / Unlisted YouTube / Loom → *Anyone with the link can view*.
- [ ] Verify all **3 links** in an Incognito window:
  1. **Deployed Link:** https://flytbase-drone-agent-153565875753.asia-south1.run.app
  2. **Report PDF (Drive link):** *(upload and paste your Drive link)*
  3. **Video Walkthrough (5–8 min, own voice):** *(record, upload, and paste link)*
