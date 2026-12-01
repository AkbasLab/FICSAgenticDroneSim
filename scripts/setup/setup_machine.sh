#!/bin/bash
# One-time setup of a fresh Linux machine to fly the FICS agent live on CarlaAir with NavRL (what Heidi was).
# Safe to re-run: each step checks before it acts. Run it from the repo's scripts/setup folder:
#   bash setup_machine.sh [path/to/NavRL-quick-demos]
# The optional argument is a copy of NavRL's quick-demos folder with its ckpts/ (the laptop has one in
# C:\Engineering\Research\new-machine-setup\NavRL\quick-demos); without it the folder is cloned from GitHub.
set -u
HERE="$(cd "$(dirname "$0")" && pwd)"
REPO="${FICS_REPO:-$HOME/FICSAgenticDroneSim}"
NAVRL_SRC="${1:-}"
say() { echo; echo "== $*"; }

say "1. repository ($REPO, branch GMB)"
if [ ! -d "$REPO/.git" ]; then
  git clone --branch GMB https://github.com/AkbasLab/FICSAgenticDroneSim.git "$REPO" || { echo "clone failed (is the repo private? use a token or copy the folder over)"; exit 1; }
else
  git -C "$REPO" fetch origin GMB && git -C "$REPO" checkout GMB && git -C "$REPO" pull --ff-only origin GMB
fi

say "2. sim (CarlaAir) present?"
if command -v carlaair >/dev/null 2>&1; then echo "carlaair found: $(command -v carlaair)"
else echo "NO 'carlaair' command. Ask the lab where CarlaAir is installed on this machine (Heidi had it under /mnt/newhome/carlaair)."; fi

say "3. python environment NavRL (python 3.10, CPU torch)"
CONDA_SH="$(ls "$HOME"/anaconda3/etc/profile.d/conda.sh "$HOME"/miniconda3/etc/profile.d/conda.sh /opt/conda/etc/profile.d/conda.sh 2>/dev/null | head -1)"
[ -n "$CONDA_SH" ] || { echo "no conda found: install miniconda first (https://docs.conda.io/en/latest/miniconda.html)"; exit 1; }
source "$CONDA_SH"
if ! conda env list | awk '{print $1}' | grep -qx NavRL; then conda create -y -n NavRL python=3.10; fi
conda activate NavRL
# NavRL's quick-demos use the old torchrl/tensordict names (CompositeSpec, tensordict.tensordict); CPU is enough for the policy.
pip install --index-url https://download.pytorch.org/whl/cpu torch==2.3.1
pip install "numpy<2" torchrl==0.4.0 tensordict==0.4.0 einops numpy scipy pytest opencv-python msgpack-rpc-python
pip install airsim carla==0.9.16 || echo "carla/airsim pip install failed: see NEW_MACHINE_SETUP.md, 'borrow the sim client from the CarlaAir environment'"

say "4. NavRL quick-demos in ~/NavRL"
mkdir -p "$HOME/NavRL"
if [ -n "$NAVRL_SRC" ] && [ -d "$NAVRL_SRC" ]; then cp -r "$NAVRL_SRC" "$HOME/NavRL/quick-demos"
elif [ ! -d "$HOME/NavRL/quick-demos" ]; then git clone https://github.com/Zhefan-Xu/NavRL.git "$HOME/NavRL.git-tmp" && cp -r "$HOME/NavRL.git-tmp/quick-demos" "$HOME/NavRL/quick-demos" && rm -rf "$HOME/NavRL.git-tmp"; fi
ls "$HOME/NavRL/quick-demos/ckpts" 2>/dev/null || echo "NO checkpoint in ~/NavRL/quick-demos/ckpts: copy navrl_checkpoint.pt there"

say "5. sim settings (six drones, lidar) in ~/Documents/AirSim/settings.json"
mkdir -p "$HOME/Documents/AirSim"
[ -f "$HOME/Documents/AirSim/settings.json" ] && cp "$HOME/Documents/AirSim/settings.json" "$HOME/Documents/AirSim/settings.json.bak-$(date +%F)"
cp "$HERE/airsim-settings.json" "$HOME/Documents/AirSim/settings.json"

say "6. launch and demo scripts into ~ (the live scripts run from the home folder)"
for f in restart_sim.sh run_navrl_py.sh go_random.sh check_setup.sh; do cp "$HERE/$f" "$HOME/$f"; chmod +x "$HOME/$f"; done
cp "$HERE/../live_runs/watchdog.sh" "$HOME/watchdog.sh"
for f in "$HERE"/../live_runs/*.py; do cp "$f" "$HOME/"; done
mkdir -p "$HOME/recordings"
sed -i 's/\r$//' "$HOME"/*.sh "$HOME"/*.py 2>/dev/null

say "done. Next: bash ~/check_setup.sh"
