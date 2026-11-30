#!/bin/bash
# After setup_machine.sh: does everything the demo needs work?  Prints OK / FAIL per line.
ok() { echo "OK   $*"; }; bad() { echo "FAIL $*"; }
REPO="${FICS_REPO:-$HOME/FICSAgenticDroneSim}"
[ -d "$REPO/.git" ] && ok "repo $(git -C "$REPO" log --oneline -1)" || bad "repo missing"
command -v carlaair >/dev/null && ok "carlaair command" || bad "no carlaair command"
for c in "$HOME/anaconda3" "$HOME/miniconda3" /opt/conda; do [ -f "$c/etc/profile.d/conda.sh" ] && source "$c/etc/profile.d/conda.sh" && break; done
conda activate NavRL 2>/dev/null && ok "conda env NavRL" || bad "conda env NavRL"
python - <<'PY' 2>&1 | sed 's/^/     /'
import importlib
for m in ("torch", "torchrl", "tensordict", "einops", "numpy", "cv2", "airsim", "carla"):
    try: importlib.import_module(m); print("OK   import", m)
    except Exception as e: print("FAIL import", m, "-", str(e)[:100])
PY
[ -f "$HOME/NavRL/quick-demos/ckpts/navrl_checkpoint.pt" ] && ok "NavRL checkpoint" || bad "NavRL checkpoint missing"
[ -f "$HOME/Documents/AirSim/settings.json" ] && ok "AirSim settings ($(grep -c VehicleType "$HOME/Documents/AirSim/settings.json") vehicles)" || bad "AirSim settings"
(cd "$REPO" && python -m pytest -q tests/test_plan3d.py tests/test_leg_planner.py tests/test_evade.py tests/test_navrl_profile.py 2>&1 | tail -2 | sed 's/^/     /')
echo "Live check (needs the sim up):  bash ~/restart_sim.sh   then   bash ~/go_random.sh T1"
