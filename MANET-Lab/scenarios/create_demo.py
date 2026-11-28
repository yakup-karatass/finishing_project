from pathlib import Path

from core.models.node import (
    NodeConfig,
    NodeRole,
    Position
)

from core.models.attack import (
    AttackConfig,
    AttackType
)

from core.models.mobility import (
    MobilityConfig,
    MobilityType
)

from core.models.traffic import (
    TrafficConfig,
    TrafficFlow
)

from core.models.simulation import (
    SimulationConfig,
    SimulatorType
)

from core.models.scenario import ScenarioConfig


def create_demo():

    nodes = [
        NodeConfig(
            node_id=0,
            role=NodeRole.SOURCE,
            position=Position(x=50, y=250)
        ),

        NodeConfig(
            node_id=1,
            position=Position(x=150, y=100)
        ),

        NodeConfig(
            node_id=2,
            role=NodeRole.MALICIOUS,
            position=Position(x=150, y=400)
        ),

        NodeConfig(
            node_id=3,
            position=Position(x=300, y=100)
        ),

        NodeConfig(
            node_id=4,
            position=Position(x=300, y=400)
        ),

        NodeConfig(
            node_id=5,
            role=NodeRole.DESTINATION,
            position=Position(x=450, y=250)
        )
    ]

    scenario = ScenarioConfig(

        name="Demo MANET Scenario",

        description="Six nodes with one malicious node",

        nodes=nodes,

        attack=AttackConfig(
            attack_type=AttackType.GRAYHOLE,
            malicious_node_ids=[2],
            packet_drop_probability=0.5,
            start_time_s=20
        ),

        mobility=MobilityConfig(
            model=MobilityType.STATIC,
            area_width_m=500,
            area_height_m=500
        ),

        traffic=TrafficConfig(
            flows=[
                TrafficFlow(
                    flow_id=0,
                    source_id=0,
                    destination_id=5,
                    data_rate_kbps=100
                )
            ]
        ),

        simulation=SimulationConfig(
            simulator=SimulatorType.MOCK,
            algorithm_id="random_routing",
            duration_s=120,
            seed=42
        )
    )

    return scenario


if __name__ == "__main__":

    scenario = create_demo()

    path = Path(__file__).with_name("demo.json")

    path.write_text(
        scenario.model_dump_json(indent=4),
        encoding="utf-8"
    )

    print(f"Scenario: {scenario.name}")
    print(f"Nodes: {scenario.node_count}")
    print(f"Attackers: {scenario.malicious_count}")
    print(f"Saved to: {path}")