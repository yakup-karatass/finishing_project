import csv
import json

import pytest

from algorithms.benchmark_example import ExampleDirectAlgorithm
from core.models.simulation import SimulatorType
from core.services.algorithm_factory import AlgorithmFactory
from core.services.benchmark import run_benchmark
from run_benchmark import main
from run_ns3_custom_routing import create_custom_scenario
from run_ns3_security import create_security_scenario
from simulators.ns3.simulator import NS3Simulator


@pytest.fixture(autouse=True)
def isolated_plugin_registry(monkeypatch):
    monkeypatch.setattr(AlgorithmFactory, "_external", {})


def test_registered_plugin_configures_ns3_and_rejects_duplicate():
    scenario = create_custom_scenario()
    scenario.simulation.algorithm_id = "example_direct"
    simulator = NS3Simulator()
    with pytest.raises(NotImplementedError, match="Unsupported ns-3 algorithm"):
        simulator.configure(scenario)
    assert AlgorithmFactory.register_external(ExampleDirectAlgorithm) == "example_direct"
    simulator.configure(scenario)
    assert simulator.scenario.simulation.algorithm_id == "example_direct"
    assert not simulator.uses_native_routing
    assert AlgorithmFactory.create("example_direct") is not AlgorithmFactory.create("example_direct")
    with pytest.raises(ValueError, match="already in use"):
        AlgorithmFactory.register_external(ExampleDirectAlgorithm)


def test_real_mock_matrix_and_plugin_export(tmp_path):
    directory = tmp_path / "benchmark"
    code = main([
        "--demo", "--simulator", "mock", "--range-m", "80",
        "--algorithms", "random_routing", "etx_routing",
        "--plugin", "algorithms.benchmark_example:ExampleDirectAlgorithm",
        "--seeds", "42", "43", "--output", str(directory),
    ])
    assert code == 0
    report = json.loads((directory / "benchmark.json").read_text(encoding="utf-8"))
    assert {(row["seed"], row["algorithm_id"]) for row in report["runs"]} == {
        (seed, algorithm) for seed in (42, 43)
        for algorithm in ("random_routing", "etx_routing", "example_direct")
    }
    assert all(row["status"] == "completed" for row in report["runs"])
    assert any(row["packets_received"] > 0 for row in report["runs"])
    assert report["summary"]["example_direct"]["completed"] == 2
    with (directory / "runs.csv").open(encoding="utf-8", newline="") as file:
        assert len(list(csv.DictReader(file))) == 6


def test_unsupported_native_attack_is_visible_without_starting_ns3():
    report = run_benchmark(create_security_scenario(), ["aodv", "olsr"], [42], 70)
    assert all(row["status"] == "unsupported" for row in report["runs"])
    assert all("AODV/OLSR" in row["error"] for row in report["runs"])
    assert report["summary"]["olsr"]["metrics"]["pdr_percent"]["n"] == 0


def test_failed_plugin_preserves_other_run_results():
    class BrokenAlgorithm(ExampleDirectAlgorithm):
        algorithm_id = "broken_example"

        def initialize(self, config):
            raise RuntimeError("plugin configuration failed")

    AlgorithmFactory.register_external(BrokenAlgorithm)
    scenario = create_custom_scenario()
    scenario.simulation.simulator = SimulatorType.MOCK
    report = run_benchmark(scenario, ["broken_example", "random_routing"], [42], 80)
    failed, completed = report["runs"]
    assert failed["status"] == "failed" and "configuration failed" in failed["error"]
    assert completed["status"] == "completed"
