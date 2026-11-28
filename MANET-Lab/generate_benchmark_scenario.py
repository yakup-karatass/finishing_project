"""Generate a connected and reproducible ns-3 benchmark scenario."""

import argparse
from math import ceil, floor, isfinite, sqrt
from pathlib import Path
from random import Random

from core.models.attack import AttackType
from core.models.mobility import MobilityType
from core.models.scenario import ScenarioConfig


def generate(*, node_count, seed, range_m, spacing_fraction, mobility, max_speed,
             rate_kbps, flow_count, duration, attack, attacker_fraction, background_kbps):
    values = (range_m, spacing_fraction, max_speed, rate_kbps, duration, attacker_fraction,
              background_kbps)
    if not all(map(isfinite, values)):
        raise ValueError("Numeric parameters must be finite")
    if node_count < 2 or not 1 <= flow_count <= node_count // 2:
        raise ValueError("Use at least two nodes and distinct endpoints for each flow")
    if not (0 < spacing_fraction < 1 and range_m > 0 and max_speed >= 0
            and rate_kbps > 0 and duration > 0 and background_kbps >= 0):
        raise ValueError("Invalid spacing, range, speed, rate or duration")
    if not 0 <= attacker_fraction <= 1:
        raise ValueError("Attacker fraction must be between zero and one")
    if attack not in {AttackType.NONE, AttackType.BLACKHOLE, AttackType.GRAYHOLE}:
        raise ValueError("Choose none, blackhole or grayhole")
    if (attack == AttackType.NONE) != (attacker_fraction == 0):
        raise ValueError("Set a positive attacker fraction for blackhole or grayhole")

    columns = ceil(sqrt(node_count))
    rows = ceil(node_count / columns)
    spacing = range_m * spacing_fraction
    jitter = min(spacing, range_m - spacing) * 0.1
    rng = Random(seed)
    destinations = set(range(node_count - flow_count, node_count))
    eligible = list(range(flow_count, node_count - flow_count))
    attacker_count = floor(len(eligible) * attacker_fraction + 0.5)
    if attack != AttackType.NONE and attacker_count == 0:
        raise ValueError("Requested attacker fraction rounds to zero eligible relay nodes")
    attackers = sorted(rng.sample(eligible, attacker_count))
    nodes = [
        {"node_id": i,
         "role": ("source" if i < flow_count else "destination" if i in destinations
                  else "malicious" if i in attackers else "normal"),
         "position": {
             "x": spacing * (i % columns + 1) + rng.uniform(-jitter, jitter),
             "y": spacing * (i // columns + 1) + rng.uniform(-jitter, jitter),
         }}
        for i in range(node_count)
    ]
    flows = [
        {"flow_id": i, "source_id": i, "destination_id": node_count - 1 - i,
         "data_rate_kbps": rate_kbps, "start_time_s": duration * 0.15, "end_time_s": duration * 0.95}
        for i in range(flow_count)
    ]
    if background_kbps:
        flows.append({**flows[0], "flow_id": flow_count, "background_load": True,
                      "data_rate_kbps": background_kbps, "start_time_s": duration * 0.35,
                      "end_time_s": duration * 0.75})
    return ScenarioConfig.model_validate({
        "name": f"{node_count}-node benchmark, topology seed {seed}, range {range_m:g} m",
        "description": "Seeded, jittered grid with separate evaluation seeds.",
        "nodes": nodes,
        "mobility": {"model": mobility, "area_width_m": (columns + 1) * spacing,
                     "area_height_m": (rows + 1) * spacing, "min_speed_mps": max_speed / 2,
                     "max_speed_mps": max_speed},
        "attack": {"attack_type": attack, "malicious_node_ids": attackers,
                   "start_time_s": duration * 0.35, "end_time_s": duration * 0.75},
        "traffic": {"flows": flows},
        "simulation": {"simulator": "ns3", "algorithm_id": "random_routing" if attackers else "aodv",
                       "seed": seed, "duration_s": duration, "enable_visualization": False},
    })


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--node-count", type=int, default=10)
    parser.add_argument("--seed", type=int, default=42, help="Topology seed")
    parser.add_argument("--range-m", type=float, default=80)
    parser.add_argument("--spacing-fraction", type=float, default=0.7)
    parser.add_argument("--mobility", type=MobilityType, choices=list(MobilityType), default=MobilityType.STATIC)
    parser.add_argument("--max-speed", type=float, default=2)
    parser.add_argument("--rate-kbps", type=float, default=100)
    parser.add_argument("--flow-count", type=int, default=1)
    parser.add_argument("--duration", type=float, default=30)
    parser.add_argument("--attack", type=AttackType, choices=("none", "blackhole", "grayhole"),
                        default=AttackType.NONE)
    parser.add_argument("--attacker-fraction", type=float, default=0)
    parser.add_argument("--background-kbps", type=float, default=0)
    args = vars(parser.parse_args())
    output = args.pop("output")
    try:
        scenario = generate(**args)
        with output.open("x", encoding="utf-8") as file:
            file.write(scenario.model_dump_json(indent=2) + "\n")
    except (OSError, ValueError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
