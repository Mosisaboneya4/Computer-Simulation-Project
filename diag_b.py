"""Diagnosis B: Per-ship QC holdings pattern."""
import sys
sys.path.insert(0, 'src')
from terminal.config import default_alexandria
from terminal.model import TerminalModel
import numpy as np

print("=== Diagnosis B: Per-ship QC holdings ===")

# Run with one ship at a time to trace QC usage
cfg = default_alexandria()
cfg.arrival.mode = 'replay'

for ship_id in [1, 2, 11, 12]:
    # Reset model state
    m = TerminalModel(cfg, 0)
    # Load only this one ship
    ships = m.load_real_ships()
    # Filter to just this ship
    ships = [s for s in ships if s.ship_id == ship_id]
    m.ships = ships
    
    # Run until this ship completes
    if m.ships:
        procs = [m.env.process(m.ship_process(ships[0]))]
        import simpy
        m.env.run(until=simpy.AllOf(m.env, procs))
    
    served = [s for s in m.ships if s.berth_end_min is not None]
    if not served:
        print(f"  Ship {ship_id}: not served")
        continue
    
    s = served[0]
    real_df = __import__('pandas').read_csv('data/raw/alexandria_ships_2014.csv')
    r = real_df[real_df['ship_id'] == ship_id].iloc[0]
    
    real_op = float(r['op_minutes_from_timestamps'])
    sim_op = s.operation_time_min
    qc_assigned = getattr(s, 'assigned_qcs', [0])
    n_qcs = len(qc_assigned) if qc_assigned else 0
    
    print(f"  Ship {ship_id}: real={real_op:.0f} min, sim={round(sim_op,1)} min, "
          f"diff={round(sim_op-real_op,1):+.0f} min, "
          f"QCs_assigned={n_qcs}, total_containers={s.total_containers}, "
          f"disch_containers={s.discharge_containers}, load_containers={s.load_containers}")
