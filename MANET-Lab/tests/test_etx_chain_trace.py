from io import StringIO
from types import SimpleNamespace

from run_etx_chain_trace import PacketTrace


def test_trace_correlates_only_contiguous_acknowledged_hops_by_packet_id():
    def event(packet_id, source, target, success=True):
        return dict(packet_id=packet_id, source=source, target=target, success=success)

    snapshot = {
        "simulation_time_s": 10,
        "routing_tables": [],
        "application_trace": {
            "events": [{"packet_id": 10, "event": "ttl_expired"}], "omitted": 0,
        },
        "omitted_transmission_events": 0,
        "transmissions": [
            event(10, 0, 1), event(20, 0, 1), event(10, 1, 0),
            event(20, 1, 0, False), event(30, 0, 1), event(30, 2, 0),
        ],
    }
    trace = PacketTrace(StringIO())
    trace.step(SimpleNamespace(get_snapshot=lambda: snapshot))
    assert trace.looped == trace.ttl_expired == {10}
    assert trace.examples == {10: [0, 1, 0]}
