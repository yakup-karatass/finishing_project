"""Compare fixed radio powers within each algorithm and seed."""

import argparse
import csv
import json
from pathlib import Path
from statistics import mean, stdev


METRICS = (
    "pdr_percent", "average_delay_ms", "goodput_kbps",
    "energy_consumed_j", "energy_per_delivered_bit_j",
)


def analyze(low, high):
    def key_rows(report):
        return {(row["algorithm_id"], row["seed"]): row for row in report["runs"]
                if row["status"] == "completed"}

    low_rows, high_rows = key_rows(low), key_rows(high)
    rows = []
    for algorithm_id in low["algorithm_ids"]:
        for field in METRICS:
            matched = [
                (a[field], b[field]) for key, a in low_rows.items()
                if key[0] == algorithm_id and (b := high_rows.get(key)) is not None
                and a.get(field) is not None and b.get(field) is not None
            ]
            deltas = [a - b for a, b in matched]
            rows.append({
                "algorithm_id": algorithm_id,
                "metric": field,
                "paired_n": len(matched),
                "mean_12_dbm": mean(a for a, _ in matched) if matched else None,
                "mean_20_dbm": mean(b for _, b in matched) if matched else None,
                "mean_delta_12_minus_20": mean(deltas) if deltas else None,
                "delta_sample_sd": stdev(deltas) if len(deltas) > 1 else None,
            })
    return rows


def load_and_verify(root: Path):
    reports = [
        json.loads((root / f"chain_power_{power}/benchmark.json").read_text(encoding="utf-8"))
        for power in (12, 20)
    ]
    scenarios = [r["source_scenario"] for r in reports]
    for power, report, scenario in zip((12, 20), reports, scenarios, strict=True):
        if not report["shared_application_traffic"] or report["communication_range_m"] != 80:
            raise ValueError("Expected shared application accounting and an 80 m range")
        if any(node["tx_power_dbm"] != power for node in scenario["nodes"]):
            raise ValueError(f"Scenario does not use fixed {power} dBm")
        if scenario["network"].get("energy_initial_j") != 100:
            raise ValueError("Expected an initial battery of 100 J per node")
        expected = {(algorithm, seed) for algorithm in report["algorithm_ids"] for seed in report["seeds"]}
        actual = {(row["algorithm_id"], row["seed"]) for row in report["runs"]}
        if actual != expected or len(report["runs"]) != len(expected):
            raise ValueError(f"Incomplete or duplicate rows for {power} dBm")
        for row in report["runs"]:
            if row["status"] != "completed" or row["accounting_scope"] != "ns3_shared_udp_application":
                raise ValueError(f"Invalid run status or accounting: {row}")
            if (row["packets_sent"] != 585 or
                    row["packets_sent"] != row["packets_received"] + row["packets_dropped"] + row["packets_pending"]
                    or not 0 < row["energy_consumed_j"] <= 400):
                raise ValueError(f"Invalid packet or energy totals: {row}")
            observed = row["energy_per_delivered_bit_j"]
            if row["received_payload_bytes"]:
                expected_energy = row["energy_consumed_j"] / (8 * row["received_payload_bytes"])
                if observed is None or abs(observed - expected_energy) > 1e-12:
                    raise ValueError(f"Energy per delivered bit does not reconcile: {row}")
            elif observed is not None:
                raise ValueError("Energy per delivered bit must be unknown without delivery")
    for field in ("algorithm_ids", "seeds"):
        if reports[0][field] != reports[1][field]:
            raise ValueError(f"Campaign levels do not share {field}")
    for field in ("network", "traffic", "simulation", "mobility", "attack"):
        if scenarios[0][field] != scenarios[1][field]:
            raise ValueError(f"Campaign levels do not share {field}")
    geometry = [
        [{key: value for key, value in node.items() if key != "tx_power_dbm"}
         for node in scenario["nodes"]]
        for scenario in scenarios
    ]
    if geometry[0] != geometry[1]:
        raise ValueError("Campaign levels do not share node settings")
    return reports


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    args = parser.parse_args()
    rows = analyze(*load_and_verify(args.root))
    with (args.root / "power_comparison.csv").open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    print(f"Verified both power levels and wrote {len(rows)} paired metric rows.")


if __name__ == "__main__":
    main()
