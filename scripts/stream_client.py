#!/usr/bin/env python3
"""Real-time WebSocket client example for the Drone Security Analyst Agent.

Usage:
    python3 scripts/stream_client.py --url ws://localhost:8080/ws/live --start --speed 2
"""

from __future__ import annotations

import argparse
import asyncio
import json

import websockets


async def listen(url: str, start: bool, speed: float, inject: str | None) -> None:
    print(f"Connecting to {url} ...")
    async with websockets.connect(url) as ws:
        if start:
            await ws.send(json.dumps({"action": "start", "speed": speed}))
        if inject:
            await ws.send(json.dumps({"action": "inject", "scenario": inject}))

        async for message in ws:
            event = json.loads(message)
            etype = event.get("type", "event")
            data = event.get("data", {})
            if etype == "telemetry_tick":
                print(
                    f"[TICK] {data.get('frame_id')} {data.get('timestamp')} | "
                    f"{data.get('zone'):<15} ALT={data.get('altitude_m')}m "
                    f"BAT={data.get('battery_pct')}% WIND={data.get('wind_mps')}m/s "
                    f"RISK={data.get('risk_score')}"
                )
            elif etype == "alert_triggered":
                a = data.get("alert", {})
                print(f"[ALERT:{a.get('severity', '').upper()}] {a.get('title')} -> {a.get('recommendation')}")
            elif etype == "frame_ingested":
                f = data.get("frame", {})
                print(f"[FRAME] {f.get('frame_id')} {f.get('summary_log')}")
            else:
                print(f"[{etype.upper()}] {json.dumps(data)}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Listen to live drone agent WebSocket events")
    parser.add_argument("--url", default="ws://localhost:8080/ws/live")
    parser.add_argument("--start", action="store_true", help="Send start command on connect")
    parser.add_argument("--speed", type=float, default=2.0)
    parser.add_argument("--inject", default=None, help="Optional scenario ID to trigger on connect")
    args = parser.parse_args()
    try:
        asyncio.run(listen(args.url, args.start, args.speed, args.inject))
    except KeyboardInterrupt:
        print("\nDisconnected.")


if __name__ == "__main__":
    main()
