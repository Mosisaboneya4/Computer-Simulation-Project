"""Debug Taranto cross-check"""
import sys
sys.path.insert(0, 'src')
from terminal.config import taranto_verification
from terminal.model import TerminalModel
from terminal.entities import Ship
import simpy

cfg = taranto_verification()
cfg.sim.horizon_hours = 200

m = TerminalModel(cfg, 0)

# Build Taranto-style ship
ship = Ship(ship_id=1, arrival_min=0.0, length_m=300.0,
            total_teu=1300,
            discharge_teu=650, load_teu=650,
            discharge_containers=325, load_containers=325,
            discharge_20ft=0, discharge_40ft=325,
            load_20ft=0, load_40ft=325)
m.ships = [ship]

procs = [m.env.process(m.ship_process(ship))]
m.env.run(until=simpy.AllOf(m.env, procs))

k = m._collect_kpis()
print('mean STT:', k.mean_ship_service_time_min)
print('ships_served:', k.ships_served)
print('total_teu:', k.total_teu)
print('qc_util:', k.qc_utilization)
print('disch_containers:', k.discharge_containers)
print('load_containers:', k.load_containers)
print('qc_busy_min:', m.stats.qc_busy_min)
print('qc_blocked_min:', m.stats.qc_blocked_min)
for s in m.ships:
    eqcs = getattr(s, 'assigned_qcs', 'N/A')
    print(f'Ship {s.ship_id}: assigned_qcs={eqcs}, disch={s.discharge_containers}, load={s.load_containers}')
