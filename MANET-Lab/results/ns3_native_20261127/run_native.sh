#!/usr/bin/env bash
# Native ns-3.47 (WSL Ubuntu 24.04) SDD test plan: full regression + P01-P09.
# Run as the non-root user that owns ~/tools/ns-3.47 from ~/projects/MANET-Lab.
set -uo pipefail
cd ~/projects/MANET-Lab
source ~/manet-venv/bin/activate
export MANET_NS3_PATH=~/tools/ns-3.47 QT_QPA_PLATFORM=offscreen PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=$PWD
OUT=results/ns3_native_20261127
mkdir -p $OUT/logs $OUT/campaigns $OUT/probe $OUT/decision_stats
log() { echo "[$(date +%H:%M:%S)] $*"; }
step() { local name=$1; shift; log "START $name"; local t0=$(date +%s)
  timeout 3600 "$@" > "$OUT/logs/$name.log" 2>&1; local rc=$?
  log "END $name rc=$rc $(( $(date +%s) - t0 ))s"; echo "$name,$rc,$(( $(date +%s) - t0 ))" >> "$OUT/steps.csv"; }
[ -f $OUT/steps.csv ] || echo "step,rc,seconds" > $OUT/steps.csv
{ echo "date=$(date -Is)"; uname -a; lsb_release -ds 2>/dev/null; echo "ns3=$(cd $MANET_NS3_PATH && git describe --tags)";
  python --version; g++ --version | head -1; cmake --version | head -1; nproc; free -m | head -2;
  python -c "import PySide6,pyqtgraph,torch,numpy,pydantic;print('PySide6',PySide6.__version__,'pyqtgraph',pyqtgraph.__version__,'torch',torch.__version__,'numpy',numpy.__version__,'pydantic',pydantic.__version__)";
  sha256sum ../models/fmappo/fmappo_anfis_gate/model-fuzzy_main.json ../models/mappo-fuzzy_main.json; } > $OUT/environment.txt 2>&1

cfg() { python - "$1" <<'EOF'
import json, sys
name = sys.argv[1]
algs = json.load(open(f"results/ns3_native_20261127/manifests/{name}.json"))["algorithms"]
out = {a: {"stats_path": f"results/ns3_native_20261127/decision_stats/{name}.jsonl"}
       for a in ("team_fuzzy_only", "team_mappo_v1", "team_fmappo", "team_fmappo_ns3") if a in algs}
if name == "p01_txpower":
    out["team_fmappo"]["tx_power_levels_dbm"] = [12, 16, 20]
p = f"results/ns3_native_20261127/manifests/{name}.cfg.json"
open(p, "w").write(json.dumps(out)); print(p)
EOF
}
PLUG="--plugin algorithms.team_fmappo:FuzzyOnlyAlgorithm --plugin algorithms.team_fmappo:MappoV1Algorithm --plugin algorithms.team_fmappo:FuzzyMappoAlgorithm"
campaign() { local name=$1 workers=${2:-4}; step "camp_$name" python run_benchmark_campaign.py $OUT/manifests/$name.json \
  --output $OUT/campaigns/$name $PLUG --algorithm-configs "$(cfg $name)" --workers $workers; }

if [ "${PHASE:-A}" = A ]; then
# ---------- A. full regression ----------
step build ./build_ns3.sh all
step pytest python -m pytest tests -v -p no:cacheprovider
for t in manet-security-test manet-routing-test manet-mobility-test; do
  step "cpp_$t" bash -c "cd $MANET_NS3_PATH && ./build/scratch/ns3.47-$t-default"; done
step security python run_ns3_security.py --output $OUT/security_validation.json
for s in run_ns3_ipc run_ns3_adapter run_ns3_controller run_ns3_experiment run_experiment run_factory_test run_ns3_discovery \
         run_ns3_telemetry run_ns3_signal run_ns3_transmissions run_ns3_stage7 run_ns3_custom_routing run_ns3_algorithms \
         run_ns3_trust run_ns3_resource_check run_ns3_queue_check run_destination_progress_check; do
  step "$s" python $s.py; done
step run_ns3_mobility python run_ns3_mobility.py --model all --algorithm all
step run_etx_chain_trace python run_etx_chain_trace.py --output $OUT/etx_chain_trace
# ---------- B. reference campaigns ----------
step camp_shared python run_benchmark_campaign.py scenarios/benchmark_campaign.json --output $OUT/campaigns/shared --workers 4
step camp_energy python run_benchmark_campaign.py scenarios/benchmark_energy_campaign.json --output $OUT/campaigns/energy --workers 2
step energy_analysis python analyze_energy_campaign.py $OUT/campaigns/energy
step camp_background python run_benchmark_campaign.py scenarios/benchmark_background_campaign.json --output $OUT/campaigns/background --workers 2
step background_check python run_ns3_background_check.py --campaign $OUT/campaigns/background
fi
# ---------- C. planned tests with the team policies ----------
campaign p01_integration
campaign p01_txpower 1
campaign p02_attack
step camp_p02_native_reference python run_benchmark_campaign.py $OUT/manifests/p02_native_reference.json --output $OUT/campaigns/p02_native_reference --workers 2
campaign p03_mobility_none
campaign p03_mobility_attack
for n in 10 20 50; do log "P04 $n"; step "timev_p04_$n" /usr/bin/time -v python run_benchmark_campaign.py $OUT/manifests/p04_scale_$n.json \
  --output $OUT/campaigns/p04_scale_$n $PLUG --algorithm-configs "$(cfg p04_scale_$n)" --workers 1; done
campaign p09_load_none
campaign p09_load_attack
# ---------- D. probes (P05 control load, P06 latency, P07 trust FP/TP) ----------
for n in 10 20 50; do step "probe_scale_$n" python $OUT/scripts/probe.py $OUT/scenarios/grid${n}_scale.json --seed 42 --out $OUT/probe/scale.jsonl; done
for f in grid10_t42_none grid10_t42_blackhole grid10_t42_grayhole grid10_rwp5_none grid10_rwp5_blackhole grid10_load800_none; do
  for s in 42 43 44 45 46 47 48 49 50 51; do
    step "probe_${f}_$s" python $OUT/scripts/probe.py $OUT/scenarios/$f.json --seed $s --out $OUT/probe/trust.jsonl; done; done
# ---------- E. P08 training in ns-3 + held-out evaluation ----------
step train_p08 python $OUT/scripts/train_fmappo_ns3.py --scenario $OUT/scenarios/grid10_t42_blackhole.json --episodes 6 --out ../models/fmappo_ns3
python - <<'EOF'
import json
cases = [{"name": n, "scenario": f"../scenarios/{n}.json", "range_m": 80} for n in
         ("grid10_t42_none", "grid10_t42_blackhole", "grid10_t42_grayhole", "grid10_t7_blackhole", "grid10_t7_grayhole")]
json.dump({"shared_app": True, "destination_progress": True, "algorithms": ["team_fmappo", "team_fmappo_ns3"],
           "seeds": list(range(42, 52)), "scenarios": cases}, open("results/ns3_native_20261127/manifests/p08_eval.json", "w"), indent=1)
EOF
step camp_p08_eval python run_benchmark_campaign.py $OUT/manifests/p08_eval.json --output $OUT/campaigns/p08_eval \
  --plugin algorithms.team_fmappo:FuzzyMappoAlgorithm --plugin algorithms.team_fmappo:FuzzyMappoNs3Algorithm --algorithm-configs "$(cfg p08_eval)" --workers 4
log "ALL DONE"
