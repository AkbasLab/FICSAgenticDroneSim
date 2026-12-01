# Running the demos on the Windows laptop (RTX 5060 Laptop GPU)

Until the lab machine has CarlaAir, the laptop runs the same demo. **Verified 2026-11-30:** a three-target run with traffic and pedestrians flew end to end (targets reached, refusals and replans as on Heidi). Legs are slower than on Heidi because the sim runs windowed on a laptop; the numbers are not comparable with the R-series timings.

## What was set up (already done on this laptop)

| Piece | Where |
|---|---|
| Sim | `C:\CarlaAir\extracted\CarlaAir-v0.1.7-Windows11-x86_64` (CARLA port 2000, AirSim 41451) |
| Python env | conda env `fics` (Python 3.10): torch 2.3.1 (CPU), torchrl 0.4.0, tensordict 0.4.0, numpy below 2, airsim, opencv, and the **sim's own** carla wheel from `PythonAPI\carla\dist` (the pip carla aborts on connect) |
| NavRL | `C:\Users\Arshad\NavRL\quick-demos` (copy of Heidi's, with the checkpoint) |
| Repo link | `C:\Users\Arshad\FICSAgenticDroneSim` is a junction to `C:\Engineering\Research\FICSAgenticDroneSim-reference` (the scripts expect `~/FICSAgenticDroneSim`) |
| Demo scripts | `C:\Users\Arshad\*.py`, copied from `scripts\live_runs` (re-copy after the repo changes: `laptop_demo.ps1` does it) |
| Sim settings | `AirSimConfig\settings.json` inside the sim folder (six vehicles with the NavLidar). **`CarlaAir.ps1` overwrites `Documents\AirSim\settings.json` from that file at every launch, so editing the Documents copy does nothing.** The original is kept as `settings.json.orig` next to it |

## Run it

```powershell
powershell -ExecutionPolicy Bypass -File C:\Engineering\Research\FICSAgenticDroneSim-reference\scripts\setup\laptop_demo.ps1 -Tag L4
```

Options: `-Window` (fly Drone2 so the normal CarlaAir window follows it), `-Mode auto` (autonomous crowd), `-Targets 10`, `-Film` (records the chase video instead; needs `ffmpeg`: `conda install -n fics -c conda-forge ffmpeg`), `-RestartSim` (stop and relaunch the sim first; it can fail with "access denied", then close CarlaAir in Task Manager by hand). It starts the sim if port 2000 is closed, waits for it, runs the demo and writes `C:\Users\Arshad\live_rand_<Tag>.json` and `.log`.

**Watching it:** add `-Window` to fly **Drone2**, the vehicle the CarlaAir window follows (found 2026-11-30: moving Drone2 moves the sim's `airsim.drone` actor and the window camera with it; moving `SimpleFlight` or `Drone3` moves neither). The normal window then shows the drone flying, and the camera trails it. Without `-Window` the demo flies Drone3 and a separate "FICS drone view (q closes)" window shows the chase camera live. The window camera itself cannot be set from a script (the CARLA spectator ignores `set_transform` there).

## If something goes wrong

- **Aborts at connect with `Version mismatch` / assertion:** the wrong carla client. `conda activate fics`, then `pip install --force-reinstall --no-deps C:\CarlaAir\extracted\CarlaAir-v0.1.7-Windows11-x86_64\PythonAPI\carla\dist\carla-0.9.16-cp310-cp310-win_amd64.whl`.
- **Legs fail in 0.1 s with `No lidar with name NavLidar`:** the sim started with the old settings. Check `AirSimConfig\settings.json` has `NavLidar` (6 times), then restart the sim (`-RestartSim`).
- **Legs fail with `batch size was not specified when creating the TensorDict`:** the old library trio is installed. `pip install --index-url https://download.pytorch.org/whl/cpu torch==2.3.1` then `pip install "numpy<2" torchrl==0.4.0 tensordict==0.4.0`.
- **`ModuleNotFoundError: fics_drone`:** the junction is missing. `cmd /c mklink /J %USERPROFILE%\FICSAgenticDroneSim C:\Engineering\Research\FICSAgenticDroneSim-reference`.
- **`KeyError: 'CARLA_PORT'`:** run through `laptop_demo.ps1` (it sets the port), or set `$env:CARLA_PORT = 2000`.
- **Frozen or very slow drone:** a sim window that is minimised or on a battery power plan ticks slowly. Plug in, bring the sim window up, and try `--quality Low` (the script already does).
- **cv2 has no `__version__`:** two OpenCV packages collided. `pip install --force-reinstall --no-deps opencv-python==4.11.0.86`.

## WSL

WSL (Ubuntu, WSL2) is installed. It is not needed for the demo: the sim runs natively on Windows and the scripts run in the `fics` env. WSL helps only for the Linux `setup_machine.sh` flow; a client inside WSL would have to reach the Windows sim over the network, and the Linux sim does not run well inside WSL. Test the lab-machine setup scripts there at your own cost of time; a syntax check (`bash -n`) is all that has been done.
