"""Time a small mixed batch of Phase 7 replications (design sizing only)."""
from __future__ import annotations

import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

from run_phase7_experiments import run_replication  # noqa: E402

TASKS = [
    ({"scenario": "bench_baseline", "gap": 1.9}, 0),
    ({"scenario": "bench_baseline2", "gap": 1.9}, 1),
    ({"scenario": "bench_trucks4", "gap": 1.9, "trucks": 4}, 0),
    ({"scenario": "bench_reserved", "gap": 1.9, "qc_assignment": "reserve_at_berth"}, 0),
    ({"scenario": "bench_pull", "gap": 1.9, "load_dispatch": "pull"}, 0),
    ({"scenario": "bench_qcs7", "gap": 1.9, "qc_count": 7}, 0),
    ({"scenario": "bench_dist3", "gap": 1.9, "distance_multiplier": 3.0}, 0),
    ({"scenario": "bench_fifo", "gap": 1.9, "truck_dispatch": "fifo"}, 0),
]


def main() -> None:
    for workers in (1, 2):
        start = time.perf_counter()
        with ProcessPoolExecutor(max_workers=workers) as pool:
            rows = list(pool.map(run_replication, TASKS))
        elapsed = time.perf_counter() - start
        per_run = elapsed / len(TASKS)
        print(
            f"workers={workers}: {elapsed:.1f}s for {len(TASKS)} runs "
            f"({per_run:.1f}s/run), service times "
            f"{[round(r['mean_ship_service_time_min'], 0) for r in rows]}"
        )


if __name__ == "__main__":
    main()
