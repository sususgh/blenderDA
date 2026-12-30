import pathlib
import tomllib
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
ADDON = ROOT / "blenderda_addon"


class NativeAddonContractTests(unittest.TestCase):
    def test_extension_manifest(self):
        manifest = tomllib.loads((ADDON / "blender_manifest.toml").read_text(encoding="utf-8"))
        self.assertEqual(manifest["id"], "dafeiyu_ai_modeling")
        self.assertEqual(manifest["type"], "add-on")
        self.assertEqual(manifest["blender_version_min"], "4.5.0")

    def test_addon_registers_native_viewport_panel(self):
        source = (ADDON / "__init__.py").read_text(encoding="utf-8")
        for token in (
            'bl_space_type = "VIEW_3D"',
            'bl_region_type = "UI"',
            'bl_category = "大肥鱼"',
            'bpy.ops.object.mode_set(mode="SCULPT")',
            'bpy.ops.wm.tool_set_by_id',
            "use_symmetry_x",
            "def register():",
            "def unregister():",
        ):
            self.assertIn(token, source)

    def test_no_fake_html_viewport_claim(self):
        readme = (ADDON / "README.md").read_text(encoding="utf-8")
        self.assertIn("真实 3D View Sidebar", readme)
        self.assertIn("尚未实现", readme)


if __name__ == "__main__":
    unittest.main()
