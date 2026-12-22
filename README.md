# Ω-Π NULL-PULSE-01

[![CI](https://github.com/dRNAcro/omega-pi-null-pulse/actions/workflows/null-pulse-ci.yml/badge.svg)](https://github.com/dRNAcro/omega-pi-null-pulse/actions/workflows/null-pulse-ci.yml)

AR252 NULL-PULSE-01 Rev C — synthetic test harness for passive-observation
identifiability, from the Ω-Π research notes (non-canonical; REF v0.9.7
remains the only canon).

This package is a reconstruction from the Rev B specification, written and
verified independently of the original draft code.

## Model

A short-lived pointer `p(t) ∈ {0, 1}` leaves a memory trace:

```
dm/dt = alpha * p(t) - lambda * m(t)
```

Scenarios:

| ID | Activity | Trace |
|---|---|---|
| K0 NULL | never active | none |
| K1 PULSE | active until `Tp`, then off | rises, then decays |
| K2 MATCHED TRACE | never active | externally set to K1's trace at `Tp` |
| K3 CONTINUOUS | always active | rises and is maintained |

## Central construction

Observing only `m(t)` for `t >= Tp`, K1 and K2 are identical although
their histories differ:

```
O(K1) = O(K2),   H(K1) != H(K2)
```

A correct passive observer must answer `NON_IDENTIFIABLE` there instead of
inventing a cause. The reference observer in the test file does exactly
that, without being told the scenario name.

## Run

```bash
python -m pytest -q test_null_pulse_01_revC.py
python test_null_pulse_01_revC.py
python test_null_pulse_01_revC.py --json
```

## Status

- Synthetic generator and controls: verified by the test suite.
- ARIADNA P.R.O.C. validation: **NOT TESTED**.
- Architectural isolation: **NOT VALIDATED**.

Passing these tests confirms the consistency of the synthetic
construction. It does not validate any claim about organizational
continuity or identity.
