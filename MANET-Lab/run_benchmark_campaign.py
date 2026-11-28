"""Run a versioned benchmark matrix and export paired comparisons."""

import argparse
import csv
from hashlib import sha256
from itertools import combinations
import json
from math import comb
from pathlib import Path
import signal
from statistics import mean, median, stdev
import subprocess
import sys
from time import monotonic, sleep
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field


class CampaignCase(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str = Field(pattern=r"^[a-z][a-z0-9_]*$")
    scenario: str
    range_m: float = Field(gt=0, allow_inf_nan=False)


class Campaign(BaseModel):
    model_config = ConfigDict(extra="forbid")
    scenarios: list[CampaignCase] = Field(min_length=1)
    algorithms: list[str] = Field(min_length=1)
    seeds: list[int] = Field(min_length=1)
    shared_app: bool = True
    destination_progress: bool = False


def paired_statistics(report):
    runs = {(row["algorithm_id"], row["seed"]): row for row in report["runs"]
            if row["status"] == "completed"}
    rows = []
    metrics = ["pdr_percent", "average_delay_ms", "goodput_kbps",
               "route_loop_packets", "ttl_drop_packets"]
    for metric in ("energy_consumed_j", "energy_per_delivered_bit_j"):
        if any(row.get(metric) is not None for row in runs.values()):
            metrics.append(metric)
    for first, second in combinations(report["algorithm_ids"], 2):
        for metric in metrics:
            pairs = []
            for seed in report["seeds"]:
                a, b = runs.get((first, seed)), runs.get((second, seed))
                if a and b and a.get(metric) is not None and b.get(metric) is not None:
                    pairs.append(a[metric] - b[metric])
            positive = sum(value > 0 for value in pairs)
            negative = sum(value < 0 for value in pairs)
            non_ties = positive + negative
            p_value = None
            if non_ties:
                p_value = min(1, 2 * sum(comb(non_ties, i)
                                        for i in range(min(positive, negative) + 1))
                              / 2 ** non_ties)
            rows.append({
                "first": first, "second": second, "metric": metric,
                "first_scope": report["summary"][first]["accounting_scope"],
                "second_scope": report["summary"][second]["accounting_scope"],
                "paired_n": len(pairs), "mean_delta": mean(pairs) if pairs else None,
                "median_delta": median(pairs) if pairs else None,
                "sample_sd": stdev(pairs) if len(pairs) > 1 else None,
                "positive": positive, "negative": negative,
                "ties": len(pairs) - non_ties, "sign_test_p_unadjusted": p_value,
            })
    return rows


def save_progress(output, campaign, inputs, states, cancelled):
    states = [states[case.name] for case in campaign.scenarios if case.name in states]
    paired_rows = []
    for state in states:
        report_path = output / state["scenario"] / "benchmark.json"
        if report_path.is_file():
            report = json.loads(report_path.read_text(encoding="utf-8"))
            paired_rows.extend({"scenario": state["scenario"], **row}
                               for row in paired_statistics(report))
    result = {"manifest": campaign.model_dump(mode="json"), "inputs": inputs,
              "scenario_status": states, "cancelled": cancelled, "paired_statistics": paired_rows}
    summary = output / "campaign.json"
    temporary = output / f".{uuid4().hex}.json"
    temporary.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    temporary.replace(summary)
    if paired_rows:
        with (output / "paired.csv").open("w", newline="", encoding="utf-8") as file:
            writer = csv.DictWriter(file, fieldnames=list(paired_rows[0]))
            writer.writeheader()
            writer.writerows(paired_rows)
    else:
        (output / "paired.csv").unlink(missing_ok=True)


def launch_case(args, campaign, case):
    directory = args.output / case.name
    if directory.exists():
        archive = args.output / "previous_attempts"
        archive.mkdir(exist_ok=True)
        directory.rename(archive / f"{case.name}_{uuid4().hex[:8]}")
    command = [
        "--scenario", str(args.manifest.parent / case.scenario),
        "--algorithms", *campaign.algorithms,
        "--seeds", *(str(seed) for seed in campaign.seeds),
        "--range-m", str(case.range_m), "--output", str(directory),
    ]
    if campaign.shared_app:
        command.append("--shared-app")
    if campaign.destination_progress:
        command.append("--destination-progress")
    for plugin in args.plugin:
        command.extend(("--plugin", plugin))
    if args.algorithm_configs:
        command.extend(("--algorithm-configs", str(args.algorithm_configs)))
    print(f"Campaign scenario: {case.name}", flush=True)
    entry_point = Path(__file__).with_name("run_benchmark.py").resolve()
    return subprocess.Popen([sys.executable, "-X", "utf8", "-B", str(entry_point), *command])


def execute_cases(args, campaign, inputs, states):
    cancelled = False
    pending = []
    for case in campaign.scenarios:
        prior = states.get(case.name)
        report_path = args.output / case.name / "benchmark.json"
        if prior and prior["exit_code"] == 0 and report_path.is_file():
            report = json.loads(report_path.read_text(encoding="utf-8"))
            print(f"Campaign reused {len(report['runs'])} trials from {case.name}", flush=True)
        else:
            pending.append(case)
    active = {}
    save_progress(args.output, campaign, inputs, states, cancelled)
    try:
        while pending or active:
            if args.cancel_file and args.cancel_file.exists():
                raise KeyboardInterrupt
            while pending and len(active) < args.workers:
                case = pending.pop(0)
                states.pop(case.name, None)
                active[case.name] = launch_case(args, campaign, case)
            finished = {name: status for name, child in active.items()
                        if (status := child.poll()) is not None}
            for name, status in finished.items():
                states[name] = {"scenario": name, "exit_code": status}
                del active[name]
            if finished:
                save_progress(args.output, campaign, inputs, states, cancelled)
            else:
                sleep(0.1)
    except KeyboardInterrupt:
        cancelled = True
    finally:
        stopping = []
        for name, child in active.items():
            status = child.poll()
            if status is None:
                child.terminate()
                stopping.append(child)
                status = 130 if cancelled else 1
            states[name] = {"scenario": name, "exit_code": status}
        deadline = monotonic() + 8
        for child in stopping:
            try:
                child.wait(timeout=max(0, deadline - monotonic()))
            except subprocess.TimeoutExpired:
                child.kill()
                child.wait()
        save_progress(args.output, campaign, inputs, states, cancelled)
    return 130 if cancelled else int(any(state["exit_code"] != 0 for state in states.values()))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--plugin", action="append", default=[], metavar="MODULE:CLASS")
    parser.add_argument("--algorithm-configs", type=Path)
    parser.add_argument("--resume", action="store_true",
                        help="Reuse successful scenarios and retry failed or interrupted ones in --output")
    parser.add_argument("--cancel-file", type=Path, help="Stop when this file appears")
    parser.add_argument("--workers", type=int, default=1, help="Maximum concurrent scenarios")
    args = parser.parse_args(argv)
    try:
        if args.workers < 1:
            raise ValueError("Workers must be positive")
        campaign = Campaign.model_validate_json(args.manifest.read_text(encoding="utf-8"))
        if len({case.name for case in campaign.scenarios}) != len(campaign.scenarios):
            raise ValueError("Campaign scenario names must be unique")
        if len(set(campaign.algorithms)) != len(campaign.algorithms):
            raise ValueError("Campaign algorithms must be unique")
        if len(set(campaign.seeds)) != len(campaign.seeds):
            raise ValueError("Campaign seeds must be unique")
        inputs = {
            "manifest_path": str(args.manifest.resolve()),
            "scenario_sha256": {
                case.name: sha256((args.manifest.parent / case.scenario).read_bytes()).hexdigest()
                for case in campaign.scenarios
            },
            "plugins": args.plugin,
            "algorithm_configs": str(args.algorithm_configs.resolve()) if args.algorithm_configs else None,
            "algorithm_configs_sha256": (
                sha256(args.algorithm_configs.read_bytes()).hexdigest() if args.algorithm_configs else None
            ),
        }
        previous = {}
        if args.resume:
            saved = json.loads((args.output / "campaign.json").read_text(encoding="utf-8"))
            if saved.get("inputs") != inputs or saved.get("manifest") != campaign.model_dump(mode="json"):
                raise ValueError("Resume requires the original manifest, scenario files and algorithm options")
            previous = {state["scenario"]: state for state in saved["scenario_status"]}
        else:
            args.output.mkdir(parents=True, exist_ok=False)
    except (OSError, ValueError) as error:
        parser.error(str(error))

    return execute_cases(args, campaign, inputs, previous)


if __name__ == "__main__":
    def interrupt(*_):
        raise KeyboardInterrupt

    signal.signal(signal.SIGTERM, interrupt)
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        sys.exit(130)
