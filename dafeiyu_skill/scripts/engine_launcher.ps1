param(
    [Parameter(Mandatory = $true)]
    [string]$Request
)

$ErrorActionPreference = "Stop"
$skillRoot = Split-Path -Parent $PSScriptRoot
$architecture = $env:PROCESSOR_ARCHITECTURE
if ($env:PROCESSOR_ARCHITEW6432) {
    $architecture = $env:PROCESSOR_ARCHITEW6432
}

switch ($architecture.ToUpperInvariant()) {
    "AMD64" { $platform = "windows-x64" }
    "ARM64" { $platform = "windows-arm64" }
    default { throw "Unsupported Windows CPU architecture: $architecture" }
}

$engine = Join-Path $skillRoot ("runtime\{0}\blender.exe" -f $platform)
$worker = Join-Path $PSScriptRoot "blenderda_worker.py"
if (!(Test-Path -LiteralPath $engine -PathType Leaf)) {
    throw "This Skill package is missing its bundled BlenderDA runtime for $platform. No external engine will be substituted."
}
if (!(Test-Path -LiteralPath $worker -PathType Leaf)) {
    throw "Bundled BlenderDA worker is missing: $worker"
}
$requestPath = (Resolve-Path -LiteralPath $Request -ErrorAction Stop).Path
Push-Location $skillRoot
try {
    & $engine --background --python $worker -- --request $requestPath
    if ($LASTEXITCODE -ne 0) {
        throw "BlenderDA worker failed with exit code $LASTEXITCODE"
    }
}
finally {
    Pop-Location
}
