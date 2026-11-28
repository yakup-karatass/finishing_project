"""Exercise independent application and background ledgers on ns-3."""

import argparse
import json
from pathlib import Path

from core.services.benchmark import run_benchmark
from core.services.scenario_service import ScenarioService


ALGORITHMS = ["aodv", "olsr", "random_routing", "etx_routing"]


def check(control, stress, seeds):
    expected = {(algorithm, seed) for algorithm in ALGORITHMS for seed in seeds}
    clean_rows, loaded_rows = [
        {(trial["algorithm_id"], trial["seed"]): trial for trial in report["runs"]}
        for report in (control, stress)
    ]
    assert clean_rows.keys() == expected and loaded_rows.keys() == expected
    assert len(control["runs"]) == len(stress["runs"]) == len(expected)
    for key, baseline in clean_rows.items():
        trial = loaded_rows[key]
        assert baseline["status"] == trial["status"] == "completed", (baseline, trial)
        assert baseline["background_packets_sent"] is None
        assert baseline["packets_sent"] == trial["packets_sent"] == 585
        assert trial["route_trace_packets"] <= trial["packets_sent"], trial
        sent = trial["background_packets_sent"]
        received = trial["background_packets_received"]
        assert sent == 1953, trial
        assert sent == received + trial["background_packets_pending"] + trial["background_packets_dropped"], trial
        assert trial["background_received_payload_bytes"] == received * 512, trial
        if trial["algorithm_id"] == "aodv":
            assert received > 0, trial
        print(f"{trial['algorithm_id']} seed {trial['seed']} received "
              f"{trial['packets_received']}/{trial['packets_sent']}"
              f" foreground and {received}/{sent} background packets")
    print(f"NS-3 BACKGROUND TRAFFIC ACCOUNTING VERIFIED FOR {2 * len(expected)} TRIALS")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--campaign", type=Path, help="Check all 40 saved campaign trials")
    args = parser.parse_args()
    if args.campaign:
        reports = [json.loads((args.campaign / name / "benchmark.json").read_text(encoding="utf-8"))
                   for name in ("chain_control", "chain_background")]
        check(*reports, seeds=range(42, 47))
    else:
        scenarios = Path(__file__).resolve().parent / "scenarios"
        reports = [
            run_benchmark(ScenarioService.load(scenarios / name), ALGORITHMS, [42], 80,
                          shared_application_traffic=True)
            for name in ("benchmark_chain.json", "benchmark_chain_loaded.json")
        ]
        check(*reports, seeds=[42])


if __name__ == "__main__":
    main()
