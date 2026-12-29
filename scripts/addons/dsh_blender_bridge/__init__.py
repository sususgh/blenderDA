# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 DSH contributors
"""Loopback-only, allowlisted HTTP bridge between DSH and Blender.

No arbitrary Python execution is exposed. HTTP worker threads enqueue operations;
all bpy access happens on Blender's main thread via a timer.
"""
bl_info = {
    "name": "DSH Blender Control Bridge",
    "author": "DSH contributors",
    "version": (0, 1, 0),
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

    if action in {"create_cube", "create_uv_sphere", "create_cylinder"}:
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
        else:
            bpy.ops.mesh.primitive_cylinder_add(radius=size / 2.0, depth=size, location=loc, vertices=48)
        obj = bpy.context.object
        if params.get("name"):
            obj.name = str(params["name"])[:120]
        return {"created": obj.name, "type": obj.type, "dimensions": [round(float(v), 5) for v in obj.dimensions]}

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

    raise ValueError("Unsupported action: " + str(action))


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
    server_version = "DSHBlenderBridge/0.1"

    def log_message(self, fmt, *args):
        return

    def do_GET(self):
        if self.path == "/health":
            _json_response(self, 200, {"ok": True, "service": "dsh-blender-bridge", "version": "0.1.0"})
        elif self.path == "/tools":
            _json_response(self, 200, {"ok": True, "actions": [
                "inspect_scene", "create_cube", "create_uv_sphere", "create_cylinder",
                "set_active_material_color", "set_active_transform", "rename_active", "save_blend"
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
