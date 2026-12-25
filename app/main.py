"""FastAPI web server, REST API, and real-time WebSocket/SSE stream hub."""

from __future__ import annotations

import asyncio
import csv
import io
import json
import os
import subprocess
import sys
import time
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any, Optional

from fastapi import FastAPI, HTTPException, Query, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, Response, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from app.agent import DroneSecurityAgent
from app.models import AlertStatusUpdate, ChatQuestion, FrameInput, RuleUpdateRequest
from app.realtime import SCENARIOS, RealtimeStreamManager
from app.vision import analyze_frame_metrics, render_annotated_frame_jpeg

BASE_DIR = Path(__file__).resolve().parent.parent
STATIC_DIR = BASE_DIR / "static"

agent = DroneSecurityAgent()
stream_manager = RealtimeStreamManager(agent)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    yield
    await stream_manager.pause()


app = FastAPI(
    title="FlytBase Drone Security Analyst Agent",
    description=(
        "Real-time autonomous docked-drone video/telemetry analyst with WebSocket/SSE streaming, "
        "SQLite FTS5 indexing, stateful Temporal Scene Graph memory, Pillow HUD annotation, "
        "explainable alerts, and ablation lab."
    ),
    version="2.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

if STATIC_DIR.exists():
    app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


class StreamSpeedRequest(BaseModel):
    speed: float = Field(..., ge=0.25, le=10.0)


class StreamStartRequest(BaseModel):
    speed: Optional[float] = Field(default=None, ge=0.25, le=10.0)


@app.get("/", include_in_schema=False)
def root() -> FileResponse:
    index_file = STATIC_DIR / "index.html"
    if not index_file.exists():
        raise HTTPException(status_code=404, detail="Dashboard UI not found")
    return FileResponse(str(index_file))


@app.get("/api/health")
def health() -> dict[str, Any]:
    return {
        "status": "ok",
        "service": "drone-security-agent",
        "version": app.version,
        "llm_mode": "external" if (os.getenv("GEMINI_API_KEY") or os.getenv("OPENAI_API_KEY")) else "local-tsg",
        "stream_running": stream_manager.is_running,
        "ws_clients": stream_manager.status()["ws_clients"],
    }


@app.get("/api/overview")
def overview() -> dict[str, Any]:
    data = agent.get_dashboard_overview()
    data["stream"] = stream_manager.status()
    return data


@app.get("/api/frames")
def list_frames(
    q: Optional[str] = Query(default=None, description="FTS5 natural-language search query"),
    zone: Optional[str] = Query(default=None),
    object_type: Optional[str] = Query(default=None),
    time_from: Optional[str] = Query(default=None),
    time_to: Optional[str] = Query(default=None),
    min_risk: Optional[int] = Query(default=None),
) -> dict[str, Any]:
    t0 = time.perf_counter()
    frames = agent.db.search_frames(
        q=q,
        zone=zone,
        object_type=object_type,
        time_from=time_from,
        time_to=time_to,
        min_risk=min_risk,
    )
    elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)
    return {
        "count": len(frames),
        "query_ms": elapsed_ms,
        "frames": [f.model_dump() for f in frames],
    }


@app.get("/api/frames/{frame_id}")
def get_frame(frame_id: str) -> dict[str, Any]:
    frame = agent.db.get_frame(frame_id)
    if not frame:
        raise HTTPException(status_code=404, detail=f"Frame {frame_id} not found")
    return {"frame": frame.model_dump()}


@app.get("/api/frames/{frame_id}/metrics")
def get_frame_metrics(frame_id: str) -> dict[str, Any]:
    frame = agent.db.get_frame(frame_id)
    if not frame:
        raise HTTPException(status_code=404, detail=f"Frame {frame_id} not found")
    return analyze_frame_metrics(frame)


@app.get("/api/frames/{frame_id}/annotated.jpg")
def get_annotated_frame(frame_id: str, quality: int = Query(default=86, ge=40, le=98)) -> Response:
    frame = agent.db.get_frame(frame_id)
    if not frame:
        raise HTTPException(status_code=404, detail=f"Frame {frame_id} not found")
    jpeg_bytes = render_annotated_frame_jpeg(frame, quality=quality)
    return Response(content=jpeg_bytes, media_type="image/jpeg")


@app.post("/api/frames", status_code=201)
async def ingest_frame(payload: FrameInput) -> dict[str, Any]:
    result = await stream_manager.ingest_and_broadcast(payload, recompute=True)
    frame_id = result["frame"]["frame_id"]
    alerts = [a.model_dump() for a in agent.db.get_alerts(mode="stateful") if frame_id in a.evidence_frame_ids]
    return {"frame": result["frame"], "triggered_alerts": alerts, "new_alerts": result["new_alerts"]}


@app.get("/api/entities")
def list_entities() -> dict[str, Any]:
    entities = agent.db.get_entity_memory()
    return {"count": len(entities), "entities": [e.model_dump() for e in entities]}


@app.get("/api/alerts")
def list_alerts(
    mode: str = Query(default="stateful", pattern="^(stateful|stateless)$"),
    severity: Optional[str] = Query(default=None),
    status: Optional[str] = Query(default=None),
) -> dict[str, Any]:
    alerts = agent.db.get_alerts(mode=mode, severity=severity, status=status)
    return {"count": len(alerts), "mode": mode, "alerts": [a.model_dump() for a in alerts]}


@app.patch("/api/alerts/{alert_id}")
async def update_alert_status(alert_id: str, body: AlertStatusUpdate) -> dict[str, Any]:
    updated = agent.db.update_alert_status(alert_id, body.status)
    if not updated:
        raise HTTPException(status_code=404, detail=f"Alert {alert_id} not found")
    await stream_manager.broadcast("alert_updated", {"alert": updated.model_dump()})
    return {"alert": updated.model_dump()}


@app.get("/api/rules")
def list_rules() -> dict[str, Any]:
    return {"rules": [r.model_dump() for r in agent.db.get_rules()]}


@app.patch("/api/rules/{rule_id}")
async def update_rule(rule_id: str, body: RuleUpdateRequest) -> dict[str, Any]:
    updated = agent.db.update_rule(rule_id, enabled=body.enabled, severity=body.severity, params=body.params)
    if not updated:
        raise HTTPException(status_code=404, detail=f"Rule {rule_id} not found")
    stats = agent.recompute_context()
    stream_manager.sync_known_alerts()
    await stream_manager.broadcast("rules_updated", {"rule": updated.model_dump(), "recomputed": stats})
    return {"rule": updated.model_dump(), "recomputed": stats}


@app.get("/api/summary")
def summary() -> dict[str, Any]:
    return agent.generate_one_sentence_summary()


@app.post("/api/chat")
def chat(body: ChatQuestion) -> dict[str, Any]:
    return agent.answer_question(body.question).model_dump()


@app.get("/api/ablation")
def ablation() -> dict[str, Any]:
    return agent.compute_ablation_metrics()


@app.get("/api/scenarios")
def list_scenarios() -> dict[str, Any]:
    return {
        "scenarios": [
            {"id": key, "label": val["label"], "description": val["description"], "payload": val["payload"]}
            for key, val in SCENARIOS.items()
        ]
    }


@app.get("/api/stream/status")
def stream_status() -> dict[str, Any]:
    return stream_manager.status()


@app.get("/api/stream/events")
def stream_events(limit: int = Query(default=50, ge=1, le=200)) -> dict[str, Any]:
    events = stream_manager.recent_events(limit=limit)
    return {"count": len(events), "events": events}


@app.post("/api/stream/start")
async def stream_start(body: Optional[StreamStartRequest] = None) -> dict[str, Any]:
    speed = body.speed if body else None
    return await stream_manager.start(speed=speed)


@app.post("/api/stream/pause")
async def stream_pause() -> dict[str, Any]:
    return await stream_manager.pause()


@app.post("/api/stream/step")
async def stream_step() -> dict[str, Any]:
    return await stream_manager.step_once()


@app.post("/api/stream/speed")
async def stream_speed(body: StreamSpeedRequest) -> dict[str, Any]:
    return await stream_manager.set_speed(body.speed)


@app.post("/api/stream/scenario/{scenario_name}", status_code=201)
async def stream_inject_scenario(scenario_name: str) -> dict[str, Any]:
    try:
        return await stream_manager.inject_scenario(scenario_name)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.get("/api/stream/sse")
async def stream_sse() -> StreamingResponse:
    queue = stream_manager.subscribe_sse()

    async def event_generator():
        try:
            init_payload = json.dumps({"type": "stream_status", "data": stream_manager.status()})
            yield f"event: stream_status\ndata: {init_payload}\n\n"
            while True:
                try:
                    event = await asyncio.wait_for(queue.get(), timeout=15.0)
                    yield f"event: {event['type']}\ndata: {json.dumps(event)}\n\n"
                except asyncio.TimeoutError:
                    yield ": keepalive\n\n"
        finally:
            stream_manager.unsubscribe_sse(queue)

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@app.websocket("/ws/live")
async def websocket_live(ws: WebSocket) -> None:
    await stream_manager.connect_ws(ws)
    try:
        while True:
            raw = await ws.receive_text()
            try:
                msg = json.loads(raw)
            except json.JSONDecodeError:
                await ws.send_json({"type": "error", "data": {"message": "Invalid JSON command"}})
                continue
            action = str(msg.get("action", "")).lower()
            if action == "ping":
                await ws.send_json({"type": "pong", "data": stream_manager.status()})
            elif action == "start":
                await stream_manager.start(speed=msg.get("speed"))
            elif action == "pause":
                await stream_manager.pause()
            elif action == "step":
                await stream_manager.step_once()
            elif action == "speed" and "speed" in msg:
                await stream_manager.set_speed(float(msg["speed"]))
            elif action == "inject" and msg.get("scenario"):
                try:
                    await stream_manager.inject_scenario(str(msg["scenario"]))
                except KeyError as exc:
                    await ws.send_json({"type": "error", "data": {"message": str(exc)}})
            else:
                await ws.send_json({"type": "error", "data": {"message": f"Unknown action: {action}"}})
    except WebSocketDisconnect:
        stream_manager.disconnect_ws(ws)
    except Exception:
        stream_manager.disconnect_ws(ws)


@app.post("/api/reset")
async def reset_demo() -> dict[str, Any]:
    await stream_manager.pause()
    stats = agent.seed_demo_data()
    stream_manager._cursor = 0
    stream_manager.sync_known_alerts()
    await stream_manager.broadcast("reset", {"stats": stats})
    return {"status": "reset", "stats": stats}


@app.get("/api/export/frames.csv")
def export_frames_csv() -> StreamingResponse:
    frames = agent.db.get_all_frames()
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["frame_id", "timestamp", "zone", "altitude_m", "battery_pct", "risk_score", "summary_log", "description", "tags"])
    for f in frames:
        writer.writerow([
            f.frame_id,
            f.telemetry.timestamp,
            f.telemetry.zone,
            f.telemetry.altitude_m,
            f.telemetry.battery_pct,
            f.risk_score,
            f.summary_log,
            f.description,
            "|".join(f.tags),
        ])
    buf.seek(0)
    return StreamingResponse(
        iter([buf.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=drone_indexed_frames.csv"},
    )


@app.post("/api/tests/run")
def run_verification_suite() -> dict[str, Any]:
    """Execute the real Python unittest suite against an isolated temp DB and return live results."""
    import tempfile

    t0 = time.perf_counter()
    with tempfile.TemporaryDirectory() as tmpdir:
        iso_env = dict(os.environ)
        iso_env["DRONE_DB_PATH"] = str(Path(tmpdir) / "live_test_runner.db")
        iso_env["PYTHONPATH"] = os.pathsep.join(
            p for p in [iso_env.get("PYTHONPATH", ""), str(BASE_DIR)] if p
        )
        proc = subprocess.run(
            [sys.executable, "-m", "unittest", "discover", "-s", "tests", "-v"],
            cwd=str(BASE_DIR),
            env=iso_env,
            capture_output=True,
            text=True,
            timeout=60,
        )
    elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 1)
    combined = (proc.stdout + "\n" + proc.stderr).strip()
    cases: list[dict[str, str]] = []
    for line in combined.splitlines():
        if " ... " in line:
            left, right = line.split(" ... ", 1)
            name = left.strip().split(" ")[0]
            cases.append({"name": name, "status": "pass" if right.strip().startswith("ok") else "fail", "detail": right.strip()})
    return {
        "passed": proc.returncode == 0,
        "exit_code": proc.returncode,
        "duration_ms": elapsed_ms,
        "total": len(cases),
        "cases": cases,
        "raw_output": combined,
    }
