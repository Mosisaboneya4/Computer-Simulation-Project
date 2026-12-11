"""Taranto verification case (Maione 2008), shared by scripts/run_taranto.py and the tests.

One ship, 4 quay cranes (QC1/QC2 unload 508 TEU, QC3/QC4 load 792 TEU), 5 trailers per QC,
yard cranes YC1-YC7, every crane cycle and trailer trip carries 2 TEU.
Cycle times are the PUB-PARAM triangular distributions from Maione (2008), Tables 6-7.
The one-way truck distance is ASSUMED (not published). Cross-check only, not proof.
"""
from __future__ import annotations

import numpy as np
import simpy

from .config import taranto_verification

QC_TRIANGLE = (0.4375, 0.5, 0.75)
YC_TRIANGLE = (0.125, 0.375, 0.625)
QC_FIXED_STEPS = (0.333, 0.333, 0.667, 0.667)
YC_FIXED_STEPS = (0.25, 0.25, 0.5, 0.5)
ONE_WAY_DISTANCE_M = 500.0  # ASSUMED; Taranto distances are not published.
TRAILERS_PER_QC = 5
UNLOAD_TEUS = 508
LOAD_TEUS = 792
UNLOAD_CYCLES_PER_QC = 127  # 254 TEU per QC / 2 TEU per cycle
LOAD_CYCLES_PER_QC = 198    # 396 TEU per QC / 2 TEU per cycle
PUBLISHED_STT_MIN = 898.0   # Maione (2008), PUB-SIM mean of 10 runs
LOWER_BOUND_STT_MIN = 792.0  # Maione (2008) eq. 9: 13.2 h
PUBLISHED_QC_UTIL = (0.6104, 0.6122, 0.9919, 0.9378)  # Maione (2008) Table 10


def sample_qc_cycle(rng: np.random.Generator) -> float:
    """One QC cycle (2 TEU): 4 triangular steps + 4 fixed steps (minutes)."""
    return sum(rng.triangular(*QC_TRIANGLE) for _ in range(4)) + sum(QC_FIXED_STEPS)


def sample_yc_cycle(rng: np.random.Generator) -> float:
    """One YC cycle (2 TEU): 4 triangular steps + 4 fixed steps (minutes)."""
    return sum(rng.triangular(*YC_TRIANGLE) for _ in range(4)) + sum(YC_FIXED_STEPS)


def use_yard_crane(env, crane, rng):
    with crane.request() as request:
        yield request
        yield env.timeout(sample_yc_cycle(rng))


def use_yc6_or_yc7(env, yc6, yc7, rng):
    """Loading from the block served by YC6/YC7; YC7 has priority (closer to the quay)."""
    request7 = yc7.request()
    request6 = yc6.request()
    granted = yield request7 | request6
    if request7 in granted:
        if request6 in granted:
            yc6.release(request6)
        else:
            request6.cancel()
        selected, request = yc7, request7
    else:
        request7.cancel()
        selected, request = yc6, request6
    try:
        yield env.timeout(sample_yc_cycle(rng))
    finally:
        selected.release(request)


def run_taranto_once(seed: int, distance_m: float = ONE_WAY_DISTANCE_M) -> dict:
    """Run one terminating Taranto replication.

    Returns a dict with ``stt_min`` (ship turnaround time, minutes), ``qc_utilization``
    (list of 4 busy fractions of QC1..QC4 over the STT), ``seed`` and ``distance_m``.
    """
    cfg = taranto_verification()
    env = simpy.Environment()
    rng = np.random.default_rng(seed)
    loaded_min = distance_m / cfg.trucks.speed_loaded_m_per_min
    empty_min = distance_m / cfg.trucks.speed_empty_m_per_min
    trailers = [simpy.Resource(env, capacity=TRAILERS_PER_QC) for _ in range(cfg.qc.count)]
    ycs = {f"yc{i}": simpy.Resource(env, capacity=1) for i in range(1, 8)}
    loading_buffer = [simpy.Store(env) for _ in range(2)]
    qc_busy = [0.0] * cfg.qc.count

    def unload_delivery(qc_index: int, cycle_index: int, trailer_request):
        yield env.timeout(loaded_min)
        # YC1 handles 66.8% of unloading as transshipment; the rest exits the modeled
        # yard flow (rail/truck-gate flows are outside the paper model).
        if cycle_index < round(UNLOAD_CYCLES_PER_QC * 0.668):
            yield env.process(use_yard_crane(env, ycs["yc1"], rng))
        yield env.timeout(empty_min)
        trailers[qc_index].release(trailer_request)

    def load_delivery(qc_index: int, cycle_index: int, buffer):
        request = trailers[qc_index].request()
        yield request
        yield env.timeout(empty_min)
        if cycle_index < 85:
            yield env.process(use_yard_crane(env, ycs["yc2" if cycle_index % 2 == 0 else "yc3"], rng))
        elif cycle_index < 165:
            yield env.process(use_yard_crane(env, ycs["yc4"], rng))
        elif qc_index == 2:
            yield env.process(use_yard_crane(env, ycs["yc5"], rng))
        else:
            yield env.process(use_yc6_or_yc7(env, ycs["yc6"], ycs["yc7"], rng))
        yield env.timeout(loaded_min)
        yield buffer.put(True)
        trailers[qc_index].release(request)

    def qc_unload(qc_index: int, cycles: int):
        deliveries = []
        for cycle_index in range(cycles):
            request = trailers[qc_index].request()
            yield request
            cycle = sample_qc_cycle(rng)
            qc_busy[qc_index] += cycle
            yield env.timeout(cycle)
            deliveries.append(env.process(unload_delivery(qc_index, cycle_index, request)))
        if deliveries:
            yield simpy.AllOf(env, deliveries)

    def qc_load(qc_index: int, cycles: int, buffer):
        deliveries = [
            env.process(load_delivery(qc_index, cycle_index, buffer))
            for cycle_index in range(cycles)
        ]
        for _ in range(cycles):
            yield buffer.get()
            cycle = sample_qc_cycle(rng)
            qc_busy[qc_index] += cycle
            yield env.timeout(cycle)
        if deliveries:
            yield simpy.AllOf(env, deliveries)

    # One fixed QC per process lane: QC1/2 unload 254 TEU each; QC3/4 load 396 TEU each.
    processes = [
        env.process(qc_unload(0, UNLOAD_CYCLES_PER_QC)),
        env.process(qc_unload(1, UNLOAD_CYCLES_PER_QC)),
        env.process(qc_load(2, LOAD_CYCLES_PER_QC, loading_buffer[0])),
        env.process(qc_load(3, LOAD_CYCLES_PER_QC, loading_buffer[1])),
    ]
    env.run(until=simpy.AllOf(env, processes))
    stt = float(env.now)
    return {
        "seed": seed,
        "distance_m": distance_m,
        "stt_min": stt,
        "qc_utilization": [busy / stt for busy in qc_busy],
    }


def run_taranto_replication(seed: int, distance_m: float = ONE_WAY_DISTANCE_M) -> float:
    """Backward-compatible helper: STT only."""
    return run_taranto_once(seed, distance_m)["stt_min"]
