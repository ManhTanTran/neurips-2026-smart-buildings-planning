$ErrorActionPreference = 'Stop'

$repoRoot = (Resolve-Path (Join-Path $PSScriptRoot '..\..')).Path
$starterRoot = Join-Path $repoRoot 'starter-kit'
$expectedCommit = '1fb75606d12e016463fbc63de704967c5b2bf9d5'
$overlayRoot = Join-Path $PSScriptRoot 'starter-kit-overlay\smart_buildings\baselines'
$targetRoot = Join-Path $starterRoot 'smart_buildings\baselines'

if (-not (Test-Path -LiteralPath (Join-Path $starterRoot '.git'))) {
    throw "Starter kit checkout not found at '$starterRoot'. Clone it at $expectedCommit first."
}

$actualCommit = (& git -C $starterRoot rev-parse HEAD).Trim()
if ($LASTEXITCODE -ne 0 -or $actualCommit -ne $expectedCommit) {
    throw "Starter kit HEAD is '$actualCommit'; expected audited commit '$expectedCommit'."
}

if (-not (Test-Path -LiteralPath $targetRoot)) {
    throw "Starter-kit baseline directory not found at '$targetRoot'."
}

$files = @(
    'policy_features.py',
    'hybrid_policy.py',
    'policy_features_test.py',
    'hybrid_policy_test.py'
)

foreach ($name in $files) {
    $source = Join-Path $overlayRoot $name
    $destination = Join-Path $targetRoot $name
    if (-not (Test-Path -LiteralPath $source)) {
        throw "Overlay file not found: '$source'."
    }

    if (Test-Path -LiteralPath $destination) {
        $sourceHash = (Get-FileHash -LiteralPath $source -Algorithm SHA256).Hash
        $destinationHash = (Get-FileHash -LiteralPath $destination -Algorithm SHA256).Hash
        if ($sourceHash -ne $destinationHash) {
            throw "Refusing to overwrite differing destination '$destination'. Compare it with '$source' manually."
        }
        Write-Output "Already present and identical: $name"
        continue
    }

    Copy-Item -LiteralPath $source -Destination $destination
    Write-Output "Installed overlay file: $name"
}
