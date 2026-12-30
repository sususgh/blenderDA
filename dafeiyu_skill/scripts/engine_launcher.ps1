param(
    [string]$Request,
    [switch]$Serve,
    [switch]$Interactive,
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
$nativeUiBootstrap = Join-Path $PSScriptRoot "launch_native_ui.py"
if (!(Test-Path -LiteralPath $engine -PathType Leaf)) {
    throw "This Skill package is missing its bundled BlenderDA runtime for $platform. No external engine will be substituted."
}
if ($Interactive) {
    if (!(Test-Path -LiteralPath $nativeUiBootstrap -PathType Leaf)) {
        throw "Native BlenderDA UI bootstrap is missing: $nativeUiBootstrap"
    }
    $bootstrapArg = '"' + $nativeUiBootstrap + '"'
    $process = Start-Process -FilePath $engine -ArgumentList @("--python", $bootstrapArg) -WorkingDirectory $skillRoot -PassThru
    Write-Host ("Dafeiyu native BlenderDA UI started (PID {0}). Open the 大肥鱼 tab in the 3D View sidebar." -f $process.Id)
    exit 0
}
if ($Serve) {
    if (!(Test-Path -LiteralPath $server -PathType Leaf)) {
        throw "Bundled Dafeiyu session server is missing: $server"
    }
    $env:DAFEIYU_PORT = [string]$Port
    $env:DAFEIYU_ENGINE = $engine
    $bridgeDir = Join-Path $skillRoot "workspace\bridge"
    New-Item -ItemType Directory -Force -Path $bridgeDir | Out-Null
    $env:DAFEIYU_BRIDGE_DIR = $bridgeDir

    # Keep the local HTTP/DSH bridge headless; all modeling happens in the
    # separate interactive BlenderDA process below.
    $serverArg = '"' + $server + '"'
    $serverProcess = Start-Process -FilePath $engine -ArgumentList @("--background", "--python", $serverArg) -WorkingDirectory $skillRoot -PassThru
    Start-Sleep -Seconds 2

    if (!(Test-Path -LiteralPath $nativeUiBootstrap -PathType Leaf)) {
        throw "Native BlenderDA UI bootstrap is missing: $nativeUiBootstrap"
    }
    $uiArg = '"' + $nativeUiBootstrap + '"'
    $uiProcess = Start-Process -FilePath $engine -ArgumentList @("--python", $uiArg) -WorkingDirectory $skillRoot -PassThru
    Start-Sleep -Seconds 3

    Write-Host ("Dafeiyu native BlenderDA workstation started. UI PID: {0}; local bridge PID: {1}; API: http://127.0.0.1:{2}/api/health" -f $uiProcess.Id, $serverProcess.Id, $Port)
    Write-Host "The actual BlenderDA window is the modeling UI; the local API is for DSH command integration."
    exit 0
}
if ([string]::IsNullOrWhiteSpace($Request)) {
    throw "Specify -Interactive, -Request <scene-request.json>, or -Serve."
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
