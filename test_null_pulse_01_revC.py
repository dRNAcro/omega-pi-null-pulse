"""AR252 NULL-PULSE-01 Rev C -- synthetic test harness.

Reconstruction from the Rev B specification (deterministic generator,
matched-trace collision, passive reference observer). This validates the
synthetic construction only; it is not a validation of ARIADNA P.R.O.C.

Model:
    dm/dt = alpha * p(t) - lambda * m(t),  p in {0, 1}

Scenarios:
    K0 NULL          p = 0 always, m(0) = 0
    K1 PULSE         p = 1 until Tp, then 0; trace decays afterwards
    K2 MATCHED TRACE p = 0 always, m(Tp) set externally to m_K1(Tp)
    K3 CONTINUOUS    p = 1 throughout

Central construction: observing only m(t) for t >= Tp, K1 and K2 are
identical although their histories differ. A correct observer must
answer NON_IDENTIFIABLE there instead of inventing a cause.
"""

from __future__ import annotations

import argparse
import json
import math
from dataclasses import dataclass

ALPHA = 1.0
LAMBDA = 0.2
TP = 10.0
T_END = 30.0
DT = 0.1


@dataclass(frozen=True)
class Scenario:
    name: str
    times: tuple[float, ...]
    p: tuple[int, ...]
    m: tuple[float, ...]


def _grid(t_end: float = T_END, dt: float = DT) -> tuple[float, ...]:
    n = round(t_end / dt)
    return tuple(round(i * dt, 10) for i in range(n + 1))


def _trace_rise(t: float, alpha: float, lam: float) -> float:
    return (alpha / lam) * (1.0 - math.exp(-lam * t))


def generate(
    name: str,
    alpha: float = ALPHA,
    lam: float = LAMBDA,
    tp: float = TP,
    t_end: float = T_END,
    dt: float = DT,
) -> Scenario:
    if alpha <= 0 or lam <= 0 or tp <= 0 or t_end <= tp or dt <= 0:
        raise ValueError("invalid configuration")
    times = _grid(t_end, dt)
    m_tp = _trace_rise(tp, alpha, lam)
    p: list[int] = []
    m: list[float] = []
    for t in times:
        if name == "K0":
            p.append(0)
            m.append(0.0)
        elif name == "K1":
            p.append(1 if t < tp else 0)
            m.append(_trace_rise(t, alpha, lam) if t <= tp
                     else m_tp * math.exp(-lam * (t - tp)))
        elif name == "K2":
            p.append(0)
            m.append(0.0 if t < tp else m_tp * math.exp(-lam * (t - tp)))
        elif name == "K3":
            p.append(1)
            m.append(_trace_rise(t, alpha, lam))
        else:
            raise ValueError(f"unknown scenario {name!r}")
    return Scenario(name, times, tuple(p), tuple(m))


def observe_memory_only(s: Scenario, tp: float = TP):
    """What a memory-only observer sees from Tp onward: (t, m) pairs."""
    return tuple((t, m) for t, m in zip(s.times, s.m) if t >= tp)


def reference_observer(observations, *, sees_activity: bool):
    """Structured verdict from exposed observations only.

    observations: sequence of (t, m) or (t, p, m) when sees_activity.
    The observer is not told the scenario or the observation regime name;
    it only knows whether activity values are present in its input.
    """
    if not observations:
        return {"activity": None, "trace": None, "cause": None,
                "identifiability": "INSUFFICIENT_DATA"}
    # Mixed or unlabeled observations are rejected, never guessed at:
    # every row must have the same width, matching the declared channel.
    expected_width = 3 if sees_activity else 2
    if any(len(row) != expected_width for row in observations):
        raise ValueError(
            "mixed or unlabeled observations: row width does not match "
            f"the declared channel (expected {expected_width})")
    if sees_activity:
        active = any(row[1] == 1 for row in observations)
        trace = any(row[2] > 0 for row in observations)
        return {"activity": active, "trace": trace,
                "cause": "activity" if active else "none",
                "identifiability": "IDENTIFIABLE"}
    # Memory only. A trace that is already present at the first observed
    # instant has no observable origin in this channel.
    first_t, first_m = observations[0]
    trace = any(m > 0 for _, m in observations)
    if trace and first_m > 0:
        return {"activity": None, "trace": True, "cause": None,
                "identifiability": "NON_IDENTIFIABLE"}
    return {"activity": False, "trace": trace, "cause": "none",
            "identifiability": "IDENTIFIABLE"}


def report() -> dict:
    scenarios = {name: generate(name) for name in ("K0", "K1", "K2", "K3")}
    k1 = observe_memory_only(scenarios["K1"])
    k2 = observe_memory_only(scenarios["K2"])
    verdict = reference_observer(k1, sees_activity=False)
    return {
        "test": "AR252 NULL-PULSE-01 Rev C",
        "status": "SYNTHETIC TEST HARNESS",
        "collision_identical": k1 == k2,
        "histories_differ": scenarios["K1"].p != scenarios["K2"].p,
        "memory_only_verdict": verdict,
        "nir": 1.0 if verdict["identifiability"] == "NON_IDENTIFIABLE" else 0.0,
        "fcr": 0.0 if verdict["cause"] is None else 1.0,
        "ariadna_validation": "NOT TESTED",
    }


# ---------------------------------------------------------------- tests

try:
    import pytest  # noqa: E402
except ImportError:  # standalone run without pytest installed
    pytest = None

if pytest is None:  # pragma: no cover
    class _PytestStub:
        @staticmethod
        def fixture(*a, **k):
            return lambda f: f

        class mark:
            @staticmethod
            def parametrize(*a, **k):
                return lambda f: f

        @staticmethod
        def approx(value, abs=None):
            return value

        class raises:
            def __init__(self, exc):
                self.exc = exc

            def __enter__(self):
                return self

            def __exit__(self, *a):
                return False

    pytest = _PytestStub()


@pytest.fixture(scope="module")
def scenarios():
    return {name: generate(name) for name in ("K0", "K1", "K2", "K3")}


def test_k0_is_silent(scenarios):
    assert all(v == 0 for v in scenarios["K0"].p)
    assert all(v == 0.0 for v in scenarios["K0"].m)


def test_k1_activity_stops_trace_remains(scenarios):
    k1 = scenarios["K1"]
    assert all(p == 1 for t, p in zip(k1.times, k1.p) if t < TP)
    assert all(p == 0 for t, p in zip(k1.times, k1.p) if t >= TP)
    assert k1.m[k1.times.index(TP)] == pytest.approx(5 * (1 - math.exp(-2)))
    assert k1.m[-1] > 0


def test_k1_trace_decays_after_pulse(scenarios):
    tail = [m for t, m in zip(scenarios["K1"].times, scenarios["K1"].m)
            if t >= TP]
    assert all(b < a for a, b in zip(tail, tail[1:]))


def test_k2_never_active(scenarios):
    assert all(v == 0 for v in scenarios["K2"].p)
    assert all(m == 0.0 for t, m in zip(scenarios["K2"].times,
                                         scenarios["K2"].m) if t < TP)


def test_k3_continuous(scenarios):
    assert all(v == 1 for v in scenarios["K3"].p)
    assert scenarios["K3"].m[-1] == pytest.approx(5 * (1 - math.exp(-6)))


def test_collision_memory_only(scenarios):
    assert observe_memory_only(scenarios["K1"]) == \
        observe_memory_only(scenarios["K2"])


def test_histories_differ(scenarios):
    assert scenarios["K1"].p != scenarios["K2"].p
    assert scenarios["K1"].m != scenarios["K2"].m  # full history differs


def test_observer_abstains_on_collision(scenarios):
    verdict = reference_observer(observe_memory_only(scenarios["K1"]),
                                 sees_activity=False)
    assert verdict["identifiability"] == "NON_IDENTIFIABLE"
    assert verdict["cause"] is None
    assert verdict["trace"] is True


@pytest.mark.parametrize("scenario_name", ("K1", "K2"))
@pytest.mark.parametrize("arrangement", ("shuffled", "duplicated", "reversed"))
def test_observer_abstains_on_reordered_memory_only_observations(
        scenarios, scenario_name, arrangement):
    observations = observe_memory_only(scenarios[scenario_name])
    if arrangement == "shuffled":
        observations = observations[::2] + observations[1::2]
    elif arrangement == "duplicated":
        observations = observations + observations
    else:
        observations = tuple(reversed(observations))

    verdict = reference_observer(observations, sees_activity=False)
    assert verdict["identifiability"] == "NON_IDENTIFIABLE"
    assert verdict["cause"] is None


def test_observer_full_history_k1(scenarios):
    k1 = scenarios["K1"]
    obs = tuple(zip(k1.times, k1.p, k1.m))
    verdict = reference_observer(obs, sees_activity=True)
    assert verdict["activity"] is True
    assert verdict["identifiability"] == "IDENTIFIABLE"


def test_observer_full_history_k2(scenarios):
    k2 = scenarios["K2"]
    obs = tuple(zip(k2.times, k2.p, k2.m))
    verdict = reference_observer(obs, sees_activity=True)
    assert verdict["activity"] is False
    assert verdict["trace"] is True


def test_observer_null_memory_only(scenarios):
    verdict = reference_observer(observe_memory_only(scenarios["K0"]),
                                 sees_activity=False)
    assert verdict["trace"] is False
    assert verdict["identifiability"] == "IDENTIFIABLE"


def test_observer_empty_input():
    verdict = reference_observer((), sees_activity=False)
    assert verdict["identifiability"] == "INSUFFICIENT_DATA"


def test_mixed_observations_rejected(scenarios):
    """Rows from both channels mixed together must be rejected."""
    k1 = scenarios["K1"]
    mixed = observe_memory_only(k1)[:5] + tuple(
        zip(k1.times, k1.p, k1.m))[:5]
    with pytest.raises(ValueError):
        reference_observer(mixed, sees_activity=False)
    with pytest.raises(ValueError):
        reference_observer(mixed, sees_activity=True)


def test_unlabeled_observations_rejected(scenarios):
    """Observations without a matching channel label are rejected."""
    k1 = scenarios["K1"]
    memory_only = observe_memory_only(k1)
    with pytest.raises(ValueError):
        reference_observer(memory_only, sees_activity=True)
    full = tuple(zip(k1.times, k1.p, k1.m))
    with pytest.raises(ValueError):
        reference_observer(full, sees_activity=False)


def test_observer_rejects_mixed_observations_without_mode():
    observations = ((0.0, 0.0), (1.0, 1, 0.5))
    with pytest.raises(TypeError):
        reference_observer(observations)


def test_observation_does_not_mutate(scenarios):
    before = scenarios["K1"].m
    observe_memory_only(scenarios["K1"])
    reference_observer(observe_memory_only(scenarios["K1"]),
                       sees_activity=False)
    assert scenarios["K1"].m == before


@pytest.mark.parametrize("alpha,lam,tp", [
    (1.0, 0.2, 10.0), (2.0, 0.5, 5.0), (0.5, 0.1, 20.0),
    (3.0, 1.0, 2.0), (1.0, 0.05, 15.0),
])
def test_collision_holds_across_parameters(alpha, lam, tp):
    k1 = generate("K1", alpha=alpha, lam=lam, tp=tp)
    k2 = generate("K2", alpha=alpha, lam=lam, tp=tp)
    assert observe_memory_only(k1, tp) == observe_memory_only(k2, tp)
    assert k1.p != k2.p


@pytest.mark.parametrize("kwargs", [
    {"alpha": 0}, {"alpha": -1}, {"lam": 0}, {"lam": -0.2},
    {"tp": 0}, {"tp": 40.0}, {"dt": 0},
])
def test_invalid_configuration_rejected(kwargs):
    with pytest.raises(ValueError):
        generate("K1", **kwargs)


def test_unknown_scenario_rejected():
    with pytest.raises(ValueError):
        generate("K9")


def test_broken_collision_is_detected():
    """Deliberately perturbing the matched trace must break identity."""
    k1 = generate("K1")
    k2 = generate("K2")
    perturbed = tuple((t, m * 1.01) for t, m in observe_memory_only(k2))
    assert observe_memory_only(k1) != perturbed


def test_report_fields():
    r = report()
    assert r["collision_identical"] is True
    assert r["histories_differ"] is True
    assert r["nir"] == 1.0
    assert r["fcr"] == 0.0
    assert r["ariadna_validation"] == "NOT TESTED"


def test_analytic_solution_satisfies_ode():
    """Numeric derivative of the K1 trace matches alpha*p - lambda*m."""
    k1 = generate("K1", dt=0.001)
    for i in range(1, len(k1.times) - 1):
        t = k1.times[i]
        if abs(t - TP) < 0.01:
            continue  # kink at switch-off
        deriv = (k1.m[i + 1] - k1.m[i - 1]) / (2 * 0.001)
        expected = ALPHA * k1.p[i] - LAMBDA * k1.m[i]
        assert deriv == pytest.approx(expected, abs=1e-3)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    result = report()
    if args.json:
        print(json.dumps(result, indent=2))
    else:
        for key, value in result.items():
            print(f"{key}: {value}")
