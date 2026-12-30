"""Unit tests for OpenPulse-PD Python telemetry logger."""
import os
import tempfile
import unittest
from openpulse_logger import parse_telemetry_line, simulate_bench_run, summarize_samples, write_csv


class TestOpenPulseLogger(unittest.TestCase):
    def test_parse_valid_and_invalid(self):
        s = parse_telemetry_line('{"ms":200,"set_v":12,"v":11.98,"a":1.25,"w":14.975,"mwh":0.83,"out":1,"ocp":0}')
        self.assertIsNotNone(s)
        self.assertEqual(s.set_v, 12)
        self.assertAlmostEqual(s.a, 1.25)
        self.assertIsNone(parse_telemetry_line("boot log line"))
        self.assertIsNone(parse_telemetry_line("{broken"))

    def test_simulate_and_csv(self):
        samples = simulate_bench_run(steps=20, set_v=20)
        self.assertEqual(len(samples), 20)
        summary = summarize_samples(samples)
        self.assertEqual(summary["count"], 20)
        self.assertEqual(summary["ocp_events"], 0)
        self.assertGreater(summary["peak_w"], 20.0)
        self.assertGreater(summary["total_mwh"], 0.0)
        with tempfile.TemporaryDirectory() as td:
            p = os.path.join(td, "log.csv")
            write_csv(samples, p)
            with open(p, "r", encoding="utf-8") as f:
                lines = f.read().strip().splitlines()
            self.assertEqual(len(lines), 21)


if __name__ == "__main__":
    unittest.main()
