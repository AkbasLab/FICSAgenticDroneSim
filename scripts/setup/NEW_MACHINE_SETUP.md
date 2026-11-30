# Setting up a new lab machine for the FICS live demos

Written 2026-11-30, after Heidi's access ended. Everything here is rebuilt from the repo and the Heidi backups; nothing was tested on a new machine yet, so the first run is also the test. Items marked **(unverified)** are best guesses.

## What the machine needs

| Piece | Where it comes from |
|---|---|
| The FICS code, branch `GMB` | `git clone` from `AkbasLab/FICSAgenticDroneSim` (done by `setup_machine.sh`) |
| CarlaAir (the sim) and its `carlaair` command | the lab installs it; Heidi had it under `/mnt/newhome/carlaair`. Ask Taner or IT where it is on this machine |
| Python env `NavRL` (3.10, CPU torch) | `setup_machine.sh` |
| NavRL's `quick-demos` and its checkpoint | cloned from `github.com/Zhefan-Xu/NavRL` by `setup_machine.sh` (Heidi's copy came from there too). The laptop folder `C:\Engineering\Research\new-machine-setup\NavRL\quick-demos` is a spare if GitHub is blocked; its extra files (`navrl_spike*.py`, `*_results.json`) are our own experiments and the demo does not need them |
| Sim settings: six drones plus the lidar | `airsim-settings.json` in this folder (from the 2026-11-08 Heidi backup) |
| Launch and demo scripts | this folder and `../live_runs/` (copied into `~` by `setup_machine.sh`) |

## Steps (about 30 minutes plus downloads)

1. **Get the files onto the machine.** Open a terminal on the lab machine (or ssh in once IT allows it). Clone the repo (NavRL needs no carrying: the setup fetches it from GitHub): `git clone --branch GMB https://github.com/AkbasLab/FICSAgenticDroneSim.git ~/FICSAgenticDroneSim`.
2. **Run the setup:** `cd ~/FICSAgenticDroneSim/scripts/setup && bash setup_machine.sh` (pass the laptop's quick-demos folder as an argument only if GitHub is blocked). It clones or updates the repo, makes the `NavRL` conda env, installs the packages, puts NavRL, the settings and the scripts in the right places, and tells you what is missing.
3. **Check it:** `bash ~/check_setup.sh`. Every line should say OK. The tests it runs are `test_plan3d`, `test_leg_planner`, `test_evade`, `test_navrl_profile` (a quick sign that torch and NavRL load).
4. **Start the sim and fly the demo:** `bash ~/go_random.sh T1` (plain crowd) or `bash ~/go_random.sh T1 auto` (autonomous crowd). It restarts the sim headless, flies 10 targets and writes `~/live_rand_T1.json`, `.log` and the video `~/recordings/rand_T1_view.mp4`.
5. **Compare with the known result.** The last Heidi run (R47, autonomous crowd) flew 10 targets in about 204 s with no collisions; the plain crowd (R43) took about 142 s. A new machine's GPU and CPU change timing, so expect different seconds, not different behaviour. Record the machine, date and the result in a new run entry (`phases/RUN_LEDGER.md`).

## Things that can go wrong

- **No `carlaair` command.** The sim is not installed for your user. Without it nothing live runs; ask the lab. The CarlaAir release is also cloned at `C:\Engineering\Research\CarlaAir-repo` (`CarlaAir_Release/install/`).
- **`pip install carla airsim` fails.** Heidi did not pip install them: it borrowed the sim client (`carla`, `airsim`, `cv2`, `msgpack`, `tornado`) from the CarlaAir conda env into `~/airsim_bridge` and put that on `PYTHONPATH`. If the pip route fails, do the same: copy those packages from the CarlaAir env's `site-packages` into a folder, then `export BRIDGE_DIR=<folder>` before `run_navrl_py.sh` (it handles the rest). The backup tarball `heidi-backup-2026-11-08\backup_2026-11-08.tgz` holds the exact folder, `airsim_bridge/` (Python 3.10 on Linux), if the new machine is similar.
- **NavRL import errors** (`CompositeSpec`, `tensordict.tensordict`). The quick-demos use old names, so `torchrl==0.2.1`, `tensordict==0.2.1` and `torch==2.1.2` are pinned. **(unverified)**: the Heidi env was not recorded, so these are matched to the code, not copied.
- **Ports.** The sim picks per-user ports and writes them to `~/.carlaair/ports.env` (it vanishes when the sim stops). Heidi used CARLA 2100 and AirSim 41500. `run_navrl_py.sh` reads that file, so do not hard-code them.
- **Sim settings are rebuilt at every launch** from `~/Documents/AirSim/settings.json`. Edit that file, never the generated one under `~/.carlaair`.
- **Windowed runs tick about once a second** on a virtual desktop, so always run headless (`restart_sim.sh` does).
- **RAM.** The old debug overlay ate 58 to 63 GB (6,384 trees drawn). Run big scripts under `~/watchdog.sh`.
- **Noclip (P key).** Record the mode for every live run; the demo lands correctly either way but the result means different things.
- **The map frame.** CARLA x, y = drone-local x, y + (-172.2, 183.86); the demo uses a street region around x 165 to 258, y -283 to -217 (mission frame). Do not change the map (Town10HD) without redoing the keep-outs.

## What is not recoverable from Heidi

Per-run logs and `.json` files for the random-target runs R19 to R47, the full-quality recordings, and the analysis helpers (`agent_legs.py` and friends). The numbers quoted in `projects/akbas-lab/NAVRL_LIMITATIONS.md` item 36 are the record. Re-running is cheap: about 3 to 5 minutes per run.
