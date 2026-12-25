"""Real-time asyncio telemetry & video frame streaming engine.

Provides:
  - Live WebSocket / SSE fan-out broker (`RealtimeStreamManager`)
  - Background real-time drone patrol simulator emitting 1 Hz telemetry ticks
    with GPS drift, battery drain, wind gusts, and live frame ingestion
  - Prebuilt emergency scenario injection (`SCENARIOS`)
  - Non-blocking optional webhook dispatcher (`ALERT_WEBHOOK_URL`)
"""

from __future__ import annotations

import asyncio
import json
import logging
import os
import random
import urllib.error
import urllib.request
from collections import deque
from datetime import datetime, timezone
from typing import Any, Optional

from fastapi import WebSocket

from app.agent import DroneSecurityAgent
from app.dataset import SIMULATED_PATROL_FRAMES
from app.models import Alert, FrameInput, IndexedFrame

logger = logging.getLogger("drone_agent.realtime")

SCENARIOS: dict[str, dict[str, Any]] = {
    "midnight_loiter": {
        "label": "Midnight Main Gate Loitering",
        "description": "Injects a hooded intruder loitering at the main gate at 00:42.",
        "payload": {
            "timestamp": "00:42:15",
            "zone": "main_gate",
            "description": "Person in dark hoodie loitering near main gate lantern, peering inside.",
            "altitude_m": 14.5,
            "battery_pct": 87.0,
            "speed_mps": 0.3,
            "wind_mps": 2.6,
            "thermal_mode": True,
        },
    },
    "fence_breach": {
        "label": "Perimeter Fence Breach Attempt",
        "description": "Injects a crouching intruder with a backpack near an ajar side gate.",
        "payload": {
            "timestamp": "02:35:00",
            "zone": "side_gate",
            "description": "Crouching person with backpack prying latch on ajar wooden side gate.",
            "altitude_m": 13.0,
            "battery_pct": 81.0,
            "speed_mps": 0.2,
            "wind_mps": 3.4,
            "thermal_mode": True,
        },
    },
    "garage_fire": {
        "label": "Garage Smoke / Fire Emergency",
        "description": "Injects an urgent smoke and flame hazard beside the garage bay.",
        "payload": {
            "timestamp": "23:18:00",
            "zone": "garage",
            "description": "Thick dark smoke and visible flame near east garage wall, urgent fire hazard.",
            "altitude_m": 21.0,
            "battery_pct": 78.0,
            "speed_mps": 0.8,
            "wind_mps": 4.2,
            "thermal_mode": True,
        },
    },
    "repeat_f150": {
        "label": "Repeat Blue Ford F150 Return",
        "description": "Injects a third return visit by the tracked blue Ford F150.",
        "payload": {
            "timestamp": "17:45:00",
            "zone": "main_gate",
            "description": "Blue Ford F150 entering through main gate again for another visit today.",
            "altitude_m": 16.0,
            "battery_pct": 72.0,
            "speed_mps": 3.1,
            "wind_mps": 2.0,
            "thermal_mode": False,
        },
    },
    "high_wind_rth": {
        "label": "High Wind Gust Safety Alert",
        "description": "Injects dangerous 14.8 m/s wind gusts triggering Return-to-Dock.",
        "payload": {
            "timestamp": "16:12:00",
            "zone": "north_perimeter",
            "description": "Strong crosswind gusts recorded along north perimeter ridge during patrol.",
            "altitude_m": 24.0,
            "battery_pct": 64.0,
            "speed_mps": 6.2,
            "wind_mps": 14.8,
            "thermal_mode": False,
        },
    },
    "low_battery_rth": {
        "label": "Critical Low Battery RTH",
        "description": "Injects a critical 14% battery telemetry event requiring immediate docking.",
        "payload": {
            "timestamp": "18:05:00",
            "zone": "north_perimeter",
            "description": "Battery critical during perimeter sweep, initiating emergency return-to-home.",
            "altitude_m": 20.0,
            "battery_pct": 14.0,
            "speed_mps": 5.4,
            "wind_mps": 3.2,
            "dock_status": "returning",
            "thermal_mode": False,
        },
    },
}


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds")


def _send_webhook_sync(url: str, payload: dict[str, Any]) -> bool:
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=data,
        headers={"Content-Type": "application/json", "User-Agent": "FlytBase-Drone-Security-Agent/2.0"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=5) as resp:
            return 200 <= resp.status < 300
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        logger.warning("Webhook delivery failed for %s: %s", url, exc)
        return False


class RealtimeStreamManager:
    """Manages real-time drone telemetry streaming, WebSocket/SSE clients, and webhooks."""

    def __init__(self, agent: DroneSecurityAgent) -> None:
        self.agent = agent
        self._ws_clients: set[WebSocket] = set()
        self._sse_queues: set[asyncio.Queue[dict[str, Any]]] = set()
        self._event_log: deque[dict[str, Any]] = deque(maxlen=200)
        self._known_alert_ids: set[str] = {a.alert_id for a in agent.db.get_alerts(mode="stateful")}

        self._task: Optional[asyncio.Task[None]] = None
        self._running = False
        self._speed = 1.0  # 1.0 = 2.0s per frame with 0.5s telemetry ticks
        self._loop_patrol = True
        self._cursor = 0
        self._ticks_emitted = 0
        self._frames_streamed = 0
        self._alerts_pushed = 0
        self._webhook_url = os.getenv("ALERT_WEBHOOK_URL", "").strip()
        self._rng = random.Random(42)

    @property
    def is_running(self) -> bool:
        return self._running and self._task is not None and not self._task.done()

    def status(self) -> dict[str, Any]:
        return {
            "running": self.is_running,
            "speed": self._speed,
            "loop": self._loop_patrol,
            "cursor": self._cursor,
            "total_script_frames": len(SIMULATED_PATROL_FRAMES),
            "ws_clients": len(self._ws_clients),
            "sse_clients": len(self._sse_queues),
            "ticks_emitted": self._ticks_emitted,
            "frames_streamed": self._frames_streamed,
            "alerts_pushed": self._alerts_pushed,
            "webhook_configured": bool(self._webhook_url),
            "recent_events_count": len(self._event_log),
        }

    def recent_events(self, limit: int = 50) -> list[dict[str, Any]]:
        limit = max(1, min(limit, 200))
        items = list(self._event_log)
        return items[-limit:][::-1]

    async def connect_ws(self, ws: WebSocket) -> None:
        await ws.accept()
        self._ws_clients.add(ws)
        await ws.send_json(
            {
                "type": "stream_status",
                "ts": _now_iso(),
                "data": self.status(),
            }
        )

    def disconnect_ws(self, ws: WebSocket) -> None:
        self._ws_clients.discard(ws)

    def subscribe_sse(self) -> asyncio.Queue[dict[str, Any]]:
        queue: asyncio.Queue[dict[str, Any]] = asyncio.Queue(maxsize=100)
        self._sse_queues.add(queue)
        return queue

    def unsubscribe_sse(self, queue: asyncio.Queue[dict[str, Any]]) -> None:
        self._sse_queues.discard(queue)

    async def broadcast(self, event_type: str, data: dict[str, Any]) -> dict[str, Any]:
        event = {"type": event_type, "ts": _now_iso(), "data": data}
        self._event_log.append(event)

        stale: list[WebSocket] = []
        for ws in list(self._ws_clients):
            try:
                await ws.send_json(event)
            except Exception:
                stale.append(ws)
        for ws in stale:
            self._ws_clients.discard(ws)

        for q in list(self._sse_queues):
            if q.full():
                try:
                    q.get_nowait()
                except asyncio.QueueEmpty:
                    pass
            try:
                q.put_nowait(event)
            except asyncio.QueueFull:
                pass

        return event

    async def _dispatch_alert_webhooks(self, alerts: list[Alert]) -> None:
        if not self._webhook_url:
            return
        for alert in alerts:
            if alert.severity in ("high", "critical"):
                await asyncio.to_thread(_send_webhook_sync, self._webhook_url, alert.model_dump())

    def sync_known_alerts(self) -> None:
        self._known_alert_ids = {a.alert_id for a in self.agent.db.get_alerts(mode="stateful")}

    async def ingest_and_broadcast(self, payload: FrameInput, *, recompute: bool = True) -> dict[str, Any]:
        """Ingest a frame into the agent and immediately push frame + new alerts live."""
        frame = await asyncio.to_thread(self.agent.ingest_frame, payload, recompute)
        self._frames_streamed += 1

        all_alerts = self.agent.db.get_alerts(mode="stateful")
        new_alerts = [a for a in all_alerts if a.alert_id not in self._known_alert_ids]
        self._known_alert_ids = {a.alert_id for a in all_alerts}

        await self.broadcast(
            "frame_ingested",
            {
                "frame": frame.model_dump(),
                "total_frames": self.agent.db.count_frames(),
                "new_alert_count": len(new_alerts),
            },
        )

        if new_alerts:
            self._alerts_pushed += len(new_alerts)
            for alert in new_alerts:
                await self.broadcast("alert_triggered", {"alert": alert.model_dump()})
            asyncio.create_task(self._dispatch_alert_webhooks(new_alerts))

        return {
            "frame": frame.model_dump(),
            "new_alerts": [a.model_dump() for a in new_alerts],
            "stream": self.status(),
        }

    async def emit_telemetry_tick(self, frame: IndexedFrame) -> dict[str, Any]:
        """Emit a realistic 1 Hz live drone telemetry heartbeat with subtle sensor drift."""
        t = frame.telemetry
        tick = {
            "frame_id": frame.frame_id,
            "timestamp": t.timestamp,
            "zone": t.zone,
            "latitude": round(t.latitude + self._rng.uniform(-0.00004, 0.00004), 6),
            "longitude": round(t.longitude + self._rng.uniform(-0.00004, 0.00004), 6),
            "altitude_m": round(max(0.0, t.altitude_m + (0.0 if t.altitude_m == 0 else self._rng.uniform(-0.25, 0.25))), 2),
            "heading_deg": round((t.heading_deg + self._rng.uniform(-1.5, 1.5)) % 360, 1),
            "speed_mps": round(max(0.0, t.speed_mps + (0.0 if t.speed_mps == 0 else self._rng.uniform(-0.15, 0.15))), 2),
            "battery_pct": round(max(0.0, t.battery_pct - self._rng.uniform(0.0, 0.12)), 1),
            "wind_mps": round(max(0.2, t.wind_mps + self._rng.uniform(-0.35, 0.35)), 2),
            "signal_dbm": int(t.signal_dbm + self._rng.randint(-2, 2)),
            "dock_status": t.dock_status,
            "thermal_mode": t.thermal_mode,
            "risk_score": frame.risk_score,
            "satellites": self._rng.randint(14, 18),
            "uplink_kbps": int(4200 + self._rng.randint(-420, 480)),
            "fps": round(29.4 + self._rng.uniform(-0.8, 0.7), 1),
            "latency_ms": int(34 + self._rng.randint(-6, 14)),
        }
        self._ticks_emitted += 1
        await self.broadcast("telemetry_tick", tick)
        return tick

    async def step_once(self) -> dict[str, Any]:
        """Advance the live patrol simulator by one frame (emits tick + live alert check)."""
        all_frames = self.agent.db.get_all_frames()
        if not all_frames:
            return {"status": "empty", "stream": self.status()}

        idx = self._cursor % len(all_frames)
        frame = all_frames[idx]
        self._cursor = (idx + 1) % len(all_frames) if self._loop_patrol else min(idx + 1, len(all_frames))

        tick = await self.emit_telemetry_tick(frame)
        self._frames_streamed += 1
        await self.broadcast(
            "patrol_cursor",
            {
                "index": idx,
                "frame_id": frame.frame_id,
                "total_frames": len(all_frames),
                "zone": frame.telemetry.zone,
                "risk_score": frame.risk_score,
            },
        )
        return {"index": idx, "frame": frame.model_dump(), "tick": tick, "stream": self.status()}

    async def inject_scenario(self, scenario_name: str) -> dict[str, Any]:
        if scenario_name not in SCENARIOS:
            raise KeyError(f"Unknown scenario: {scenario_name}")
        raw = dict(SCENARIOS[scenario_name]["payload"])
        payload = FrameInput(**raw, source=f"scenario:{scenario_name}")
        result = await self.ingest_and_broadcast(payload, recompute=True)
        await self.broadcast(
            "scenario_injected",
            {
                "scenario": scenario_name,
                "label": SCENARIOS[scenario_name]["label"],
                "frame_id": result["frame"]["frame_id"],
                "new_alert_count": len(result["new_alerts"]),
            },
        )
        return result

    async def _run_loop(self) -> None:
        logger.info("Real-time patrol stream started at %.2fx speed", self._speed)
        idle_cycles = 0
        try:
            while self._running:
                await self.step_once()
                if not self._ws_clients and not self._sse_queues:
                    idle_cycles += 1
                    if idle_cycles >= 6:
                        logger.info("No active live clients — pausing patrol stream to save resources")
                        break
                else:
                    idle_cycles = 0

                frame_delay = max(0.35, 2.2 / max(self._speed, 0.25))
                sub_ticks = max(1, int(round(frame_delay / 0.9)))
                all_frames = self.agent.db.get_all_frames()
                current_frame = all_frames[(self._cursor - 1) % len(all_frames)] if all_frames else None
                for step_i in range(sub_ticks):
                    await asyncio.sleep(frame_delay / sub_ticks)
                    if not self._running:
                        break
                    if current_frame is not None and step_i < sub_ticks - 1 and (self._ws_clients or self._sse_queues):
                        await self.emit_telemetry_tick(current_frame)
        except asyncio.CancelledError:
            logger.info("Real-time patrol stream task cancelled")
        finally:
            self._running = False

    async def start(self, speed: Optional[float] = None) -> dict[str, Any]:
        if speed is not None:
            self._speed = max(0.25, min(float(speed), 10.0))
        if not self.is_running:
            self._running = True
            self._task = asyncio.create_task(self._run_loop())
        await self.broadcast("stream_status", self.status())
        return self.status()

    async def pause(self) -> dict[str, Any]:
        self._running = False
        if self._task is not None and not self._task.done():
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
        self._task = None
        await self.broadcast("stream_status", self.status())
        return self.status()

    async def set_speed(self, speed: float) -> dict[str, Any]:
        self._speed = max(0.25, min(float(speed), 10.0))
        await self.broadcast("stream_status", self.status())
        return self.status()
