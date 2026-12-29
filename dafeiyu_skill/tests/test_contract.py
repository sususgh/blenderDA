import json
import pathlib
import unittest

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
        self.assertIn("--background --python", launcher)

    def test_bundle_builder_creates_single_root_with_bundled_runtime(self):\n        with tempfile.TemporaryDirectory() as temp:\n            temp_path = pathlib.Path(temp)\n            engine = temp_path / "engine"\n            engine.mkdir()\n            (engine / "blender.exe").write_bytes(b"test-runtime-placeholder")\n            archive = temp_path / "dafeiyu-test.zip"\n            builder = ROOT / "scripts" / "build_bundle.py"\n            subprocess.run([\n                sys.executable, str(builder),\n                "--engine-dir", str(engine),\n                "--output", str(archive),\n                "--platform", "windows-x64",\n                "--source-revision", "test-revision",\n            ], check=True, capture_output=True, text=True)\n            with zipfile.ZipFile(archive) as package:\n                names = set(package.namelist())\n                self.assertIn("runtime/windows-x64/blender.exe", names)\n                self.assertIn("scripts/engine_launcher.ps1", names)\n                self.assertIn("bundle-manifest.json", names)\n                self.assertFalse(any(name.startswith("dafeiyu-test_staging/") for name in names))\n                manifest = json.loads(package.read("bundle-manifest.json"))\n                self.assertTrue(manifest["engine_included"])\n                self.assertEqual(manifest["engine_source_revision"], "test-revision")\n\n    def test_bundle_layout_is_relative_to_package_root(self):
        builder = (ROOT / "scripts" / "build_bundle.py").read_text(encoding="utf-8")
        self.assertIn("item.relative_to(stage).as_posix()", builder)
        self.assertIn('"engine_source_revision": args.source_revision', builder)
        self.assertIn('"runtime_inventory": inventory', builder)


if __name__ == "__main__":
    unittest.main()
