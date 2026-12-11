"""Taranto verification cross-check (Maione 2008, published parameters).

Thin wrapper: all simulation logic lives in src/terminal/taranto.py (shared with the tests).
Run:  py scripts\run_taranto.py
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from terminal.taranto import (  # noqa: E402
    LOWER_BOUND_STT_MIN,
    ONE_WAY_DISTANCE_M,
    PUBLISHED_QC_UTIL,
    PUBLISHED_STT_MIN,
    run_taranto_once,
)

N_REPLICATIONS = 30


def main() -> None:
    results = [run_taranto_once(seed) for seed in range(N_REPLICATIONS)]
    stt = np.array([r["stt_min"] for r in results])
    util = np.array([r["qc_utilization"] for r in results])
    half = 2.045 * stt.std(ddof=1) / np.sqrt(len(stt))  # t(0.975, 29)
    lines = [
        "Taranto Verification (30 seeded replications; cross-check only, not proof)",
        f"STT mean = {stt.mean():.1f} min ({stt.mean() / 60:.2f} h), 95% CI half-width {half:.1f} min, "
        f"min {stt.min():.1f}, max {stt.max():.1f}",
        f"Published: STT about {PUBLISHED_STT_MIN:.0f} min (10 runs: 891-902); lower bound {LOWER_BOUND_STT_MIN:.0f} min",
        "QC utilization, simulated mean (published Maione Table 10): "
        + ", ".join(f"QC{i + 1} {util[:, i].mean():.3f} ({PUBLISHED_QC_UTIL[i]:.3f})" for i in range(4)),
        "Setup: QC1/QC2 unload 508 TEU (254 each); QC3/QC4 load 792 TEU (396 each); 5 trailers per QC;",
        "  2 TEU per cycle and per trailer trip; speeds 300/400 m/min; YC1-YC7 modeled separately; no QC length rule or cap.",
        f"Distance is ASSUMED ({ONE_WAY_DISTANCE_M:.0f} m one way; not published); yard routing shares are an explicit abstraction.",
    ]
    text = "\n".join(lines) + "\n"
    print(text, end="")
    out = ROOT / "reports" / "tables"
    out.mkdir(parents=True, exist_ok=True)
    (out / "taranto_verification.txt").write_text(text, encoding="utf-8")


if __name__ == "__main__":
    main()
