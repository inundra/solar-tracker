# P16 overnight runner: leak-free MWp masks, then the 21 OSM MWp test parks (see LOG 2026-12-10).
# One park per Python process; a park whose output file exists is skipped, so re-running resumes.
# Each failed park is retried once (after 2 min); EE memory errors and killed processes are named in the summary.
# Waits (up to 15 min) while the PC has < 2 GB free RAM. Keeps the PC awake while it runs.
# Start from a PowerShell window in pipeline/:
#   powershell -ExecutionPolicy Bypass -File run_p16_night.ps1
# Summary: data\p16\night_summary.txt   Per-park logs: data\logs\osmpanels-*.log

Set-Location $PSScriptRoot
$py = "..\.venv\Scripts\python.exe"
$summary = "data\p16\night_summary.txt"
New-Item -ItemType Directory -Force "data\p16" | Out-Null

# keep the PC awake until this script exits (ES_CONTINUOUS | ES_SYSTEM_REQUIRED)
Add-Type -Namespace Win32 -Name Power -MemberDefinition '[DllImport("kernel32.dll")] public static extern uint SetThreadExecutionState(uint esFlags);'
[Win32.Power]::SetThreadExecutionState([uint32]"0x80000001") | Out-Null

$jobs = @()
foreach ($y in "titu", "isalnita") {
    foreach ($x in "ciorani", "ratesti", "studina", "vacaresti") {
        $jobs += , @("mask --site $x --without $y", "data\p16\panelmask\without_$y\$x.json")
    }
}
foreach ($x in "ciorani", "ratesti", "studina") {
    $jobs += , @("mask --site $x --without vacaresti", "data\p16\panelmask\without_vacaresti\$x.json")
}
$tests = (Get-Content "checks\osm_test_parks.geojson" -Raw -Encoding UTF8 | ConvertFrom-Json).features |
    ForEach-Object { $_.properties.osm_id }
foreach ($t in $tests) { $jobs += , @("test --park $t", "data\p16\test\$t.json") }

function Write-Summary($m) {
    $line = "$(Get-Date -Format s) $m"
    Write-Host $line
    Add-Content $summary $line -Encoding UTF8
}
function Get-FreeGB { [math]::Round((Get-CimInstance Win32_OperatingSystem).FreePhysicalMemory / 1MB, 1) }

Write-Summary "start: $($jobs.Count) jobs, $(Get-FreeGB) GB free"
$failed = 0
foreach ($j in $jobs) {
    $cmd, $out = $j
    if (Test-Path $out) { Write-Summary "skip (done): $cmd"; continue }
    for ($try = 1; $try -le 2; $try++) {
        $waited = 0
        while ((Get-FreeGB) -lt 2 -and $waited -lt 15) {
            Write-Summary "low memory: $(Get-FreeGB) GB free, waiting before: $cmd"
            Start-Sleep 60
            $waited++
        }
        $t0 = Get-Date
        $text = cmd /c "$py -m src.osmpanels $cmd 2>&1" | Out-String
        $code = $LASTEXITCODE
        $mins = [math]::Round(((Get-Date) - $t0).TotalMinutes, 1)
        if (Test-Path $out) { Write-Summary "done in $mins min: $cmd"; break }
        if ($text -match "memory limit|capacity exceeded|MemoryError") { $why = "memory (Earth Engine or Python)" }
        elseif (-not $text.Trim()) { $why = "process ended with no output (killed?)" }
        else { $why = ($text -split "`n" | Where-Object { $_ -match "Error|Exception|SystemExit|need" } | Select-Object -Last 1) }
        Write-Summary "FAILED try $try after $mins min (exit $code, $(Get-FreeGB) GB free): $cmd :: $why"
        if ($try -eq 1) { Start-Sleep 120 } else { $failed++ }
    }
}
Write-Summary "end: $failed failed after retry"
[Win32.Power]::SetThreadExecutionState([uint32]"0x80000000") | Out-Null
