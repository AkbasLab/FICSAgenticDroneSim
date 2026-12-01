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

## When something goes wrong

Work top to bottom: find the line that matches what you see, run the commands under it. Commands run on the lab machine, in a terminal. Anything marked **(unverified)** is a best guess that was not tested on a real machine.

### 0. First, collect the evidence

Run these and keep the output (paste it to Claude if you get stuck):

```bash
bash ~/check_setup.sh > ~/check.txt 2>&1; cat ~/check.txt
tail -60 ~/carlaair_live.log        # the sim's own log
tail -60 ~/live_rand_T1.log         # the demo's log (use your run tag)
nvidia-smi | head -15               # GPU and driver
free -g                             # memory
```

### 1. `git clone` fails or asks for a login

The repo may be private. Either sign in with the GitHub CLI (`gh auth login`, then repeat the clone), or bring the code from the laptop as a single file. On the laptop (PowerShell, in the repo folder):

```powershell
git bundle create fics.bundle GMB
```

Copy `fics.bundle` to the lab machine (USB or OneDrive), then:

```bash
git clone -b GMB fics.bundle ~/FICSAgenticDroneSim
```

If the scripts say `^M: bad interpreter` or `$'\r': command not found`, they have Windows line endings:

```bash
sed -i 's/\r$//' ~/FICSAgenticDroneSim/scripts/setup/*.sh ~/*.sh ~/*.py
```

### 2. `setup_machine.sh` says "no conda found"

```bash
wget https://repo.anaconda.com/miniconda/Miniconda3-latest-Linux-x86_64.sh -O ~/miniconda.sh
bash ~/miniconda.sh -b -p ~/miniconda3
~/miniconda3/bin/conda init bash && source ~/.bashrc
```

Then run `setup_machine.sh` again (it skips steps that are already done).

### 3. "NO 'carlaair' command"

The sim is not installed for your user. Look for it, and ask the lab if nothing turns up:

```bash
command -v carlaair
ls -d /mnt/*/carlaair /opt/carlaair* ~/carlaair* 2>/dev/null
find / -maxdepth 5 \( -name "carlaair" -o -name "CarlaUE4.sh" \) 2>/dev/null | head
```

If you find the folder (say `/mnt/newhome/carlaair/bin`), put it on the path for good: `echo 'export PATH=$PATH:/mnt/newhome/carlaair/bin' >> ~/.bashrc && source ~/.bashrc`. If CarlaAir is not installed at all, the lab must install it (Ubuntu 22.04, NVIDIA driver 535 or newer; the laptop's `C:\Engineering\Research\CarlaAir-repo\CarlaAir_Release\install\README.md` has the steps, in Chinese).

### 4. The sim does not start (`restart_sim.sh` prints no ports file)

```bash
tail -60 ~/carlaair_live.log
ps -u $USER -o pid,cmd | grep -i [C]arlaUE4        # is it running at all?
pkill -u $USER -f CarlaUE4; sleep 10               # clear a stuck copy, then bash ~/restart_sim.sh
nvidia-smi                                         # does the GPU show up?
vulkaninfo 2>&1 | head -5                          # Vulkan must work (apt install vulkan-tools if missing)
cat ~/.carlaair/ports.env                          # appears once the sim is up; names the per-user ports
```

- A new Blackwell GPU needs a recent driver: if `nvidia-smi` fails or shows a driver older than 570, tell the lab. **(unverified)**
- Another user's sim on the same machine can hold the ports. `ss -ltn | head -30` shows what is listening; the launcher picks per-user ports, so two users normally do not clash.
- Give the sim more time: `bash ~/restart_sim.sh` waits up to two minutes for the ports file. On a slow first start run it twice.

### 5. `check_setup.sh` shows `FAIL import carla` or `import airsim`, or the demo aborts on connect

**A pip `carla` can import fine and still be the wrong build.** The sim is a custom build; with the pip package the script died at connect with `Version mismatch` and an assertion abort (seen on the laptop). The matching client ships with the sim: on Windows `...\CarlaAir-v0.1.7-Windows11-x86_64\PythonAPI\carla\dist\carla-0.9.16-cp310-cp310-win_amd64.whl`, installed with `pip install --force-reinstall --no-deps <that wheel>`. On Linux look for the same `dist` folder under the CarlaAir install, or use the borrow route below.

Try these in order, in the `NavRL` env (`conda activate NavRL`):

```bash
pip install carla==0.9.16
pip install setuptools==65.5.1 wheel numpy "msgpack-rpc-python"
pip install --no-build-isolation airsim         # airsim often fails to build without these first
python -c "import carla, airsim; print('ok')"
```

If that still fails, do what Heidi did: borrow the sim client from CarlaAir's own conda env. Find that env (Heidi's was `/mnt/newhome/carlaair/conda/envs/carlaAir`; here use `conda env list` or the path the lab gives you), then:

```bash
ENV=/path/to/carlaAir/env            # the env that already imports carla and airsim
SITE=$(ls -d $ENV/lib/python3.*/site-packages)
mkdir -p ~/airsim_bridge/lib
for p in airsim carla carla.libs msgpackrpc msgpack tornado cv2 opencv_contrib_python.libs; do cp -r "$SITE/$p" ~/airsim_bridge/ 2>/dev/null; done
cp $ENV/lib/libboost_python3*.so* ~/airsim_bridge/lib/ 2>/dev/null
echo 'export BRIDGE_DIR=$HOME/airsim_bridge' >> ~/.bashrc && source ~/.bashrc
ldd ~/airsim_bridge/carla/*.so 2>/dev/null | grep "not found"      # anything listed here is a missing library: copy it into ~/airsim_bridge/lib
```

The NavRL env's Python must match the borrowed packages' version (Heidi: 3.10). `run_navrl_py.sh` puts `BRIDGE_DIR` on the path. The exact working folder from Heidi is inside the backup `heidi-backup-2026-11-08/backup_2026-11-08.tgz` on the laptop (`airsim_bridge/`).

### 6. `FAIL import torchrl` / `tensordict`, or the NavRL policy will not load

NavRL's demo code uses old library names, so versions matter. Look at what you have, then change one thing at a time:

```bash
conda activate NavRL
python -c "import torch, torchrl, tensordict; print(torch.__version__, torchrl.__version__, tensordict.__version__)"
pip install "numpy<2"                                          # numpy 2 breaks the old torch
pip install --index-url https://download.pytorch.org/whl/cpu torch==2.3.1
pip install torchrl==0.4.0 tensordict==0.4.0
```

Still failing? Neighbouring versions are the next thing to try (`torch 2.4.1 / torchrl 0.5.0 / tensordict 0.5.0`). **(unverified)** Whichever set works, write it down in this file. Then check the policy loads:

```bash
cd ~/NavRL/quick-demos && python -c "import agent, ppo, utils; print('policy modules ok')"
ls -la ~/NavRL/quick-demos/ckpts/navrl_checkpoint.pt          # the checkpoint must be there (about 700 KB)
```

### 7. The demo starts but dies right away

```bash
tail -60 ~/live_rand_T1.log
```

| You see | Do this |
|---|---|
| `KeyError: 'CARLA_PORT'` | the sim is not up: `cat ~/.carlaair/ports.env`, then `bash ~/restart_sim.sh` |
| `Connection refused` / `timeout` | same: the sim crashed or is still loading. `tail -30 ~/carlaair_live.log`, restart it, wait a minute |
| `StopIteration` right at the start | the scenario file has no `Drone3`: you are probably not on branch `GMB` (`git -C ~/FICSAgenticDroneSim branch --show-current`) |
| an AirSim error that a vehicle (`Drone3`) does not exist | the sim started without the six vehicles: `grep -c VehicleType ~/Documents/AirSim/settings.json` should print 6 or more. Re-copy `scripts/setup/airsim-settings.json` to `~/Documents/AirSim/settings.json` and run `bash ~/restart_sim.sh` (settings are only read at sim start) |
| `ModuleNotFoundError: fics_drone` | `run_navrl_py.sh` starts in `~/FICSAgenticDroneSim`: check `FICS_REPO` is not set to a wrong path (`echo $FICS_REPO`) and the folder exists |
| `ModuleNotFoundError: run_recorder` or `zone_overlay` | the scripts were not copied to `~`: `cp ~/FICSAgenticDroneSim/scripts/live_runs/*.py ~/` |
| `ffmpeg` not found, or no video in `~/recordings` | `sudo apt install ffmpeg` (or `conda install -c conda-forge ffmpeg`); the run itself is fine without it |

### 8. The drone does not move, hangs, or the run takes far too long

- A leg times out after 90 s and the demo carries on, so a hung run still ends (target limit 10, 330 s cap). Look for `HOVER` and `guardian_blocked` lines in the log.
- Windowed sim ticks about once a second, so the drone looks frozen. Always use `restart_sim.sh` (headless).
- The drone sits on the ground or falls: noclip (the P key) is on or off by accident. `reference_carlaair_noclip` in the memory notes explains it; record which mode you flew in.
- The drone is stuck against something after a crash: restart the sim (`bash ~/restart_sim.sh`); a stuck vehicle stays stuck until then.
- Results look very different from the numbers below: different GPU and CPU change timing, but collisions and refused legs should not rise. If they do, send the log.

### 9. The machine runs out of memory

```bash
free -g
nohup bash ~/watchdog.sh > /dev/null 2>&1 &       # logs the biggest processes and kills runaway live scripts above 6 GB
tail -20 ~/mem_watch.log
```

The old debug overlay drew 6,384 trees and ate 58 to 63 GB. Never run a script with `--overlay` without the watchdog.

### 10. Get the results back to the laptop

```bash
ffmpeg -i ~/recordings/rand_T1_view.mp4 -vf scale=1024:-2,fps=20 -crf 34 -an ~/rand_T1_small.mp4
cp ~/live_rand_T1.json ~/live_rand_T1.log ~/rand_T1_small.mp4 /path/to/OneDrive-or-USB/
```

Copy the `.json` and `.log` too: Heidi's run records were lost because they were never copied out.

## Facts worth knowing

- **Ports** are per user: the sim writes `~/.carlaair/ports.env` when it starts and deletes it when it stops (Heidi: CARLA 2100, AirSim 41500). `run_navrl_py.sh` reads it; never hard-code ports.
- **Sim settings are rebuilt at every launch** from `~/Documents/AirSim/settings.json`. Edit that file and restart; never edit the generated copy under `~/.carlaair`.
- **Map frame:** CARLA x, y = drone-local x, y + (-172.2, 183.86). The demo's street region is x 165 to 258, y -283 to -217 (mission frame) on Town10HD. A different map needs new keep-outs.
- **Noclip (the P key):** record the mode in every run entry.

## What is not recoverable from Heidi

Per-run logs and `.json` files for the random-target runs R19 to R47, the full-quality recordings, and the analysis helpers (`agent_legs.py` and friends). The numbers quoted in `projects/akbas-lab/NAVRL_LIMITATIONS.md` item 36 are the record. Re-running is cheap: about 3 to 5 minutes per run.
