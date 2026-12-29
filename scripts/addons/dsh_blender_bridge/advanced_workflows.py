# SPDX-License-Identifier: GPL-2.0-or-later
"""Advanced, allowlisted Blender workflows used by the DSH bridge.

These are deterministic Blender operations, not claims of neural AI sculpting.
The DSH model authors the design and supplies parameters; Blender executes them.
"""
import math
import os


def _active_mesh(bpy):
    obj = bpy.context.view_layer.objects.active
    if obj is None or obj.type != "MESH":
        raise ValueError("Select an active mesh object")
    if obj.mode != "OBJECT":
        bpy.ops.object.mode_set(mode="OBJECT")
    return obj


def _active_armature(bpy):
    obj = bpy.context.view_layer.objects.active
    if obj is None or obj.type != "ARMATURE":
        raise ValueError("Select an active armature")
    return obj


def _sculpt_refine(bpy, params):
    obj = _active_mesh(bpy)
    voxel = max(0.001, min(float(params.get("voxel_size", 0.025)), 1.0))
    obj.data.remesh_voxel_size = voxel
    obj.data.remesh_voxel_adaptivity = max(0.0, min(float(params.get("adaptivity", 0.0)), 1.0))
    bpy.ops.object.voxel_remesh()
    smooth = max(0, min(int(params.get("smooth_iterations", 2)), 30))
    if smooth:
        mod = obj.modifiers.new("DSH_SculptRelax", "SMOOTH")
        mod.factor = max(0.0, min(float(params.get("smooth_factor", 0.5)), 1.0))
        mod.iterations = smooth
        bpy.context.view_layer.objects.active = obj
        bpy.ops.object.modifier_apply(modifier=mod.name)
    for poly in obj.data.polygons:
        poly.use_smooth = True
    return {
        "object": obj.name, "vertices": len(obj.data.vertices),
        "polygons": len(obj.data.polygons), "voxel_size": voxel,
        "smooth_iterations": smooth,
        "note": "Voxel remesh/refinement completed. This is not semantic facial sculpting or automatic retopology."
    }


def _clean_topology(bpy, params):
    obj = _active_mesh(bpy)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    distance = max(0.0, min(float(params.get("merge_distance", 0.0001)), 0.1))
    bpy.ops.mesh.remove_doubles(threshold=distance)
    bpy.ops.mesh.dissolve_degenerate(threshold=max(distance, 1e-8))
    if bool(params.get("recalculate_normals", True)):
        bpy.ops.mesh.normals_make_consistent(inside=False)
    bpy.ops.object.mode_set(mode="OBJECT")
    return {"object": obj.name, "vertices": len(obj.data.vertices),
            "edges": len(obj.data.edges), "polygons": len(obj.data.polygons),
            "merge_distance": distance}


def _add_multires(bpy, params):
    obj = _active_mesh(bpy)
    levels = max(1, min(int(params.get("levels", 1)), 4))
    mod = obj.modifiers.new(str(params.get("name", "DSH_Multires"))[:60], "MULTIRES")
    for _ in range(levels):
        bpy.context.view_layer.objects.active = obj
        bpy.ops.object.multires_subdivide(modifier=mod.name, mode="CATMULL_CLARK")
    return {"object": obj.name, "modifier": mod.name,
            "levels": mod.total_levels, "sculpt_levels": mod.sculpt_levels,
            "note": "Multiresolution levels added; sculpt detail still requires artist/AI-authored strokes."}


def _weight_report(bpy, params):
    obj = _active_mesh(bpy)
    groups = list(obj.vertex_groups)
    unweighted = 0
    over_limit = 0
    non_normalized = 0
    limit = max(1, min(int(params.get("max_influences", 4)), 8))
    tolerance = max(0.0001, min(float(params.get("tolerance", 0.02)), 0.25))
    for vertex in obj.data.vertices:
        weights = [g.weight for g in vertex.groups if g.weight > 1e-8]
        if not weights:
            unweighted += 1
        if len(weights) > limit:
            over_limit += 1
        total = sum(weights)
        if weights and abs(total - 1.0) > tolerance:
            non_normalized += 1
    return {"object": obj.name, "vertex_count": len(obj.data.vertices),
            "vertex_groups": len(groups), "unweighted_vertices": unweighted,
            "vertices_over_influence_limit": over_limit,
            "vertices_with_non_normalized_weights": non_normalized,
            "max_influences_target": limit}


def _repair_weights(bpy, params):
    obj = _active_mesh(bpy)
    if not obj.vertex_groups:
        raise ValueError("Mesh has no vertex groups; create or bind an armature first")
    limit = max(1, min(int(params.get("max_influences", 4)), 8))
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.vertex_group_limit_total(limit=limit)
    bpy.ops.object.vertex_group_normalize_all(lock_active=False)
    report = _weight_report(bpy, {"max_influences": limit})
    report["repaired"] = True
    report["note"] = "Weights normalized and influence count limited. Unweighted vertices still need manual or automatic assignment."
    return report


def _generate_action(bpy, params):
    arm = _active_armature(bpy)
    template = str(params.get("template", "idle")).lower()
    if template not in {"idle", "wave", "walk"}:
        raise ValueError("template must be idle, wave, or walk")
    start = max(1, min(int(params.get("start_frame", 1)), 100000))
    frames = max(8, min(int(params.get("frame_count", 48)), 240))
    end = start + frames
    action_name = str(params.get("action_name", "DSH_" + template.title()))[:100]
    action = bpy.data.actions.new(action_name)
    if hasattr(arm, "animation_data_create"):
        arm.animation_data_create()
    arm.animation_data.action = action
    bones = list(arm.pose.bones)
    if not bones:
        raise ValueError("Armature has no pose bones")
    # Deterministic starter motion. Bone-specific production choreography is authored by the AI/user.
    for i, frame in enumerate((start, start + frames // 2, end)):
        bpy.context.scene.frame_set(frame)
        phase = (i / 2.0) * math.tau
        for bone in bones:
            bone.rotation_mode = "XYZ"
            if template == "idle":
                bone.rotation_euler[2] = 0.025 * math.sin(phase)
            elif template == "wave":
                if any(k in bone.name.lower() for k in ("arm", "hand", "wrist")):
                    bone.rotation_euler[1] = 0.65 * math.sin(phase)
                    bone.rotation_euler[2] = 0.2 * math.sin(phase * 2.0)
            elif template == "walk":
                if any(k in bone.name.lower() for k in ("leg", "thigh", "shin", "foot")):
                    sign = -1.0 if i % 2 else 1.0
                    bone.rotation_euler[0] = sign * 0.45 * math.sin(phase)
                if any(k in bone.name.lower() for k in ("arm", "hand")):
                    sign = 1.0 if i % 2 else -1.0
                    bone.rotation_euler[0] = sign * 0.25 * math.sin(phase)
            bone.keyframe_insert(data_path="rotation_euler", frame=frame, group=bone.name)
    scene = bpy.context.scene
    scene.frame_start = start
    scene.frame_end = end
    scene.frame_set(start)
    return {"armature": arm.name, "action": action.name, "template": template,
            "frame_start": start, "frame_end": end, "animated_bones": len(bones),
            "note": "Starter procedural motion only; inspect and refine bone mapping, foot contacts and deformations."}


def _preview_action(bpy, params):
    arm = _active_armature(bpy)
    if not arm.animation_data or not arm.animation_data.action:
        raise ValueError("Active armature has no action")
    frame = max(1, min(int(params.get("frame", bpy.context.scene.frame_start)), 100000))
    bpy.context.scene.frame_set(frame)
    return {"armature": arm.name, "action": arm.animation_data.action.name,
            "frame": frame, "frame_start": bpy.context.scene.frame_start,
            "frame_end": bpy.context.scene.frame_end}


def _procedural_material(bpy, params):
    obj = _active_mesh(bpy)
    name = str(params.get("name", "DSH_Procedural"))[:100]
    pattern = str(params.get("pattern", "noise")).lower()
    if pattern not in {"noise", "voronoi", "wave"}:
        raise ValueError("pattern must be noise, voronoi, or wave")
    scale = max(0.01, min(float(params.get("scale", 5.0)), 1000.0))
    roughness = max(0.0, min(float(params.get("roughness", 0.5)), 1.0))
    metallic = max(0.0, min(float(params.get("metallic", 0.0)), 1.0))
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    nodes.clear()
    out = nodes.new("ShaderNodeOutputMaterial")
    bsdf = nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Metallic"].default_value = metallic
    tex = nodes.new({"noise": "ShaderNodeTexNoise", "voronoi": "ShaderNodeTexVoronoi",
                     "wave": "ShaderNodeTexWave"}[pattern])
    tex.inputs["Scale"].default_value = scale
    ramp = nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.25
    ramp.color_ramp.elements[0].color = tuple(params.get("color_a", [0.03, 0.08, 0.2, 1.0]))
    ramp.color_ramp.elements[1].position = 0.8
    ramp.color_ramp.elements[1].color = tuple(params.get("color_b", [0.2, 0.65, 0.95, 1.0]))
    bump = nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = max(0.0, min(float(params.get("bump_strength", 0.18)), 1.0))
    bump.inputs["Distance"].default_value = max(0.0, min(float(params.get("bump_distance", 0.08)), 1.0))
    links.new(tex.outputs["Fac"], ramp.inputs["Fac"])
    links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
    links.new(tex.outputs["Fac"], bump.inputs["Height"])
    links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    obj.data.materials.append(mat)
    return {"object": obj.name, "material": mat.name, "pattern": pattern,
            "scale": scale, "metallic": metallic, "roughness": roughness,
            "note": "Procedural node material created. This is not a neural texture-generation model."}


def _pack_uv(bpy, params):
    obj = _active_mesh(bpy)
    if not obj.data.uv_layers:
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_all(action="SELECT")
        bpy.ops.uv.smart_project(island_margin=0.02)
        bpy.ops.object.mode_set(mode="OBJECT")
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    margin = max(0.0, min(float(params.get("margin", 0.02)), 0.2))
    bpy.ops.uv.pack_islands(margin=margin)
    bpy.ops.object.mode_set(mode="OBJECT")
    return {"object": obj.name, "uv_layers": [uv.name for uv in obj.data.uv_layers],
            "margin": margin, "packed": True}


def _bake_texture(bpy, params):
    obj = _active_mesh(bpy)
    mat = obj.active_material
    if mat is None or not mat.use_nodes:
        raise ValueError("Active mesh needs a node-based material before baking")
    if not obj.data.uv_layers:
        raise ValueError("Unwrap the mesh before baking")
    filepath = str(params.get("filepath", "")).strip()
    if not filepath:
        raise ValueError("An explicit output filepath is required")
    bake_type = str(params.get("bake_type", "DIFFUSE")).upper()
    if bake_type not in {"DIFFUSE", "NORMAL", "AO", "EMIT"}:
        raise ValueError("bake_type must be DIFFUSE, NORMAL, AO, or EMIT")
    resolution = max(256, min(int(params.get("resolution", 1024)), 4096))
    image = bpy.data.images.new("DSH_Bake_" + bake_type, width=resolution, height=resolution, alpha=True)
    nodes = mat.node_tree.nodes
    image_node = nodes.new("ShaderNodeTexImage")
    image_node.image = image
    for node in nodes:
        node.select = False
    image_node.select = True
    nodes.active = image_node
    scene = bpy.context.scene
    old_engine = scene.render.engine
    old_bake = scene.cycles.bake_type if hasattr(scene, "cycles") else None
    try:
        scene.render.engine = "CYCLES"
        scene.cycles.bake_type = bake_type
        scene.render.bake.use_clear = True
        bpy.ops.object.select_all(action="DESELECT")
        obj.select_set(True)
        bpy.context.view_layer.objects.active = obj
        bpy.ops.object.bake(type=bake_type)
        image.filepath_raw = bpy.path.abspath(filepath)
        image.file_format = "PNG"
        image.save()
    finally:
        scene.render.engine = old_engine
        if old_bake is not None and hasattr(scene, "cycles"):
            scene.cycles.bake_type = old_bake
    return {"object": obj.name, "material": mat.name, "bake_type": bake_type,
            "resolution": resolution, "saved": image.filepath_raw,
            "note": "Bake completed if Blender reported success; verify the saved image and bake settings."}


def dispatch(bpy, action, params):
    routes = {
        "sculpt_refine_mesh": _sculpt_refine,
        "clean_mesh_topology": _clean_topology,
        "add_multires_sculpt_levels": _add_multires,
        "inspect_skin_weights": _weight_report,
        "repair_skin_weights": _repair_weights,
        "generate_starter_action": _generate_action,
        "preview_character_action": _preview_action,
        "create_procedural_pbr_material": _procedural_material,
        "pack_uv_islands": _pack_uv,
        "bake_pbr_texture": _bake_texture,
    }
    fn = routes.get(action)
    if fn is None:
        raise ValueError("Unsupported advanced action: " + str(action))
    return fn(bpy, params)
