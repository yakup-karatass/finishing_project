from analyze_energy_campaign import analyze


def test_power_comparison_pairs_seed_and_excludes_undefined_energy_per_bit():
    def trial(seed, **metrics):
        return dict(algorithm_id="aodv", seed=seed, status="completed", **metrics)

    low = {"algorithm_ids": ["aodv"], "runs": [
        trial(42, energy_consumed_j=31, energy_per_delivered_bit_j=0.001),
        trial(43, energy_consumed_j=33, energy_per_delivered_bit_j=None),
    ]}
    high = {"algorithm_ids": ["aodv"], "runs": [
        trial(43, energy_consumed_j=39, energy_per_delivered_bit_j=0.003),
        trial(42, energy_consumed_j=35, energy_per_delivered_bit_j=0.002),
    ]}
    rows = {row["metric"]: row for row in analyze(low, high)}
    assert rows["energy_consumed_j"]["paired_n"] == 2
    assert rows["energy_consumed_j"]["mean_delta_12_minus_20"] == -5
    assert rows["energy_per_delivered_bit_j"]["paired_n"] == 1
    assert rows["energy_per_delivered_bit_j"]["mean_delta_12_minus_20"] == -0.001
