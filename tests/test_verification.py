from __future__ import annotations

import math
import os
import sys

import numpy as np
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from terminal.config import default_alexandria, taranto_verification
from terminal.entities import Ship
from terminal.model import TerminalModel


def make_ship(
    ship_id: int,
    arrival_min: float = 0.0,
    discharge_20ft: int = 0,
    discharge_40ft: int = 0,
    load_20ft: int = 0,
    load_40ft: int = 0,
    length_m: float = 180.0,
) -> Ship:
    discharge_teu = discharge_20ft + 2 * discharge_40ft
    load_teu = load_20ft + 2 * load_40ft
    return Ship(
        ship_id=ship_id,
        arrival_min=arrival_min,
        length_m=length_m,
        total_teu=discharge_teu + load_teu,
        discharge_teu=discharge_teu,
        load_teu=load_teu,
        discharge_containers=discharge_20ft + discharge_40ft,
        load_containers=load_20ft + load_40ft,
        discharge_20ft=discharge_20ft,
        discharge_40ft=discharge_40ft,
        load_20ft=load_20ft,
        load_40ft=load_40ft,
    )


def deterministic_single_ship_model(qcs: int = 1, qc_time: float = 1.7, yc_time: float = 0.0) -> TerminalModel:
    cfg = default_alexandria()
    cfg.arrival.mode = "replay"
    cfg.berths.count = 1
    cfg.qc.count = qcs
    cfg.qc.max_per_ship = qcs
    cfg.trucks.count = max(1, qcs)
    cfg.trucks.fixed_handling_min_per_end = 0.0
    cfg.trucks.distance_quay_import_m = 0.0
    cfg.trucks.distance_quay_export_m = 0.0
    cfg.trucks.distance_quay_other_m = 0.0
    for pool in cfg.yard.pools.values():
        pool.servers = 20
    model = TerminalModel(cfg, 0)
    model._qc_move_time = lambda: qc_time
    model._yc_move_time = lambda: yc_time
    return model


def test_resource_event_order_and_capacity_invariants():
    model = TerminalModel(default_alexandria(), 0)
    model.cfg.arrival.mode = "replay"
    model.run()

    times = [event["time"] for event in model.resource_audit_events]
    assert times == sorted(times)
    for event in model.resource_audit_events:
        assert 0 <= event["count"] <= event["capacity"]
    assert all(count == 0 for count in model.resource_counts.values())
    assert all(count >= 0 for count in model.qc_held_by_ship.values())


def test_container_flow_conservation():
    model = TerminalModel(default_alexandria(), 0)
    model.cfg.arrival.mode = "replay"
    model.run()
    flows = model.container_flow_counts()

    assert flows["discharge_unloaded"] == (
        flows["discharge_stacked"] + flows["discharge_in_transit"]
    )
    assert flows["load_retrieved"] == flows["load_loaded"] + flows["load_in_transit"]
    assert flows["discharge_in_transit"] == 0
    assert flows["load_in_transit"] == 0


def test_seed_reproducibility_and_seed_sensitivity():
    def run(seed: int):
        cfg = default_alexandria()
        cfg.arrival.mode = "stochastic"
        cfg.sim.horizon_hours = 72
        cfg.sim.master_seed = seed
        return TerminalModel(cfg, 0).run()

    first = run(70421)
    repeated = run(70421)
    different = run(70422)
    assert first.to_dict() == repeated.to_dict()
    assert (
        first.total_teu != different.total_teu
        or first.mean_ship_service_time_min != different.mean_ship_service_time_min
    )


def test_deterministic_single_ship_hand_calculation():
    model = deterministic_single_ship_model(qc_time=2.0, yc_time=3.0)
    model.cfg.yard.pools["import"].servers = 1
    ship = make_ship(1, discharge_40ft=1)

    model.run([ship])

    assert math.isclose(ship.operation_time_min, 2.0 + 3.0, abs_tol=1e-9)


def test_exponential_single_qc_case_matches_mm1_mean_sojourn():
    rng_arrivals = np.random.default_rng(991)
    rng_service = np.random.default_rng(997)
    count = 6000
    arrivals = np.cumsum(rng_arrivals.exponential(scale=2.0, size=count))
    ships = [make_ship(i + 1, float(arrival), discharge_40ft=1) for i, arrival in enumerate(arrivals)]

    cfg = default_alexandria()
    cfg.arrival.mode = "replay"
    cfg.berths.count = count
    cfg.qc.count = 1
    cfg.qc.max_per_ship = 1
    cfg.trucks.count = 1
    cfg.trucks.fixed_handling_min_per_end = 0.0
    cfg.trucks.distance_quay_import_m = 0.0
    cfg.trucks.distance_quay_export_m = 0.0
    cfg.trucks.distance_quay_other_m = 0.0
    for pool in cfg.yard.pools.values():
        pool.servers = 1
    model = TerminalModel(cfg, 0)
    model._qc_move_time = lambda: float(rng_service.exponential(scale=1.0))
    model._yc_move_time = lambda: float(rng_service.exponential(scale=0.0001))
    model.run(ships)

    # M/M/1: lambda=0.5/min, mu=1/min, E[time in system]=1/(mu-lambda)=2 min.
    observed = np.mean([ship.operation_time_min for ship in ships[1000:]])
    assert observed == pytest.approx(2.0, abs=0.14)


def test_littles_law_for_replay_berth_queue():
    model = TerminalModel(default_alexandria(), 0)
    model.cfg.arrival.mode = "replay"
    kpi = model.run()
    arrival_rate = kpi.ships_arrived / kpi.horizon_min
    expected_queue = arrival_rate * kpi.mean_ship_waiting_time_min

    assert kpi.mean_ship_queue_length == pytest.approx(expected_queue, abs=1e-10)


@pytest.mark.parametrize(
    ("ship", "container_count"),
    [
        (make_ship(11, discharge_20ft=212, discharge_40ft=242, load_20ft=313, load_40ft=305, length_m=194), 1072),
        (make_ship(2, discharge_20ft=61, discharge_40ft=209, load_20ft=46, load_40ft=110, length_m=183), 426),
    ],
)
def test_single_ship_three_qc_hand_calculation(ship: Ship, container_count: int):
    model = deterministic_single_ship_model(qcs=3)
    model.cfg.qc.length_cap_enabled = True

    model.run([ship])

    expected = math.ceil(container_count / 3) * 1.7
    assert math.isclose(ship.operation_time_min, expected, abs_tol=1e-9)
    assert max(model.qc_hold_minutes_by_ship(ship.ship_id)) <= 3


def test_qc_assigned_wait_fraction_is_bounded():
    model = TerminalModel(default_alexandria(), 0)
    model.cfg.arrival.mode = "replay"
    kpi = model.run()

    assert 0.0 <= kpi.qc_starvation_fraction <= 1.0
    assert kpi.qc_starvation_fraction == pytest.approx(kpi.qc_assigned_wait_fraction)


def test_taranto_configuration_does_not_apply_alexandria_qc_cap():
    cfg = taranto_verification()
    model = TerminalModel(cfg, 0)

    assert cfg.qc.count == 4
    assert cfg.qc.max_per_ship == 4
    assert not cfg.qc.length_cap_enabled
    assert model._qc_cap_for_ship(make_ship(99, length_m=300.0)) == 4
    assert cfg.trucks.count == 20
    assert cfg.trucks.payload_teu == 2
    assert set(cfg.yard.pools) == {f"yc{i}" for i in range(1, 8)}
