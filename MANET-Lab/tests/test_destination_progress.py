import copy
from pathlib import Path
import subprocess
import sys

import pytest

from core.models.scenario import ScenarioConfig
from run_ns3_custom_routing import create_custom_scenario
from simulators.ns3.observation_builder import NS3ObservationBuilder
from simulators.ns3.simulator import NS3Simulator
from tests.test_ns3_observations import create_snapshot


def test_destination_progress_is_local_and_destination_specific():
    snapshot = create_snapshot()
    entry = snapshot["neighbor_tables"][0]["neighbors"][0]
    entry["destination_routes"] = [
        {"destination_id": 3, "path": [1, 2, 3], "origin_time_s": 8.0},
    ]
    observations = NS3ObservationBuilder.build(snapshot, [3, 4])
    node0 = {obs.destination_id: obs for obs in observations if obs.node_id == 0}
    assert node0[3].estimated_hops_to_destination == 3
    neighbor = node0[3].neighbors[0]
    assert neighbor.advertised_hops == 2
    assert neighbor.route_progress == 1
    assert neighbor.route_information_age_s == 2
    assert node0[4].estimated_hops_to_destination is None
    assert node0[4].neighbors[0].route_progress is None
    other = copy.deepcopy(snapshot)
    other["links"] = [(0, 3)]
    other["routing_tables"] = [{"node_id": 0, "routes": [{"destination_id": 3, "next_hop_id": 3}]}]
    other["security"] = {"malicious_node_ids": [1]}
    assert NS3ObservationBuilder.build(other, [3, 4]) == observations


@pytest.mark.parametrize(("path", "origin"), [
    ([1, 2, 3], 0.0), ([1, 2, 3], 13.0), ([1, 2, 1, 3], 11.0),
    ([1, 0, 2, 3], 11.0), ([2, 1, 3], 11.0), ([1, 2], 11.0),
])
def test_expired_or_looping_hello_advertisement_is_not_a_policy_feature(path, origin):
    snapshot = create_snapshot()
    snapshot["simulation_time_s"] = 12
    snapshot["neighbor_tables"][0]["neighbors"][0]["destination_routes"] = [
        {"destination_id": 3, "path": path, "origin_time_s": origin},
    ]
    node0 = next(obs for obs in NS3ObservationBuilder.build(snapshot, [3]) if obs.node_id == 0)
    assert node0.estimated_hops_to_destination is None
    assert node0.neighbors[0].route_progress is None


def test_too_many_destinations_rejected_before_process_start():
    data = create_custom_scenario().model_dump(mode="json")
    data["nodes"].extend(
        {"node_id": node_id, "position": {"x": 150, "y": 50}}
        for node_id in range(4, 12)
    )
    flow = data["traffic"]["flows"][0]
    data["traffic"]["flows"] = [
        {**flow, "flow_id": i, "destination_id": node_id}
        for i, node_id in enumerate(range(3, 12))
    ]
    simulator = NS3Simulator(destination_progress=True)
    with pytest.raises(ValueError, match="at most 8"):
        simulator.configure(ScenarioConfig.model_validate(data))
    assert simulator.process is None


@pytest.mark.parametrize("supports_progress", [True, False])
def test_destination_option_crosses_the_ipc_boundary(tmp_path, monkeypatch, supports_progress):
    """Exercise the real TCP bridge and executable lifecycle with a fixture peer."""
    peer = tmp_path / "fixture_peer.py"
    peer.write_text(f"""
import json
import socket
import sys

with socket.create_connection(("127.0.0.1", int(sys.argv[1]))) as connection:
    with connection.makefile("rb") as stream:
        init = json.loads(stream.readline())
        assert init["type"] == "INIT"
        scenario = init["payload"]["scenario"]
        assert scenario["destination_progress"] is True
        assert scenario["simulation"]["algorithm_id"] == "custom"
        state = {{"simulation_time_s": 0, "snapshot": {{
            "destination_progress_enabled": {supports_progress},
        }}}}
        connection.sendall(json.dumps({{"type": "READY", "payload": state}}).encode() + b"\\n")
        stop = json.loads(stream.readline())
        assert stop["type"] == "STOP"
        state["finished"] = True
        connection.sendall(json.dumps({{"type": "FINISHED", "payload": state}}).encode() + b"\\n")
""", encoding="utf-8")
    real_popen = subprocess.Popen
    processes = []

    def fixture_popen(argv, **kwargs):
        port = argv[1].split("=", 1)[1]
        process = real_popen([sys.executable, "-B", str(peer), port], **kwargs)
        processes.append(process)
        return process

    simulator = NS3Simulator(ns3_path=tmp_path, destination_progress=True)
    simulator.executable = Path(sys.executable)
    simulator.configure(create_custom_scenario())
    monkeypatch.setattr("simulators.ns3.simulator.subprocess.Popen", fixture_popen)
    try:
        if supports_progress:
            simulator.start()
            assert simulator.get_snapshot()["destination_progress_enabled"]
        else:
            with pytest.raises(RuntimeError, match="HELLO destination progress is unavailable"):
                simulator.start()
    finally:
        simulator.close()
    assert [process.returncode for process in processes] == [0]
    assert simulator.process is None and simulator.bridge is None
