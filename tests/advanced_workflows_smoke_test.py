"""Advanced workflow smoke test. Run with:
blender --background --python tests/advanced_workflows_smoke_test.py
"""
import os
import sys
import tempfile

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(ROOT, "scripts", "addons"))

import bpy
import dsh_blender_bridge as bridge

bridge.register()
try:
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(use_global=False)

    bridge._dispatch("create_uv_sphere", {"size": 2.0, "name": "DSH_CharacterMesh"})
    mesh = bpy.context.view_layer.objects.active

    refined = bridge._dispatch("sculpt_refine_mesh", {
        "voxel_size": 0.08, "smooth_iterations": 1,
    })
    assert refined["vertices"] > 0

    cleaned = bridge._dispatch("clean_mesh_topology", {"merge_distance": 0.0001})
    assert cleaned["polygons"] > 0

    multires = bridge._dispatch("add_multires_sculpt_levels", {"levels": 1})
    assert multires["levels"] >= 1

    material = bridge._dispatch("create_procedural_pbr_material", {
        "pattern": "noise", "name": "DSH_Procedural_Test",
    })
    assert material["material"].startswith("DSH_Procedural_Test")

    uv = bridge._dispatch("pack_uv_islands", {"margin": 0.02})
    assert uv["uv_layers"]

    rig = bridge._dispatch("create_basic_rig", {
        "name": "DSH_TestRig",
        "bones": [
            {"name": "root", "head": [0, 0, -0.5], "tail": [0, 0, 0.0]},
            {"name": "arm.L", "head": [0.1, 0, 0.2], "tail": [0.5, 0, 0.2], "parent": "root"},
            {"name": "arm.R", "head": [-0.1, 0, 0.2], "tail": [-0.5, 0, 0.2], "parent": "root"},
            {"name": "leg.L", "head": [0.1, 0, -0.2], "tail": [0.1, 0, -0.7], "parent": "root"},
            {"name": "leg.R", "head": [-0.1, 0, -0.2], "tail": [-0.1, 0, -0.7], "parent": "root"},
        ],
    })
    assert rig["bones"] >= 5

    bpy.ops.object.select_all(action="DESELECT")
    mesh.select_set(True)
    bpy.context.view_layer.objects.active = mesh
    weights = bridge._dispatch("inspect_skin_weights", {"max_influences": 4})
    assert weights["vertex_count"] == len(mesh.data.vertices)
    bridge._dispatch("repair_skin_weights", {"max_influences": 4})

    armature = bpy.data.objects.get(rig["armature"])
    bpy.ops.object.select_all(action="DESELECT")
    armature.select_set(True)
    bpy.context.view_layer.objects.active = armature
    action = bridge._dispatch("generate_starter_action", {
        "template": "wave", "action_name": "DSH_TestWave",
        "start_frame": 1, "frame_count": 24,
    })
    assert action["action"] == "DSH_TestWave"
    preview = bridge._dispatch("preview_character_action", {"frame": 12})
    assert preview["frame"] == 12

    print("DSH Blender advanced workflows smoke test: PASS")
finally:
    bridge.unregister()
