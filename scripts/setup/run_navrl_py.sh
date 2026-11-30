#!/bin/bash
# Run a script from ~ in the NavRL environment against the live sim:  ~/run_navrl_py.sh live_random.py --tag R1 ...
# If the sim client (carla, airsim, cv2) could not be pip-installed into the NavRL env, set BRIDGE_DIR to a folder holding
# those packages (Heidi borrowed them from the CarlaAir env into ~/airsim_bridge) and it is put on the path.
script=$1; shift
for c in "$HOME/anaconda3" "$HOME/miniconda3" /opt/conda; do [ -f "$c/etc/profile.d/conda.sh" ] && source "$c/etc/profile.d/conda.sh" && break; done
conda activate NavRL
source ~/.carlaair/ports.env
if [ -n "${BRIDGE_DIR:-}" ]; then export PYTHONPATH="$BRIDGE_DIR:${EXTRA_PP:-}"; export LD_LIBRARY_PATH="$BRIDGE_DIR/lib:${LD_LIBRARY_PATH:-}"; else export PYTHONPATH="${EXTRA_PP:-}"; fi
cd "${FICS_REPO:-$HOME/FICSAgenticDroneSim}" || exit 1
python "$HOME/$script" "$@"
