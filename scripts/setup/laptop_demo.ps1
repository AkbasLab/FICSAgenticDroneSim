# Run the random-target demo on the Windows laptop. See LAPTOP_WINDOWS.md.
#   powershell -ExecutionPolicy Bypass -File laptop_demo.ps1 -Tag L4 [-Mode auto] [-Targets 10] [-Film] [-RestartSim]
param(
    [Parameter(Mandatory = $true)][string]$Tag,
    [ValidateSet('plain', 'auto')][string]$Mode = 'plain',
    [int]$Targets = 10,
    [switch]$Film,
    [switch]$Window,      # fly Drone2, the vehicle the CarlaAir window follows, so the drone moves in the normal window
    [switch]$Yaw,         # turn the drone to face the way it flies (off by default: every earlier result was flown without yaw)
    [switch]$RestartSim
)
$ErrorActionPreference = 'Stop'
$Sim = 'C:\CarlaAir\extracted\CarlaAir-v0.1.7-Windows11-x86_64'
$Repo = 'C:\Engineering\Research\FICSAgenticDroneSim-reference'
$Py = "$env:USERPROFILE\miniconda3\envs\fics\python.exe"
if (-not (Test-Path $Py)) { throw "conda env 'fics' not found at $Py (see LAPTOP_WINDOWS.md)" }
if (-not (Test-Path "$env:USERPROFILE\FICSAgenticDroneSim")) { cmd /c mklink /J "$env:USERPROFILE\FICSAgenticDroneSim" $Repo | Out-Null }

# the demo scripts expect to sit in the home folder (as on Heidi); copy the repo's versions
Copy-Item "$Repo\scripts\live_runs\*.py" $env:USERPROFILE -Force

function Test-SimPort {
    try { $c = New-Object Net.Sockets.TcpClient; $r = $c.BeginConnect('127.0.0.1', 2000, $null, $null); $ok = $r.AsyncWaitHandle.WaitOne(800); $c.Close(); return $ok } catch { return $false }
}
if ($RestartSim) {
    foreach ($n in 'CarlaUE4-Win64-Shipping.exe', 'CarlaUE4.exe') { & taskkill /F /IM $n 2>$null | Out-Null }
    Start-Sleep 10
}
if (-not (Test-SimPort)) {
    # the launcher copies AirSimConfig\settings.json (six vehicles + lidar) over Documents\AirSim\settings.json at every start
    if (-not (Select-String -Path "$Sim\AirSimConfig\settings.json" -Pattern NavLidar -Quiet)) { throw "$Sim\AirSimConfig\settings.json has no NavLidar: copy scripts\setup\airsim-settings.json there first" }
    Start-Process powershell -ArgumentList '-ExecutionPolicy', 'Bypass', '-File', "$Sim\CarlaAir.ps1", 'Town10HD', '--quality', 'Low' -WindowStyle Minimized
    Write-Host 'starting the sim ...'
    $deadline = (Get-Date).AddMinutes(5)
    while (-not (Test-SimPort)) { if ((Get-Date) -gt $deadline) { throw 'sim did not open port 2000 within 5 minutes' }; Start-Sleep 5 }
    Start-Sleep 30      # the world needs longer than the port
}

if ($Mode -eq 'auto') { $script = 'live_random_auto.py'; $peds = 14; $cars = 12; $env:EVADE_SPEED = '2.0' } else { $script = 'live_random.py'; $peds = 6; $cars = 8 }
if ($Yaw) { $env:AIRSIM_FACE_HEADING = '1' } else { Remove-Item Env:AIRSIM_FACE_HEADING -ErrorAction SilentlyContinue }
$env:CARLA_PORT = '2000'; $env:PYTHONIOENCODING = 'utf-8'
# cars and pedestrians left by earlier runs that were stopped early crowd the streets and make the drone refuse legs and wait; clear them first
$ErrorActionPreference = 'Continue'
& $Py "$Repo\scripts\setup\clean_sim.py" 2000 2>$null
$env:NAVRL_PROFILE = 'limit5'; $env:AGENT_MOVER_OVERFLY_MIN = '1'; $env:NAVRL_STATIC_CLEAR = '0.7'; $env:NAVRL_TREE_MARGIN = '1.0'
$args2 = @("$env:USERPROFILE\$script", '--tag', $Tag, '--peds', $peds, '--cars', $cars, '--targets', $Targets, '--max-seconds', '330', '--height', '0.75', '--hide-object', 'InstancedFoliageActor_0_Inst_127_31')
if ($Film) { $args2 += @('--film', "rand_$Tag") } elseif ($Window) { $args2 += @('--drone', 'Drone2') } else { $args2 += '--follow' }      # no video: a separate "FICS drone view" window shows the chase camera live (the CarlaAir window's own camera cannot be driven from a script)
Set-Location "$env:USERPROFILE\FICSAgenticDroneSim"
$log = "$env:USERPROFILE\live_rand_$Tag.log"
Write-Host "flying $Targets targets ($Mode crowd); log: $log"
$ErrorActionPreference = 'Continue'      # python writes warnings to stderr; they are not errors here
& $Py @args2 *> $log
Write-Host "done. results: $env:USERPROFILE\live_rand_$Tag.json"
Select-String -Path $log -Pattern '^target|->' | ForEach-Object { $_.Line }
