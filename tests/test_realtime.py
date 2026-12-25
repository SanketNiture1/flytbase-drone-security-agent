"""Integration tests for real-time WebSocket/SSE streaming, Pillow vision HUD, REST API, and CLI."""

from __future__ import annotations

import io
import unittest

from fastapi.testclient import TestClient
from PIL import Image

from app import cli
from app.main import app


class TestRealtimeAndVision(unittest.TestCase):
    def setUp(self) -> None:
        self.client = TestClient(app)
        # Ensure clean baseline before each test
        resp = self.client.post("/api/reset")
        self.assertEqual(resp.status_code, 200)

    def test_01_health_and_scenarios(self) -> None:
        h = self.client.get("/api/health")
        self.assertEqual(h.status_code, 200)
        body = h.json()
        self.assertEqual(body["status"], "ok")
        self.assertEqual(body["version"], "2.0.0")

        sc = self.client.get("/api/scenarios")
        self.assertEqual(sc.status_code, 200)
        ids = {s["id"] for s in sc.json()["scenarios"]}
        self.assertIn("garage_fire", ids)
        self.assertIn("fence_breach", ids)
        self.assertIn("repeat_f150", ids)

    def test_02_pillow_frame_metrics_and_annotated_jpeg(self) -> None:
        m = self.client.get("/api/frames/FRM-001/metrics")
        self.assertEqual(m.status_code, 200)
        data = m.json()
        self.assertEqual(data["frame_id"], "FRM-001")
        self.assertGreater(data["width"], 100)
        self.assertGreater(data["height"], 100)
        self.assertIn(data["recommended_sensor"], ("thermal_ir", "electro_optical"))

        jpg = self.client.get("/api/frames/FRM-001/annotated.jpg")
        self.assertEqual(jpg.status_code, 200)
        self.assertEqual(jpg.headers["content-type"], "image/jpeg")
        img = Image.open(io.BytesIO(jpg.content))
        self.assertEqual(img.format, "JPEG")
        self.assertEqual(img.size, (data["width"], data["height"]))

    def test_03_annotated_jpeg_synthetic_fallback_for_missing_image(self) -> None:
        resp = self.client.post(
            "/api/frames",
            json={
                "timestamp": "19:30",
                "zone": "west_roof",
                "description": "Maintenance worker inspecting solar array near west roof.",
                "image_url": "/static/frames/does_not_exist.jpg",
                "altitude_m": 22.0,
                "battery_pct": 75.0,
            },
        )
        self.assertEqual(resp.status_code, 201)
        fid = resp.json()["frame"]["frame_id"]
        jpg = self.client.get(f"/api/frames/{fid}/annotated.jpg")
        self.assertEqual(jpg.status_code, 200)
        img = Image.open(io.BytesIO(jpg.content))
        self.assertEqual(img.format, "JPEG")

    def test_04_stream_step_and_scenario_injection(self) -> None:
        step = self.client.post("/api/stream/step")
        self.assertEqual(step.status_code, 200)
        sdata = step.json()
        self.assertIn("tick", sdata)
        self.assertEqual(sdata["tick"]["frame_id"], "FRM-001")

        inj = self.client.post("/api/stream/scenario/garage_fire")
        self.assertEqual(inj.status_code, 201)
        idata = inj.json()
        self.assertGreaterEqual(len(idata["new_alerts"]), 1)
        self.assertTrue(any(a["severity"] == "critical" for a in idata["new_alerts"]))

        events = self.client.get("/api/stream/events?limit=20")
        self.assertEqual(events.status_code, 200)
        etypes = {e["type"] for e in events.json()["events"]}
        self.assertIn("frame_ingested", etypes)
        self.assertIn("alert_triggered", etypes)
        self.assertIn("telemetry_tick", etypes)

    def test_05_websocket_live_ping_step_and_inject(self) -> None:
        with self.client.websocket_connect("/ws/live") as ws:
            hello = ws.receive_json()
            self.assertEqual(hello["type"], "stream_status")

            ws.send_json({"action": "ping"})
            pong = ws.receive_json()
            self.assertEqual(pong["type"], "pong")

            ws.send_json({"action": "step"})
            tick = ws.receive_json()
            cursor = ws.receive_json()
            self.assertEqual(tick["type"], "telemetry_tick")
            self.assertEqual(cursor["type"], "patrol_cursor")

            ws.send_json({"action": "inject", "scenario": "high_wind_rth"})
            received_types = set()
            for _ in range(6):
                msg = ws.receive_json()
                received_types.add(msg["type"])
                if msg["type"] == "scenario_injected":
                    break
            self.assertIn("frame_ingested", received_types)
            self.assertIn("scenario_injected", received_types)

    def test_06_unknown_scenario_returns_404(self) -> None:
        res = self.client.post("/api/stream/scenario/nonexistent")
        self.assertEqual(res.status_code, 404)

    def test_07_cli_subcommands_exit_zero(self) -> None:
        self.assertEqual(cli.main(["summary"]), 0)
        self.assertEqual(cli.main(["ablation"]), 0)
        self.assertEqual(cli.main(["search", "show all truck events"]), 0)
        self.assertEqual(cli.main(["ask", "What objects were in the video?"]), 0)
        self.assertEqual(cli.main(["live", "--speed", "100", "--limit", "3"]), 0)


if __name__ == "__main__":
    unittest.main()
