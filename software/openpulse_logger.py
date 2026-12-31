"""
OpenPulse-PD USB-Serial Telemetry Logger & Bench Analyzer.
Supports real hardware over serial (--port COMx) or deterministic simulation (--simulate).
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import sys
from dataclasses import dataclass


@dataclass
class Sample:
    ms: int
    set_v: int
    v: float
    a: float
    w: float
    mwh: float
    out: int
    ocp: int


def parse_telemetry_line(line: str) -> Sample | None:
    text = line.strip()
    if not text.startswith("{"):
        return None
    try:
        obj = json.loads(text)
        return Sample(
            ms=int(obj["ms"]),
            set_v=int(obj["set_v"]),
            v=float(obj["v"]),
            a=float(obj["a"]),
            w=float(obj["w"]),
            mwh=float(obj["mwh"]),
            out=int(obj["out"]),
            ocp=int(obj["ocp"]),
        )
    except (ValueError, KeyError, TypeError):
        return None


def summarize_samples(samples: list[Sample]) -> dict:
    if not samples:
        return {"count": 0, "peak_w": 0.0, "peak_a": 0.0, "avg_v": 0.0, "total_mwh": 0.0, "ocp_events": 0}
    return {
        "count": len(samples),
        "peak_w": round(max(s.w for s in samples), 3),
        "peak_a": round(max(s.a for s in samples), 4),
        "avg_v": round(sum(s.v for s in samples) / len(samples), 3),
        "total_mwh": round(samples[-1].mwh, 3),
        "ocp_events": sum(1 for s in samples if s.ocp),
    }


def simulate_bench_run(steps: int = 25, set_v: int = 12) -> list[Sample]:
    samples: list[Sample] = []
    mwh = 0.0
    for i in range(steps):
        ms = i * 200
        v = set_v - 0.04 * math.sin(i * 0.25)
        a = 1.20 + 0.15 * math.sin(i * 0.4)
        w = v * a
        mwh += w * 1000.0 * (0.2 / 3600.0)
        samples.append(Sample(ms=ms, set_v=set_v, v=round(v, 3), a=round(a, 4), w=round(w, 3), mwh=round(mwh, 3), out=1, ocp=0))
    return samples


def write_csv(samples: list[Sample], path: str) -> None:
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["ms", "set_v", "v", "a", "w", "mwh", "out", "ocp"])
        for s in samples:
            w.writerow([s.ms, s.set_v, s.v, s.a, s.w, s.mwh, s.out, s.ocp])


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="OpenPulse-PD Telemetry Logger")
    ap.add_argument("--simulate", action="store_true", help="Run offline simulated 12V bench log")
    ap.add_argument("--port", default="", help="Serial port of a connected board, for example COM5")
    ap.add_argument("--seconds", type=float, default=0, help="Stop after this many seconds (0 = until Ctrl+C)")
    ap.add_argument("--csv", default="", help="Optional CSV export path")
    args = ap.parse_args(argv)
    if args.simulate:
        samples = simulate_bench_run()
        if args.csv:
            write_csv(samples, args.csv)
        print(json.dumps(summarize_samples(samples)))
        return 0
    if not args.port:
        ap.print_help()
        return 2
    import serial  # pip install pyserial

    samples = []
    with serial.Serial(args.port, 115200, timeout=1) as link:
        try:
            while args.seconds <= 0 or not samples or samples[-1].ms - samples[0].ms < args.seconds * 1000:
                s = parse_telemetry_line(link.readline().decode("utf-8", "replace"))
                if s:
                    samples.append(s)
                    print(f"{s.v:7.3f} V {s.a:7.4f} A {s.w:7.3f} W {s.mwh:9.2f} mWh")
        except KeyboardInterrupt:
            pass
    if args.csv:
        write_csv(samples, args.csv)
    print(json.dumps(summarize_samples(samples)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
