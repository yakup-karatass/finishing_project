"""network_stats: the full-metric summary computed from the KURT_OLCU=1 simulator output."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from experiments.rl_ai.env import network_stats  # noqa: E402

RAW = {
    "tx_s": [2.0, 4.0], "rx_s": [1.0, 2.0], "busy_s": [1.0, 2.0],
    "frames": {"app_data": {"frames": 30, "bytes": 15000}, "other_data": {"frames": 10, "bytes": 1000},
               "mac_ctl": {"frames": 30, "bytes": 420}, "mgt": {"frames": 0, "bytes": 0}},
    "mac_retries": 5, "mac_drops": {"2": 1, "3": 2},
    "flows": [{"dst": 1, "sent": 10, "recv": 10, "delay_sum_ms": 100.0, "delay_sq_ms": 1000.0, "jitter_sum_ms": 9.0, "jitter_n": 9},
              {"dst": 2, "sent": 10, "recv": 5, "delay_sum_ms": 50.0, "delay_sq_ms": 500.0, "jitter_sum_ms": 4.0, "jitter_n": 4}],
}


def test_network_stats_values():
    r = network_stats(RAW, 40.0, 15, [[0, 10, 10], [1, 10, 2], [2, 0, 0]], {7: 2.0, 8: 4.0}, {7, 8, 9}, [0, 98, 0, 2])
    assert r["chan_mean"] == pytest.approx(100 * 6.0 / 40)      # mean of (4, 8) seconds busy over 40 s
    assert r["chan_max"] == pytest.approx(100 * 8.0 / 40)
    assert r["airtime_s"] == pytest.approx(6.0)
    assert r["tx_kbps"] == pytest.approx(16420 * 8 / 40 / 1000)
    assert r["ctrl_kbps"] == pytest.approx(1000 * 8 / 40 / 1000)
    assert r["nrl"] == pytest.approx(10 / 15) and r["app_tx"] == pytest.approx(30 / 15)
    assert r["mac_retries"] == 5 and r["mac_drops"] == 3
    assert r["jitter"] == pytest.approx(13 / 13)
    assert r["delay_sd"] == pytest.approx(0.0)                   # every delay is 10 ms
    assert r["jain"] == pytest.approx((1 + .5) ** 2 / (2 * (1 + .25)))
    assert r["flow_pdr_min"] == pytest.approx(50.0)
    assert r["d99"] == 20.0                                      # 99th packet falls in the fourth 5 ms bin
    assert r["outage_s"] == 1                                    # only the second traffic second is below 50 %
    assert r["det_s"] == pytest.approx(3.0) and r["det_found"] == pytest.approx(100 * 2 / 3)


def test_network_stats_without_measurement_build():
    r = network_stats(None, 40.0, 0, [], {}, set(), [])
    assert r == {"outage_s": 0}
