import json
import pathlib
import subprocess
import sys
import tempfile
import unittest
import zipfile

ROOT = pathlib.Path(__file__).resolve().parents[1]


class SkillContractTests(unittest.TestCase):
    def test_engine_lock(self):
        skill = (ROOT / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn("唯一生产引擎", skill)
        self.assertIn("BlenderDA", skill)
        self.assertIn("不偷偷替换", skill)

    def test_worker_uses_bpy(self):
        worker = (ROOT / "scripts" / "blenderda_worker.py").read_text(encoding="utf-8")
        self.assertIn("import bpy", worker)
        self.assertIn("bpy.ops.wm.save_as_mainfile", worker)
        self.assertIn("bpy.ops.render.render", worker)

    def test_character_pipeline_contract(self):
        pipeline = (ROOT / "scripts" / "character_pipeline.py").read_text(encoding="utf-8")
        for token in ("def build_character", "def animate_character", "Armature_Deform", "thigh.L", "forearm.R"):
            self.assertIn(token, pipeline)
        for detail in ("NoseBridge", "NoseTip", "Mouth", "Finger_%s_%d", "ShoeSole_", "SockCuff_"):
            self.assertIn(detail, pipeline)

    def test_schema(self):
        schema = json.loads((ROOT / "schemas" / "scene-request.schema.json").read_text(encoding="utf-8"))
        self.assertEqual(schema["required"], ["project_name", "output_dir", "objects"])
        for key in ("animation", "character", "character_animation", "exports"):
            self.assertIn(key, schema["properties"])

    def test_python_launcher_refuses_external_engine_fallback(self):
        launcher = (ROOT / "scripts" / "engine_launcher.py").read_text(encoding="utf-8")
        self.assertIn('ROOT / "runtime" / key', launcher)
        self.assertNotIn("BLENDERDA_EXE", launcher)
        self.assertIn("no external engine will be substituted", launcher)

    def test_windows_launcher_uses_only_bundled_engine(self):
        launcher = (ROOT / "scripts" / "engine_launcher.ps1").read_text(encoding="utf-8")
        self.assertIn(r"runtime\{0}\blender.exe", launcher)
        self.assertIn("no external engine will be substituted", launcher.lower())
        self.assertIn('"--background"', launcher)
        self.assertIn('"--python"', launcher)

    def test_local_bridge_and_workstation_ui_contract(self):
        bridge = (ROOT / "scripts" / "session_server.py").read_text(encoding="utf-8")
        ui = (ROOT / "workstation" / "index.html").read_text(encoding="utf-8")
        self.assertIn("ThreadingHTTPServer((HOST, PORT)", bridge)
        self.assertIn("/api/tasks", bridge)
        self.assertIn("/api/health", bridge)
        self.assertIn('parts[3] == "preview"', bridge)
        self.assertIn("fetch('/api/tasks'", ui)
        self.assertIn("大肥鱼 AI 3D 工作站", ui)

    def test_native_addon_registers_real_sculpt_tools(self):
        addon = (ROOT / "blenderda_addon" / "__init__.py").read_text(encoding="utf-8")
        for token in ("bpy.types.Panel", 'bl_space_type = "VIEW_3D"',
                      "bpy.ops.object.mode_set(mode=\"SCULPT\")",
                      "builtin_brush.Draw", "use_symmetry_x"):
            self.assertIn(token, addon)

    def test_native_addon_consumes_allow_listed_dsh_commands(self):
        addon = (ROOT / "blenderda_addon" / "__init__.py").read_text(encoding="utf-8")
        bridge = (ROOT / "scripts" / "session_server.py").read_text(encoding="utf-8")
        for token in ("_poll_bridge_commands", "CREATE_PRIMITIVE", "SET_TRANSFORM",
                      "ENTER_SCULPT", "SAVE_PROJECT", "bpy.app.timers.register"):
            self.assertIn(token, addon)
        for token in ("/api/viewport/commands", "/api/viewport/status",
                      "UI_COMMANDS", "OUTBOX"):
            self.assertIn(token, bridge)

    def test_windows_launcher_supports_workstation_mode(self):
        launcher = (ROOT / "scripts" / "engine_launcher.ps1").read_text(encoding="utf-8")
        self.assertIn("[switch]$Serve", launcher)
        self.assertIn("[switch]$Interactive", launcher)
        self.assertIn("launch_native_ui.py", launcher)
        self.assertIn("session_server.py", launcher)
        self.assertIn("127.0.0.1", launcher)

    def test_bundle_builder_creates_single_root_with_bundled_runtime(self):
        with tempfile.TemporaryDirectory() as temp:
            temp_path = pathlib.Path(temp)
            engine = temp_path / "engine"
            engine.mkdir()
            (engine / "blender.exe").write_bytes(b"test-runtime-placeholder")
            archive = temp_path / "dafeiyu-test.zip"
            builder = ROOT / "scripts" / "build_bundle.py"
            subprocess.run(
                [
                    sys.executable,
                    str(builder),
                    "--engine-dir",
                    str(engine),
                    "--output",
                    str(archive),
                    "--platform",
                    "windows-x64",
                    "--source-revision",
                    "test-revision",
                ],
                check=True,
                capture_output=True,
                text=True,
            )
            with zipfile.ZipFile(archive) as package:
                names = set(package.namelist())
                self.assertIn("runtime/windows-x64/blender.exe", names)
                self.assertIn("scripts/engine_launcher.ps1", names)
                self.assertIn("scripts/launch_native_ui.py", names)
                self.assertIn("blenderda_addon/__init__.py", names)
                self.assertIn("bundle-manifest.json", names)
                self.assertFalse(any(name.startswith("dafeiyu-test_staging/") for name in names))
                manifest = json.loads(package.read("bundle-manifest.json"))
                self.assertTrue(manifest["engine_included"])
                self.assertEqual(manifest["engine_source_revision"], "test-revision")

    def test_bundle_layout_is_relative_to_package_root(self):
        builder = (ROOT / "scripts" / "build_bundle.py").read_text(encoding="utf-8")
        self.assertIn("item.relative_to(stage).as_posix()", builder)
        self.assertIn('"engine_source_revision": args.source_revision', builder)
        self.assertIn('"runtime_inventory": inventory', builder)


if __name__ == "__main__":
    unittest.main()
