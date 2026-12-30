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

    def test_session_server_validates_native_sculpt_commands(self):
        import importlib.util
        server_path = ROOT / "scripts" / "session_server.py"
        spec = importlib.util.spec_from_file_location("dafeiyu_session_server", server_path)
        server = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(server)
        command, payload = server.validate_ui_command({
            "command": "SET_SCULPT_BRUSH_SETTINGS",
            "payload": {"size": 72, "strength": 0.35},
        })
        self.assertEqual(command, "SET_SCULPT_BRUSH_SETTINGS")
        self.assertEqual(payload, {"size": 72, "strength": 0.35})
        with self.assertRaises(ValueError):
            server.validate_ui_command({
                "command": "CREATE_PRIMITIVE",
                "payload": {"primitive": "RUN_ARBITRARY_CODE"},
            })
        with self.assertRaises(ValueError):
            server.validate_ui_command({
                "command": "SET_SCULPT_BRUSH_SETTINGS",
                "payload": {"strength": 9},
            })

    def test_native_sculpt_stroke_validation(self):
        import importlib.util
        server_path = ROOT / "scripts" / "session_server.py"
        spec = importlib.util.spec_from_file_location("dafeiyu_session_server_stroke", server_path)
        server = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(server)
        command, payload = server.validate_ui_command({
            "command": "SCULPT_STROKE",
            "payload": {"points": [{"x": 0.2, "y": 0.4}, {"x": 0.8, "y": 0.6, "pressure": 0.7}], "size": 64},
        })
        self.assertEqual(command, "SCULPT_STROKE")
        self.assertEqual(len(payload["points"]), 2)
        with self.assertRaises(ValueError):
            server.validate_ui_command({"command": "SCULPT_STROKE", "payload": {"points": [{"x": 2, "y": 0}, {"x": 0, "y": 1}]}})
        with self.assertRaises(ValueError):
            server.validate_ui_command({"command": "SCULPT_STROKE", "payload": {"points": [{"x": 0, "y": 0}]}})

    def test_native_sculpt_stroke_uses_viewport_location_override(self):
        source = (ADDON / "__init__.py").read_text(encoding="utf-8")
        self.assertIn("bpy.ops.sculpt.brush_stroke(", source)
        self.assertIn("override_location=True", source)
        self.assertIn("ignore_background_click=True", source)

    def test_interactive_mode_starts_server_and_native_ui(self):
        launcher = (ROOT / "scripts" / "engine_launcher.ps1").read_text(encoding="utf-8")
        self.assertIn("if ($Interactive -or $Serve)", launcher)
        self.assertIn("session_server.py", launcher)
        self.assertIn("launch_native_ui.py", launcher)

    def test_native_sculpt_controls_and_live_state(self):
        source = (ADDON / "__init__.py").read_text(encoding="utf-8")
        for token in (
            'if kind == "SET_SCULPT_BRUSH":',
            'if kind == "SET_SCULPT_SYMMETRY":',
            'if kind == "SET_SCULPT_BRUSH_SETTINGS":',
            'bpy.context.temp_override(**override',
            '"brush_size": int(bpy.context.tool_settings.sculpt.brush.size)',
            '"brush_strength": float(bpy.context.tool_settings.sculpt.brush.strength)',
            '"symmetry_x": bool(bpy.context.tool_settings.sculpt.use_symmetry_x)',
        ):
            self.assertIn(token, source)

    def test_skill_documents_real_ui_limits(self):
        skill = (ROOT / "SKILL.md").read_text(encoding="utf-8")
        for token in (
            "SET_SCULPT_BRUSH",
            "SET_SCULPT_SYMMETRY",
            "SET_SCULPT_BRUSH_SETTINGS",
            "真实屏幕鼠标/键盘笔迹闭环",
            "Windows 实机验收",
        ):
            self.assertIn(token, skill)

    def test_visible_os_mouse_keyboard_driver_is_scoped_to_blenderda(self):
        driver = (ROOT / "scripts" / "desktop_input.py").read_text(encoding="utf-8")
        server = (ROOT / "scripts" / "session_server.py").read_text(encoding="utf-8")
        addon = (ADDON / "__init__.py").read_text(encoding="utf-8")
        for token in ("SendInput", "SetCursorPos", "GetForegroundWindow",
                      "visible_os_input", "normalized to 0..1"):
            self.assertIn(token, driver)
        for token in ('"/api/desktop/input"', "execute_visible_input",
                      "allowed_types", "BlenderDA process id is unavailable"):
            self.assertIn(token, server)
        self.assertIn('"pid": os.getpid()', addon)

    def test_no_fake_html_viewport_claim(self):
        readme = (ADDON / "README.md").read_text(encoding="utf-8")
        self.assertIn("真实 3D 视图右侧侧栏", readme)
        self.assertIn("尚未实现", readme)


if __name__ == "__main__":
    unittest.main()
