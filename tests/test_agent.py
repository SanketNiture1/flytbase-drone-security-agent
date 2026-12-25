"""Automated verification suite for the Drone Security Analyst Agent.

Covers:
  - Entity extraction & log formatting ("Blue Ford F150 spotted at garage, 12:00.")
  - SQLite FTS5 indexing & temporal/object queries ("show all truck events")
  - Cross-frame Temporal Scene Graph reasoning (repeat vehicle visits, dwell merge)
  - Midnight loitering & perimeter breach emergency alerts + recommendations
  - Dynamic live frame injection (smoke/fire hazard, low battery RTH, wind gust)
  - Stateless baseline vs. Stateful agent ablation improvements
  - One-sentence summary & citation-grounded follow-up Q&A
"""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from app.agent import DroneSecurityAgent
from app.database import DroneDatabase
from app.models import FrameInput


class TestDroneSecurityAgent(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.db_path = Path(self._tmp.name) / "test_drone.db"
        self.db = DroneDatabase(self.db_path)
        self.agent = DroneSecurityAgent(db=self.db, auto_seed=True)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_01_demo_dataset_seeded_and_indexed(self) -> None:
        frames = self.db.get_all_frames()
        self.assertEqual(len(frames), 24)
        self.assertEqual(frames[0].frame_id, "FRM-001")

    def test_02_blue_ford_f150_logged_correctly(self) -> None:
        f17 = self.db.get_frame("FRM-017")
        self.assertIsNotNone(f17)
        assert f17 is not None
        self.assertIn("Blue Ford F150", f17.summary_log)
        self.assertIn("garage", f17.summary_log.lower())
        self.assertIn("12:00", f17.summary_log)

    def test_03_fts_search_show_all_truck_events(self) -> None:
        hits = self.db.search_frames(q="show all truck events")
        # Should match Ford F150 frames across morning and noon visits
        self.assertGreaterEqual(len(hits), 4)
        self.assertTrue(any(f.frame_id == "FRM-017" for f in hits))

    def test_04_time_window_filter(self) -> None:
        night = self.db.search_frames(time_from="00:00", time_to="00:10")
        self.assertEqual(len(night), 4)
        self.assertTrue(all(f.telemetry.zone == "main_gate" for f in night))

    def test_05_midnight_loitering_alert_merged(self) -> None:
        alerts = self.db.get_alerts(mode="stateful")
        loiter = [a for a in alerts if a.rule_id == "R01_NIGHT_LOITERING"]
        self.assertEqual(len(loiter), 1, "4 midnight loitering frames must merge into 1 stateful alert")
        self.assertEqual(loiter[0].severity, "critical")
        self.assertGreaterEqual(len(loiter[0].evidence_frame_ids), 3)
        self.assertTrue(loiter[0].recommendation)

    def test_06_repeat_vehicle_cross_frame_detection(self) -> None:
        entities = self.db.get_entity_memory()
        f150 = [e for e in entities if "ford f150" in e.label.lower()]
        self.assertEqual(len(f150), 1)
        self.assertEqual(f150[0].visit_episodes, 2)
        alerts = self.db.get_alerts(mode="stateful")
        repeat_alerts = [a for a in alerts if a.rule_id == "R03_REPEAT_VEHICLE" and "f150" in (a.entity_key or "")]
        self.assertEqual(len(repeat_alerts), 1)

    def test_07_side_gate_breach_attempt_critical(self) -> None:
        alerts = self.db.get_alerts(mode="stateful")
        breaches = [a for a in alerts if a.rule_id == "R02_BREACH_ATTEMPT"]
        self.assertEqual(len(breaches), 1)
        self.assertEqual(breaches[0].zone, "side_gate")
        self.assertEqual(breaches[0].severity, "critical")

    def test_08_drone_low_battery_safety_alert(self) -> None:
        alerts = self.db.get_alerts(mode="stateful")
        safety = [a for a in alerts if a.rule_id == "R06_DRONE_SAFETY"]
        self.assertGreaterEqual(len(safety), 1)
        self.assertTrue(any("battery" in a.title.lower() for a in safety))

    def test_09_dynamic_emergency_smoke_injection(self) -> None:
        frame = self.agent.ingest_frame(
            FrameInput(
                timestamp="23:15",
                zone="garage",
                description="Thick black smoke and small flame emerging from east garage corner.",
                altitude_m=20.0,
                battery_pct=82.0,
            ),
            recompute=True,
        )
        alerts = self.db.get_alerts(mode="stateful")
        fire = [a for a in alerts if frame.frame_id in a.evidence_frame_ids and a.severity == "critical"]
        self.assertGreaterEqual(len(fire), 1)
        self.assertIn("emergency", fire[0].recommendation.lower())

    def test_10_dynamic_third_f150_visit_increments_episode(self) -> None:
        self.agent.ingest_frame(
            FrameInput(
                timestamp="17:45",
                zone="main_gate",
                description="Blue Ford F150 entering main gate for a third visit.",
                altitude_m=16.0,
                battery_pct=70.0,
            ),
            recompute=True,
        )
        f150 = [e for e in self.db.get_entity_memory() if "ford f150" in e.label.lower()][0]
        self.assertEqual(f150.visit_episodes, 3)

    def test_11_rule_toggle_updates_alerts(self) -> None:
        before = [a for a in self.db.get_alerts("stateful") if a.rule_id == "R03_REPEAT_VEHICLE"]
        self.assertTrue(before)
        self.db.update_rule("R03_REPEAT_VEHICLE", enabled=False)
        self.agent.recompute_context()
        after = [a for a in self.db.get_alerts("stateful") if a.rule_id == "R03_REPEAT_VEHICLE"]
        self.assertEqual(len(after), 0)

    def test_12_ablation_stateful_beats_stateless_noise(self) -> None:
        ab = self.agent.compute_ablation_metrics()
        self.assertLess(ab["stateful"]["alert_count"], ab["stateless"]["alert_count"])
        self.assertGreater(ab["gains"]["alert_noise_reduction_pct"], 40.0)
        self.assertGreater(ab["gains"]["vlm_token_savings_pct"], 50.0)
        self.assertGreaterEqual(ab["gains"]["cross_frame_recall_gain"], 1)

    def test_13_one_sentence_summary_and_followup_qa(self) -> None:
        s = self.agent.generate_one_sentence_summary()
        self.assertIn("24 indexed frames", s["summary"])
        ans_obj = self.agent.answer_question("What objects were in the video?")
        self.assertIn("Ford F150", ans_obj.answer)
        self.assertTrue(ans_obj.evidence_frame_ids)
        ans_repeat = self.agent.answer_question("How many times did the blue Ford F150 enter?")
        self.assertIn("2 separate visit", ans_repeat.answer)

    def test_14_alert_acknowledge_persists_across_recompute(self) -> None:
        alerts = self.db.get_alerts("stateful")
        target_id = alerts[0].alert_id
        self.db.update_alert_status(target_id, "acknowledged")
        self.agent.recompute_context()
        refreshed = [a for a in self.db.get_alerts("stateful") if a.alert_id == target_id][0]
        self.assertEqual(refreshed.status, "acknowledged")


if __name__ == "__main__":
    unittest.main()
