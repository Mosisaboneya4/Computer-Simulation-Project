"""Diagnosis C: QC/utilization breakdown per resource type."""
import sys
sys.path.insert(0, 'src')
from terminal.config import default_alexandria
from terminal.model import TerminalModel
import numpy as np

print("=== Diagnosis C: Resource utilization breakdown ===")

# Run concurrent mode
cfg = default_alexandria()
cfg.arrival.mode = 'replay'
cfg.policy.discharge_load_concurrency = True
m = TerminalModel(cfg, 0)
k = m.run()

print("\n--- Concurrent mode (discharge+load) ---")
print(f"  QC utilization: {k.qc_utilization:.3f} (busy / (5 * horizon))")
print(f"  QC blocked fraction: {k.qc_blocked_fraction:.3f}")
print(f"  QC starvation fraction: {k.qc_starvation_fraction:.3f}")
print(f"  Truck utilization: {k.truck_utilization:.3f}")
print(f"  Berth occupancy: {k.berth_occupancy:.3f}")
print(f"  YC overall: {k.yc_utilization_overall:.3f} "
      f"(import={k.yc_utilization_import:.3f}, export={k.yc_utilization_export:.3f}, other={k.yc_utilization_other:.3f})")
print(f"  Completed containers: {k.total_containers}")
print(f"  Completed TEU: {k.total_teu}")
print(f"  QC blocked min: {m.stats.qc_blocked_min:.0f}")
print(f"  QC starvation min: {m.stats.qc_starvation_min:.0f}")
print(f"  Truck busy min: {m.stats.truck_busy_min:.0f}")
print(f"  Truck travel min: {m.stats.truck_travel_min:.0f}")
print(f"  Truck wait YC min: {m.stats.truck_wait_yc_min:.0f}")
print(f"  Truck wait QC min: {m.stats.truck_wait_qc_min:.0f}")
print(f"  QC assigned min: {m.stats.qc_assigned_min:.0f}" if hasattr(m.stats, 'qc_assigned_min') else "  QC assigned min: N/A")

# Also compute some derived metrics
horizon = k.horizon_min
print(f"\n  Horizon: {horizon:.0f} min")
print(f"  Max possible QC busy min: {5 * horizon:.0f} (5 QCs * horizon)")
print(f"  QC busy fraction of max: {m.stats.qc_busy_min / (5 * horizon) if horizon > 0 else 0:.3f}")

# Breakdown: what fraction of QC time is blocked vs busy vs waiting
if horizon > 0:
    print(f"\n  QC breakdown of assigned time:")
    print(f"    Blocked: {m.stats.qc_blocked_min:.0f} min ({m.stats.qc_blocked_min/(m.stats.qc_assigned_min+0.001)*100:.1f}%)")
    print(f"    Starvation: {m.stats.qc_starvation_min:.0f} min ({m.stats.qc_starvation_min/(m.stats.qc_assigned_min+0.001)*100:.1f}%)")
    print(f"    Productive busy: {m.stats.qc_busy_min:.0f} min ({m.stats.qc_busy_min/(m.stats.qc_assigned_min+0.001)*100:.1f}%)")

# Run discharge-then-load mode for comparison
print("\n--- Discharge-then-load mode ---")
cfg2 = default_alexandria()
cfg2.arrival.mode = 'replay'
cfg2.policy.discharge_load_concurrency = False
m2 = TerminalModel(cfg2, 0)
k2 = m2.run()
print(f"  mean_service={round(k2.mean_ship_service_time_min,1)} min, "
      f"qc_blocked_frac={k2.qc_blocked_fraction:.3f}, "
      f"qc_starvation_frac={k2.qc_starvation_fraction:.3f}, "
      f"truck_util={k2.truck_utilization:.3f}, qc_util={k2.qc_utilization:.3f}")
