"""Command-line interface for the FlytBase Drone Security Analyst Agent.

Subcommands:
  serve     Launch the FastAPI + WebSocket real-time Operations Console
  live      Stream a real-time patrol simulation directly in your terminal
  search    Query the SQLite FTS5 frame-by-frame index
  ask       Ask a citation-grounded follow-up question over the patrol memory
  summary   Print the one-sentence AI patrol summary
  ablation  Show Stateless vs. Stateful benchmark comparison
  test      Run the automated unit & integration test suite
"""

from __future__ import annotations

import argparse
import asyncio
import json
import subprocess
import sys
import time
from pathlib import Path

from app.agent import DroneSecurityAgent
from app.models import FrameInput
from app.realtime import SCENARIOS

BASE_DIR = Path(__file__).resolve().parent.parent


def _cmd_serve(args: argparse.Namespace) -> int:
    import uvicorn

    uvicorn.run("app.main:app", host=args.host, port=args.port, reload=args.reload)
    return 0


async def _run_live_stream(args: argparse.Namespace) -> int:
    agent = DroneSecurityAgent()
    frames = agent.db.get_all_frames()
    if args.limit > 0:
        frames = frames[: args.limit]
    known_alerts = set()

    print("=" * 78)
    print("  FLYTBASE DRONE SECURITY ANALYST AGENT — REAL-TIME TERMINAL STREAM")
    print("=" * 78)
    print(f"  Frames queued : {len(frames)} | Speed: {args.speed:.1f}x | DB: {agent.db.db_path}")
    print("-" * 78)

    for idx, frame in enumerate(frames, start=1):
        t0 = time.perf_counter()
        # Simulate real-time lookup latency on the live FTS5 index
        _ = agent.db.search_frames(zone=frame.telemetry.zone)
        idx_ms = (time.perf_counter() - t0) * 1000.0
        t = frame.telemetry
        risk_badge = "CRIT" if frame.risk_score >= 85 else "HIGH" if frame.risk_score >= 65 else "MED " if frame.risk_score >= 40 else "LOW "
        print(
            f"[{idx:02d}/{len(frames):02d}] {t.timestamp} | {t.zone:<15} | "
            f"ALT {t.altitude_m:4.1f}m BAT {t.battery_pct:3.0f}% WIND {t.wind_mps:4.1f}m/s | "
            f"RISK {frame.risk_score:2d} [{risk_badge}] ({idx_ms:.2f}ms)"
        )
        print(f"        LOG: {frame.summary_log}")
        if frame.episode_notes:
            for note in frame.episode_notes:
                print(f"        TSG: {note}")

        matching_alerts = [a for a in agent.db.get_alerts("stateful") if frame.frame_id in a.evidence_frame_ids]
        for alert in matching_alerts:
            if alert.alert_id not in known_alerts:
                known_alerts.add(alert.alert_id)
                print(f"        >>> ALERT [{alert.severity.upper()}] {alert.title}")
                print(f"            ACTION: {alert.recommendation}")

        if args.speed > 0 and idx < len(frames):
            await asyncio.sleep(max(0.02, 0.8 / args.speed))

    if args.scenario:
        if args.scenario not in SCENARIOS:
            print(f"Unknown scenario '{args.scenario}'. Available: {', '.join(SCENARIOS)}")
            return 1
        sc = SCENARIOS[args.scenario]
        print("-" * 78)
        print(f"  [LIVE INJECTION] {sc['label']}")
        injected = agent.ingest_frame(FrameInput(**sc["payload"], source=f"cli:{args.scenario}"), recompute=True)
        print(f"  INGESTED {injected.frame_id}: {injected.summary_log}")
        for alert in agent.db.get_alerts("stateful"):
            if injected.frame_id in alert.evidence_frame_ids and alert.alert_id not in known_alerts:
                print(f"  >>> NEW ALERT [{alert.severity.upper()}] {alert.title}")
                print(f"      ACTION: {alert.recommendation}")

    print("-" * 78)
    print(f"  SUMMARY: {agent.generate_one_sentence_summary()['summary']}")
    print("=" * 78)
    return 0


def _cmd_live(args: argparse.Namespace) -> int:
    return asyncio.run(_run_live_stream(args))


def _cmd_search(args: argparse.Namespace) -> int:
    agent = DroneSecurityAgent()
    t0 = time.perf_counter()
    hits = agent.db.search_frames(
        q=args.query,
        zone=args.zone,
        time_from=args.time_from,
        time_to=args.time_to,
    )
    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    if args.json:
        print(json.dumps({"count": len(hits), "query_ms": round(elapsed_ms, 2), "frames": [f.model_dump() for f in hits]}, indent=2))
        return 0
    print(f"Found {len(hits)} frame(s) in {elapsed_ms:.2f} ms:")
    for f in hits:
        print(f"  {f.frame_id}  {f.telemetry.timestamp}  {f.telemetry.zone:<15}  risk={f.risk_score:2d}  {f.summary_log}")
    return 0


def _cmd_ask(args: argparse.Namespace) -> int:
    agent = DroneSecurityAgent()
    ans = agent.answer_question(args.question)
    if args.json:
        print(json.dumps(ans.model_dump(), indent=2))
        return 0
    print(f"Q: {ans.question}")
    print(f"A: {ans.answer}")
    print(f"Evidence: {', '.join(ans.evidence_frame_ids) or 'none'}  (engine={ans.engine}, conf={ans.confidence:.2f})")
    return 0


def _cmd_summary(args: argparse.Namespace) -> int:
    agent = DroneSecurityAgent()
    s = agent.generate_one_sentence_summary()
    if args.json:
        print(json.dumps(s, indent=2))
        return 0
    print(s["summary"])
    return 0


def _cmd_ablation(args: argparse.Namespace) -> int:
    agent = DroneSecurityAgent()
    ab = agent.compute_ablation_metrics()
    if args.json:
        print(json.dumps(ab, indent=2))
        return 0
    print("Metric                          Stateless Baseline    Stateful Agent (TSG)")
    print("-" * 74)
    print(f"Total alerts emitted            {ab['stateless']['alert_count']:<22}{ab['stateful']['alert_count']}")
    print(f"Duplicate alerts                {ab['stateless'].get('duplicate_alerts', 0):<22}{ab['stateful'].get('duplicate_alerts', 0)}")
    print(f"Est. VLM tokens                 {ab['stateless'].get('estimated_vlm_tokens', 0):<22}{ab['stateful'].get('estimated_vlm_tokens', 0)}")
    print("-" * 74)
    print(f"Alert noise reduction           {ab['gains']['alert_noise_reduction_pct']}%")
    print(f"VLM token savings               {ab['gains']['vlm_token_savings_pct']}%")
    print(f"Cross-frame recall gain         +{ab['gains']['cross_frame_recall_gain']} events")
    return 0


def _cmd_test(_args: argparse.Namespace) -> int:
    proc = subprocess.run([sys.executable, "-m", "unittest", "discover", "-s", "tests", "-v"], cwd=str(BASE_DIR))
    return proc.returncode


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="drone-agent", description="FlytBase Drone Security Analyst Agent CLI")
    sub = parser.add_subparsers(dest="command", required=True)

    p_serve = sub.add_parser("serve", help="Start FastAPI + WebSocket real-time server")
    p_serve.add_argument("--host", default="0.0.0.0")
    p_serve.add_argument("--port", type=int, default=8080)
    p_serve.add_argument("--reload", action="store_true")
    p_serve.set_defaults(func=_cmd_serve)

    p_live = sub.add_parser("live", help="Run real-time terminal patrol stream")
    p_live.add_argument("--speed", type=float, default=4.0, help="Playback speed multiplier (default: 4.0)")
    p_live.add_argument("--limit", type=int, default=0, help="Optional limit on frames streamed (0 = all)")
    p_live.add_argument("--scenario", choices=list(SCENARIOS.keys()), default=None, help="Inject an emergency scenario at the end")
    p_live.set_defaults(func=_cmd_live)

    p_search = sub.add_parser("search", help="Search SQLite FTS5 frame index")
    p_search.add_argument("query", nargs="?", default=None)
    p_search.add_argument("--zone", default=None)
    p_search.add_argument("--from", dest="time_from", default=None)
    p_search.add_argument("--to", dest="time_to", default=None)
    p_search.add_argument("--json", action="store_true")
    p_search.set_defaults(func=_cmd_search)

    p_ask = sub.add_parser("ask", help="Ask the citation-grounded Q&A agent")
    p_ask.add_argument("question")
    p_ask.add_argument("--json", action="store_true")
    p_ask.set_defaults(func=_cmd_ask)

    p_summary = sub.add_parser("summary", help="Print one-sentence AI patrol summary")
    p_summary.add_argument("--json", action="store_true")
    p_summary.set_defaults(func=_cmd_summary)

    p_ablation = sub.add_parser("ablation", help="Compare Stateless baseline vs Stateful TSG agent")
    p_ablation.add_argument("--json", action="store_true")
    p_ablation.set_defaults(func=_cmd_ablation)

    p_test = sub.add_parser("test", help="Run automated verification suite")
    p_test.set_defaults(func=_cmd_test)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
