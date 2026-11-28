# Reproducibility

Use WSL Ubuntu, Python 3.12, the existing `.venv` and ns-3.47. Package pins are
in `requirements.txt`. Follow README build/test commands. Rebuilding C++ is
required; changing Python alone does not update the ns-3 binary.

`run_ns3_security.py --output results/security_validation.json` uses a four-node
chain with explicit routes, network seed 42, security seed 123, 512-byte CBR
packets at 100 kbps, 30 s duration, traffic 5–29 s and attack 10–20 s. Range is
70 m; spacing is 50 m. The final second drains traffic. Mild mobility uses
0.1–0.2 m/s.

The 12 runs cover baseline, blackhole, grayhole p=0/0.25/0.5/0.75/1, repeated
seed, two attackers and three dynamic mobility models. Phase counters cover
pre-attack, attack and recovery. Repeated-seed phase counters must match.
Probability checks require >=100 eligible receptions and use a five-standard-
deviation binomial tolerance plus one-sample discretization. These are
functional checks, not confidence intervals or policy comparisons.

Standalone C++ tests use 20,000 decisions per probability, and check RNG
independence, changed seed, exact time boundaries, configuration errors,
local/broadcast protection and accounting without duplicate drops.

For scientific results record Git commit **and dirty diff**, scenario JSON,
ns-3/build version, seeds, algorithm/model version, runtime and metric
definitions. The runner does not yet automate full benchmark provenance.
Keep future training, validation and final test sets independent.
