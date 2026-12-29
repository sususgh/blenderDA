#!/usr/bin/env python3
"""Assemble a self-contained Skill bundle with a user-built BlenderDA runtime."""
import argparse, json, platform, shutil, zipfile
from pathlib import Path

def key():
    s=platform.system().lower(); m=platform.machine().lower()
    if s=="windows": return "windows-x64" if m in ("amd64","x86_64") else "windows-arm64"
    if s=="darwin": return "macos-arm64" if m in ("arm64","aarch64") else "macos-x64"
    if s=="linux": return "linux-arm64" if m in ("arm64","aarch64") else "linux-x64"
    raise RuntimeError("Unsupported host OS: "+s)

def main():
    p=argparse.ArgumentParser(description="Package Dafeiyu Skill and BlenderDA runtime")
    p.add_argument("--engine-dir",required=True,help="Directory containing the built BlenderDA executable and its runtime files")
    p.add_argument("--output",required=True,help="Output .zip file")
    p.add_argument("--platform",default=key(),help="Target runtime folder, e.g. windows-x64")
    a=p.parse_args()
    repo=Path(__file__).resolve().parents[2]
    skill=repo/"dafeiyu_skill"
    engine=Path(a.engine_dir).expanduser().resolve()
    exe_names=("blender.exe","blender")
    if not any((engine/n).is_file() for n in exe_names):
        raise SystemExit("Engine directory must contain blender.exe (Windows) or blender executable.")
    out=Path(a.output).expanduser().resolve()
    stage=out.parent/(out.stem+"_staging")
    if stage.exists(): shutil.rmtree(stage)
    shutil.copytree(skill,stage,ignore=shutil.ignore_patterns("__pycache__","*.pyc","tests"))
    runtime=stage/"runtime"/a.platform
    shutil.copytree(engine,runtime)
    manifest={
      "package":"dafeiyu-blenderda-3d-skill",
      "engine":"BlenderDA built from sususgh/blenderDA",
      "engine_platform":a.platform,
      "engine_included":True,
      "launcher":"scripts/engine_launcher.py",
      "worker":"scripts/blenderda_worker.py",
      "license_notice":"See THIRD_PARTY_NOTICES.md; include the corresponding BlenderDA source and build scripts when redistributing binaries."
    }
    (stage/"bundle-manifest.json").write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding="utf-8")
    notices="""BlenderDA is built from the Blender source tree in https://github.com/sususgh/blenderDA.\nThe upstream repository states GNU GPL licensing; verify the exact license for the selected revision and every bundled third-party component before redistribution.\nWhen distributing a binary bundle, provide the complete corresponding source and installation/build scripts as required by the applicable GPL version. Preserve upstream copyright and license notices.\n"""
    (stage/"THIRD_PARTY_NOTICES.md").write_text(notices,encoding="utf-8")
    out.parent.mkdir(parents=True,exist_ok=True)
    with zipfile.ZipFile(out,"w",zipfile.ZIP_DEFLATED,compresslevel=6) as z:
      for f in stage.rglob("*"):
        if f.is_file(): z.write(f,f.relative_to(stage.parent))
    shutil.rmtree(stage)
    print(json.dumps({"bundle":str(out),"platform":a.platform,"engine_included":True},ensure_ascii=False))
if __name__=="__main__": main()
