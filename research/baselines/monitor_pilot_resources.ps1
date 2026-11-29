param(
    [Parameter(Mandatory = $true)]
    [string]$LabeledProcess
)

$ErrorActionPreference = 'Stop'
$outputPath = Join-Path $PSScriptRoot '..\..\experiments\baselines\baseline-reference-30x8640-v1-pilot\execution\process-resource-samples.csv'
$outputPath = [System.IO.Path]::GetFullPath($outputPath)
$entries = @{}
foreach ($item in $LabeledProcess.Split(',')) {
    $parts = $item.Split('=', 2)
    if ($parts.Count -ne 2) { throw "Expected label=pid, got: $item" }
    $entries[$parts[0]] = [int]$parts[1]
}

$headers = @('time_utc', 'elapsed_seconds', 'free_physical_bytes', 'total_physical_bytes')
foreach ($label in $entries.Keys) {
    $headers += @("${label}_pid", "${label}_cpu_seconds", "${label}_working_set_bytes", "${label}_peak_working_set_bytes")
}
Set-Content -LiteralPath $outputPath -Value ($headers -join ',') -Encoding UTF8
$monitorStart = [DateTimeOffset]::UtcNow
$lastSample = @{}

do {
    $now = [DateTimeOffset]::UtcNow
    $os = Get-CimInstance Win32_OperatingSystem
    $row = [ordered]@{
        time_utc = $now.ToString('o')
        elapsed_seconds = [math]::Round(($now - $monitorStart).TotalSeconds, 1)
        free_physical_bytes = [long]$os.FreePhysicalMemory * 1KB
        total_physical_bytes = [long]$os.TotalVisibleMemorySize * 1KB
    }
    $alive = $false
    foreach ($label in $entries.Keys) {
        $processId = $entries[$label]
        $process = Get-Process -Id $processId -ErrorAction SilentlyContinue
        if ($process) {
            $alive = $true
            $sample = [ordered]@{
                pid = $processId
                cpu_seconds = if ($null -ne $process.CPU) { [math]::Round($process.CPU, 3) } else { '' }
                working_set_bytes = [long]$process.WorkingSet64
                peak_working_set_bytes = [long]$process.PeakWorkingSet64
            }
            $lastSample[$label] = $sample
        } elseif ($lastSample.ContainsKey($label)) {
            $sample = $lastSample[$label]
        } else {
            $sample = [ordered]@{ pid = $processId; cpu_seconds = ''; working_set_bytes = ''; peak_working_set_bytes = '' }
        }
        $row["${label}_pid"] = $sample.pid
        $row["${label}_cpu_seconds"] = $sample.cpu_seconds
        $row["${label}_working_set_bytes"] = $sample.working_set_bytes
        $row["${label}_peak_working_set_bytes"] = $sample.peak_working_set_bytes
    }
    $csvRow = ($headers | ForEach-Object {
        $value = $row[$_]
        if ($null -eq $value) { '' } else { [string]$value }
    }) -join ','
    Add-Content -LiteralPath $outputPath -Value $csvRow -Encoding UTF8
    if ($alive) { Start-Sleep -Seconds 10 }
} while ($alive)
