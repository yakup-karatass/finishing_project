import pytest

from simulators.ns3.observation_builder import (
    NS3ObservationBuilder
)


def create_snapshot():

    return {

        "simulation_time_s": 10.0,

        "nodes": [

            {

                "node_id": 0,

                "queue_length": 2,

                "speed_mps": 0,

                "role": "source"
            },

            {

                "node_id": 1,

                "queue_length": 99,

                "speed_mps": 0,

                "role": "malicious"
            }
        ],

        "neighbor_tables": [

            {

                "node_id": 0,

                "neighbors": [

                    {

                        "node_id": 1,

                        "active": True,

                        "incoming_prr": 0.8,

                        "outgoing_prr": 0.9,

                        "etx": 1 / (0.8 * 0.9),

                        "reported_queue_length": 3,

                        "last_seen_s": 9.5,

                        "age_s": 0.5
                    }
                ]
            },

            {

                "node_id": 1,

                "neighbors": []
            }
        ],

        "link_quality": [

            {

                "source": 1,

                "target": 0,

                "rssi_dbm": -71.0,

                "noise_dbm": -94.0,

                "sinr_db": 23.0,

                "ewma_rssi_dbm": -72.0,

                "ewma_sinr_db": 22.0,

                "samples": 20,

                "age_s": 0.2
            }
        ]
    }


def get_first_observation(snapshot):

    observations = NS3ObservationBuilder.build(

        snapshot,

        destination_ids=[1]
    )

    return observations[0]


def test_observation_creation():

    observation = get_first_observation(
        create_snapshot()
    )

    assert observation.node_id == 0

    assert observation.destination_id == 1

    assert observation.queue_length == 2

    assert observation.neighbor_count == 1


def test_signal_measurement():

    observation = get_first_observation(
        create_snapshot()
    )

    neighbor = observation.neighbors[0]

    assert neighbor.rssi_dbm == -71.0

    assert neighbor.sinr_db == 23.0

    assert neighbor.ewma_sinr_db == 22.0


def test_prr_values():

    observation = get_first_observation(
        create_snapshot()
    )

    neighbor = observation.neighbors[0]

    assert neighbor.incoming_prr == 0.8

    assert neighbor.outgoing_prr == 0.9

    assert neighbor.prr == 0.9


def test_etx_value():

    observation = get_first_observation(
        create_snapshot()
    )

    neighbor = observation.neighbors[0]

    assert neighbor.etx == pytest.approx(

        1 / (0.8 * 0.9)
    )


def test_neighbor_queue_is_reported_queue():

    observation = get_first_observation(
        create_snapshot()
    )

    neighbor = observation.neighbors[0]

    # Global ground truth is 99.
    # Locally reported value is 3.

    assert neighbor.queue_length == 3


def test_no_attack_ground_truth():

    observation = get_first_observation(
        create_snapshot()
    )

    neighbor = observation.neighbors[0]

    data = neighbor.model_dump()

    assert "role" not in data

    assert neighbor.trust_score is None


def test_stale_signal():

    snapshot = create_snapshot()

    snapshot["link_quality"][0]["age_s"] = 10

    observation = get_first_observation(
        snapshot
    )

    neighbor = observation.neighbors[0]

    assert neighbor.rssi_dbm is None

    assert neighbor.sinr_db is None

    assert neighbor.ewma_sinr_db is None


def test_inactive_neighbor():

    snapshot = create_snapshot()

    snapshot["neighbor_tables"][0][
        "neighbors"
    ][0]["active"] = False

    observation = get_first_observation(
        snapshot
    )

    assert observation.neighbor_count == 0


def test_unknown_etx():

    snapshot = create_snapshot()

    neighbor = snapshot[
        "neighbor_tables"
    ][0]["neighbors"][0]

    neighbor["incoming_prr"] = None

    neighbor["outgoing_prr"] = None

    neighbor["etx"] = None

    observation = get_first_observation(
        snapshot
    )

    assert observation.neighbors[0].etx is None


def test_no_global_distance():

    observation = get_first_observation(
        create_snapshot()
    )

    neighbor = observation.neighbors[0]

    assert neighbor.distance_m is None

    assert neighbor.route_progress is None


def test_destination_excluded():

    observations = NS3ObservationBuilder.build(

        create_snapshot(),

        destination_ids=[1]
    )

    assert all(

        observation.node_id != 1

        for observation in observations
    )


def test_missing_queue_rejected():

    snapshot = create_snapshot()

    snapshot["nodes"][0][
        "queue_length"
    ] = None

    with pytest.raises(ValueError):

        get_first_observation(snapshot)