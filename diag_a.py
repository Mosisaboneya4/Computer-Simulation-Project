"""Diagnosis A: Why discharge-then-load is faster than concurrent."""
import sys
sys.path.insert(0, 'src')
from terminal.config import default_alexandria
from terminal.model import TerminalModel
import numpy as np

print("=== Diagnosis A: concurrent vs discharge-then-load ===")
for conc in [True, False]:
    cfg = default_alexandria()
    cfg.arrival.mode = 'replay'
    cfg.policy.discharge_load_concurrency = conc
    m = TerminalModel(cfg, 0)
    k = m.run()
    print(f"  conc={conc}: mean_service={round(k.mean_ship_service_time_min,1)} min, "
          f"throughput={round(k.throughput_teu_per_week,1)} TEU/week, "
          f"qc_blocked_frac={k.qc_blocked_fraction:.3f}, "
          f"qc_starvation_frac={k.qc_starvation_fraction:.3f}, "
          f"truck_util={k.truck_utilization:.3f}, "
          f"qc_util={k.qc_utilization:.3f}, "
          f"served={k.ships_served}")
