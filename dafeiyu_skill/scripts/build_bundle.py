#!/usr/bin/env python3
"""Build a clean, self-contained Dafeiyu Skill ZIP with BlenderDA runtime."""
import argparse
import hashlib
import json
import platform
import shutil
import tempfile
import zipfile
from pathlib import Path

PLATFORMS = {
    "windows-x64": ("blender.exe",),
    "windows-arm64": ("blender.exe",),
    "linux-x64": ("blender",),
    "linux-arm64": ("blender",),
    "macos-x64": ("Blender.app/Contents/MacOS/Blender", "blender"),
    "macos-arm64": ("Blender.app/Contents/MacOS/Blender", "blender"),
}
def host_platform():
    system = platform.system().lower()
    machine = platform.machine().lower()
    table = {
        ("windows", "amd64"): "windows-x64", ("windows", "x86_64"): "windows-x64",
        ("windows", "arm64"): "windows-arm64", ("windows", "aarch64"): "windows-arm64",
        ("linux", "x86_64"): "linux-x64", ("linux", "amd64"): "linux-x64",
        ("linux", "aarch64"): "linux-arm64", ("linux", "arm64"): "linux-arm64",
        ("darwin", "x86_64"): "macos-x64", ("darwin", "arm64"): "macos-arm64",
        ("darwin", "aarch64"): "macos-arm64",
    }
    try:
        return table[(system, machine)]
    except KeyError:
        raise RuntimeError("Unsupported build host: %s/%s" % (system, machine))

def sha256(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--engine-dir", required=True,
                        help="Complete BlenderDA build output directory, including runtime libraries")
    parser.add_argument("--output", required=True, help="Destination ZIP")
    parser.add_argument("--platform", default=host_platform(), choices=sorted(PLATFORMS))
    parser.add_argument("--source-revision", required=True,
                        help="Exact Git commit SHA of the BlenderDA source used for this binary")
    parser.add_argument("--source-url", default="https://github.com/sususgh/blenderDA")
    args = parser.parse_args()

    repo = Path(__file__).resolve().parents[2]
    skill = repo / "dafeiyu_skill"
    engine = Path(args.engine_dir).expanduser().resolve()
    if not engine.is_dir():
        parser.error("--engine-dir must be an existing directory")
    executable = next((engine / n for n in PLATFORMS[args.platform]
                       if (engine / n).is_file()), None)
    if executable is None:
        parser.error("No platform executable found in engine directory for " + args.platform)
    if not (skill / "SKILL.md").is_file() or not (skill / "scripts" / "blenderda_worker.py").is_file():
        parser.error("Skill source tree is incomplete")

    output = Path(args.output).expanduser().resolve()
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="dafeiyu-bundle-") as temp:
        stage = Path(temp) / "package"
        shutil.copytree(skill, stage,
                        ignore=shutil.ignore_patterns("__pycache__", "*.pyc", "tests", "runtime"))
        runtime = stage / "runtime" / args.platform
        shutil.copytree(engine, runtime)
        bundled_exe = runtime / executable.name
        inventory = []
        for item in sorted(runtime.rglob("*")):
            if item.is_file():
                inventory.append({"path": item.relative_to(stage).as_posix(),
                                  "size": item.stat().st_size,
                                  "sha256": sha256(item)})
        manifest = {
            "package": "dafeiyu-blenderda-3d-skill",
            "version": "0.2.0-dev",
            "engine": "BlenderDA",
            "engine_source": args.source_url,
            "engine_source_revision": args.source_revision,
            "engine_platform": args.platform,
            "engine_included": True,
            "engine_executable": bundled_exe.relative_to(stage).as_posix(),
            "engine_executable_sha256": sha256(bundled_exe),
            "runtime_inventory": inventory,
            "launcher": "scripts/engine_launcher.ps1" if args.platform.startswith("windows-") else "scripts/engine_launcher.py",
            "worker": "scripts/blenderda_worker.py",
            "native_addon": "blenderda_addon",
            "native_ui_bootstrap": "scripts/launch_native_ui.py"
        }
        (stage / "bundle-manifest.json").write_text(
            json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        notices = (
            "BlenderDA source: %s\nSource revision: %s\n\n"
            "This package includes a BlenderDA executable and runtime files. "
            "Before redistribution, verify the exact license and notices for this source "
            "revision and every bundled third-party component. Include the complete "
            "corresponding source and required build/install scripts under the applicable "
            "license terms. The repository currently contains inconsistent license indicators; "
            "do not publish a binary release until that discrepancy is resolved.\n"
        ) % (args.source_url, args.source_revision)
        (stage / "THIRD_PARTY_NOTICES.md").write_text(notices, encoding="utf-8")
        with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
            for item in sorted(stage.rglob("*")):
                if item.is_file():
                    archive.write(item, item.relative_to(stage).as_posix())
    print(json.dumps({"bundle": str(output), "platform": args.platform,
                      "engine_included": True, "engine_files": len(inventory),
                      "engine_sha256": manifest["engine_executable_sha256"]},
                     ensure_ascii=False))

if __name__ == "__main__":
    main()
