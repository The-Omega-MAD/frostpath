import os
import unittest

from fastapi.testclient import TestClient

import app as app_module
from backend import analyze_telemetry_rows, parse_csv_rows


class TelemetryParsingTests(unittest.TestCase):
    def test_parse_csv_rows_reports_skipped_invalid_rows(self):
        csv_text = """timestamp,temp_c,ambient_c,door_open,handoff_event
2026-12-16T13:00:00Z,1.2,35.0,false,in_transit
bad-ts,2.0,35.0,false,in_transit
2026-12-16T13:10:00Z,not-a-number,35.0,false,in_transit
2026-12-16T13:20:00Z,2.4,35.0,false,dock_b_handoff_delay
"""
        rows, skipped = parse_csv_rows(csv_text)
        self.assertEqual(len(rows), 2)
        self.assertEqual(skipped, 2)
        self.assertEqual(rows[0]["handoff_event"], "in_transit")
        self.assertTrue(rows[1]["door_open"] is False)

    def test_analyze_telemetry_uses_real_timestamp_intervals(self):
        csv_text = """timestamp,temp_c,ambient_c,door_open,handoff_event
2026-12-16T13:00:00Z,1.0,35.0,false,in_transit
2026-12-16T13:02:00Z,2.0,35.0,false,mid_highway_transit
2026-12-16T13:12:00Z,5.0,35.0,true,dock_b_handoff_delay
"""
        rows, skipped = parse_csv_rows(csv_text)
        stats = analyze_telemetry_rows(rows, safe_min_c=0.0, safe_max_c=2.0, skipped_invalid_rows=skipped)
        self.assertEqual(stats["timestamp_mode"], "actual_iso")
        self.assertEqual(stats["skipped_invalid_rows"], 0)
        # max slope is over 2 minutes: (2.0-1.0)/2 = 0.5 C/min
        self.assertAlmostEqual(stats["max_rate_of_change_c_per_min"], 0.5, places=3)
        # only the 3rd point exceeds 2.0C; with a 10-minute prior interval that contributes 10.0 min
        self.assertAlmostEqual(stats["excursion_duration_minutes"], 10.0, places=2)
        self.assertEqual(stats["peak_change_event"], "mid_highway_transit")

    def test_analyze_telemetry_falls_back_without_timestamps(self):
        csv_text = """timestamp,temp_c,ambient_c,door_open,handoff_event
,1.0,35.0,false,in_transit
,3.0,35.0,false,in_transit
,1.0,35.0,false,in_transit
"""
        rows, skipped = parse_csv_rows(csv_text)
        stats = analyze_telemetry_rows(rows, safe_min_c=0.0, safe_max_c=2.0, skipped_invalid_rows=skipped)
        self.assertEqual(stats["timestamp_mode"], "fallback_5min")
        self.assertEqual(stats["excursion_duration_minutes"], 5)


class ApiSmokeTests(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app_module.app)
        self._env_backup = {k: os.environ.get(k) for k in ("HINDSIGHT_API_KEY", "GROQ_API_KEY")}

    def tearDown(self):
        for k, v in self._env_backup.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v

    def test_health_reports_configured_flags_without_values(self):
        os.environ["HINDSIGHT_API_KEY"] = "secret-hindsight"
        os.environ.pop("GROQ_API_KEY", None)
        res = self.client.get("/api/health")
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertEqual(data["status"], "ok")
        self.assertTrue(data["hindsight_configured"])
        self.assertFalse(data["groq_configured"])
        self.assertNotIn("secret-hindsight", str(data))

    def test_shipments_endpoint_smoke(self):
        res = self.client.get("/api/shipments")
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertIn("shipments", data)
        self.assertGreaterEqual(data["count"], 1)


if __name__ == "__main__":
    unittest.main()
