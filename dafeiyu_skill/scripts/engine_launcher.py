#!/usr/bin/env python3
"""Launch only the BlenderDA runtime bundled with this Skill."""
import argparse
import json
import os
import platform
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SUPPORTED = {
    ("windows", "amd64"): "windows-x64",
    ("windows", "x86_64"): "windows-x64",
    ("windows", "arm64"): "windows-arm64",
    ("windows", "aarch64"): "windows-arm64",
    ("linux", "x86_64"): "linux-x64",
    ("linux", "amd64"): "linux-x64",
    ("linux", "aarch64"): "linux-arm64",
    ("linux", "arm64"): "linux-arm64",
    ("darwin", "arm64"): "macos-arm64",
    ("darwin", "aarch64"): "macos-arm64",
    ("darwin", "x86_64"): "macos-x64",
}
def platform_key():
    key = SUPPORTED.get((platform.system().lower(), platform.machine().lower()))
    if not key:
        raise RuntimeError("Unsupported OS/CPU architecture: %s/%s" %
                           (platform.system(), platform.machine()))
    return key

def find_engine():
    key = platform_key()
    runtime = ROOT / "runtime" / key
    names = ("blender.exe",) if key.startswith("windows") else (("Blender.app/Contents/MacOS/Blender", "blender") if key.startswith("macos") else ("blender",))
    for name in names:
        candidate = runtime / name
        if candidate.is_file():
            return candidate.resolve()
    raise FileNotFoundError(
        "This Skill package does not contain its BlenderDA engine for %s. "
        "Install the matching self-contained package; no external engine will be substituted." % key
    )

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--request", required=True)
    args = parser.parse_args()
    engine = find_engine()
    worker = ROOT / "scripts" / "blenderda_worker.py"
    request = Path(args.request).expanduser().resolve()
    if not worker.is_file():
        raise FileNotFoundError("Bundled worker script is missing: %s" % worker)
    if not request.is_file():
        raise FileNotFoundError("Request JSON does not exist: %s" % request)
    command = [str(engine), "--background", "--python", str(worker),
               "--", "--request", str(request)]
    print(json.dumps({"engine": str(engine), "platform": platform_key(),
                      "request": str(request)}, ensure_ascii=False))
    return subprocess.call(command, cwd=str(ROOT))

if __name__ == "__main__":
    raise SystemExit(main())
