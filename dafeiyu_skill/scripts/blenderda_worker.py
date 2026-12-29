#!/usr/bin/env python3
"""Dafeiyu worker. Execute only inside the user's BlenderDA build."""
import argparse
import json
import sys
import traceback
from pathlib import Path
import bpy
from character_pipeline import build_character, animate_character


def safe_output_dir(raw):
    root = Path(raw).expanduser().resolve()
    root.mkdir(parents=True, exist_ok=True)
    return root


def vec(value, default):
    return tuple(value) if isinstance(value, list) and len(value) == 3 else default


def make_material(name, spec):
    mat = bpy.data.materials.get(name) or bpy.data.materials.new(name=name)
    mat.diffuse_color = tuple(spec.get("base_color", [0.72, 0.72, 0.72, 1.0]))
    mat.use_nodes = True
    nodes, links = mat.node_tree.nodes, mat.node_tree.links
    bsdf = nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = mat.diffuse_color
        bsdf.inputs["Metallic"].default_value = float(spec.get("metallic", 0.0))
        bsdf.inputs["Roughness"].default_value = float(spec.get("roughness", 0.45))
        noise_scale = spec.get("noise_scale")
        if noise_scale:
            tex = nodes.new("ShaderNodeTexNoise")
            tex.inputs["Scale"].default_value = float(noise_scale)
            bump = nodes.new("ShaderNodeBump")
            bump.inputs["Strength"].default_value = 0.12
            bump.inputs["Distance"].default_value = 0.035
            links.new(tex.outputs["Fac"], bump.inputs["Height"])
            links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def create_primitive(spec):
    ops = {
        "CUBE": lambda: bpy.ops.mesh.primitive_cube_add(size=2),
        "UV_SPHERE": lambda: bpy.ops.mesh.primitive_uv_sphere_add(segments=48, ring_count=24),
        "ICO_SPHERE": lambda: bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=3),
        "CYLINDER": lambda: bpy.ops.mesh.primitive_cylinder_add(vertices=48),
        "CONE": lambda: bpy.ops.mesh.primitive_cone_add(vertices=48),
        "TORUS": lambda: bpy.ops.mesh.primitive_torus_add(major_segments=64, minor_segments=24),
        "PLANE": lambda: bpy.ops.mesh.primitive_plane_add(size=2),
        "MONKEY": lambda: bpy.ops.mesh.primitive_monkey_add(),
    }
    primitive = spec["primitive"]
    if primitive not in ops:
        raise ValueError("Unsupported primitive: " + str(primitive))
    ops[primitive]()
    obj = bpy.context.object
    obj.name = spec["name"]
    obj.location = vec(spec.get("location"), (0.0, 0.0, 0.0))
    obj.rotation_euler = vec(spec.get("rotation_euler"), (0.0, 0.0, 0.0))
    obj.scale = vec(spec.get("scale"), (1.0, 1.0, 1.0))
    return obj


def refine_object(obj, settings):
    if settings.get("smooth", True) and obj.type == "MESH":
        bpy.context.view_layer.objects.active = obj
        obj.select_set(True)
        bpy.ops.object.shade_smooth()
        obj.select_set(False)
    width = float(settings.get("bevel_width", 0.0))
    if width > 0 and obj.type == "MESH":
        mod = obj.modifiers.new("Dafeiyu_Bevel", "BEVEL")
        mod.width = width
        mod.segments = int(settings.get("bevel_segments", 3))
    levels = int(settings.get("subdivision", 0))
    if levels > 0 and obj.type == "MESH":
        mod = obj.modifiers.new("Dafeiyu_Subdivision", "SUBSURF")
        mod.levels = min(levels, 6)
        mod.render_levels = min(levels + 1, 6)
    if obj.type == "MESH":
        obj.modifiers.new("Dafeiyu_WeightedNormals", "WEIGHTED_NORMAL")


def unwrap_object(obj):
    if obj.type != "MESH":
        return
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    if not obj.data.uv_layers:
        obj.data.uv_layers.new(name="UVMap")
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(island_margin=0.02)
    bpy.ops.object.mode_set(mode="OBJECT")
    obj.select_set(False)


def setup_scene(out_dir):
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(use_global=False)
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_EEVEE_NEXT"
    scene.render.resolution_x, scene.render.resolution_y = 1920, 1080
    scene.render.resolution_percentage = 100
    scene.render.filepath = str(out_dir / "preview")
    world = scene.world or bpy.data.worlds.new("Dafeiyu_World")
    scene.world = world
    world.color = (0.08, 0.08, 0.08)
    bpy.ops.object.camera_add(location=(7.5, -9.5, 6.5))
    camera = bpy.context.object
    camera.name = "Dafeiyu_Camera"
    camera.rotation_euler = (1.05, 0.0, 0.67)
    camera.data.lens = 50
    scene.camera = camera
    for name, location, energy, size in [
        ("Dafeiyu_KeyLight", (4, -4, 7), 1200, 5),
        ("Dafeiyu_FillLight", (-4, -1, 3), 650, 4),
        ("Dafeiyu_RimLight", (0, 5, 5), 900, 3),
    ]:
        bpy.ops.object.light_add(type="AREA", location=location)
        light = bpy.context.object
        light.name = name
        light.data.energy = energy
        light.data.shape = "DISK"
        light.data.size = size
    return scene


def animate_objects(request, scene):
    animation = request.get("animation", {})
    if not animation.get("enabled"):
        return
    scene.frame_start = int(animation.get("frame_start", 1))
    scene.frame_end = int(animation.get("frame_end", 120))
    scene.render.fps = int(animation.get("fps", 24))
    for spec in request.get("objects", []):
        obj = bpy.data.objects.get(spec["name"])
        if obj is None:
            continue
        for key in animation.get("keyframes", []):
            frame = int(key["frame"])
            for prop in ("location", "rotation_euler", "scale"):
                if prop in key:
                    setattr(obj, prop, vec(key[prop], getattr(obj, prop)))
                    obj.keyframe_insert(data_path=prop, frame=frame)


def export_scene(request, out_dir):
    exported = []
    for fmt in request.get("exports", []):
        path = out_dir / ("asset." + fmt.lower())
        try:
            if fmt in ("GLB", "GLTF"):
                bpy.ops.export_scene.gltf(filepath=str(path), export_format=fmt)
            elif fmt == "FBX":
                bpy.ops.export_scene.fbx(filepath=str(path), use_selection=False)
            elif fmt == "OBJ":
                bpy.ops.wm.obj_export(filepath=str(path), export_selected_objects=False)
            elif fmt == "STL":
                bpy.ops.wm.stl_export(filepath=str(path), export_selected_objects=False)
            else:
                continue
            if path.exists():
                exported.append(str(path))
        except Exception as exc:
            print("EXPORT_WARNING", fmt, str(exc))
    return exported


def run(request):
    if not isinstance(request, dict):
        raise ValueError("Request root must be a JSON object")
    out_dir = safe_output_dir(request["output_dir"])
    scene = setup_scene(out_dir)
    made = []
    character_report = None
    character_spec = request.get("character")
    if character_spec:
        armature, character_parts = build_character(character_spec)
        made.extend(character_parts)
        anim = request.get("character_animation", {})
        action_name = animate_character(armature, anim) if anim.get("enabled", False) else None
        character_report = {"armature": armature.name, "parts": character_parts, "action": action_name,
                            "bone_count": len(armature.data.bones),
                            "weighted_parts": sum(1 for n in character_parts if bpy.data.objects[n].parent == armature)}
    for spec in request.get("objects", []):
        obj = create_primitive(spec)
        if "material" in spec:
            mat = make_material(spec["name"] + "_Material", spec["material"])
            obj.data.materials.append(mat)
        refine_object(obj, spec.get("refine", {}))
        unwrap_object(obj)
        made.append(obj.name)
    quality = request.get("quality", "production")
    render = request.get("render", {})
    samples = int(render.get("samples", 16 if quality == "draft" else 128 if quality == "high_detail" else 64))
    scene.render.resolution_x = int(render.get("resolution_x", 1920))
    scene.render.resolution_y = int(render.get("resolution_y", 1080))
    if render.get("engine") in ("BLENDER_EEVEE_NEXT", "CYCLES"):
        scene.render.engine = render["engine"]
    if scene.render.engine == "CYCLES":
        scene.cycles.samples = samples
        scene.cycles.use_denoising = True
    scene.render.image_settings.file_format = render.get("format", "PNG")
    animate_objects(request, scene)
    blend_path = out_dir / "project.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(blend_path))
    preview_path = None
    if render.get("enabled", True):
        bpy.ops.render.render(write_still=True)
        preview_path = str(out_dir / "preview.png")
    exports = export_scene(request, out_dir)
    report = {
        "status": "completed", "engine": "BlenderDA",
        "project_name": request["project_name"], "objects": made, "character": character_report,
        "blend": str(blend_path), "preview": preview_path, "exports": exports,
        "checks": {
            "objects_created": len(made),
            "meshes_have_uv_layers": all(
                bpy.data.objects[n].type != "MESH" or len(bpy.data.objects[n].data.uv_layers) > 0 for n in made
            ),
            "blend_saved": blend_path.exists()
        },
        "note": "Procedural blockout pipeline; high-fidelity assets require iterative topology/detail work and reference validation."
    }
    (out_dir / "production-report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print("DAFEIYU_RESULT=" + json.dumps(report, ensure_ascii=False))
    return report


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--request", required=True)
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    args = parser.parse_args(argv)
    request_path = Path(args.request).expanduser().resolve()
    request = json.loads(request_path.read_text(encoding="utf-8"))
    try:
        run(request)
    except Exception:
        traceback.print_exc()
        raise


if __name__ == "__main__":
    main()
