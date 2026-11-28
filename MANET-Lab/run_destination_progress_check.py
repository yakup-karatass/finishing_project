"""Check three-hop HELLO propagation, masked actions and episode lifecycle."""
from pathlib import Path

from core.models.routing_space import RoutingActionSpace
from core.models.simulation import ExecutionMode
from core.services.routing_environment import RoutingEnvironment
from core.services.scenario_service import ScenarioService
from run_ns3_custom_routing import advance_to
from simulators.ns3.simulator import NS3Simulator


def main():
    scenario = ScenarioService.load(Path(__file__).parent / "scenarios/benchmark_chain.json")
    scenario.simulation.algorithm_id = "custom"
    simulator = NS3Simulator(communication_range_m=80, destination_progress=True)
    simulator.configure(scenario)
    try:
        simulator.start()
        assert all(o.estimated_hops_to_destination is None for o in simulator.get_observations())
        advance_to(simulator, 8)
        observations = {o.node_id: o for o in simulator.get_observations()}
        assert {node: o.estimated_hops_to_destination for node, o in observations.items()} == {
            0: 3, 1: 2, 2: 1,
        }
        first_relay = {n.node_id: n for n in observations[1].neighbors}
        assert first_relay[0].advertised_hops is None, "Advertisement via receiving node should be discarded"
        assert first_relay[2].route_progress == 1
        assert all(not table["routes"] for table in simulator.get_routing_tables())
        print("HELLO destination progress passed: N0=3, N1=2, N2=1 hops")

        # Install fixture routes using the same masked indices as a team policy.
        # HELLO propagation above is tested before any data route is installed.
        actions = []
        for node, observation in observations.items():
            space = RoutingActionSpace.from_observation(observation, "ns3", max_neighbors=4)
            assert not space.mask[3]
            try:
                space.action(3)
            except ValueError:
                pass
            else:
                raise AssertionError("Padding was accepted as a next hop")
            actions.append(space.action(space.next_hops.index(node + 1)))
        simulator.apply_actions(actions)
        advance_to(simulator, 10)
        metrics = simulator.get_metrics()
        assert metrics.packets_received > 0 and metrics.route_loop_packets == 0
        print("Masked next-hop actions delivered packets without observed loops")
    finally:
        simulator.close()

    scenario.simulation.mode = ExecutionMode.TRAINING
    with RoutingEnvironment(simulator, scenario) as environment:
        initial = environment.reset(seed=42)
        assert initial and simulator.current_time_s == 0
        actions = {}
        for agent, observation in initial.items():
            space = RoutingActionSpace.from_observation(observation, "ns3")
            actions[agent] = space.action(len(space.next_hops))
        step = environment.step(actions)
        assert step.metrics.simulation_time_s > 0 and not step.truncated
        assert step.rewards is None
        assert "neighbor_tables" in environment.training_snapshot()
        assert environment.reset(seed=42) == initial
    assert simulator.process is None and simulator.bridge is None
    print("External-policy episode reset, step and cleanup passed")


if __name__ == "__main__":
    main()
