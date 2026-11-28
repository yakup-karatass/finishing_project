import pytest

from pydantic import ValidationError

from scenarios.create_demo import create_demo

from core.models.scenario import ScenarioConfig
from core.models.traffic import TrafficFlow

from core.services.scenario_service import (
    ScenarioService
)


def test_valid_scenario():

    scenario = create_demo()

    assert scenario.node_count == 6
    assert scenario.malicious_count == 1


def test_duplicate_nodes():

    data = create_demo().model_dump()

    data["nodes"][1]["node_id"] = 0

    with pytest.raises(ValidationError):
        ScenarioConfig.model_validate(data)


def test_invalid_malicious_node():

    data = create_demo().model_dump()

    data["attack"]["malicious_node_ids"] = [99]

    with pytest.raises(ValidationError):
        ScenarioConfig.model_validate(data)


def test_invalid_position():

    data = create_demo().model_dump()

    data["nodes"][0]["position"]["x"] = 1000

    with pytest.raises(ValidationError):
        ScenarioConfig.model_validate(data)


def test_invalid_traffic_flow():

    with pytest.raises(ValidationError):

        TrafficFlow(
            flow_id=0,
            source_id=1,
            destination_id=1
        )


def test_invalid_traffic_destination():

    data = create_demo().model_dump()

    data["traffic"]["flows"][0]["destination_id"] = 99

    with pytest.raises(ValidationError):
        ScenarioConfig.model_validate(data)


def test_invalid_attack_time():

    data = create_demo().model_dump()

    data["attack"]["start_time_s"] = 200

    with pytest.raises(ValidationError):
        ScenarioConfig.model_validate(data)


def test_save_and_load(tmp_path):

    scenario = create_demo()

    path = tmp_path / "scenario.json"

    ScenarioService.save(scenario, path)

    loaded = ScenarioService.load(path)

    assert loaded == scenario