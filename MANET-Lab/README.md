# MANET-Lab

Modular MANET experiments with Python algorithms, an ns-3.47 backend and a
PySide6 GUI. Verified work includes forwarding trust, destination observations,
PHY TX power, battery cutoff and matched static, moving and fixed-power
benchmarks. Team algorithms attach through the policy plug-in or episode API.

## Environment

The maintained environment is WSL Ubuntu, Python 3.12, `.venv`, uv and ns-3.47
under `~/tools/ns-3.47`. Keep the existing environment when possible.
For a new Python environment, install uv first, then run from the repository:

```bash
uv venv --python 3.12
source .venv/bin/activate
uv pip install -r requirements.txt
```

The C++ build requires an already configured ns-3.47 tree, a C++ compiler/CMake
and the nlohmann/json headers. `build_ns3.sh` copies project C++ sources into
ns-3's `scratch/` directory. Set `MANET_NS3_PATH` to configure the build and
runtime together, or use `NS3_DIR` for a build-only override.

## Run and verify

```bash
cd ~/projects/MANET-Lab
source .venv/bin/activate
./build_ns3.sh all
python -m compileall -q core algorithms simulators gui tests run_ns3_security.py
python -m pytest tests/ -v
python run_ns3_security.py --output results/security_validation.json
python run_ns3_custom_routing.py
python run_ns3_algorithms.py
python run_ns3_stage7.py
python run_ns3_mobility.py --model all --algorithm all
python main.py
```

Standalone C++ tests:

```bash
cd ~/tools/ns-3.47
./ns3 run scratch/manet-security-test
./ns3 run scratch/manet-routing-test
./ns3 run scratch/manet-mobility-test
```

To configure mobility or custom-routing security from the Simulation workspace,
see [mobility and security controls](docs/MOBILITY_SECURITY_GUI.md).

See [development status](docs/DEVELOPMENT_STATUS.md),
[security model](docs/SECURITY_MODEL.md), [results](docs/EXPERIMENT_RESULTS.md),
[limitations](docs/KNOWN_LIMITATIONS.md) and [roadmap](docs/ROADMAP.md).

For team algorithms and batch evaluation, see
[plug-in and benchmark instructions](docs/ALGORITHM_BENCHMARK.md).
