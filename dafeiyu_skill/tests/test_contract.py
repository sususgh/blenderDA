import json
import pathlib
import tempfile
import unittest
import zipfile

ROOT = pathlib.Path(__file__).resolve().parents[1]

class SkillContractTests(unittest.TestCase):
    def test_engine_lock(self):
        skill = (ROOT / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn("唯一生产引擎", skill)
        self.assertIn("BlenderDA", skill)
        self.assertIn("不得偷偷替换", skill)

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

    def test_launcher_refuses_external_engine_fallback(self):
        launcher = (ROOT / "scripts" / "engine_launcher.py").read_text(encoding="utf-8")
        self.assertIn('ROOT / "runtime" / key', launcher)
        self.assertNotIn("BLENDERDA_EXE", launcher)
        self.assertIn("no external engine will be substituted", launcher)

    def test_windows_launcher_uses_only_bundled_engine(self):\n        launcher = (ROOT / "scripts" / "engine_launcher.ps1").read_text(encoding="utf-8")\n        self.assertIn("runtime\\\\{0}\\\\blender.exe", launcher)\n        self.assertIn("no external engine will be substituted", launcher)\n        self.assertIn("--background --python", launcher)\n\n    def test_bundle_layout_is_relative_to_package_root(self):
        builder = (ROOT / "scripts" / "build_bundle.py").read_text(encoding="utf-8")
        self.assertIn('item.relative_to(stage).as_posix()', builder)
        self.assertIn('"engine_source_revision": args.source_revision', builder)
        self.assertIn('"runtime_inventory": inventory', builder)

if __name__ == "__main__":
    unittest.main()
