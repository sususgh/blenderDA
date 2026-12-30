#!/usr/bin/env python3
"""Dafeiyu native BlenderDA UI bridge.

Run inside the interactive BlenderDA process with:
    blender.exe --python dafeiyu_blender_ui.py

The local session server writes allow-listed commands into workspace/bridge/inbox.
All bpy work is performed by this timer on Blender's main thread.
"""
import json
import os
import time
import traceback
import uuid
from pathlib import Path

import bpy

SKILL_ROOT = Path(__file__).resolve().parents[1]
BRIDGE_ROOT = Path(os.environ.get(
    "DAFEIYU_BRIDGE_DIR", str(SKILL_ROOT / "workspace" / "bridge")
)).resolve()
INBOX = BRIDGE_ROOT / "inbox"
OUTBOX = BRIDGE_ROOT / "outbox"
STATUS_FILE = BRIDGE_ROOT / "status.json"
POLL_INTERVAL = 0.20
_REGISTERED = False
_LAST_STATUS_WRITE = 0.0


def _atomic_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(path.suffix + "." + uuid.uuid4().hex + ".tmp")
    temp.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(str(temp), str(path))


def _view3d_override():
    wm = bpy.context.window_manager
    for window in wm.windows:
        screen = window.screen
        for area in screen.areas:
            if area.type == "VIEW_3D":
                region = next((r for r in area.regions if r.type == "WINDOW"), None)
                if region:
                    return {"window": window, "screen": screen, "area": area, "region": region}
    return None


def _set_active(obj):
    for selected in tuple(bpy.context.selected_objects):
        selected.select_set(False)
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj


def _create_primitive(payload):
    name = str(payload.get("name", "Dafeiyu_Object")).strip()[:96]
    kind = str(payload.get("primitive", "CUBE")).upper()
    dimensions = {
        "CUBE": (2, 2), "UV_SPHERE": (48, 24), "ICO_SPHERE": (3,),
        "CYLINDER": (48,), "CONE": (48,), "TORUS": (64, 24), "PLANE": (2,),
    }
    if kind not in dimensions:
        raise ValueError("Unsupported primitive: " + kind)
    # Use Blender's native operators for standard primitive topology.
    # These are invoked with a real VIEW_3D context when available.
    override = _view3d_override()
    operators = {
        "CUBE": lambda: bpy.ops.mesh.primitive_cube_add(size=2),
        "UV_SPHERE": lambda: bpy.ops.mesh.primitive_uv_sphere_add(segments=48, ring_count=24),
        "ICO_SPHERE": lambda: bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=3),
        "CYLINDER": lambda: bpy.ops.mesh.primitive_cylinder_add(vertices=48),
        "CONE": lambda: bpy.ops.mesh.primitive_cone_add(vertices=48),
        "TORUS": lambda: bpy.ops.mesh.primitive_torus_add(major_segments=64, minor_segments=24),
        "PLANE": lambda: bpy.ops.mesh.primitive_plane_add(size=2),
    }
    if override:
        with bpy.context.temp_override(**override):
            operators[kind]()
    else:
        operators[kind]()
    obj = bpy.context.object
    if obj is None or obj.type != "MESH":
        raise RuntimeError("BlenderDA did not create a mesh object")
    obj.name = name
    obj.location = tuple(payload.get("location", (0.0, 0.0, 0.0)))
    obj.rotation_euler = tuple(payload.get("rotation_euler", (0.0, 0.0, 0.0)))
    obj.scale = tuple(payload.get("scale", (1.0, 1.0, 1.0)))
    _set_active(obj)
    return {"object": obj.name, "vertices": len(obj.data.vertices), "polygons": len(obj.data.polygons)}


def _execute(command):
    kind = str(command.get("command", "")).upper()
    payload = command.get("payload") or {}
    if kind == "PING":
        return {"engine": "BlenderDA", "version": bpy.app.version_string,
                "scene": bpy.context.scene.name, "objects": len(bpy.context.scene.objects),
                "ui_process": True}
    if kind == "CREATE_PRIMITIVE":
        return _create_primitive(payload)
    if kind == "SET_TRANSFORM":
        obj = bpy.data.objects.get(str(payload.get("object", "")))
        if obj is None:
            raise ValueError("Object not found")
        for key in ("location", "rotation_euler", "scale"):
            if key in payload:
                value = payload[key]
                if not isinstance(value, (list, tuple)) or len(value) != 3:
                    raise ValueError(key + " must contain three numbers")
                setattr(obj, key, tuple(float(v) for v in value))
        _set_active(obj)
        return {"object": obj.name, "location": list(obj.location),
                "rotation_euler": list(obj.rotation_euler), "scale": list(obj.scale)}
    if kind == "ENTER_SCULPT":
        obj = bpy.data.objects.get(str(payload.get("object", ""))) if payload.get("object") else bpy.context.view_layer.objects.active
        if obj is None or obj.type != "MESH":
            raise ValueError("Select a mesh object before entering Sculpt Mode")
        _set_active(obj)
        override = _view3d_override()
        if override:
            with bpy.context.temp_override(**override, active_object=obj, object=obj):
                bpy.ops.object.mode_set(mode="SCULPT")
        else:
            bpy.ops.object.mode_set(mode="SCULPT")
        return {"mode": "SCULPT", "object": obj.name}
    if kind == "EXIT_SCULPT":
        override = _view3d_override()
        if override:
            with bpy.context.temp_override(**override):
                bpy.ops.object.mode_set(mode="OBJECT")
        else:
            bpy.ops.object.mode_set(mode="OBJECT")
        return {"mode": "OBJECT"}
    if kind == "SAVE_PROJECT":
        raw = payload.get("path")
        if not raw:
            raise ValueError("SAVE_PROJECT requires payload.path")
        target = Path(raw).expanduser().resolve()
        projects = (SKILL_ROOT / "workspace" / "projects").resolve()
        if not target.is_relative_to(projects):
            raise ValueError("Project saves are restricted to the bundled workspace/projects directory")
        target.parent.mkdir(parents=True, exist_ok=True)
        bpy.ops.wm.save_as_mainfile(filepath=str(target))
        return {"path": str(target), "saved": target.is_file()}
    if kind == "UNDO":
        bpy.ops.ed.undo()
        return {"undo": True}
    if kind == "REDO":
        bpy.ops.ed.redo()
        return {"redo": True}
    raise ValueError("Unsupported Dafeiyu UI command: " + kind)


def _write_status(last_command=None, last_error=None):
    active = bpy.context.view_layer.objects.active
    _atomic_json(STATUS_FILE, {
        "ok": True,
        "engine": "BlenderDA",
        "version": bpy.app.version_string,
        "ui_process": True,
        "scene": bpy.context.scene.name,
        "active_object": active.name if active else None,
        "active_mode": bpy.context.mode,
        "object_count": len(bpy.context.scene.objects),
        "last_command": last_command,
        "last_error": last_error,
        "updated_at": time.time(),
    })


def _poll_commands():
    global _LAST_STATUS_WRITE
    if not _REGISTERED:
        return None
    INBOX.mkdir(parents=True, exist_ok=True)
    OUTBOX.mkdir(parents=True, exist_ok=True)
    for path in sorted(INBOX.glob("*.json"))[:8]:
        processing = path.with_suffix(".processing")
        try:
            os.replace(str(path), str(processing))
        except OSError:
            continue
        command_id = path.stem
        result = {"command_id": command_id, "status": "completed", "finished_at": time.time()}
        try:
            command = json.loads(processing.read_text(encoding="utf-8"))
            result["result"] = _execute(command)
        except Exception as exc:
            result["status"] = "failed"
            result["error"] = str(exc)
            result["traceback"] = traceback.format_exc(limit=8)
        finally:
            try:
                processing.unlink(missing_ok=True)
            except OSError:
                pass
            _atomic_json(OUTBOX / (command_id + ".json"), result)
            _write_status(last_command=command_id,
                          last_error=result.get("error"))
            _LAST_STATUS_WRITE = time.time()
    if time.time() - _LAST_STATUS_WRITE >= 2.0:
        _write_status()
        _LAST_STATUS_WRITE = time.time()
    return POLL_INTERVAL


class DAFEIYU_OT_enter_sculpt(bpy.types.Operator):
    bl_idname = "dafeiyu.enter_sculpt"
    bl_label = "进入雕刻模式"
    bl_description = "在真实 BlenderDA 视口中进入原生 Sculpt Mode"
    bl_options = {"REGISTER", "UNDO"}

    @classmethod
    def poll(cls, context):
        obj = context.active_object
        return obj is not None and obj.type == "MESH"

    def execute(self, context):
        bpy.ops.object.mode_set(mode="SCULPT")
        return {"FINISHED"}


class DAFEIYU_OT_exit_sculpt(bpy.types.Operator):
    bl_idname = "dafeiyu.exit_sculpt"
    bl_label = "退出雕刻模式"

    def execute(self, context):
        if context.object and context.object.mode != "OBJECT":
            bpy.ops.object.mode_set(mode="OBJECT")
        return {"FINISHED"}


class DAFEIYU_PT_native_panel(bpy.types.Panel):
    bl_label = "大肥鱼 AI 控制"
    bl_idname = "DAFEIYU_PT_native_panel"
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "大肥鱼"

    def draw(self, context):
        layout = self.layout
        obj = context.active_object
        layout.label(text="BlenderDA 原生视口已加载", icon="CHECKMARK")
        layout.label(text="引擎版本: " + bpy.app.version_string)
        layout.label(text="活动对象: " + (obj.name if obj else "未选择"))
        layout.label(text="当前模式: " + context.mode)
        row = layout.row(align=True)
        row.operator("dafeiyu.enter_sculpt", icon="SCULPTMODE_HLT")
        row.operator("dafeiyu.exit_sculpt", icon="OBJECT_DATAMODE")
        layout.separator()
        layout.label(text="AI 命令通过本机桥接队列执行")
        layout.label(text="鼠标笔刷由 Blender 原生雕刻系统处理")


_CLASSES = (
    DAFEIYU_OT_enter_sculpt,
    DAFEIYU_OT_exit_sculpt,
    DAFEIYU_PT_native_panel,
)


def register():
    global _REGISTERED
    if _REGISTERED:
        return
    for cls in _CLASSES:
        bpy.utils.register_class(cls)
    _REGISTERED = True
    INBOX.mkdir(parents=True, exist_ok=True)
    OUTBOX.mkdir(parents=True, exist_ok=True)
    if not bpy.app.timers.is_registered(_poll_commands):
        bpy.app.timers.register(_poll_commands, first_interval=POLL_INTERVAL, persistent=True)
    _write_status()


def unregister():
    global _REGISTERED
    _REGISTERED = False
    if bpy.app.timers.is_registered(_poll_commands):
        bpy.app.timers.unregister(_poll_commands)
    for cls in reversed(_CLASSES):
        try:
            bpy.utils.unregister_class(cls)
        except RuntimeError:
            pass


if __name__ == "__main__":
    register()
