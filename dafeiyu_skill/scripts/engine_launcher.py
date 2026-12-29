#!/usr/bin/env python3
"""Locate the bundled BlenderDA runtime and launch the Dafeiyu worker."""
import argparse, json, os, platform, subprocess, sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
def platform_key():
    system=platform.system().lower()
    machine=platform.machine().lower()
    if system=="windows": return "windows-x64" if machine in ("amd64","x86_64") else "windows-arm64"
    if system=="darwin": return "macos-arm64" if machine in ("arm64","aarch64") else "macos-x64"
    if system=="linux": return "linux-arm64" if machine in ("arm64","aarch64") else "linux-x64"
    raise RuntimeError("Unsupported operating system: "+system)

def find_engine(explicit=None):
    key=platform_key()
    candidates=[]
    if explicit: candidates.append(Path(explicit).expanduser())
    env=os.environ.get("BLENDERDA_EXE")
    if env: candidates.append(Path(env).expanduser())
    runtime=ROOT/"runtime"/key
    names=("blender.exe","blender") if key.startswith("windows") else ("blender","Blender.app/Contents/MacOS/Blender")
    candidates.extend(runtime/n for n in names)
    for p in candidates:
        if p.is_file(): return p.resolve()
    raise FileNotFoundError(
      "Bundled BlenderDA runtime missing for "+key+
      ". Rebuild the self-contained Skill bundle with the matching BlenderDA build."
    )

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--request",required=True)
    ap.add_argument("--engine",default=None)
    ap.add_argument("--background",action="store_true",default=True)
    args=ap.parse_args()
    engine=find_engine(args.engine)
    worker=ROOT/"scripts"/"blenderda_worker.py"
    request=Path(args.request).expanduser().resolve()
    if not worker.is_file() or not request.is_file(): raise FileNotFoundError("Worker or request JSON not found")
    cmd=[str(engine),"--background","--python",str(worker),"--","--request",str(request)]
    print(json.dumps({"engine":str(engine),"request":str(request),"platform":platform_key()},ensure_ascii=False))
    return subprocess.call(cmd,cwd=str(ROOT))
if __name__=="__main__": raise SystemExit(main())
