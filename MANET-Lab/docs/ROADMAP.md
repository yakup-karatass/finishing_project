# Roadmap

Each row is a separate implementation/validation package. Fix failed checks
before proceeding; preserve simulator/algorithm boundaries and local actors.

| Order | Package | State |
|---|---|---|
| 1 | 9.4–9.5 forwarding attacks, timing, telemetry, accounting/tests | Verified 2026-11-26 |
| 2 | 9.7 local forwarding evidence and Trust Engine | Verified 2026-11-26 |
| 3 | 9.8 Link Stability, confidence and measurement age | Verified 2026-11-26 |
| 4 | 9.9 Mobility/Security GUI with operator-only truth | Verified 2026-11-26 |
| 5 | Team algorithm plug-in contract and paired CLI benchmark (12.8 initial slice) | Verified 2026-11-26 |
| 6 | Shared UDP accounting, versioned benchmark campaigns and paired analysis | 80 ns-3 runs verified 2026-11-26 |
| 7 | 10.1–10.4 local observations and actions | Ubuntu HELLO propagation and masked forwarding verified |
| 8 | Team Fuzzy, MAPPO and hybrid decision logic | Supplied by the project team |
| 9 | Evaluation/training adapter, model loading and diagnostics | Episode reset, step and cleanup verified in ns-3; team training code remains external |
| 10 | 11 per-node TX power, resource actions and energy measurements | PHY power, RSSI, energy and radio cutoff verified in Ubuntu |
| 11 | 12 shared baseline matrices and fixed-power sensitivity | 80 shared and 40 energy runs verified |
| 12 | 9.6 controlled background load, generated scenarios, and benchmark workspace | Offscreen Qt and all 40 ns-3 trials verified |
| 13 | 12 campaign parallelism, larger pilot matrices and policy-specific ablations | Scenario-level parallelism implemented; larger live matrices and ablations remain |
| 14 | 13–14 additional simulation backends and physical testbed | Requires separate environments |
| 15 | 11.2 MAC queue occupancy and drop reporting | Implemented; live and Qt rechecks pending |

Native attack equivalence and ledger scaling remain open for broader benchmarking.

The project team owns Fuzzy/MAPPO design. The benchmark infrastructure supports
plugging in their own implementation when it is ready.

P1: team training integration, per-state energy and large-network optimization.
P2: OMNeT++/INET feasibility, CORE/EMANE and authorized physical testbeds after
the ns-3 graduation-project core is validated.
