"""Estimate persistence of a directed neighbor link from current local telemetry."""

from math import isfinite
from typing import NamedTuple


class LinkStability(NamedTuple):
    score: float
    confidence: float
    measurement_age_s: float


def _number(value):
    return (isinstance(value, (int, float)) and not isinstance(value, bool)
            and isfinite(value))


def _unit(value: float) -> float:
    return max(0.0, min(1.0, value))


def estimate_link_stability(
    hello: dict, signal: dict, now_s: float, freshness_s: float = 3.5,
) -> LinkStability | None:
    """Return unknown until the current discovery episode has usable HELLO evidence."""
    prr = hello.get("incoming_prr")
    hello_age = hello.get("age_s")
    first_seen = hello.get("first_seen_s")
    received = hello.get("received_hello")
    if not all(_number(value) for value in (prr, hello_age, first_seen, received, now_s)):
        return None
    if not (hello.get("active", True) and 0 <= prr <= 1 and received >= 3
            and 0 <= hello_age < freshness_s and 0 <= first_seen <= now_s - hello_age + 1e-9):
        return None

    lifetime = max(0.0, now_s - hello_age - first_seen)
    persistence = _unit(lifetime / 4.0)
    score = 0.75 * prr + 0.25 * persistence
    coverage = 0.75
    measurement_age = hello_age

    signal_age = signal.get("age_s")
    sinr = signal.get("ewma_sinr_db")
    samples = signal.get("samples")
    if (all(_number(value) for value in (signal_age, sinr, samples))
            and samples >= 3 and 0 <= signal_age < freshness_s
            and signal_age <= now_s - first_seen + 1e-9):
        margin = _unit((sinr - 4.0) / 16.0)
        instantaneous = signal.get("sinr_db")
        if _number(instantaneous):
            # A sample far below the smoothed SINR is a local fading warning.
            margin *= 1.0 - 0.5 * _unit((sinr - instantaneous) / 12.0)
        # Fade out PHY influence as the last reception goes stale.
        weight = 0.2 * (1.0 - signal_age / freshness_s)
        score = (1.0 - weight) * score + weight * margin
        coverage += 0.25 * (1.0 - signal_age / freshness_s)
        measurement_age = max(hello_age, signal_age)

    confidence = _unit(received / 8.0) * (1.0 - hello_age / freshness_s) * coverage
    return LinkStability(_unit(score), _unit(confidence), measurement_age)
