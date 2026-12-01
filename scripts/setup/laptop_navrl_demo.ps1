# NavRL's own demos (a 2-D toy world, no simulator needed). They open an animated matplotlib window; close the window to stop.
#   powershell -ExecutionPolicy Bypass -File laptop_navrl_demo.ps1 [-Demo random|simple|multi]
param([ValidateSet('random', 'simple', 'multi')][string]$Demo = 'random')
$Py = "$env:USERPROFILE\miniconda3\envs\fics\python.exe"
$Dir = "$env:USERPROFILE\NavRL\quick-demos"
if (-not (Test-Path $Py)) { throw "conda env 'fics' not found at $Py (see LAPTOP_WINDOWS.md)" }
if (-not (Test-Path "$Dir\ckpts\navrl_checkpoint.pt")) { throw "NavRL checkpoint missing in $Dir\ckpts" }
$file = @{ random = 'random-navigation.py'; simple = 'simple-navigation.py'; multi = 'multi-robot-navigation.py' }[$Demo]
Set-Location $Dir      # the policy loads its checkpoint from a path relative to this folder
$ErrorActionPreference = 'Continue'
& $Py $file
