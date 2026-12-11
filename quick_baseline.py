"""Quick baseline checks at gap 0 with max QCs 1 and 2, 5 seeds each."""
import sys
sys.path.insert(0, 'src')
from terminal.config import default_alexandria
from terminal.model import TerminalModel
import numpy as np

print('=== Quick Baseline Check: gap=0, max_QCs in {1,2}, 5 seeds ===')
for max_qc in [1, 2]:
    cfg = default_alexandria()
    cfg.arrival.mode = 'replay'
    cfg.qc.max_per_ship = max_qc
    cfg.qc.length_threshold_m = 60
    cfg.qc.non_productive_gap_min = 0.0
    results = []
    for seed in range(5):
        m = TerminalModel(cfg, seed)
        k = m.run()
        served = [s for s in m.ships if s.berth_end_min is not None]
        if served:
            results.append(k.mean_ship_service_time_min)
    if results:
        mean_STT = np.mean(results)
        mean_err = np.mean([r - 946.1 for r in results])
        mape = np.mean([abs(r-946.1)/946.1*100 for r in results])
        print(f'max_QC={max_qc}: mean_STT={mean_STT:.1f}, mean_err={mean_err:.1f} min ({mape:.1f}% MAPE)')

print()
print('=== Checking +/-10% tolerance condition ===')
for max_qc in [1, 2]:
    cfg = default_alexandria()
    cfg.arrival.mode = 'replay'
    cfg.qc.max_per_ship = max_qc
    cfg.qc.length_threshold_m = 60
    cfg.qc.non_productive_gap_min = 0.0
    results = []
    for seed in range(5):
        m = TerminalModel(cfg, seed)
        k = m.run()
        served = [s for s in m.ships if s.berth_end_min is not None]
        if served:
            results.append(k.mean_ship_service_time_min)
    if results:
        mean_err = np.mean([r - 946.1 for r in results])
        within_10 = abs(mean_err) <= 0.1 * 946.1
        print(f'max_QC={max_qc}: mean_err={mean_err:.1f} min, within +/-10%: {within_10}')

print()
print('=== Per-ship MAPE vs gap-1.9 value of 36.78% ===')
for max_qc in [1, 2]:
    cfg = default_alexandria()
    cfg.arrival.mode = 'replay'
    cfg.qc.max_per_ship = max_qc
    cfg.qc.length_threshold_m = 60
    cfg.qc.non_productive_gap_min = 0.0
    per_ship_errs = []
    for seed in range(5):
        m = TerminalModel(cfg, seed)
        served = [s for s in m.ships if s.berth_end_min is not None]
        if served:
            for s in served:
                ship_err = s.mean_ship_service_time_min - 946.1
                per_ship_errs.append(ship_err)
    if per_ship_errs:
        mape = np.mean([abs(e)/946.1*100 for e in per_ship_errs])
        print(f'max_QC={max_qc}: per-ship MAPE={mape:.1f}% (gap-1.9: 36.78%)')