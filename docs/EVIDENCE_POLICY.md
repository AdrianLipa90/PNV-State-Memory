# Evidence Policy

PNV-State-Memory preserves the exact evidential status of every result.

## Evidence classes

- `ARCHITECTURE_TEST` — software execution demonstrates storage semantics or reconstruction behavior.
- `DETERMINISTIC_DYNAMICS` — deterministic endogenous runtime dynamics.
- `STOCHASTIC_STRESS` — controlled noise, perturbation, or randomized stress testing.
- `HARDWARE_REPORTED` — metadata reported by an attached device/controller.
- `HARDWARE_MEASURED` — direct instrument or hardware-counter measurement.
- `PHYSICAL_QUANTUM_EXPERIMENT` — result obtained from a physical quantum system with an explicit measurement protocol.

## Rules

1. Architecture tests are never promoted to physical quantum evidence by wording alone.
2. Endogenous QHTRI/Hypercrystal oscillator states are recorded as endogenous runtime dynamics.
3. Negative, mixed, neutral, and supportive outcomes are retained.
4. Integrity failures are fail-closed.
5. Reconstruction metrics must include the exact representation stored and the exact reconstruction path.
6. Compression claims must report their baseline and error threshold.
7. Any hardware frequency or crystal topology must distinguish `MEASURED`, `REPORTED`, `INFERRED`, and `UNKNOWN`.
8. Every promoted result should carry a reproducibility receipt.

## Current QCRUZER evidence status

The current QCRUZER results belong to software architecture/dynamics evidence layers. They establish persistence and reconstruction behavior of the tested representation and do not by themselves establish physical quantum coherence.
