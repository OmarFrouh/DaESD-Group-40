param(
    [Parameter(Mandatory = $true)]
    [ValidateSet('install', 'start', 'status', 'stop')]
    [string]$Action,
    [string]$Archive,
    [int]$Port = 18084
)
$ErrorActionPreference = 'Stop'
$demo = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '..')).Path
$install = Join-Path $demo '.local\c8run'
if ($Action -eq 'install') {
    if (-not $Archive) { throw 'Pass -Archive with the Camunda 8 Run 8.10.9 Windows ZIP path.' }
    if (Test-Path -LiteralPath $install) { throw "Installation already exists at $install." }
    Expand-Archive -LiteralPath $Archive -DestinationPath $install
    exit 0
}
if ($Action -eq 'status') {
    $topology = Invoke-RestMethod -Uri "http://127.0.0.1:$Port/v2/topology" -Headers @{
        Authorization = 'Basic ' + [Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes('demo:demo'))
    }
    $topology | ConvertTo-Json -Depth 8
    exit 0
}
$binaries = @(Get-ChildItem -LiteralPath $install -Filter 'c8run.exe' -File -Recurse)
if ($binaries.Count -ne 1) { throw 'Install the Camunda 8 Run Windows ZIP first.' }
# Keep the literal NTFS short working directory when launching the bundled JVM.
$fs = New-Object -ComObject Scripting.FileSystemObject
$binary = $fs.GetFile($binaries[0].FullName).ShortPath
$working = [IO.Path]::GetDirectoryName($binary)
if ($working.Contains(' ')) { throw 'Use a path without spaces when NTFS short names are disabled.' }
foreach ($child in @('secrets','log','camunda-data')) {
    [IO.Directory]::CreateDirectory([IO.Path]::Combine($working,$child)) | Out-Null
}
$env:C8RUN_SECRETS_DIR = [IO.Path]::Combine($working,'secrets')
$arguments = $Action
if ($Action -eq 'start') {
    Copy-Item -LiteralPath (Join-Path $demo 'runtime\camunda-local.yaml') -Destination (Join-Path $working 'practice.yaml')
    $arguments = "start --no-browser --disable-connectors --port $Port --config practice.yaml"
}
$process = New-Object System.Diagnostics.ProcessStartInfo
$process.FileName = $binary
$process.Arguments = $arguments
$process.WorkingDirectory = $working
$process.UseShellExecute = $false
$childProcess = [System.Diagnostics.Process]::Start($process)
$childProcess.WaitForExit()
exit $childProcess.ExitCode
