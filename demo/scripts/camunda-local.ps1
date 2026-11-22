param(
    [Parameter(Mandatory = $true)]
    [ValidateSet('install', 'start', 'status', 'stop')]
    [string]$Action
)
$ErrorActionPreference = 'Stop'
$projectRoot = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '..')).Path
$cachePath = Join-Path $projectRoot '.local\c8run'
$secretsPath = Join-Path $projectRoot '.local\c8run-secrets'
foreach ($directory in @($cachePath, $secretsPath)) {
    if (-not (Test-Path -LiteralPath $directory)) { New-Item -ItemType Directory -Path $directory | Out-Null }
}
# C8 Run 8.10.9 double-quotes JAVACMD in its Windows launcher. NTFS short
# paths avoid the reproducible batch parse failure when a parent has spaces.
# Files stay in the repository; no drive mapping or global settings change.
$fileSystem = New-Object -ComObject Scripting.FileSystemObject
$env:C8RUN_CACHE_DIR = $fileSystem.GetFolder($cachePath).ShortPath
$env:C8RUN_SECRETS_DIR = $fileSystem.GetFolder($secretsPath).ShortPath
if ($env:C8RUN_CACHE_DIR.Contains(' ') -or $env:C8RUN_SECRETS_DIR.Contains(' ')) {
    throw 'Camunda 8 Run 8.10.9 requires a space-free launch path. NTFS short paths are unavailable for this checkout.'
}
$cli = Get-Command 'c8ctl.cmd' -ErrorAction Stop
if ($Action -eq 'install') {
    & $cli.Source cluster install 8.10.9
    exit $LASTEXITCODE
}
if ($Action -eq 'status') {
    Push-Location $projectRoot
    try { & node --env-file-if-exists=.env dist/b/workers/doctor.js }
    finally { Pop-Location }
    exit $LASTEXITCODE
}
$distribution = Join-Path $env:C8RUN_CACHE_DIR 'c8run-8.10.9'
$binaries = @(Get-ChildItem -LiteralPath $distribution -Filter 'c8run.exe' -File -Recurse)
if ($binaries.Count -ne 1) { throw 'Run npm run camunda:install to install the pinned runtime.' }
$binaryPath = $fileSystem.GetFile($binaries[0].FullName).ShortPath
$configDirectory = $fileSystem.GetFolder((Join-Path $projectRoot 'runtime')).ShortPath
# c8ctl 4.3.0 drops --config and --no-browser on cluster start. Invoke the
# installed c8run binary directly so these flags reach the runtime unchanged.
& node (Join-Path $PSScriptRoot 'run-camunda.mjs') $binaryPath $Action $configDirectory
exit $LASTEXITCODE
