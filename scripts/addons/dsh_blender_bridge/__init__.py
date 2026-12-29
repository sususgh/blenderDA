# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 DSH contributors
"""Loopback-only, allowlisted HTTP bridge between DSH and Blender.

No arbitrary Python execution is exposed. HTTP worker threads enqueue operations;
all bpy access happens on Blender's main thread via a timer.
"""
bl_info = {
    "name": "DSH Blender Control Bridge",
    "author": "DSH contributors",
    "version": (0, 3, 0),
    "blender": (3, 6, 0),
    "location": "Edit > Preferences > Add-ons > DSH Blender Control Bridge",
    "description": "Secure local control API for the BigFish DSH modeling assistant",
    "category": "Interface",
}

import bpy
import json
import queue
import secrets
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from . import advanced_workflows

_HOST = "127.0.0.1"
_DEFAULT_PORT = 8765
_jobs = queue.Queue()
_server = None
_server_thread = None
_timer_registered = False
_bridge_token = ""
_MAX_BODY = 1024 * 1024


def _prefs():
    addon = bpy.context.preferences.addons.get(__package__)
    return addon.preferences if addon else None


def _json_response(handler, status, payload):
    raw = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    handler.send_response(status)
    handler.send_header("Content-Type", "application/json; charset=utf-8")
    handler.send_header("Content-Length", str(len(raw)))
    handler.send_header("Cache-Control", "no-store")
    handler.send_header("Access-Control-Allow-Origin", "null")
    handler.end_headers()
    handler.wfile.write(raw)


def _dispatch(action, params):
    if action == "inspect_scene":
        objects = []
        for obj in bpy.context.scene.objects:
            objects.append({
                "name": obj.name,
                "type": obj.type,
                "location": [round(float(v), 5) for v in obj.location],
                "dimensions": [round(float(v), 5) for v in obj.dimensions],
                "materials": [m.name for m in obj.data.materials if m] if hasattr(obj.data, "materials") else [],
            })
        return {"objects": objects, "active_object": bpy.context.view_layer.objects.active.name if bpy.context.view_layer.objects.active else None}

    if action in {"create_cube", "create_uv_sphere", "create_cylinder", "create_plane", "create_cone", "create_torus", "create_monkey"}:
        size = float(params.get("size", 2.0))
        if not 0.001 <= size <= 10000:
            raise ValueError("size must be between 0.001 and 10000")
        location = params.get("location", [0.0, 0.0, 0.0])
        if not isinstance(location, list) or len(location) != 3:
            raise ValueError("location must be a 3-number array")
        loc = tuple(float(v) for v in location)
        if action == "create_cube":
            bpy.ops.mesh.primitive_cube_add(size=size, location=loc)
        elif action == "create_uv_sphere":
            bpy.ops.mesh.primitive_uv_sphere_add(radius=size / 2.0, location=loc, segments=32, ring_count=16)
        elif action == "create_cylinder":
            bpy.ops.mesh.primitive_cylinder_add(radius=size / 2.0, depth=size, location=loc, vertices=48)
        elif action == "create_plane":
            bpy.ops.mesh.primitive_plane_add(size=size, location=loc)
        elif action == "create_cone":
            bpy.ops.mesh.primitive_cone_add(radius1=size / 2.0, depth=size, location=loc, vertices=48)
        elif action == "create_torus":
            bpy.ops.mesh.primitive_torus_add(major_radius=size / 2.0, minor_radius=size / 8.0, location=loc, major_segments=48, minor_segments=12)
        else:
            bpy.ops.mesh.primitive_monkey_add(size=size, location=loc)
        obj = bpy.context.object
        if params.get("name"):
            obj.name = str(params["name"])[:120]
        return {"created": obj.name, "type": obj.type, "dimensions": [round(float(v), 5) for v in obj.dimensions]}


    if action == "create_mesh":
        vertices = params.get("vertices")
        faces = params.get("faces")
        if not isinstance(vertices, list) or not isinstance(faces, list):
            raise ValueError("vertices and faces must be arrays")
        if not vertices or len(vertices) > 50000 or len(faces) > 50000:
            raise ValueError("mesh must contain 1-50000 vertices and at most 50000 faces")
        clean_vertices = []
        for vertex in vertices:
            if not isinstance(vertex, list) or len(vertex) != 3:
                raise ValueError("each vertex must contain exactly three coordinates")
            clean_vertices.append(tuple(float(v) for v in vertex))
        clean_faces = []
        for face in faces:
            if not isinstance(face, list) or len(face) < 3 or len(face) > 1000:
                raise ValueError("each face must contain between 3 and 1000 vertex indices")
            indices = tuple(int(i) for i in face)
            if any(i < 0 or i >= len(clean_vertices) for i in indices):
                raise ValueError("face contains an out-of-range vertex index")
            clean_faces.append(indices)
        mesh = bpy.data.meshes.new(str(params.get("name", "DSH_Mesh"))[:120] + "_Mesh")
        mesh.from_pydata(clean_vertices, [], clean_faces)
        mesh.update()
        obj = bpy.data.objects.new(str(params.get("name", "DSH_Mesh"))[:120], mesh)
        bpy.context.collection.objects.link(obj)
        bpy.ops.object.select_all(action="DESELECT")
        obj.select_set(True)
        bpy.context.view_layer.objects.active = obj
        return {"created": obj.name, "vertices": len(mesh.vertices), "edges": len(mesh.edges), "polygons": len(mesh.polygons)}
    if action == "select_object":
        name = str(params.get("name", "")).strip()
        obj = bpy.data.objects.get(name)
        if obj is None or obj.name not in bpy.context.scene.objects:
            raise ValueError("Object not found in current scene: " + name)
        bpy.ops.object.select_all(action="DESELECT")
        obj.select_set(True)
        bpy.context.view_layer.objects.active = obj
        return {"active_object": obj.name, "type": obj.type}

    if action == "add_modifier":
        obj = bpy.context.view_layer.objects.active
        if obj is None:
            raise ValueError("No active object")
        kind = str(params.get("kind", "")).upper()
        allowed = {"BEVEL", "SUBSURF", "SOLIDIFY", "MIRROR", "ARRAY", "DECIMATE", "WEIGHTED_NORMAL"}
        if kind not in allowed:
            raise ValueError("Modifier kind must be one of: " + ", ".join(sorted(allowed)))
        mod = obj.modifiers.new(name=str(params.get("name", kind.title()))[:60], type=kind)
        if kind == "BEVEL":
            mod.width = max(0.0, min(float(params.get("width", 0.1)), 10.0))
            mod.segments = max(1, min(int(params.get("segments", 3)), 12))
            mod.limit_method = "ANGLE"
        elif kind == "SUBSURF":
            mod.levels = max(0, min(int(params.get("levels", 2)), 6))
            mod.render_levels = max(0, min(int(params.get("render_levels", 3)), 6))
        elif kind == "SOLIDIFY":
            mod.thickness = max(-100.0, min(float(params.get("thickness", 0.05)), 100.0))
        elif kind == "MIRROR":
            mod.use_axis[0] = bool(params.get("x", True))
            mod.use_axis[1] = bool(params.get("y", False))
            mod.use_axis[2] = bool(params.get("z", False))
        elif kind == "ARRAY":
            mod.count = max(1, min(int(params.get("count", 2)), 100))
            mod.relative_offset_displace = tuple(float(v) for v in params.get("offset", [1.0, 0.0, 0.0]))
        elif kind == "DECIMATE":
            mod.ratio = max(0.01, min(float(params.get("ratio", 0.5)), 1.0))
        return {"object": obj.name, "modifier": mod.name, "type": mod.type}

    if action == "apply_modifier":
        obj = bpy.context.view_layer.objects.active
        if obj is None:
            raise ValueError("No active object")
        name = str(params.get("name", "")).strip()
        mod = obj.modifiers.get(name)
        if mod is None:
            raise ValueError("Modifier not found: " + name)
        if obj.type != "MESH" or obj.mode != "OBJECT":
            raise ValueError("Applying modifiers requires an active mesh in Object Mode")
        bpy.ops.object.modifier_apply(modifier=mod.name)
        return {"object": obj.name, "applied_modifier": name}

    if action == "shade_smooth":
        obj = bpy.context.view_layer.objects.active
        if obj is None or obj.type != "MESH":
            raise ValueError("Select an active mesh object")
        for polygon in obj.data.polygons:
            polygon.use_smooth = True
        return {"object": obj.name, "polygons": len(obj.data.polygons), "shading": "SMOOTH"}

    if action == "set_pbr_material":
        obj = bpy.context.view_layer.objects.active
        if obj is None or not hasattr(obj.data, "materials"):
            raise ValueError("No active object with material slots")
        rgba = params.get("base_color", [0.8, 0.8, 0.8, 1.0])
        if not isinstance(rgba, list) or len(rgba) != 4:
            raise ValueError("base_color must be a four-number RGBA array")
        rgba = [max(0.0, min(1.0, float(v))) for v in rgba]
        metallic = max(0.0, min(1.0, float(params.get("metallic", 0.0))))
        roughness = max(0.0, min(1.0, float(params.get("roughness", 0.5))))
        mat = bpy.data.materials.new(name=str(params.get("name", "DSH_PBR"))[:120])
        mat.diffuse_color = rgba
        mat.use_nodes = True
        bsdf = mat.node_tree.nodes.get("Principled BSDF")
        if bsdf:
            bsdf.inputs["Base Color"].default_value = rgba
            bsdf.inputs["Metallic"].default_value = metallic
            bsdf.inputs["Roughness"].default_value = roughness
        obj.data.materials.append(mat)
        return {"object": obj.name, "material": mat.name, "base_color": rgba, "metallic": metallic, "roughness": roughness}

    if action == "uv_smart_project":
        obj = bpy.context.view_layer.objects.active
        if obj is None or obj.type != "MESH":
            raise ValueError("Select an active mesh object")
        if obj.mode != "OBJECT":
            bpy.ops.object.mode_set(mode="OBJECT")
        bpy.ops.object.select_all(action="DESELECT")
        obj.select_set(True)
        bpy.context.view_layer.objects.active = obj
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_all(action="SELECT")
        bpy.ops.uv.smart_project(island_margin=max(0.0, min(float(params.get("margin", 0.02)), 0.2)))
        bpy.ops.object.mode_set(mode="OBJECT")
        return {"object": obj.name, "uv_layers": [uv.name for uv in obj.data.uv_layers]}

    if action == "create_basic_rig":
        mesh_obj = bpy.context.view_layer.objects.active
        if mesh_obj is None or mesh_obj.type != "MESH":
            raise ValueError("Select the character mesh as the active object before rigging")
        bones = params.get("bones")
        if not isinstance(bones, list) or len(bones) < 2 or len(bones) > 100:
            raise ValueError("bones must contain between 2 and 100 bone definitions")
        arm_data = bpy.data.armatures.new(str(params.get("name", "DSH_Rig"))[:100])
        arm_obj = bpy.data.objects.new(arm_data.name, arm_data)
        bpy.context.collection.objects.link(arm_obj)
        bpy.ops.object.select_all(action="DESELECT")
        arm_obj.select_set(True)
        bpy.context.view_layer.objects.active = arm_obj
        bpy.ops.object.mode_set(mode="EDIT")
        created = {}
        try:
            for item in bones:
                if not isinstance(item, dict):
                    raise ValueError("each bone definition must be an object")
                name = str(item.get("name", "")).strip()
                head = item.get("head")
                tail = item.get("tail")
                if not name or not isinstance(head, list) or not isinstance(tail, list) or len(head) != 3 or len(tail) != 3:
                    raise ValueError("each bone needs name and 3D head/tail coordinates")
                bone = arm_data.edit_bones.new(name[:64])
                bone.head = tuple(float(v) for v in head)
                bone.tail = tuple(float(v) for v in tail)
                if (bone.tail - bone.head).length < 0.0001:
                    bone.tail.y += 0.01
                created[name] = bone
            for item in bones:
                parent_name = item.get("parent")
                if parent_name:
                    if parent_name not in created:
                        raise ValueError("unknown parent bone: " + str(parent_name))
                    created[str(item["name"])].parent = created[parent_name]
        finally:
            bpy.ops.object.mode_set(mode="OBJECT")
        bpy.ops.object.select_all(action="DESELECT")
        mesh_obj.select_set(True)
        arm_obj.select_set(True)
        bpy.context.view_layer.objects.active = arm_obj
        try:
            bpy.ops.object.parent_set(type="ARMATURE_AUTO")
            weighted = True
            warning = None
        except Exception as exc:
            weighted = False
            warning = "Armature created, but automatic weights failed: " + str(exc)
        return {"armature": arm_obj.name, "bones": len(arm_data.bones), "automatic_weights": weighted, "warning": warning}

    if action == "insert_pose_keyframe":
        arm_obj = bpy.context.view_layer.objects.active
        if arm_obj is None or arm_obj.type != "ARMATURE":
            raise ValueError("Select an armature as the active object")
        bone_name = str(params.get("bone", "")).strip()
        pose_bone = arm_obj.pose.bones.get(bone_name) if bone_name else None
        if pose_bone is None:
            raise ValueError("Pose bone not found: " + bone_name)
        frame = max(1, min(int(params.get("frame", 1)), 100000))
        bpy.context.scene.frame_set(frame)
        pose_bone.keyframe_insert(data_path="location", frame=frame, group=bone_name)
        pose_bone.keyframe_insert(data_path="rotation_euler", frame=frame, group=bone_name)
        pose_bone.keyframe_insert(data_path="scale", frame=frame, group=bone_name)
        return {"armature": arm_obj.name, "bone": bone_name, "keyframe": frame}

    if action == "insert_transform_keyframe":
        obj = bpy.context.view_layer.objects.active
        if obj is None:
            raise ValueError("No active object")
        frame = max(1, min(int(params.get("frame", 1)), 100000))
        bpy.context.scene.frame_set(frame)
        obj.keyframe_insert(data_path="location", frame=frame, group="DSH Transform")
        obj.keyframe_insert(data_path="rotation_euler", frame=frame, group="DSH Transform")
        obj.keyframe_insert(data_path="scale", frame=frame, group="DSH Transform")
        return {"object": obj.name, "keyframe": frame, "location": list(obj.location), "rotation": list(obj.rotation_euler), "scale": list(obj.scale)}

    if action == "set_frame_range":
        start = max(1, min(int(params.get("start", 1)), 100000))
        end = max(start, min(int(params.get("end", 120)), 100000))
        bpy.context.scene.frame_start = start
        bpy.context.scene.frame_end = end
        return {"frame_start": start, "frame_end": end}

    if action == "render_still":
        scene = bpy.context.scene
        filepath = str(params.get("filepath", "")).strip()
        if not filepath:
            raise ValueError("An explicit render filepath is required")
        image_format = str(params.get("format", "PNG")).upper()
        if image_format not in {"PNG", "JPEG", "OPEN_EXR"}:
            raise ValueError("Render format must be PNG, JPEG, or OPEN_EXR")
        scene.render.filepath = bpy.path.abspath(filepath)
        scene.render.image_settings.file_format = image_format
        bpy.ops.render.render(write_still=True)
        return {"rendered": scene.render.filepath, "format": image_format}

    if action == "set_active_material_color":
        obj = bpy.context.view_layer.objects.active
        if obj is None or not hasattr(obj.data, "materials"):
            raise ValueError("No active object with material slots")
        color = params.get("rgba", [1.0, 0.0, 0.0, 1.0])
        if not isinstance(color, list) or len(color) != 4:
            raise ValueError("rgba must be a 4-number array")
        rgba = [max(0.0, min(1.0, float(v))) for v in color]
        mat = bpy.data.materials.new(name=(str(params.get("name", "DSH_Material"))[:120]))
        mat.diffuse_color = rgba
        mat.use_nodes = True
        bsdf = mat.node_tree.nodes.get("Principled BSDF")
        if bsdf:
            bsdf.inputs["Base Color"].default_value = rgba
        obj.data.materials.append(mat)
        return {"object": obj.name, "material": mat.name, "rgba": rgba}

    if action == "set_active_transform":
        obj = bpy.context.view_layer.objects.active
        if obj is None:
            raise ValueError("No active object")
        for key, attr in (("location", "location"), ("rotation", "rotation_euler"), ("scale", "scale")):
            if key in params:
                values = params[key]
                if not isinstance(values, list) or len(values) != 3:
                    raise ValueError(key + " must be a 3-number array")
                setattr(obj, attr, tuple(float(v) for v in values))
        return {"object": obj.name, "location": list(obj.location), "rotation": list(obj.rotation_euler), "scale": list(obj.scale)}

    if action == "rename_active":
        obj = bpy.context.view_layer.objects.active
        if obj is None:
            raise ValueError("No active object")
        name = str(params.get("name", "")).strip()
        if not name:
            raise ValueError("name is required")
        obj.name = name[:120]
        return {"renamed": obj.name}

    if action == "save_blend":
        filepath = str(params.get("filepath", "")).strip()
        if not filepath or not filepath.lower().endswith(".blend"):
            raise ValueError("filepath must be an explicit .blend file path")
        bpy.ops.wm.save_as_mainfile(filepath=bpy.path.abspath(filepath))
        return {"saved": bpy.data.filepath}

    return advanced_workflows.dispatch(bpy, action, params)



def _pump_jobs():
    global _timer_registered
    for _ in range(20):
        try:
            job = _jobs.get_nowait()
        except queue.Empty:
            break
        try:
            result = _dispatch(job["action"], job["params"])
            job["result"] = {"ok": True, "result": result}
        except Exception as exc:
            job["result"] = {"ok": False, "error": str(exc)}
        finally:
            job["event"].set()
    return 0.05


class _Handler(BaseHTTPRequestHandler):
    server_version = "DSHBlenderBridge/0.2"

    def log_message(self, fmt, *args):
        return

    def do_GET(self):
        if self.path == "/health":
            _json_response(self, 200, {"ok": True, "service": "dsh-blender-bridge", "version": "0.2.0"})
        elif self.path == "/tools":
            _json_response(self, 200, {"ok": True, "actions": [
                "inspect_scene", "create_mesh", "create_cube", "create_uv_sphere", "create_cylinder", "create_plane", "create_cone", "create_torus", "create_monkey",
                "select_object", "add_modifier", "apply_modifier", "shade_smooth", "set_pbr_material", "uv_smart_project", "create_basic_rig", "insert_pose_keyframe",
                "set_active_material_color", "set_active_transform", "rename_active", "uv_smart_project", "create_basic_rig", "insert_pose_keyframe", "insert_transform_keyframe",
                "set_frame_range", "render_still", "save_blend",\n                "sculpt_refine_mesh", "clean_mesh_topology", "add_multires_sculpt_levels",\n                "inspect_skin_weights", "repair_skin_weights", "generate_starter_action",\n                "preview_character_action", "create_procedural_pbr_material", "pack_uv_islands", "bake_pbr_texture"
            ]})
        else:
            _json_response(self, 404, {"ok": False, "error": "not_found"})

    def do_POST(self):
        if self.path != "/execute":
            _json_response(self, 404, {"ok": False, "error": "not_found"})
            return
        expected = _bridge_token
        supplied = self.headers.get("Authorization", "")
        if not expected or not secrets.compare_digest(supplied, "Bearer " + expected):
            _json_response(self, 401, {"ok": False, "error": "unauthorized"})
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if length <= 0 or length > _MAX_BODY:
                raise ValueError("request body must be between 1 byte and 1 MiB")
            payload = json.loads(self.rfile.read(length).decode("utf-8"))
            action = str(payload.get("action", ""))
            params = payload.get("params", {})
            if not isinstance(params, dict):
                raise ValueError("params must be an object")
            event = threading.Event()
            job = {"action": action, "params": params, "event": event, "result": None}
            _jobs.put(job)
            if not event.wait(timeout=30):
                _json_response(self, 504, {"ok": False, "error": "blender_main_thread_timeout"})
                return
            result = job["result"]
            _json_response(self, 200 if result["ok"] else 400, result)
        except Exception as exc:
            _json_response(self, 400, {"ok": False, "error": str(exc)})


def _start_server():
    global _server, _server_thread, _timer_registered, _bridge_token
    if _server is not None:
        return
    prefs = _prefs()
    if not prefs or len(prefs.token) < 24:
        raise RuntimeError("Set a bridge token of at least 24 characters in Add-on Preferences first.")
    _bridge_token = prefs.token
    _server = ThreadingHTTPServer((_HOST, prefs.port), _Handler)
    _server.daemon_threads = True
    _server_thread = threading.Thread(target=_server.serve_forever, name="DSHBlenderBridge", daemon=True)
    _server_thread.start()
    if not _timer_registered:
        bpy.app.timers.register(_pump_jobs, first_interval=0.05, persistent=True)
        _timer_registered = True


def _stop_server():
    global _server, _server_thread, _timer_registered, _bridge_token
    if _server is not None:
        _server.shutdown()
        _server.server_close()
        _server = None
    _bridge_token = ""
    _server_thread = None
    if _timer_registered and bpy.app.timers.is_registered(_pump_jobs):
        bpy.app.timers.unregister(_pump_jobs)
    _timer_registered = False


class DSH_OT_bridge_start(bpy.types.Operator):
    bl_idname = "dsh_blender_bridge.start"
    bl_label = "Start DSH Bridge"

    def execute(self, context):
        try:
            _start_server()
        except Exception as exc:
            self.report({"ERROR"}, str(exc))
            return {"CANCELLED"}
        self.report({"INFO"}, "DSH bridge listening on 127.0.0.1")
        return {"FINISHED"}


class DSH_OT_bridge_stop(bpy.types.Operator):
    bl_idname = "dsh_blender_bridge.stop"
    bl_label = "Stop DSH Bridge"

    def execute(self, context):
        _stop_server()
        self.report({"INFO"}, "DSH bridge stopped")
        return {"FINISHED"}


class DSH_Preferences(bpy.types.AddonPreferences):
    bl_idname = __package__
    token: bpy.props.StringProperty(name="Bridge token", subtype="PASSWORD")
    port: bpy.props.IntProperty(name="Port", default=_DEFAULT_PORT, min=1024, max=65535)

    def draw(self, context):
        layout = self.layout
        layout.label(text="Local-only DSH control bridge (127.0.0.1)")
        layout.prop(self, "token")
        layout.prop(self, "port")
        row = layout.row(align=True)
        row.operator(DSH_OT_bridge_start.bl_idname, icon="PLAY")
        row.operator(DSH_OT_bridge_stop.bl_idname, icon="PAUSE")
        layout.label(text="Use the same token in DSH_BLENDER_TOKEN for the MCP server.")
        layout.label(text="Only allowlisted actions are exposed; arbitrary Python execution is disabled.")


_CLASSES = (DSH_OT_bridge_start, DSH_OT_bridge_stop, DSH_Preferences)


def register():
    for cls in _CLASSES:
        bpy.utils.register_class(cls)


def unregister():
    _stop_server()
    for cls in reversed(_CLASSES):
        bpy.utils.unregister_class(cls)


if __name__ == "__main__":
    register()
