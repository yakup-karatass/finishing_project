"""Headless benchmark entry point for MANET-Lab."""

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import platform
import signal
import subprocess
import sys

from core.models.scenario import ScenarioConfig
from core.services.algorithm_factory import AlgorithmFactory
from core.services.benchmark import run_benchmark, write_benchmark
from core.services.result_service import ResultService
from core.services.scenario_service import ScenarioService


def git_value(*args):
    try:
        return subprocess.run(
            ["git", *args], cwd=Path(__file__).resolve().parent, capture_output=True,
            text=True, check=True, timeout=5,
        ).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return None


def load_scenario(args):
    if args.scenario:
        scenario = ScenarioService.load(args.scenario)
    else:
        from run_ns3_custom_routing import create_custom_scenario
        scenario = create_custom_scenario()
    if args.simulator is None:
        return scenario
    data = scenario.model_dump(mode="json")
    data["simulation"]["simulator"] = args.simulator
    return ScenarioConfig.model_validate(data)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    scenario = parser.add_mutually_exclusive_group(required=True)
    scenario.add_argument("--scenario", type=Path, help="ScenarioConfig JSON")
    scenario.add_argument("--demo", action="store_true", help="Built-in four-node UDP scenario")
    parser.add_argument("--simulator", choices=("mock", "ns3"), help="Override the scenario backend")
    parser.add_argument("--algorithms", nargs="+", help="Algorithm IDs; default is backend baselines")
    parser.add_argument("--plugin", action="append", default=[], metavar="MODULE:CLASS",
                        help="Register a trusted Python algorithm and include it in the matrix")
    parser.add_argument("--algorithm-configs", type=Path, help="JSON object keyed by algorithm ID")
    parser.add_argument("--seeds", nargs="+", type=int, default=[42, 43, 44])
    parser.add_argument("--range-m", type=float, default=80.0)
    parser.add_argument("--shared-app", action="store_true",
                        help="Use the same UDP sender and application accounting across ns-3 protocols")
    parser.add_argument("--destination-progress", action="store_true",
                        help="Expose HELLO route progress to external ns-3 policies")
    parser.add_argument("--output", type=Path, help="New output directory")
    args = parser.parse_args(argv)

    output = args.output or ResultService.results_root() / (
        "benchmark_" + datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    )
    if output.exists():
        parser.error(f"Output directory already exists: {output}")
    try:
        revision = git_value("rev-parse", "HEAD")
        dirty = git_value("status", "--porcelain")
        base = load_scenario(args)
        simulator = base.simulation.simulator.value
        configs = (json.loads(args.algorithm_configs.read_text(encoding="utf-8"))
                   if args.algorithm_configs else {})
        if not isinstance(configs, dict):
            raise ValueError("Algorithm configuration file must contain a JSON object")
        algorithms = list(args.algorithms or (
            algorithm_id for _, algorithm_id in AlgorithmFactory.get_supported_algorithms(simulator)
        ))
        for reference in args.plugin:
            plugin_id = AlgorithmFactory.load_external(reference)
            if plugin_id not in algorithms:
                algorithms.append(plugin_id)
        report = run_benchmark(
            base, algorithms, args.seeds, args.range_m, configs,
            shared_application_traffic=args.shared_app,
            destination_progress=args.destination_progress,
            on_result=lambda row: print(
                f"{row['algorithm_id']} seed={row['seed']} {row['status']}"
                + (f" — {row['error']}" if row["error"] else ""), flush=True
            ),
        )
        report["provenance"] = {
            "git_commit": revision,
            "git_dirty": None if dirty is None else bool(dirty),
            "python_version": platform.python_version(),
            "simulator_version": "3.47" if simulator == "ns3" else None,
            "plugin_references": args.plugin,
        }
        write_benchmark(report, output)
    except (ValueError, OSError, ImportError, AttributeError, TypeError) as error:
        parser.error(str(error))
    print(f"JSON and CSV results: {output.resolve()}")
    statuses = {row["status"] for row in report["runs"]}
    return int("failed" in statuses or "completed" not in statuses)


if __name__ == "__main__":
    def interrupt(*_):
        raise KeyboardInterrupt

    signal.signal(signal.SIGTERM, interrupt)
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        sys.exit(130)
