"""Generate a clean, spacious, interviewer-friendly 3-page PDF report via headless Chrome."""

from __future__ import annotations

import base64
import subprocess
from pathlib import Path

BASE = Path(__file__).resolve().parent
FRAMES = BASE.parent / "static" / "frames"
IMG_OPS = BASE / "dashboard_ops.png"
IMG_GARAGE = FRAMES / "garage_f150.jpg"
IMG_GATE = FRAMES / "gate_night.jpg"
IMG_FIRE = FRAMES / "garage_fire.jpg"
IMG_DEER = FRAMES / "deer_perimeter.jpg"
IMG_PKG = FRAMES / "package_garage.jpg"
OUT_HTML = BASE / "report_render.html"
OUT_PDF = BASE / "FlytBase_Drone_Security_Agent_Report.pdf"

LIVE_URL = "https://flytbase-drone-agent-153565875753.asia-south1.run.app"
GITHUB_URL = "https://github.com/SanketNiture1/flytbase-drone-security-agent"


def b64(path: Path, mime: str) -> str:
    return f"data:{mime};base64," + base64.b64encode(path.read_bytes()).decode("ascii")


def main() -> None:
    ops_uri = b64(IMG_OPS, "image/png")
    garage_uri = b64(IMG_GARAGE, "image/jpeg")
    gate_uri = b64(IMG_GATE, "image/jpeg")
    fire_uri = b64(IMG_FIRE, "image/jpeg")
    deer_uri = b64(IMG_DEER, "image/jpeg")
    pkg_uri = b64(IMG_PKG, "image/jpeg")

    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8" />
<title>Drone Security Analyst Agent — FlytBase Report</title>
<style>
  @page {{
    size: A4;
    margin: 10mm 12mm 10mm 12mm;
  }}
  * {{ box-sizing: border-box; }}
  body {{
    margin: 0;
    font-family: "Inter", -apple-system, BlinkMacSystemFont, "Segoe UI", Arial, sans-serif;
    color: #18222e;
    font-size: 9.2pt;
    line-height: 1.42;
  }}
  a {{ color: #1a66c2; text-decoration: none; }}

  /* Hero */
  .hero {{
    background: #0f1620;
    color: #f3f7fb;
    border-radius: 12px;
    padding: 17px 21px;
    margin-bottom: 12px;
  }}
  .hero a {{ color: #7cc0ff; font-weight: 600; }}
  .badge {{
    display: inline-block;
    font-size: 7.4pt;
    font-weight: 700;
    letter-spacing: 0.08em;
    text-transform: uppercase;
    color: #7cc0ff;
    margin-bottom: 5px;
  }}
  .hero h1 {{
    margin: 0 0 6px;
    font-size: 20.5pt;
    letter-spacing: -0.02em;
    line-height: 1.15;
  }}
  .hero p {{
    margin: 0;
    font-size: 9.6pt;
    color: #c2cfdd;
  }}
  .link-row {{
    display: flex;
    gap: 16px;
    flex-wrap: wrap;
    margin-top: 9px;
    font-size: 8.4pt;
    color: #dce7f3;
  }}
  .kpi-row {{
    display: grid;
    grid-template-columns: repeat(4, 1fr);
    gap: 10px;
    margin-top: 12px;
    padding-top: 11px;
    border-top: 1px solid #263445;
  }}
  .kpi-label {{
    font-size: 7pt;
    text-transform: uppercase;
    letter-spacing: 0.06em;
    color: #8ea1b5;
  }}
  .kpi-val {{
    font-size: 13.5pt;
    font-weight: 700;
    margin-top: 2px;
  }}
  .kpi-val.green {{ color: #48d597; }}
  .kpi-val.blue {{ color: #6bb2fa; }}
  .kpi-sub {{ font-size: 7.3pt; color: #9db0c4; }}

  /* Headings */
  h2 {{
    font-size: 11.4pt;
    margin: 8px 0 4px;
    padding-bottom: 2.5px;
    border-bottom: 2px solid #e1e8f0;
    color: #0f1924;
    page-break-after: avoid;
  }}
  p {{ margin: 3px 0 6px; }}
  ul {{ margin: 3px 0 7px; padding-left: 18px; }}
  li {{ margin-bottom: 3px; }}

  /* Simple cards */
  .summary-grid {{
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 9px;
    margin: 6px 0 9px;
    break-inside: avoid;
  }}
  .card {{
    background: #f6f8fb;
    border: 1px solid #dde5ee;
    border-radius: 9px;
    padding: 9px 11px;
    break-inside: avoid;
  }}
  .card h3 {{
    margin: 0 0 3px;
    font-size: 9.3pt;
    color: #0f1f30;
  }}
  .card p {{
    margin: 0;
    font-size: 8.5pt;
    color: #364759;
  }}

  /* Clean 6-step flow */
  .flow {{
    display: grid;
    grid-template-columns: repeat(6, 1fr);
    gap: 6px;
    margin: 7px 0 9px;
  }}
  .step {{
    border: 1px solid #d5e0ec;
    border-radius: 8px;
    padding: 7px 5px;
    text-align: center;
    background: #ffffff;
  }}
  .step.highlight {{
    background: #eefaf4;
    border-color: #6bcba1;
  }}
  .step-num {{
    display: inline-block;
    width: 18px;
    height: 18px;
    line-height: 18px;
    border-radius: 50%;
    background: #1b6ac9;
    color: #fff;
    font-size: 7.4pt;
    font-weight: 700;
    margin-bottom: 3px;
  }}
  .step.highlight .step-num {{ background: #1c8c5e; }}
  .step-title {{ font-size: 7.9pt; font-weight: 700; color: #122130; }}
  .step-desc {{ font-size: 6.8pt; color: #54687d; margin-top: 2px; line-height: 1.28; }}

  /* Screenshot */
  .shot {{
    margin-top: 8px;
    border: 1px solid #cfd9e4;
    border-radius: 9px;
    overflow: hidden;
    background: #0d1218;
  }}
  .shot img {{
    width: 100%;
    display: block;
    max-height: 295px;
    object-fit: cover;
    object-position: top;
  }}
  .shot-cap {{
    padding: 6px 10px;
    font-size: 8pt;
    color: #425466;
    background: #f4f7fa;
    border-top: 1px solid #dae2eb;
  }}

  /* Tables */
  table {{
    width: 100%;
    border-collapse: collapse;
    margin: 5px 0 8px;
    font-size: 8.4pt;
  }}
  th, td {{
    border: 1px solid #d9e2ec;
    padding: 3.3px 6.5px;
    text-align: left;
  }}
  th {{
    background: #f1f5f9;
    color: #1d2d3d;
    font-weight: 600;
  }}
  .win {{ color: #0f7f52; font-weight: 700; }}
  .muted {{ color: #5b6d80; }}

  /* Callout */
  .callout {{
    background: #f1f6fd;
    border-left: 4px solid #2b7bd6;
    border-radius: 0 8px 8px 0;
    padding: 7px 11px;
    font-size: 8.5pt;
    margin: 6px 0 8px;
    break-inside: avoid;
  }}
  .callout.green {{
    background: #eefaf4;
    border-left-color: #219664;
  }}

  /* Visual gallery */
  .gal-2 {{ display: grid; grid-template-columns: 1fr 1fr; gap: 10px; margin-bottom: 10px; }}
  .gal-3 {{ display: grid; grid-template-columns: 1fr 1fr 1fr; gap: 10px; }}
  .pic {{
    border: 1px solid #d5dee8;
    border-radius: 8px;
    overflow: hidden;
    background: #fff;
  }}
  .pic img {{ width: 100%; height: 132px; object-fit: cover; display: block; }}
  .pic .cap {{ padding: 5px 8px; font-size: 7.9pt; color: #2b3c4e; background: #f8fafc; }}
  .pic .cap strong {{ color: #0e1924; }}

  /* Example outputs */
  .ex-box {{
    background: #0f1620;
    color: #e6eef7;
    border-radius: 8px;
    padding: 10px 14px;
    font-size: 8.5pt;
    line-height: 1.55;
    margin: 7px 0;
  }}
  .tag {{
    display: inline-block;
    font-size: 7pt;
    font-weight: 700;
    padding: 1px 6px;
    border-radius: 4px;
    margin-right: 6px;
    text-transform: uppercase;
  }}
  .tag.log {{ background: #26486d; color: #9ad0ff; }}
  .tag.alert {{ background: #6b2421; color: #ffb3ae; }}
  .tag.find {{ background: #1e5740; color: #8af0c2; }}

  .fix-list {{ margin: 4px 0 6px; padding: 0; list-style: none; }}
  .fix-list li {{
    background: #f8fafc;
    border: 1px solid #e1e8f0;
    border-radius: 7px;
    padding: 5.5px 9px;
    margin-bottom: 4.5px;
    font-size: 8.4pt;
    break-inside: avoid;
  }}

  .page-break {{ page-break-before: always; }}
</style>
</head>
<body>

  <!-- ================= PAGE 1 ================= -->
  <div class="hero">
    <div class="badge">FlytBase Hiring Assignment &bull; Agentic AI Engineer</div>
    <h1>Drone Security Analyst Agent</h1>
    <p>A live, real-time AI assistant that watches a docked drone&rsquo;s video and sensors, remembers the whole day, cuts alarm spam in half, and explains every alert clearly.</p>
    <div class="link-row">
      <div><strong>Live App:</strong> <a href="{LIVE_URL}">{LIVE_URL}</a></div>
      <div><strong>GitHub:</strong> <a href="{GITHUB_URL}">{GITHUB_URL}</a></div>
    </div>
    <div class="kpi-row">
      <div>
        <div class="kpi-label">Alarm Spam Cut</div>
        <div class="kpi-val green">&minus;50%</div>
        <div class="kpi-sub">16 alerts &rarr; 8 clean ones</div>
      </div>
      <div>
        <div class="kpi-label">AI Cost Saved</div>
        <div class="kpi-val green">&minus;66.8%</div>
        <div class="kpi-sub">Smart two-step checking</div>
      </div>
      <div>
        <div class="kpi-label">Search Speed</div>
        <div class="kpi-val blue">~1 ms</div>
        <div class="kpi-sub">Find any frame instantly</div>
      </div>
      <div>
        <div class="kpi-label">Tests Passing</div>
        <div class="kpi-val green">21 / 21</div>
        <div class="kpi-sub">CI + inside the live app</div>
      </div>
    </div>
  </div>

  <div class="summary-grid">
    <div class="card">
      <h3>The Problem</h3>
      <p>A security drone records far more footage than a person can watch. Simple motion alarms buzz for every passing van, yet still miss big patterns like the <strong>same truck returning twice</strong> or someone <strong>waiting at your gate at midnight</strong>.</p>
    </div>
    <div class="card">
      <h3>What This Agent Does</h3>
      <p>It streams live video + sensors, remembers every object across the day, merges repeat alerts into one clear warning with <strong>next-step advice</strong>, lets you search in plain English, and answers follow-up questions with frame proof.</p>
    </div>
  </div>

  <h2>How It Works (In 6 Simple Steps)</h2>
  <div class="flow">
    <div class="step">
      <div class="step-num">1</div>
      <div class="step-title">Watch Live</div>
      <div class="step-desc">Video frames + GPS, battery, wind</div>
    </div>
    <div class="step">
      <div class="step-num">2</div>
      <div class="step-title">Spot Objects</div>
      <div class="step-desc">People, cars, hazards + boxes</div>
    </div>
    <div class="step">
      <div class="step-num">3</div>
      <div class="step-title">Save &amp; Index</div>
      <div class="step-desc">Fast ~1 ms SQLite FTS5 search</div>
    </div>
    <div class="step highlight">
      <div class="step-num">4</div>
      <div class="step-title">Remember</div>
      <div class="step-desc">Counts repeat visits &amp; wait time</div>
    </div>
    <div class="step highlight">
      <div class="step-num">5</div>
      <div class="step-title">Smart Alerts</div>
      <div class="step-desc">6 rules + zero duplicate spam</div>
    </div>
    <div class="step">
      <div class="step-num">6</div>
      <div class="step-title">Show Live</div>
      <div class="step-desc">WebSockets, summary &amp; Q&amp;A</div>
    </div>
  </div>

  <p style="font-size:8.6pt;color:#445668;"><strong>Smart cost trick:</strong> Instead of sending every boring frame to an expensive AI model, a fast step checks all frames first and only escalates <strong>high-risk moments</strong> (score &ge; 70) to heavy AI analysis.</p>

  <div class="shot">
    <img src="{ops_uri}" alt="Live Cloud Run Operations Console" />
    <div class="shot-cap"><strong>Live Operations Console (Google Cloud Run):</strong> Real-time WebSocket stream (<code>LIVE WS</code>), ticking clock, synced <code>DOCK-01 AIRBORNE</code> badge, live bounding boxes, uplink telemetry, and prioritized alerts with clear action steps.</div>
  </div>

  <div class="page-break"></div>

  <!-- ================= PAGE 2 ================= -->
  <h2>Before vs. After: Why Memory Matters</h2>
  <p>Instead of just saying &ldquo;my agent works,&rdquo; I built <strong>both</strong> a simple frame-by-frame version and my smart agent inside the app&rsquo;s <strong>Ablation Lab</strong> so you can compare them live on the exact same 24-frame day:</p>

  <table>
    <thead>
      <tr>
        <th style="width:36%;">What We Measured</th>
        <th style="width:21%;">Basic (No Memory)</th>
        <th style="width:21%;">My Agent (With Memory)</th>
        <th style="width:22%;">Result</th>
      </tr>
    </thead>
    <tbody>
      <tr><td>Total alerts sent</td><td>16 alerts</td><td><strong>8 alerts</strong></td><td class="win">50% less noise</td></tr>
      <tr><td>Duplicate alerts (same person)</td><td>8 repeats</td><td><strong>0 repeats</strong></td><td class="win">100% removed</td></tr>
      <tr><td>Routine daytime van false alarms</td><td>2 false alarms</td><td><strong>0 false alarms</strong></td><td class="win">Eliminated</td></tr>
      <tr><td>Repeat vehicle visits caught</td><td>0 (missed)</td><td><strong>2</strong> (F150 &amp; van)</td><td class="win">+2 caught</td></tr>
      <tr><td>Drone safety warnings (battery/wind)</td><td>0 (missed)</td><td><strong>2 warnings</strong></td><td class="win">+2 caught</td></tr>
      <tr><td>Frames needing heavy AI vision</td><td>24 / 24 (100%)</td><td><strong>7 / 24 (29%)</strong></td><td class="win">66.8% cheaper</td></tr>
      <tr><td>Search time per query</td><td class="muted">Slow full scan</td><td><strong>~1.0 ms</strong></td><td class="win">Instant lookup</td></tr>
    </tbody>
  </table>

  <div class="callout green">
    <strong>Honest note on AI savings:</strong> That <strong>66.8%</strong> saving is on a busy demo reel packed with incidents (7 of 24 frames are high-risk). On a normal quiet home day (less than 1% unusual frames), this design saves <strong>over 94%</strong> on vision AI cost.
  </div>

  <h2>Example Outputs You Can Try Live</h2>
  <div class="ex-box">
    <div><span class="tag log">Log</span> &ldquo;Blue Ford F150 spotted at garage, 12:00.&rdquo; <em>(Linked as Visit #2 &mdash; first seen at 08:12)</em></div>
    <div><span class="tag alert">Alert</span> &ldquo;Person in dark hoodie loitering at main gate, 00:01.&rdquo; <em>(4 frames merged into 1 alert &mdash; suggests spotlight deterrence + notify security)</em></div>
    <div><span class="tag find">Search</span> &ldquo;show all truck events&rdquo; &rarr; Instantly returns all <strong>Ford F150</strong> frames in ~1 ms.</div>
    <div><span class="tag find">Q&amp;A</span> &ldquo;What objects were in the video?&rdquo; &rarr; Clear answer with clickable proof frame IDs.</div>
  </div>

  <h2>Real-Looking Aerial Scenes Tracked by the Agent (10 Total)</h2>
  <div class="gal-2">
    <div class="pic">
      <img src="{gate_uri}" alt="Midnight main gate" />
      <div class="cap"><strong>Midnight Loitering (FRM-001..004):</strong> 4 frames merged into 1 critical gate alert.</div>
    </div>
    <div class="pic">
      <img src="{garage_uri}" alt="Blue Ford F150" />
      <div class="cap"><strong>Repeat Truck Visit (FRM-017):</strong> Blue Ford F150 recognized returning at 12:00.</div>
    </div>
  </div>
  <div class="gal-3">
    <div class="pic">
      <img src="{fire_uri}" alt="Garage smoke and fire" />
      <div class="cap"><strong>Smoke / Fire Trigger:</strong> Instant critical alert + upwind safety advice.</div>
    </div>
    <div class="pic">
      <img src="{deer_uri}" alt="Deer along wall" />
      <div class="cap"><strong>Wildlife (FRM-009):</strong> Two deer logged quietly &mdash; zero false alarm spam.</div>
    </div>
    <div class="pic">
      <img src="{pkg_uri}" alt="Unattended package" />
      <div class="cap"><strong>Package (FRM-019):</strong> Unattended box spotted near the garage door.</div>
    </div>
  </div>

  <div class="page-break"></div>

  <!-- ================= PAGE 3 ================= -->
  <h2>Tools I Picked (And Why)</h2>
  <table>
    <thead>
      <tr><th style="width:22%;">Part</th><th style="width:26%;">Tool Chosen</th><th>Simple Reason (vs. Alternative)</th></tr>
    </thead>
    <tbody>
      <tr><td>Live Backend</td><td><strong>FastAPI + WebSockets</strong></td><td>Fast Python API pushing live telemetry &amp; alerts (simpler async than Flask).</td></tr>
      <tr><td>Frame Search</td><td><strong>SQLite + FTS5</strong></td><td>Zero extra DB server; ~1 ms search with synonyms (over heavy vector DB for MVP).</td></tr>
      <tr><td>Image HUD</td><td><strong>Pillow (pure Python)</strong></td><td>Draws boxes &amp; telemetry right on frames without bulky C++ OpenCV installs.</td></tr>
      <tr><td>Memory</td><td><strong>Custom Python Tracker</strong></td><td>Deterministic repeat-visit &amp; dwell rules (more testable than LangChain chat memory).</td></tr>
      <tr><td>Live Hosting</td><td><strong>Google Cloud Run</strong></td><td>Free HTTPS link with WebSocket support; sleeps when idle.</td></tr>
      <tr><td>Auto Testing</td><td><strong>GitHub Actions + Pytest</strong></td><td>Runs linter &amp; all 21 tests automatically on every push.</td></tr>
    </tbody>
  </table>
  <p style="font-size:8.2pt;color:#445668;"><strong>In production with GPUs:</strong> On-dock <strong>YOLOv9 + ByteTrack</strong> + <strong>CLIP</strong> for repeat-car matching (chosen over BLIP because CLIP matches similar vehicles much faster), calling <strong>Gemini / Qwen-VL</strong> only on high-risk frames.</p>

  <h2>Assumptions</h2>
  <div class="callout" style="margin:4px 0 6px;">
    <strong>Dataset:</strong> Simulated 24-frame day + 10 AI-generated aerial photos (no live drone hardware needed). &nbsp;&bull;&nbsp;
    <strong>Rules:</strong> Quiet hours = <code>22:00&ndash;05:00</code>; repeat visit = <code>&gt;20 min gap</code> or <code>exit&rarr;enter</code>. &nbsp;&bull;&nbsp;
    <strong>AI Model Mode:</strong> Runs locally with zero API keys so the live link never crashes (optional <code>GEMINI_API_KEY</code> / <code>OPENAI_API_KEY</code> upgrades text phrasing).
  </div>

  <h2>Testing (Dynamic Inputs &amp; Emergency Scenarios) + Bugs Fixed</h2>
  <p style="font-size:8.2pt;"><strong>21/21 automated tests pass</strong> (CI + live <em>Run Tests Now</em>) covering <em>dynamic inputs</em> (3rd F150 visit, toggling rule <code>R03</code> live, ack persistence) and <em>emergencies</em> (garage smoke/fire, midnight gate loitering, side-gate breach, low battery 14% RTH, high wind 14.8 m/s, WebSocket live inject).</p>
  <ul class="fix-list">
    <li><strong>1. Search missed the truck:</strong> <em>&ldquo;show all truck events&rdquo;</em> returned 1 frame (caption said <em>Ford F150</em>). Added synonym matching (<code>truck &rarr; f150, ford, pickup</code>) &rarr; 100% recall.</li>
    <li><strong>2. Cloud Run startup crash:</strong> Slim Python 3.13 lacked <code>libsqlite3.so.0</code>. Added a 3-line fallback to bundled <code>pysqlite3-binary</code>.</li>
    <li><strong>3. CI import error:</strong> GitHub Actions couldn&rsquo;t import <code>app</code>. Added <code>pythonpath = ["."]</code> and turned CI green.</li>
    <li><strong>4. Live browser QA fixes:</strong> Fixed faded <code>LIVE FEED</code> badge, stuck <code>DOCK-01 READY</code> pill, overlapping radar text, and isolated live tests on a temp DB.</li>
  </ul>

  <h2>Scaling From 1 Drone to 1,000+ Drones</h2>
  <table>
    <thead>
      <tr><th style="width:22%;">Area</th><th style="width:28%;">Today (1 Dock)</th><th>At Scale (1,000+ Docks)</th></tr>
    </thead>
    <tbody>
      <tr><td>Video &amp; Sensors</td><td>WebSocket + REST</td><td>RTSP live video + <strong>Kafka</strong> queues split by dock ID</td></tr>
      <tr><td>Object Detection</td><td>Simulated + Pillow HUD</td><td>Edge GPU (<strong>Jetson Orin</strong>) running YOLOv9 + ByteTrack</td></tr>
      <tr><td>Search &amp; Storage</td><td>SQLite FTS5 (~1 ms)</td><td><strong>TimescaleDB</strong> (telemetry) + <strong>pgvector / Qdrant</strong> (images)</td></tr>
      <tr><td>Memory</td><td>In-process Python</td><td><strong>Flink / Bytewax</strong> sliding time windows per property</td></tr>
      <tr><td>Reliability</td><td>21 tests + CI healthcheck</td><td>Accuracy dashboards, shadow rule testing, heartbeat alerts</td></tr>
    </tbody>
  </table>

  <div class="summary-grid" style="margin-top:6px;">
    <div class="card">
      <h3>How I Used AI Tools (Specifics)</h3>
      <p>Before prompting, I designed the <strong>Baseline vs. Smart Agent</strong> test from the rubric. AI wrote the first FastAPI/WebSocket routes, CSS layout, and 10 aerial photos. I rewrote the FTS5 query to add synonyms, raised the VLM cutoff to <code>risk &ge; 70</code> for honest savings, fixed Cloud Run&rsquo;s SQLite crash, and ran live browser QA.</p>
    </div>
    <div class="card">
      <h3>New Tools Learned &amp; Next Steps</h3>
      <p><strong>New to me:</strong> SQLite FTS5 (BM25 + stemming), FastAPI WebSockets, Pillow HUD overlays, midnight wrap-around math, and Cloud Run deploys.<br/><strong>Next:</strong> Real <code>.mp4</code> upload + YOLOv9, map no-go zones, true/false alarm feedback, and FlytBase dock commands.</p>
    </div>
  </div>

  <div class="callout" style="margin-top:8px;text-align:center;">
    <strong>Try everything live:</strong> <a href="{LIVE_URL}">{LIVE_URL}</a> &nbsp;&bull;&nbsp;
    <strong>Source &amp; CI:</strong> <a href="{GITHUB_URL}">{GITHUB_URL}</a>
  </div>

</body>
</html>
"""
    OUT_HTML.write_text(html, encoding="utf-8")
    subprocess.run(
        [
            "google-chrome",
            "--headless=new",
            "--disable-gpu",
            "--no-sandbox",
            f"--print-to-pdf={OUT_PDF}",
            "--no-pdf-header-footer",
            f"file://{OUT_HTML}",
        ],
        check=True,
    )
    OUT_HTML.unlink(missing_ok=True)
    print(f"Generated {OUT_PDF} ({OUT_PDF.stat().st_size / 1024:.1f} KB)")


if __name__ == "__main__":
    main()
