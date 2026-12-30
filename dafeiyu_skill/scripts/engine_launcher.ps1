param(
    [string]$Request,
    [switch]$Serve,
    [int]$Port = 8765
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
$server = Join-Path $PSScriptRoot "session_server.py"
if (!(Test-Path -LiteralPath $engine -PathType Leaf)) {
    throw "This Skill package is missing its bundled BlenderDA runtime for $platform. No external engine will be substituted."
}
if ($Serve) {
    if (!(Test-Path -LiteralPath $server -PathType Leaf)) {
        throw "Bundled Dafeiyu session server is missing: $server"
    }
    $env:DAFEIYU_PORT = [string]$Port
    $env:DAFEIYU_ENGINE = $engine
    $serverArg = '"' + $server + '"'
    $process = Start-Process -FilePath $engine -ArgumentList @("--background", "--python", $serverArg) -WorkingDirectory $skillRoot -PassThru
    Start-Sleep -Seconds 2
    Start-Process ("http://127.0.0.1:{0}/" -f $Port)
    Write-Host ("Dafeiyu workstation started: http://127.0.0.1:{0}/ (PID {1})" -f $Port, $process.Id)
    exit 0
}
if ([string]::IsNullOrWhiteSpace($Request)) {
    throw "Specify -Request <scene-request.json> or -Serve."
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
