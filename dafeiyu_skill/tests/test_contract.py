import json
import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]


class SkillContractTests(unittest.TestCase):
    def test_engine_lock(self):
        skill = (ROOT / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn("唯一生产引擎", skill)
        self.assertIn("BlenderDA", skill)

    def test_worker_uses_bpy(self):
        worker = (ROOT / "scripts" / "blenderda_worker.py").read_text(encoding="utf-8")
        self.assertIn("import bpy", worker)
        self.assertIn("bpy.ops.wm.save_as_mainfile", worker)
        self.assertIn("bpy.ops.render.render", worker)

    def test_character_pipeline_contract(self):
        pipeline = (ROOT / "scripts" / "character_pipeline.py").read_text(encoding="utf-8")
        for token in ("def build_character", "def animate_character", "Armature_Deform", "thigh.L", "forearm.R"):
            self.assertIn(token, pipeline)
        worker = (ROOT / "scripts" / "blenderda_worker.py").read_text(encoding="utf-8")
        self.assertIn("build_character", worker)
        self.assertIn("character_report", worker)

    def test_schema(self):
        schema = json.loads((ROOT / "schemas" / "scene-request.schema.json").read_text(encoding="utf-8"))
        self.assertEqual(schema["required"], ["project_name", "output_dir", "objects"])
        self.assertIn("animation", schema["properties"])
        self.assertIn("character", schema["properties"])
        self.assertIn("character_animation", schema["properties"])
        self.assertIn("exports", schema["properties"])


if __name__ == "__main__":
    unittest.main()
