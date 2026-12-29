"""Run with: blender --background --python tests/blender_bridge_smoke_test.py"""
import os
import sys
import tempfile

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
ADDON_DIR = os.path.join(ROOT, "scripts", "addons")
sys.path.insert(0, ADDON_DIR)

import bpy
import dsh_blender_bridge as bridge

bridge.register()
try:
    cube = bridge._dispatch("create_cube", {"size": 2.0, "location": [0, 0, 0], "name": "DSH_TestCube"})
    assert cube["created"] == "DSH_TestCube"

    material = bridge._dispatch("set_pbr_material", {
        "name": "DSH_TestPBR", "base_color": [0.8, 0.1, 0.05, 1.0],
        "metallic": 0.2, "roughness": 0.35,
    })
    assert material["material"].startswith("DSH_TestPBR")

    uv = bridge._dispatch("uv_smart_project", {"margin": 0.02})
    assert uv["uv_layers"], "UV layer was not created"

    modifier = bridge._dispatch("add_modifier", {
        "kind": "BEVEL", "name": "DSH_TestBevel", "width": 0.05, "segments": 2,
    })
    assert modifier["modifier"] == "DSH_TestBevel"

    bridge._dispatch("insert_transform_keyframe", {"frame": 1})
    scene = bridge._dispatch("inspect_scene", {})
    assert any(obj["name"] == "DSH_TestCube" for obj in scene["objects"])

    path = os.path.join(tempfile.gettempdir(), "dsh_blender_bridge_smoke_test.blend")
    saved = bridge._dispatch("save_blend", {"filepath": path})
    assert os.path.exists(saved["saved"]), "Blend file was not written"

    print("DSH Blender bridge smoke test: PASS")
finally:
    bridge.unregister()
