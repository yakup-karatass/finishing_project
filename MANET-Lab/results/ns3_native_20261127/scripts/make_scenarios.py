"""Create scenarios and campaign manifests for the native ns-3 SDD test plan."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from core.models.attack import AttackType  # noqa: E402
from core.models.mobility import MobilityType  # noqa: E402
from generate_benchmark_scenario import generate  # noqa: E402

OUT = Path(__file__).resolve().parents[1]
SC = OUT / "scenarios"
SC.mkdir(parents=True, exist_ok=True)
TEAM = ["team_fuzzy_only", "team_mappo_v1", "team_fmappo"]
CUSTOM = ["random_routing", "etx_routing", *TEAM]
SEEDS10 = list(range(42, 52))
SEEDS5 = list(range(42, 47))


def gen(name, **kw):
    args = dict(node_count=10, seed=42, range_m=80, spacing_fraction=0.7, mobility=MobilityType.STATIC,
                max_speed=2, rate_kbps=100, flow_count=1, duration=30, attack=AttackType.NONE,
                attacker_fraction=0, background_kbps=0)
    args.update(kw)
    scenario = generate(**args)
    scenario.network.static_arp = True  # removes synchronized ARP-retry stalls (see SDD 7.3)
    (SC / f"{name}.json").write_text(scenario.model_dump_json(indent=2) + "\n", encoding="utf-8")
    return {"name": name, "scenario": f"../scenarios/{name}.json", "range_m": args["range_m"]}


def manifest(name, algorithms, seeds, cases, progress=True):
    d = OUT / "manifests"
    d.mkdir(exist_ok=True)
    (d / f"{name}.json").write_text(json.dumps({"shared_app": True, "destination_progress": progress,
                                                 "algorithms": algorithms, "seeds": seeds, "scenarios": cases}, indent=1))


B = lambda k: AttackType(k)
# P01: plug-in integration on the versioned multihop scenarios (attack-free).
base = ROOT / "scenarios"
p01 = [{"name": n, "scenario": f"../../../scenarios/benchmark_{n}.json", "range_m": 80}
       for n in ("chain", "diamond", "mobile_chain", "mobile_diamond")]
manifest("p01_integration", ["aodv", "olsr", *CUSTOM], SEEDS5, p01)

# P01b: TX-power resource action (chain, power control enabled 0-25 dBm, 100 J energy).
chain = json.loads((base / "benchmark_chain_energy_20.json").read_text())
chain["name"] = "Chain with TX power control"
chain["network"].update(static_arp=True, tx_power_control_enabled=True, min_tx_power_dbm=10, max_tx_power_dbm=22, tx_power_dbm=20)
chain["simulation"]["algorithm_id"] = "random_routing"
(SC / "chain_txpower.json").write_text(json.dumps(chain, indent=2))
manifest("p01_txpower", ["etx_routing", "team_fmappo"], SEEDS5,
         [{"name": "chain_txpower", "scenario": "../scenarios/chain_txpower.json", "range_m": 80}])

# P02: attack comparison, two topologies x {none, blackhole, grayhole}, 10 seeds.
p02 = []
for topo in (42, 7):
    for k, frac in (("none", 0), ("blackhole", .25), ("grayhole", .25)):
        p02.append(gen(f"grid10_t{topo}_{k}", seed=topo, attack=B(k), attacker_fraction=frac))
manifest("p02_attack", CUSTOM, SEEDS10, p02)
manifest("p02_native_reference", ["aodv", "olsr"], SEEDS10, [c for c in p02 if c["name"].endswith("none")])

# P03: high mobility (Random Waypoint, 2.5-5 m/s), none and blackhole.
p03n = [gen("grid10_rwp5_none", mobility=MobilityType.RANDOM_WAYPOINT, max_speed=5)]
p03a = [gen("grid10_rwp5_blackhole", mobility=MobilityType.RANDOM_WAYPOINT, max_speed=5,
            attack=B("blackhole"), attacker_fraction=.25)]
manifest("p03_mobility_none", ["aodv", "olsr", *CUSTOM], SEEDS10, p03n)
manifest("p03_mobility_attack", CUSTOM, SEEDS10, p03a)

# P04: scalability 10 / 20 / 50 nodes (2 flows).
for n in (10, 20, 50):
    manifest(f"p04_scale_{n}", ["aodv", "olsr", "etx_routing", "team_fuzzy_only", "team_fmappo"], [42, 43, 44],
             [gen(f"grid{n}_scale", node_count=n, flow_count=2)])

# P09: traffic load 50 / 200 / 800 kbps, 2 flows, none and grayhole.
p09n, p09a = [], []
for r in (50, 200, 800):
    p09n.append(gen(f"grid10_load{r}_none", rate_kbps=r, flow_count=2))
    p09a.append(gen(f"grid10_load{r}_grayhole", rate_kbps=r, flow_count=2, attack=B("grayhole"), attacker_fraction=.25))
manifest("p09_load_none", ["aodv", "olsr", *CUSTOM], SEEDS5, p09n)
manifest("p09_load_attack", CUSTOM, SEEDS5, p09a)
print("scenarios:", len(list(SC.glob("*.json"))), "manifests:", len(list((OUT / "manifests").glob("*.json"))))
