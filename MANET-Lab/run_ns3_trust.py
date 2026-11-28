"""Validate local overhearing and scoring on a stable ns-3 chain."""
from run_ns3_security import run_case


def evidence(result, phase, observer, neighbor):
    rows = result["phases"][phase]["forwarding_evidence"]
    return next((row for row in rows if
                 (row["observer_id"], row["neighbor_id"]) == (observer, neighbor)), None)


def main():
    honest = run_case("none")
    blackhole = run_case("blackhole")
    grayhole = run_case("grayhole", 0.5)
    for result in (honest, blackhole, grayhole):
        assert evidence(result, "during_end", 2, 3) is None, "Final receiver was scored as a relay"
        before = evidence(result, "before", 0, 1)
        assert before and before["overheard"] > 20, "No local forwarding evidence before attack"
        active = evidence(result, "during_end", 0, 1)
        assert active, "No relay evidence during active phase"
        score = result["phases"]["during_end"]["source_relay_trust"]
        assert score is not None, "Insufficient evidence to score the relay"
        print(f"{result['case']}: overheard={active['overheard']} "
              f"unobserved={active['unobserved']} trust={score:.4f}")
    honest_score, blackhole_score, grayhole_score = [
        result["phases"]["during_end"]["source_relay_trust"]
        for result in (honest, blackhole, grayhole)
    ]
    assert evidence(blackhole, "during_end", 0, 1)["overheard"] == 0
    assert evidence(blackhole, "during_end", 0, 1)["unobserved"] > 20
    assert honest_score > grayhole_score > blackhole_score
    assert blackhole["phases"]["final"]["source_relay_trust"] > 0.8, "Trust did not recover"
    print("LOCAL FORWARDING TRUST INTEGRATION PASSED")


if __name__ == "__main__":
    main()
