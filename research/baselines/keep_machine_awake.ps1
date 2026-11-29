$ErrorActionPreference = 'Stop'
$lockPath = [System.IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..\..\experiments\baselines\baseline-reference-30x8640-v1\execution\.runner.lock'))
$statusPath = [System.IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..\..\experiments\baselines\baseline-reference-30x8640-v1\execution\keep_awake_status.json'))

Add-Type @'
using System.Runtime.InteropServices;
public static class CodexBaselinePowerRequest {
    [DllImport("kernel32.dll", SetLastError = true)]
    public static extern uint SetThreadExecutionState(uint executionState);
}
'@

$startedAt = [DateTimeOffset]::UtcNow
$continuousSystemRequired = [Convert]::ToUInt32('2147483649')
$continuousOnly = [Convert]::ToUInt32('2147483648')
$requestResult = [CodexBaselinePowerRequest]::SetThreadExecutionState($continuousSystemRequired)
if ($requestResult -eq 0) {
    throw "SetThreadExecutionState failed with Win32 error $([Runtime.InteropServices.Marshal]::GetLastWin32Error())"
}

$status = [ordered]@{
    status = 'holding_system_awake'
    started_at_utc = $startedAt.ToString('o')
    process_id = $PID
    runner_lock = $lockPath
    request = 'ES_CONTINUOUS | ES_SYSTEM_REQUIRED; display may still turn off'
}
try {
    $status | ConvertTo-Json -Depth 5 | Set-Content -LiteralPath $statusPath -Encoding UTF8
    while (Test-Path -LiteralPath $lockPath) {
        Start-Sleep -Seconds 30
    }
} finally {
    [void][CodexBaselinePowerRequest]::SetThreadExecutionState($continuousOnly)
    $status.status = 'released'
    $status.finished_at_utc = [DateTimeOffset]::UtcNow.ToString('o')
    $status | ConvertTo-Json -Depth 5 | Set-Content -LiteralPath $statusPath -Encoding UTF8
}
