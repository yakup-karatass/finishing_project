import pytest

from pydantic import ValidationError

from simulators.ns3.config import NS3Config

from simulators.ns3.process_bridge import (
    NS3ProcessBridge
)


def test_default_config():

    config = NS3Config()

    assert config.node_count == 6

    assert config.protocol.value == "aodv"


def test_invalid_node_count():

    with pytest.raises(ValidationError):

        NS3Config(node_count=1)


def test_invalid_protocol():

    with pytest.raises(ValidationError):

        NS3Config(protocol="unknown")


def test_parse_json_result():

    output = """
Simulation started
Some terminal output
MANET_RESULT {"packets_sent": 561, "packets_received": 546}
"""

    result = NS3ProcessBridge.parse_output(
        output
    )

    assert result["packets_sent"] == 561

    assert result["packets_received"] == 546


def test_missing_json_result():

    with pytest.raises(ValueError):

        NS3ProcessBridge.parse_output(
            "Simulation started"
        )


def test_metrics_conversion():

    result = {

        "simulation_time_s": 30,

        "packets_sent": 561,

        "packets_received": 546,

        "packets_dropped": 15,

        "received_payload_bytes": 279552,

        "average_delay_ms": 8.16,

        "average_hop_count": 5.01
    }

    metrics = NS3ProcessBridge.to_metrics(
        result
    )

    assert metrics.pdr_percent == pytest.approx(
        97.3262,
        abs=0.001
    )

    assert metrics.goodput_kbps == pytest.approx(
        74.5472
    )


def test_disconnected_metrics():

    result = {

        "simulation_time_s": 30,

        "packets_sent": 100,

        "packets_received": 0,

        "packets_dropped": 100,

        "received_payload_bytes": 0,

        "average_delay_ms": None
    }

    metrics = NS3ProcessBridge.to_metrics(
        result
    )

    assert metrics.pdr_percent == 0

    assert metrics.average_delay_ms is None