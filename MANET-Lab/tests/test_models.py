import pytest

from pydantic import ValidationError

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
    MobilityConfig
)


def test_node_creation():

    node = NodeConfig(
        node_id=1,
        role=NodeRole.NORMAL,
        position=Position(x=100, y=200)
    )

    assert node.node_id == 1
    assert node.position.x == 100
    assert node.enabled is True


def test_invalid_node_id():

    with pytest.raises(ValidationError):
        NodeConfig(node_id=-1)


def test_invalid_attack_probability():

    with pytest.raises(ValidationError):
        AttackConfig(
            attack_type=AttackType.GRAYHOLE,
            packet_drop_probability=1.5
        )


def test_invalid_mobility_speed():

    with pytest.raises(ValidationError):
        MobilityConfig(
            min_speed_mps=10,
            max_speed_mps=5
        )


def test_invalid_attack_time():

    with pytest.raises(ValidationError):
        AttackConfig(
            start_time_s=20,
            end_time_s=10
        )