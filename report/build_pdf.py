"""Generate a publication-grade v2.0 PDF submission report via headless Google Chrome."""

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
<title>FlytBase Drone Security Analyst Agent — Report v2.0</title>
<style>
  @page {{
    size: A4;
    margin: 10mm 12mm 11mm 12mm;
  }}
  * {{ box-sizing: border-box; }}
  body {{
    margin: 0;
    font-family: "Inter", "Segoe UI", Arial, sans-serif;
    color: #16202a;
    font-size: 8.6pt;
    line-height: 1.38;
  }}
  a {{ color: #1d64b8; text-decoration: none; }}
  .cover {{
    padding: 15px 19px;
    border-radius: 9px;
    background: #0e141c;
    color: #eef3f8;
    margin-bottom: 10px;
  }}
  .cover a {{ color: #7cc0ff; }}
  .eyebrow {{
    font-family: "JetBrains Mono", monospace;
    font-size: 7.2pt;
    letter-spacing: 0.1em;
    text-transform: uppercase;
    color: #5ca7f7;
    margin-bottom: 4px;
  }}
  .cover h1 {{ margin: 0 0 4px; font-size: 17.5pt; letter-spacing: -0.02em; }}
  .cover p {{ margin: 0; color: #b4c2d1; font-size: 8.8pt; }}
  .links-bar {{
    margin-top: 8px;
    font-family: "JetBrains Mono", monospace;
    font-size: 7.4pt;
    color: #c5d4e5;
  }}
  .meta-row {{
    display: grid;
    grid-template-columns: repeat(4, 1fr);
    gap: 10px;
    margin-top: 9px;
    padding-top: 8px;
    border-top: 1px solid #243040;
  }}
  .meta-k {{
    font-size: 6.8pt;
    text-transform: uppercase;
    color: #8294a8;
    letter-spacing: 0.06em;
  }}
  .meta-v {{
    font-family: "JetBrains Mono", monospace;
    font-size: 10.6pt;
    font-weight: 700;
    color: #ffffff;
    margin-top: 2px;
  }}
  .meta-v.green {{ color: #43cb91; }}
  .meta-v.blue {{ color: #67aef8; }}

  h2 {{
    font-size: 10.8pt;
    margin: 9px 0 4px;
    padding-bottom: 2px;
    border-bottom: 1.5px solid #d5dde7;
    color: #0e1620;
    page-break-after: avoid;
  }}
  p {{ margin: 3px 0 5px; }}
  ul {{ margin: 3px 0 6px; padding-left: 16px; }}
  li {{ margin-bottom: 2px; }}
  code {{
    font-family: "JetBrains Mono", monospace;
    font-size: 7.8pt;
    background: #eef2f6;
    padding: 0.5px 3px;
    border-radius: 3px;
  }}
  table {{
    width: 100%;
    border-collapse: collapse;
    margin: 5px 0 7px;
    font-size: 8pt;
  }}
  th, td {{
    border: 1px solid #d7dfe8;
    padding: 4px 6.5px;
    text-align: left;
    vertical-align: top;
  }}
  th {{ background: #f2f5f9; font-weight: 600; color: #203040; }}
  .num {{ font-family: "JetBrains Mono", monospace; font-weight: 600; }}
  .gain {{ color: #0f7f52; font-weight: 700; }}
  .callout {{
    padding: 7px 10px;
    border-left: 3px solid #2d7fd6;
    background: #f3f7fc;
    border-radius: 0 5px 5px 0;
    font-size: 8.1pt;
    margin: 6px 0 8px;
  }}
  .shot-box {{
    margin: 6px 0 4px;
    border: 1px solid #cfd8e3;
    border-radius: 7px;
    overflow: hidden;
    background: #0d1117;
  }}
  .shot-box img {{ width: 100%; display: block; max-height: 300px; object-fit: cover; object-position: top; }}
  .shot-cap {{
    padding: 4px 9px;
    background: #f4f6f9;
    color: #465768;
    font-size: 7.5pt;
    border-top: 1px solid #d8e0e8;
  }}
  .two-col {{ display: grid; grid-template-columns: 1fr 1fr; gap: 8px; }}
  .three-col {{ display: grid; grid-template-columns: 1fr 1fr 1fr; gap: 8px; }}
  .thumb-card {{ border: 1px solid #d5dde7; border-radius: 6px; overflow: hidden; }}
  .thumb-card img {{ width: 100%; display: block; max-height: 122px; object-fit: cover; }}
  .thumb-card div {{ padding: 3.5px 6.5px; font-size: 7.4pt; background: #f7f9fb; }}
  .page-break {{ page-break-before: always; }}
  .diagram {{
    width: 100%;
    height: auto;
    border: 1px solid #d8e0e8;
    border-radius: 7px;
    background: #fafcfe;
    padding: 4px;
    margin: 4px 0 5px;
  }}
</style>
</head>
<body>

  <div class="cover">
    <div class="eyebrow">FlytBase Hiring Assignment &bull; Agentic AI Engineer &bull; v2.0</div>
    <h1>Drone Security Analyst Agent</h1>
    <p>Real-Time WebSocket/SSE Telemetry Stream, Pillow Vision HUD Annotation, Stateful Temporal Scene Graph (TSG), and SQLite FTS5 Frame-by-Frame Indexing for Autonomous Docked Security Drones.</p>
    <div class="links-bar">
      <strong>Live App:</strong> <a href="{LIVE_URL}">{LIVE_URL}</a><br/>
      <strong>GitHub Repo:</strong> <a href="{GITHUB_URL}">{GITHUB_URL}</a>
    </div>
    <div class="meta-row">
      <div><div class="meta-k">Alert Noise Reduction</div><div class="meta-v green">&minus;50.0%</div></div>
      <div><div class="meta-k">VLM Token Savings</div><div class="meta-v green">&minus;66.8%</div></div>
      <div><div class="meta-k">FTS5 Query Latency</div><div class="meta-v blue">~1.0 ms</div></div>
      <div><div class="meta-k">Automated Tests (CI)</div><div class="meta-v green">21 / 21 PASS</div></div>
    </div>
  </div>

  <h2>1. Feature Spec</h2>
  <p><strong>Value to a Property Owner:</strong> Docked security drones produce far more video and telemetry than any human can monitor continuously. Naive per-frame alarms cause <em>alert fatigue</em> on routine activity while missing <em>cross-frame patterns</em> like repeat vehicle visits or multi-minute loitering. This agent acts as an always-on analyst that remembers the full day, streams live telemetry, deduplicates noise, annotates frames with Python/Pillow HUD overlays, cites exact evidence frames, and answers follow-up questions in ~1 ms.</p>
  <ul>
    <li><strong>Requirement 1 &mdash; Real-Time Multimodal Ingestion &amp; Indexing:</strong> Stream synchronized drone telemetry (<code>timestamp</code>, <code>zone</code>, <code>GPS</code>, <code>altitude</code>, <code>battery</code>, <code>wind</code>, <code>signal_dbm</code>, <code>dock_status</code>) and frame descriptions over WebSockets/SSE into SQLite FTS5 with semantic synonym expansion.</li>
    <li><strong>Requirement 2 &mdash; Stateful Cross-Frame Reasoning &amp; Alerting:</strong> Track canonical entities across the full timeline, separate continuous presence from distinct return visits (e.g., <em>blue Ford F150 entered twice today</em>), compute loitering dwell duration, and raise immediate security + drone-safety alerts with actionable recommendations.</li>
    <li><strong>Requirement 3 &mdash; Live Mission-Control Console, Summary &amp; Q&amp;A:</strong> Deliver a hosted Operations Console with a live IST clock, pulsing <code>LIVE FEED</code>, SVG sparklines, radar map with flight trail, scrolling event log, 6 one-click emergency triggers, one-sentence AI summary, cited Q&amp;A, and an in-app 21-test runner.</li>
  </ul>

  <h2>2. System Architecture (v2.0 Real-Time Hybrid Pipeline)</h2>
  <svg class="diagram" viewBox="0 0 820 158" xmlns="http://www.w3.org/2000/svg">
    <defs>
      <marker id="arr" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
        <path d="M 0 1 L 10 5 L 0 9 z" fill="#4f647a" />
      </marker>
    </defs>
    <g font-family="Inter, Arial, sans-serif">
      <rect x="8" y="28" width="118" height="72" rx="7" fill="#edf4fc" stroke="#4d9df6" stroke-width="1.4"/>
      <text x="67" y="51" text-anchor="middle" font-size="9.2" font-weight="700" fill="#10253c">Live Feed &amp;</text>
      <text x="67" y="63" text-anchor="middle" font-size="9.2" font-weight="700" fill="#10253c">1 Hz Telemetry</text>
      <text x="67" y="81" text-anchor="middle" font-size="7.3" fill="#40566e">10 aerial scenes + GPS</text>

      <line x1="126" y1="64" x2="146" y2="64" stroke="#4f647a" stroke-width="1.5" marker-end="url(#arr)"/>

      <rect x="148" y="28" width="118" height="72" rx="7" fill="#ffffff" stroke="#8aa0b8" stroke-width="1.3"/>
      <text x="207" y="50" text-anchor="middle" font-size="9" font-weight="700" fill="#142230">Tier 1 Perception</text>
      <text x="207" y="64" text-anchor="middle" font-size="7.3" fill="#4c6278">perception + vision.py</text>
      <text x="207" y="79" text-anchor="middle" font-size="7.2" fill="#5b7085">Entities, bboxes,</text>
      <text x="207" y="90" text-anchor="middle" font-size="7.2" fill="#5b7085">Pillow HUD JPEGs</text>

      <line x1="266" y1="64" x2="286" y2="64" stroke="#4f647a" stroke-width="1.5" marker-end="url(#arr)"/>

      <rect x="288" y="28" width="118" height="72" rx="7" fill="#ffffff" stroke="#8aa0b8" stroke-width="1.3"/>
      <text x="347" y="50" text-anchor="middle" font-size="9" font-weight="700" fill="#142230">SQLite + FTS5</text>
      <text x="347" y="64" text-anchor="middle" font-size="7.3" fill="#4c6278">database.py</text>
      <text x="347" y="79" text-anchor="middle" font-size="7.2" fill="#5b7085">BM25, synonyms,</text>
      <text x="347" y="90" text-anchor="middle" font-size="7.2" fill="#5b7085">pysqlite3 fallback</text>

      <line x1="406" y1="64" x2="426" y2="64" stroke="#4f647a" stroke-width="1.5" marker-end="url(#arr)"/>

      <rect x="428" y="28" width="118" height="72" rx="7" fill="#eef9f4" stroke="#34b37e" stroke-width="1.4"/>
      <text x="487" y="50" text-anchor="middle" font-size="9" font-weight="700" fill="#0d3b29">Temporal Memory</text>
      <text x="487" y="64" text-anchor="middle" font-size="7.3" fill="#2c6f53">temporal_memory.py</text>
      <text x="487" y="79" text-anchor="middle" font-size="7.2" fill="#2d634d">Visit episodes,</text>
      <text x="487" y="90" text-anchor="middle" font-size="7.2" fill="#2d634d">dwell, repeat count</text>

      <line x1="546" y1="64" x2="566" y2="64" stroke="#4f647a" stroke-width="1.5" marker-end="url(#arr)"/>

      <rect x="568" y="28" width="112" height="72" rx="7" fill="#fff7ec" stroke="#e2a03f" stroke-width="1.4"/>
      <text x="624" y="50" text-anchor="middle" font-size="9" font-weight="700" fill="#5a3808">Rules + Stream</text>
      <text x="624" y="64" text-anchor="middle" font-size="7.3" fill="#825617">rules + realtime.py</text>
      <text x="624" y="79" text-anchor="middle" font-size="7.2" fill="#704a16">R01–R06, WS/SSE,</text>
      <text x="624" y="90" text-anchor="middle" font-size="7.2" fill="#704a16">Alert webhooks</text>

      <line x1="680" y1="64" x2="700" y2="64" stroke="#4f647a" stroke-width="1.5" marker-end="url(#arr)"/>

      <rect x="702" y="28" width="110" height="72" rx="7" fill="#0e141c" stroke="#2f4156" stroke-width="1.4"/>
      <text x="757" y="49" text-anchor="middle" font-size="8.9" font-weight="700" fill="#ffffff">Cloud Run UI</text>
      <text x="757" y="63" text-anchor="middle" font-size="7.3" fill="#92a8bf">FastAPI + CLI</text>
      <text x="757" y="78" text-anchor="middle" font-size="7.1" fill="#6ab0f9">Live HUD, Q&amp;A,</text>
      <text x="757" y="89" text-anchor="middle" font-size="7.1" fill="#6ab0f9">Ablation, 21 tests</text>

      <path d="M 624 100 L 624 128 L 757 128 L 757 102" fill="none" stroke="#c94b44" stroke-width="1.2" stroke-dasharray="4 3" marker-end="url(#arr)"/>
      <rect x="440" y="117" width="230" height="22" rx="4" fill="#fdf1f0" stroke="#e5534b" stroke-width="0.9"/>
      <text x="555" y="131" text-anchor="middle" font-size="7.6" font-weight="600" fill="#992a24">Tier 2 VLM/LLM Escalation (risk &ge; 70 only &rarr; 66.8% saved)</text>
    </g>
  </svg>

  <div class="shot-box">
    <img src="{ops_uri}" alt="Live Cloud Run Operations Console v2.0" />
    <div class="shot-cap"><strong>Figure 1:</strong> Live Google Cloud Run deployment (<code>asia-south1</code>) displaying the auto-connected <code>LIVE WS</code> indicator, live IST clock, synced <code>DOCK-01 AIRBORNE</code> badge, high-contrast <code>LIVE FEED</code> overlay, uplink telemetry strip, live toast (<code>FRM-025</code>), and prioritized <code>CRITICAL</code> Smoke/Fire alert.</div>
  </div>

  <div class="page-break"></div>

  <h2>3. Experimentation &amp; Ablation Study (30% Evaluation Focus)</h2>
  <p>To go beyond a stateless prompt wrapper, I implemented both a <strong>Stateless Per-Frame Baseline</strong> and the proposed <strong>Stateful Temporal Agent</strong> side-by-side inside the dashboard&rsquo;s <strong>Ablation Lab</strong>:</p>
  <table>
    <thead>
      <tr>
        <th>Metric (24-Frame Choreographed Patrol)</th>
        <th>Stateless Per-Frame Baseline</th>
        <th>Stateful Temporal Agent (Proposed)</th>
        <th>Measured Gain</th>
      </tr>
    </thead>
    <tbody>
      <tr><td>Total Alerts Raised</td><td class="num">16</td><td class="num">8</td><td class="gain">&minus;50.0% alert noise</td></tr>
      <tr><td>Duplicate Alerts (same incident across frames)</td><td class="num">8</td><td class="num">0</td><td class="gain">100% deduplicated</td></tr>
      <tr><td>Passing Daytime Van False Alarms</td><td class="num">2</td><td class="num">0</td><td class="gain">Eliminated</td></tr>
      <tr><td>Repeat Vehicle Visits Detected</td><td class="num">0 (missed)</td><td class="num">2 (F150, van)</td><td class="gain">+2 caught</td></tr>
      <tr><td>Drone Telemetry Safety Alerts (Battery / Wind)</td><td class="num">0 (missed)</td><td class="num">2 (RTH, wind)</td><td class="gain">+2 caught</td></tr>
      <tr><td>High-Res VLM Frames Escalated</td><td class="num">24 / 24 (100%)</td><td class="num">7 / 24 (29%)</td><td class="gain">&minus;66.8% token spend</td></tr>
      <tr><td>Estimated VLM Token Cost (1,150/img; 65/text)</td><td class="num">27,600 tokens</td><td class="num">9,155 tokens</td><td class="gain">18,445 tokens saved</td></tr>
      <tr><td>Mean FTS5 Natural-Language Query Latency</td><td class="num">Linear scan</td><td class="num">~0.98&ndash;1.26 ms</td><td class="gain">Sub-2 ms lookup</td></tr>
    </tbody>
  </table>

  <svg class="diagram" viewBox="0 0 820 128" xmlns="http://www.w3.org/2000/svg">
    <g font-family="Inter, Arial, sans-serif">
      <text x="20" y="22" font-size="9.8" font-weight="700" fill="#182736">Alert Volume (lower noise, higher precision)</text>
      <text x="20" y="44" font-size="8.3" fill="#4b5e73">Stateless Baseline</text>
      <rect x="145" y="33" width="230" height="14" rx="4" fill="#e2a03f"/>
      <text x="383" y="44" font-size="8.3" font-weight="700" fill="#5e3d0a">16 (8 dupes)</text>
      <text x="20" y="66" font-size="8.3" fill="#4b5e73">Stateful TSG Agent</text>
      <rect x="145" y="55" width="115" height="14" rx="4" fill="#34b37e"/>
      <text x="268" y="66" font-size="8.3" font-weight="700" fill="#0f7f52">8 (0 dupes, &minus;50%)</text>

      <text x="455" y="22" font-size="9.8" font-weight="700" fill="#182736">Estimated VLM Tokens (24-frame reel)</text>
      <text x="455" y="44" font-size="8.3" fill="#4b5e73">Every-Frame VLM</text>
      <rect x="570" y="33" width="190" height="14" rx="4" fill="#e2a03f"/>
      <text x="766" y="44" font-size="8.3" font-weight="700" fill="#5e3d0a">27.6k</text>
      <text x="455" y="66" font-size="8.3" fill="#4b5e73">Two-Tier Hybrid</text>
      <rect x="570" y="55" width="63" height="14" rx="4" fill="#34b37e"/>
      <text x="640" y="66" font-size="8.3" font-weight="700" fill="#0f7f52">9.2k (&minus;66.8%)</text>

      <rect x="20" y="84" width="780" height="32" rx="5" fill="#f1f6fc" stroke="#cfe0f2"/>
      <text x="34" y="104" font-size="8.2" fill="#23405f"><strong>Honest Scale Note:</strong> 66.8% savings is measured on an incident-packed highlight reel (7/24 frames high-risk). On a real 24h quiet stream (1 fps = 86,400 frames, &lt;1% anomalies), two-tier escalation cuts VLM token cost by <strong>&gt;94%</strong>.</text>
    </g>
  </svg>

  <h2>4. Sample Photorealistic Tracked Aerial Scenes (10 Unique Scenes)</h2>
  <div class="two-col" style="margin-top:4px;">
    <div class="thumb-card">
      <img src="{gate_uri}" alt="Midnight main gate" />
      <div><strong>FRM-001..004 (00:01&ndash;00:05):</strong> 4 loitering frames merged into <strong>1 Critical Alert</strong> with dwell time &amp; deterrence action.</div>
    </div>
    <div class="thumb-card">
      <img src="{garage_uri}" alt="Blue Ford F150 garage" />
      <div><strong>FRM-017 (12:00):</strong> <em>&ldquo;Blue Ford F150 spotted at garage, 12:00.&rdquo;</em> Correlated as <strong>Visit #2</strong> (first seen 08:12).</div>
    </div>
  </div>
  <div class="three-col" style="margin-top:8px;">
    <div class="thumb-card">
      <img src="{fire_uri}" alt="Garage smoke and fire" />
      <div><strong>Smoke / Fire Trigger:</strong> Night flame &amp; plume (<code>garage_fire.jpg</code>, 93% conf).</div>
    </div>
    <div class="thumb-card">
      <img src="{deer_uri}" alt="Deer along perimeter" />
      <div><strong>FRM-009 Wildlife:</strong> Two deer crossing wall (<code>deer_perimeter.jpg</code>, 88% conf).</div>
    </div>
    <div class="thumb-card">
      <img src="{pkg_uri}" alt="Unattended garage package" />
      <div><strong>FRM-019 Hazard:</strong> Unattended box (<code>package_garage.jpg</code>, 91% conf).</div>
    </div>
  </div>

  <div class="page-break"></div>

  <h2>5. Assumptions &amp; Tool Choices</h2>
  <ul>
    <li><strong>FastAPI + WebSockets + SSE:</strong> Typed Pydantic v2 contracts with real-time 1 Hz telemetry ticks, bidirectional <code>/ws/live</code> controls, Server-Sent Events (<code>/api/stream/sse</code>), and optional alert webhooks (<code>ALERT_WEBHOOK_URL</code>).</li>
    <li><strong>SQLite + FTS5 (WAL) + <code>pysqlite3-binary</code>:</strong> Zero-dependency edge index (~1 ms query latency, BM25 + porter stemming + semantic synonym expansion) that runs seamlessly on Cloud Run&rsquo;s slim <code>python313</code> base image.</li>
    <li><strong>Pure-Python Vision HUD (<code>app/vision.py</code>):</strong> Pillow analyzes real pixel luminance, contrast, RGB, and thermal recommendation, and renders downloadable HUD-annotated JPEGs (<code>/api/frames/{{id}}/annotated.jpg</code>) with zero C++ CV bloat.</li>
    <li><strong>Explicit Temporal Scene Graph + Optional LLM Hook:</strong> Episode boundaries (20-min gap OR <code>exit&rarr;enter</code>, midnight wrap-around) are deterministic and unit-tested. Optional <code>GEMINI_API_KEY</code> / <code>OPENAI_API_KEY</code> upgrades summary &amp; Q&amp;A phrasing.</li>
    <li><strong>Production Vision Upgrade Path:</strong> Swap captioner with on-dock <strong>YOLOv9 + ByteTrack</strong> (30 fps) + <strong>CLIP ViT-B/32</strong> embeddings (chosen over BLIP for fast re-ID), escalating only high-risk keyframes to <strong>Qwen2.5-VL / Gemini 2.0 Flash</strong>.</li>
  </ul>

  <h2>6. Testing, CI &amp; Real Engineering Issues Fixed</h2>
  <p>An automated <strong>21-case Python test suite</strong> (<code>tests/test_agent.py</code> [14] + <code>tests/test_realtime.py</code> [7]) validates FTS5 search, midnight loitering merge, repeat vehicles, safety alerts, dynamic smoke/fire injection, rule toggling, WebSocket ping/step/inject, Pillow HUD JPEGs, CLI subcommands, and ablation gains. <strong>All 21/21 pass</strong> locally, in <strong>GitHub Actions CI</strong> (<code>ruff</code> + <code>pytest</code>), and live inside the app&rsquo;s <strong>Simulate &amp; Test</strong> tab.</p>
  <div class="callout">
    <strong>Key defects caught and solved during iteration:</strong><br/>
    1. <em>FTS5 Recall Bug:</em> <code>"show all truck events"</code> initially returned 1 frame because captions said <em>&ldquo;Blue Ford F150&rdquo;</em>; semantic synonym expansion raised recall to all F150 frames.<br/>
    2. <em>Cloud Run <code>libsqlite3</code> / <code>GLIBC_2.38</code> Failure:</em> Cloud Run&rsquo;s slim Python 3.13 base lacked <code>libsqlite3.so.0</code> and ran older glibc. Solved cleanly with statically linked <code>pysqlite3-binary</code> (<code>manylinux2014_x86_64</code>) via a 3-line fallback in <code>app/database.py</code>.<br/>
    3. <em>GitHub Actions CI <code>PYTHONPATH</code>:</em> Added <code>pythonpath = ["."]</code> in <code>pyproject.toml</code> and switched CI to <code>python -m pytest -v</code> so package imports resolve cleanly.<br/>
    4. <em>Live Browser Visual QA Fixes:</em> Fixed translucent <code>LIVE FEED</code> badge washout on daylight trees, synced top-bar <code>DOCK-01</code> pill to live flight state, offset radar labels away from the pulsing ring, and isolated <code>/api/tests/run</code> to a temp DB so running live tests never resets active demo data.
  </div>

  <h2>7. Scaling From 1 Dock to 1,000+ Drones</h2>
  <table>
    <thead>
      <tr><th>Layer</th><th>Prototype (1 Dock)</th><th>Production Fleet (1,000+ Docks)</th></tr>
    </thead>
    <tbody>
      <tr><td>Stream Ingestion</td><td>WebSocket <code>/ws/live</code> + REST</td><td>RTSP/WebRTC + MQTT/MAVLink into <strong>Kafka / NATS</strong> partitioned by <code>dock_id</code></td></tr>
      <tr><td>Perception</td><td>Hybrid parser + Pillow HUD</td><td>Edge <strong>Jetson Orin</strong> (YOLOv9 + ByteTrack + CLIP); transmit metadata + keyframes only</td></tr>
      <tr><td>Index &amp; Memory</td><td>SQLite + FTS5 (~1.0 ms)</td><td><strong>TimescaleDB</strong> (telemetry) + <strong>pgvector / Qdrant</strong> (CLIP) + <strong>Flink / Bytewax</strong> windows</td></tr>
      <tr><td>VLM Escalation</td><td>Rule gate (<code>risk &ge; 70</code>)</td><td>Async GPU queue with per-tenant token budgets; anomaly &amp; Q&amp;A queries only</td></tr>
      <tr><td>Reliability</td><td>Healthcheck + 21 tests + CI</td><td>Shadow-mode rule rollouts, precision/recall dashboards, dock heartbeat watchdog</td></tr>
    </tbody>
  </table>

  <h2>8. AI Tool Usage, Learnings &amp; Next Steps</h2>
  <p><strong>AI Workflow:</strong> Mapped the FlytBase rubric (Experimentation 30%, Correctness 25%, Reasoning/Scalability 25%, Documentation/Process 20%) before prompting. AI tools accelerated FastAPI/WebSocket scaffolding, Pillow HUD rendering, dashboard styling, and 10 photorealistic aerial frames; I directed architecture, debugging, Cloud Run hosting, CI, browser QA, and honest cost/noise benchmarking.</p>
  <p><strong>New Tools Learned:</strong> SQLite FTS5 with porter stemming + BM25 ranking, FastAPI WebSocket/SSE fan-out, Pillow alpha-composited HUD rendering, Google Cloud Run <code>--no-build</code> Python 3.13 deployment, and midnight-wrapping visit episode detection.</p>
  <p><strong>Next Steps:</strong> (1) Upload real <code>.mp4</code> drone footage with OpenCV keyframe extraction + YOLOv9/CLIP indexing; (2) interactive polygon geofencing on the aerial map; (3) human-in-the-loop true/false-positive feedback auto-tuning rule thresholds; (4) closed-loop FlytBase dock command simulation (spotlight, plate zoom, standby dock handoff).</p>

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
