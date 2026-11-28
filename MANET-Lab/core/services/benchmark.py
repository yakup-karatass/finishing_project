"""Run a paired algorithm/seed matrix using the normal evaluation controller."""

import csv
from datetime import datetime, timezone
import json
from math import isfinite
from pathlib import Path
from statistics import mean, stdev
from tempfile import TemporaryDirectory
from time import perf_counter

from core.models.metrics import SimulationMetrics
from core.models.scenario import ScenarioConfig
from core.services.algorithm_factory import AlgorithmFactory
from core.services.experiment_controller import ExperimentController
from core.services.simulator_factory import SimulatorFactory


SCORE_FIELDS = ("pdr_percent", "goodput_kbps", "average_delay_ms", "runtime_s",
                "route_trace_packets", "route_loop_packets", "ttl_drop_packets",
                "energy_consumed_j", "energy_per_delivered_bit_j",
                "background_packets_sent", "background_packets_received",
                "background_packets_dropped", "background_packets_pending",
                "background_received_payload_bytes", "mac_queue_failed_enqueue_reports",
                "mac_queue_expired_reports", "mac_queue_peak_packets")


def run_benchmark(
    scenario: ScenarioConfig,
    algorithm_ids: list[str],
    seeds: list[int],
    communication_range_m: float,
    algorithm_configs: dict | None = None,
    on_result=None,
    shared_application_traffic=False,
    destination_progress=False,
) -> dict:
    simulator_id = scenario.simulation.simulator.value
    if shared_application_traffic and simulator_id != "ns3":
        raise ValueError("Shared UDP traffic is only available on ns-3")
    if destination_progress and simulator_id != "ns3":
        raise ValueError("HELLO destination progress is only available on ns-3")
    configs = algorithm_configs or {}
    if not algorithm_ids or len(set(algorithm_ids)) != len(algorithm_ids):
        raise ValueError("Choose one or more distinct algorithms")
    if not seeds or len(set(seeds)) != len(seeds):
        raise ValueError("Choose one or more distinct seeds")
    if scenario.simulation.mode.value != "evaluation":
        raise ValueError("Benchmark scenarios must use evaluation mode")
    if not isfinite(communication_range_m) or communication_range_m <= 0:
        raise ValueError("Communication range must be finite and positive")
    supported = {key: label for label, key in AlgorithmFactory.get_supported_algorithms(simulator_id)}
    if set(algorithm_ids) - supported.keys():
        missing = sorted(set(algorithm_ids) - supported.keys())
        raise ValueError(f"Algorithms unavailable for {simulator_id}: {', '.join(missing)}")
    if set(configs) - set(algorithm_ids):
        raise ValueError("Algorithm configuration includes an algorithm outside the matrix")
    if any(not isinstance(value, dict) for value in configs.values()):
        raise ValueError("Each algorithm configuration must be an object")
    if any({"seed", "simulator_id"} & value.keys() for value in configs.values()):
        raise ValueError("The benchmark assigns seed and simulator_id")

    base = scenario.model_dump(mode="json")
    cases = []
    for seed in seeds:
        for algorithm_id in algorithm_ids:
            data = {**base, "simulation": {
                **base["simulation"], "seed": seed, "algorithm_id": algorithm_id,
                "enable_visualization": False,
            }}
            cases.append(ScenarioConfig.model_validate(data))

    rows = []
    for case in cases:
        algorithm_id = case.simulation.algorithm_id
        seed = case.simulation.seed
        simulator = SimulatorFactory.create(
            simulator_id, communication_range_m, shared_application_traffic=shared_application_traffic,
            destination_progress=destination_progress,
        )
        native = algorithm_id in {"aodv", "olsr"}
        accounting = ("ns3_shared_udp_application" if shared_application_traffic else
                      "mock_application" if simulator_id == "mock" else
                      "ns3_native_flow_monitor" if native else "ns3_custom_application")
        row = {
            "algorithm_id": algorithm_id,
            "algorithm_name": supported[algorithm_id],
            "seed": seed,
            "status": "completed",
            "accounting_scope": accounting,
            "error": None,
        }
        started = perf_counter()
        try:
            simulator.configure(case)
        except NotImplementedError as error:
            row.update(status="unsupported", error=str(error))
        except Exception as error:
            row.update(status="failed", error=f"{type(error).__name__}: {error}")
        else:
            try:
                algorithm = AlgorithmFactory.create(algorithm_id)
                row["algorithm_class"] = f"{type(algorithm).__module__}:{type(algorithm).__qualname__}"
                final = ExperimentController(simulator, algorithm).run(
                    case, algorithm_config=configs.get(algorithm_id)
                )
                if abs(final.simulation_time_s - case.simulation.duration_s) > 1e-6:
                    raise RuntimeError("Evaluation ended before the configured duration")
                row.update(final.model_dump(mode="json"))
                row.update(pdr_percent=final.pdr_percent, goodput_kbps=final.goodput_kbps)
            except Exception as error:
                row.update(status="failed", error=f"{type(error).__name__}: {error}")
        row["runtime_s"] = perf_counter() - started
        rows.append(row)
        if on_result is not None:
            on_result(row)

    summary = {}
    for algorithm_id in algorithm_ids:
        matching = [row for row in rows if row["algorithm_id"] == algorithm_id]
        completed = [row for row in matching if row["status"] == "completed"]
        statistics = {}
        for field in SCORE_FIELDS:
            values = [row[field] for row in completed if row.get(field) is not None]
            statistics[field] = {
                "n": len(values),
                "mean": mean(values) if values else None,
                "sample_sd": stdev(values) if len(values) > 1 else None,
            }
        summary[algorithm_id] = {
            "accounting_scope": matching[0]["accounting_scope"],
            "completed": len(completed),
            "unsupported": sum(row["status"] == "unsupported" for row in matching),
            "failed": sum(row["status"] == "failed" for row in matching),
            "metrics": statistics,
        }
    return {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "source_scenario": base,
        "simulator_id": simulator_id,
        "communication_range_m": communication_range_m,
        "algorithm_ids": algorithm_ids,
        "seeds": seeds,
        "algorithm_configs": configs,
        "shared_application_traffic": shared_application_traffic,
        "destination_progress": destination_progress,
        "route_diagnostics_scope": {
            "route_trace_packets": "unique benchmark UDP datagrams observed at IPv4 SendOutgoing",
            "route_loop_packets": "tagged datagrams received at the same Wi-Fi node more than once",
            "ttl_drop_packets": "tagged datagrams with an explicit IPv4 TTL expiration",
        },
        "runs": rows,
        "summary": summary,
    }


def write_benchmark(report: dict, directory: Path) -> None:
    directory.parent.mkdir(parents=True, exist_ok=True)
    if directory.exists():
        raise FileExistsError(f"Output directory already exists: {directory}")
    fields = ["algorithm_id", "algorithm_name", "algorithm_class", "seed", "status",
              "accounting_scope", "error", "runtime_s", "pdr_percent", "goodput_kbps",
              *SimulationMetrics.model_fields]
    with TemporaryDirectory(prefix=".benchmark-", dir=directory.parent) as staging:
        temporary = Path(staging)
        (temporary / "benchmark.json").write_text(
            json.dumps(report, indent=2, allow_nan=False) + "\n", encoding="utf-8"
        )
        with (temporary / "runs.csv").open("w", newline="", encoding="utf-8") as file:
            writer = csv.DictWriter(file, fieldnames=fields)
            writer.writeheader()
            writer.writerows(report["runs"])
        temporary.rename(directory)
