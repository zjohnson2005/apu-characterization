# Start the mock CPU-saturation c-ladder in WSL background (scripted LLM,
# no OpenAI key). result_validity=debug_only — not quotable for CPU shares.
# Purpose: measure host-CPU-bound N_max after the openai ladder hit TPM limits.
#
#   .\apu_characterization\run_sweep_mock_saturation.ps1 [-AllowDirty] [-Resume]
#
# Poll:
#   Get-Content apu_characterization\out\mock_sweep.log -Tail 30 -Wait
#   Get-Content apu_characterization\out\mock_sweep.state.json

param(
    [switch]$AllowDirty,
    [switch]$Resume
)

$ErrorActionPreference = "Stop"

$repo = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
if ($repo -match '^([A-Z]):\\(.*)$') {
    $wslRepo = "/mnt/$($Matches[1].ToLower())/$($Matches[2] -replace '\\', '/')"
} else {
    Write-Error "Cannot convert path to WSL: $repo"
    exit 1
}

$allowArg = ""
if ($AllowDirty) { $allowArg = "--allow-dirty" }
$resumeArg = ""
if ($Resume) { $resumeArg = "--resume" }

$oeExports = @()
foreach ($name in @("OE_MOCK_LEVELS", "OE_MOCK_SEEDS", "OE_MOCK_LLM_SCALE", "OE_BATCH_TIMEOUT_S")) {
    $val = [Environment]::GetEnvironmentVariable($name)
    if ($val) {
        $escaped = $val -replace "'", "''"
        $oeExports += "export $name='$escaped'"
    }
}
$oeExportLine = ($oeExports -join "; ")
if ($oeExportLine) { $oeExportLine = "$oeExportLine; " }

Write-Host "Starting MOCK CPU-saturation sweep (scripted LLM, debug_only)..."
Write-Host "  Levels default: 50,100,150,200,300,400,500  (override with `$env:OE_MOCK_LEVELS)"
Write-Host "  Stops only on host util >85% (--saturate-on-cpu-only)"
wsl.exe bash --noprofile --norc -c "export PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin:`$HOME/.local/bin; export OPENBLAS_NUM_THREADS=1; export MKL_NUM_THREADS=1; export OMP_NUM_THREADS=1; export APU_REPO_ROOT='$wslRepo'; ${oeExportLine}cd '$wslRepo' && tr -d '\r' < apu_characterization/run_sweep_mock_saturation.sh | bash -s -- $allowArg $resumeArg"
exit $LASTEXITCODE
