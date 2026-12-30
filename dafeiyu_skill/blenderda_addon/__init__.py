# SPDX-FileCopyrightText: 2026 Dafeiyu Contributors
# SPDX-License-Identifier: GPL-3.0-or-later
"""Native BlenderDA integration for the Dafeiyu AI 3D workflow.

This add-on extends the real BlenderDA interface. It does not draw a fake
viewport or emulate sculpting in HTML: sculpt strokes are performed by
BlenderDA's own Sculpt Mode and native viewport tools.
"""
bl_info = {
    "name": "Dafeiyu AI Modeling",
    "author": "Dafeiyu Contributors",
    "version": (0, 1, 0),
    "blender": (4, 5, 0),
    "location": "View3D > Sidebar > 大肥鱼",
    "description": "Native AI-assisted modeling controls for BlenderDA",
    "category": "3D View",
}

import bpy
from bpy.props import EnumProperty
import json
import os
import time
import uuid
from pathlib import Path

SKILL_ROOT = Path(__file__).resolve().parents[1]
BRIDGE_ROOT = Path(os.environ.get(
    "DAFEIYU_BRIDGE_DIR", str(SKILL_ROOT / "workspace" / "bridge")
)).resolve()
INBOX = BRIDGE_ROOT / "inbox"
OUTBOX = BRIDGE_ROOT / "outbox"
STATUS_FILE = BRIDGE_ROOT / "status.json"
BRIDGE_POLL_INTERVAL = 0.20
_LAST_STATUS_WRITE = 0.0


def _write_bridge_status(last_command=None, last_error=None):
    active = bpy.context.view_layer.objects.active
    status = {
        "ok": True,
        "engine": "BlenderDA",
        "version": bpy.app.version_string,
        "ui_process": True,
        "pid": os.getpid(),
        "scene": bpy.context.scene.name,
        "active_object": active.name if active else None,
        "active_mode": bpy.context.mode,
        "object_count": len(bpy.context.scene.objects),
        "sculpt": {
            "symmetry_x": bool(bpy.context.tool_settings.sculpt.use_symmetry_x),
            "brush": bpy.context.tool_settings.sculpt.brush.name if bpy.context.tool_settings.sculpt.brush else None,
            "brush_size": int(bpy.context.tool_settings.sculpt.brush.size) if bpy.context.tool_settings.sculpt.brush else None,
            "brush_strength": float(bpy.context.tool_settings.sculpt.brush.strength) if bpy.context.tool_settings.sculpt.brush else None,
        },
        "last_command": last_command,
        "last_error": last_error,
        "updated_at": time.time(),
    }
    BRIDGE_ROOT.mkdir(parents=True, exist_ok=True)
    temp = STATUS_FILE.with_suffix(".tmp")
    temp.write_text(json.dumps(status, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(str(temp), str(STATUS_FILE))


def _view3d_override():
    for window in bpy.context.window_manager.windows:
        for area in window.screen.areas:
            if area.type == "VIEW_3D":
                region = next((item for item in area.regions if item.type == "WINDOW"), None)
                if region:
                    return {"window": window, "screen": window.screen,
                            "area": area, "region": region}
    return None


def _execute_bridge_command(command):
    kind = str(command.get("command", "")).upper()
    payload = command.get("payload") or {}
    if kind == "PING":
        return {"engine": "BlenderDA", "version": bpy.app.version_string,
                "scene": bpy.context.scene.name, "objects": len(bpy.context.scene.objects),
                "ui_process": True}
    if kind == "CREATE_PRIMITIVE":
        name = str(payload.get("name", "Dafeiyu_Object")).strip()[:96]
        primitive = str(payload.get("primitive", "CUBE")).upper()
        operators = {
            "CUBE": lambda: bpy.ops.mesh.primitive_cube_add(size=2),
            "UV_SPHERE": lambda: bpy.ops.mesh.primitive_uv_sphere_add(segments=48, ring_count=24),
            "ICO_SPHERE": lambda: bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=3),
            "CYLINDER": lambda: bpy.ops.mesh.primitive_cylinder_add(vertices=48),
            "CONE": lambda: bpy.ops.mesh.primitive_cone_add(vertices=48),
            "TORUS": lambda: bpy.ops.mesh.primitive_torus_add(major_segments=64, minor_segments=24),
            "PLANE": lambda: bpy.ops.mesh.primitive_plane_add(size=2),
        }
        if primitive not in operators:
            raise ValueError("Unsupported primitive: " + primitive)
        override = _view3d_override()
        if override:
            with bpy.context.temp_override(**override):
                operators[primitive]()
        else:
            operators[primitive]()
        obj = bpy.context.object
        if obj is None or obj.type != "MESH":
            raise RuntimeError("BlenderDA did not create a mesh object")
        obj.name = name
        obj.location = tuple(payload.get("location", (0.0, 0.0, 0.0)))
        obj.rotation_euler = tuple(payload.get("rotation_euler", (0.0, 0.0, 0.0)))
        obj.scale = tuple(payload.get("scale", (1.0, 1.0, 1.0)))
        return {"object": obj.name, "vertices": len(obj.data.vertices),
                "polygons": len(obj.data.polygons)}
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
        return {"object": obj.name, "location": list(obj.location),
                "rotation_euler": list(obj.rotation_euler), "scale": list(obj.scale)}
    if kind == "ENTER_SCULPT":
        obj = bpy.data.objects.get(str(payload.get("object", ""))) if payload.get("object") else bpy.context.view_layer.objects.active
        if obj is None or obj.type != "MESH":
            raise ValueError("Select a mesh object before entering Sculpt Mode")
        for selected in tuple(bpy.context.selected_objects):
            selected.select_set(False)
        obj.select_set(True)
        bpy.context.view_layer.objects.active = obj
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
    if kind == "SET_SCULPT_BRUSH":
        brushes = {"Draw": "builtin_brush.Draw", "Smooth": "builtin_brush.Smooth",
                   "Grab": "builtin_brush.Grab", "Clay": "builtin_brush.Clay",
                   "Crease": "builtin_brush.Crease"}
        brush = brushes.get(str(payload.get("brush", "")))
        if not brush:
            raise ValueError("Unsupported sculpt brush")
        obj = bpy.context.view_layer.objects.active
        if obj is None or obj.type != "MESH":
            raise ValueError("Select an active mesh before choosing a sculpt brush")
        if obj.mode != "SCULPT":
            override = _view3d_override()
            if override:
                with bpy.context.temp_override(**override, active_object=obj, object=obj):
                    bpy.ops.object.mode_set(mode="SCULPT")
            else:
                bpy.ops.object.mode_set(mode="SCULPT")
        override = _view3d_override()
        if override:
            with bpy.context.temp_override(**override):
                bpy.ops.wm.tool_set_by_id(name=brush)
        else:
            bpy.ops.wm.tool_set_by_id(name=brush)
        return {"brush": brush.rsplit(".", 1)[-1], "mode": bpy.context.mode, "object": obj.name}
    if kind == "SET_SCULPT_SYMMETRY":
        enabled = payload.get("enabled")
        if not isinstance(enabled, bool):
            raise ValueError("enabled must be boolean")
        obj = bpy.context.view_layer.objects.active
        if obj is None or obj.type != "MESH":
            raise ValueError("Select an active mesh before changing sculpt symmetry")
        if obj.mode != "SCULPT":
            override = _view3d_override()
            if override:
                with bpy.context.temp_override(**override, active_object=obj, object=obj):
                    bpy.ops.object.mode_set(mode="SCULPT")
            else:
                bpy.ops.object.mode_set(mode="SCULPT")
        bpy.context.tool_settings.sculpt.use_symmetry_x = enabled
        return {"use_symmetry_x": bpy.context.tool_settings.sculpt.use_symmetry_x, "object": obj.name}
    if kind == "SET_SCULPT_BRUSH_SETTINGS":
        obj = bpy.context.view_layer.objects.active
        if obj is None or obj.type != "MESH":
            raise ValueError("Select an active mesh before changing brush settings")
        if obj.mode != "SCULPT":
            override = _view3d_override()
            if override:
                with bpy.context.temp_override(**override, active_object=obj, object=obj):
                    bpy.ops.object.mode_set(mode="SCULPT")
            else:
                bpy.ops.object.mode_set(mode="SCULPT")
        brush = bpy.context.tool_settings.sculpt.brush
        if brush is None:
            raise RuntimeError("No active native sculpt brush")
        if "size" in payload:
            size = int(payload["size"])
            if not 1 <= size <= 5000:
                raise ValueError("brush size must be between 1 and 5000")
            brush.size = size
        if "strength" in payload:
            strength = float(payload["strength"])
            if not 0.0 <= strength <= 1.0:
                raise ValueError("brush strength must be between 0 and 1")
            brush.strength = strength
        return {"size": brush.size, "strength": brush.strength, "object": obj.name}
    if kind == "SCULPT_STROKE":
        obj = bpy.context.view_layer.objects.active
        if obj is None or obj.type != "MESH":
            raise ValueError("Select a mesh object before sending a sculpt stroke")
        if obj.mode != "SCULPT":
            override = _view3d_override()
            if override:
                with bpy.context.temp_override(**override, active_object=obj, object=obj):
                    bpy.ops.object.mode_set(mode="SCULPT")
            else:
                bpy.ops.object.mode_set(mode="SCULPT")
        override = _view3d_override()
        if not override:
            raise RuntimeError("A visible 3D View region is required for native sculpt strokes")
        region = override["region"]
        points = payload["points"]
        stroke_property = bpy.ops.sculpt.brush_stroke.get_rna_type().properties.get("stroke")
        if stroke_property is None or not hasattr(stroke_property, "fixed_type"):
            raise RuntimeError("This BlenderDA build does not expose native sculpt stroke elements")
        element_properties = stroke_property.fixed_type.properties
        stroke = []
        for index, point in enumerate(points):
            x = int(round(float(point["x"]) * max(1, region.width - 1)))
            y = int(round(float(point["y"]) * max(1, region.height - 1)))
            values = {
                "name": "Dafeiyu AI Stroke",
                "mouse": (x, y),
                "mouse_event": (x, y),
                "pressure": float(point.get("pressure", 1.0)),
                "size": int(payload.get("size", bpy.context.tool_settings.sculpt.brush.size)),
                "x_tilt": 0.0,
                "y_tilt": 0.0,
                "is_start": index == 0,
                "time": index * 0.02,
            }
            element = {}
            for key, value in values.items():
                prop = element_properties.get(key)
                if prop is not None and not prop.is_readonly:
                    element[key] = value
            stroke.append(element)
        with bpy.context.temp_override(**override, active_object=obj, object=obj):
            if not bpy.ops.sculpt.brush_stroke.poll():
                raise RuntimeError("Native sculpt brush stroke is unavailable in the current viewport context")
            result = bpy.ops.sculpt.brush_stroke(
                stroke=stroke,
                override_location=True,
                ignore_background_click=True,
            )
        if "FINISHED" not in result:
            raise RuntimeError("BlenderDA rejected the native sculpt stroke: " + str(result))
        return {"object": obj.name, "mode": obj.mode, "points": len(stroke),
                "native_operator": "bpy.ops.sculpt.brush_stroke", "result": sorted(result)}
    if kind == "SAVE_PROJECT":
        raw = payload.get("path")
        if not raw:
            raise ValueError("SAVE_PROJECT requires payload.path")
        target = Path(raw).expanduser().resolve()
        projects = (SKILL_ROOT / "workspace" / "projects").resolve()
        if not target.is_relative_to(projects):
            raise ValueError("Project saves are restricted to workspace/projects")
        target.parent.mkdir(parents=True, exist_ok=True)
        bpy.ops.wm.save_as_mainfile(filepath=str(target))
        return {"path": str(target), "saved": target.is_file()}
    if kind == "UNDO":
        bpy.ops.ed.undo()
        return {"undo": True}
    if kind == "REDO":
        bpy.ops.ed.redo()
        return {"redo": True}
    raise ValueError("Unsupported BlenderDA command: " + kind)


def _poll_bridge_commands():
    global _LAST_STATUS_WRITE
    INBOX.mkdir(parents=True, exist_ok=True)
    OUTBOX.mkdir(parents=True, exist_ok=True)
    for path in sorted(INBOX.glob("*.json"))[:8]:
        processing = path.with_suffix(".processing")
        try:
            os.replace(str(path), str(processing))
        except OSError:
            continue
        command_id = path.stem
        result = {"command_id": command_id, "status": "completed",
                  "finished_at": time.time()}
        try:
            command = json.loads(processing.read_text(encoding="utf-8"))
            result["result"] = _execute_bridge_command(command)
        except Exception as exc:
            result["status"] = "failed"
            result["error"] = str(exc)
        finally:
            processing.unlink(missing_ok=True)
            temp = OUTBOX / (command_id + ".tmp")
            temp.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
            os.replace(str(temp), str(OUTBOX / (command_id + ".json")))
            _write_bridge_status(last_command=command_id, last_error=result.get("error"))
            _LAST_STATUS_WRITE = time.time()
    if time.time() - _LAST_STATUS_WRITE >= 2.0:
        _write_bridge_status()
        _LAST_STATUS_WRITE = time.time()
    return BRIDGE_POLL_INTERVAL


class DAFEIYU_OT_enter_sculpt(bpy.types.Operator):
    """Prepare the selected mesh for native viewport sculpting."""
    bl_idname = "dafeiyu.enter_sculpt"
    bl_label = "进入真实雕刻模式"
    bl_options = {"REGISTER", "UNDO"}

    @classmethod
    def poll(cls, context):
        obj = context.active_object
        return obj is not None and obj.type == "MESH"

    def execute(self, context):
        obj = context.active_object
        if obj.mode != "OBJECT":
            bpy.ops.object.mode_set(mode="OBJECT")
        bpy.ops.object.mode_set(mode="SCULPT")
        sculpt = context.tool_settings.sculpt
        sculpt.use_symmetry_x = True
        try:
            bpy.ops.wm.tool_set_by_id(name="builtin_brush.Draw")
        except RuntimeError:
            self.report({"WARNING"}, "已进入雕刻模式；请从工具栏选择 Draw 笔刷")
        self.report({"INFO"}, "已进入 BlenderDA 原生雕刻模式；鼠标笔迹将直接修改真实网格")
        return {"FINISHED"}


class DAFEIYU_OT_set_native_brush(bpy.types.Operator):
    """Select a built-in BlenderDA sculpt brush in the real 3D viewport."""
    bl_idname = "dafeiyu.set_native_brush"
    bl_label = "选择原生雕刻笔刷"
    bl_options = {"REGISTER", "UNDO"}

    brush: EnumProperty(
        name="笔刷",
        items=(
            ("builtin_brush.Draw", "Draw", "向外推拉网格表面"),
            ("builtin_brush.Smooth", "Smooth", "平滑真实网格表面"),
            ("builtin_brush.Grab", "Grab", "拖动网格表面"),
            ("builtin_brush.Clay", "Clay", "增加黏土式体积"),
            ("builtin_brush.Crease", "Crease", "雕刻沟槽与褶皱"),
        ),
        default="builtin_brush.Draw",
    )

    @classmethod
    def poll(cls, context):
        return context.active_object is not None and context.active_object.type == "MESH"

    def execute(self, context):
        if context.active_object.mode != "SCULPT":
            bpy.ops.object.mode_set(mode="SCULPT")
        try:
            bpy.ops.wm.tool_set_by_id(name=self.brush)
        except RuntimeError as exc:
            self.report({"ERROR"}, "BlenderDA 无法切换原生笔刷: " + str(exc))
            return {"CANCELLED"}
        self.report({"INFO"}, "已切换原生笔刷: " + self.brush.rsplit(".", 1)[-1])
        return {"FINISHED"}


class DAFEIYU_OT_toggle_x_symmetry(bpy.types.Operator):
    """Toggle X-axis symmetry in BlenderDA's native sculpt settings."""
    bl_idname = "dafeiyu.toggle_x_symmetry"
    bl_label = "切换 X 轴对称"
    bl_options = {"REGISTER", "UNDO"}

    @classmethod
    def poll(cls, context):
        return (
            context.active_object is not None
            and context.active_object.type == "MESH"
            and context.mode == "SCULPT"
        )

    def execute(self, context):
        sculpt = context.tool_settings.sculpt
        sculpt.use_symmetry_x = not sculpt.use_symmetry_x
        self.report(
            {"INFO"},
            "X 轴对称已" + ("开启" if sculpt.use_symmetry_x else "关闭"),
        )
        return {"FINISHED"}


class DAFEIYU_PT_native_modeling(bpy.types.Panel):
    """Dafeiyu controls embedded in BlenderDA's actual 3D View sidebar."""
    bl_label = "大肥鱼 AI 建模"
    bl_idname = "DAFEIYU_PT_native_modeling"
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "大肥鱼"

    @classmethod
    def poll(cls, context):
        return context.area is not None and context.area.type == "VIEW_3D"

    def draw(self, context):
        layout = self.layout
        obj = context.active_object

        status = layout.box()
        status.label(text="BlenderDA 原生引擎", icon="BLENDER")
        if obj is None:
            status.label(text="尚未选择模型", icon="INFO")
        else:
            status.label(text="对象: " + obj.name, icon="OBJECT_DATA")
            status.label(text="模式: " + obj.mode)

        if obj is None or obj.type != "MESH":
            layout.label(text="请选择一个网格对象以开始雕刻", icon="MESH_DATA")
            return

        layout.operator("dafeiyu.enter_sculpt", icon="SCULPTMODE_HLT")
        brushes = layout.box()
        brushes.label(text="原生雕刻笔刷", icon="BRUSH_DATA")
        for brush, label, icon in (
            ("builtin_brush.Draw", "Draw 推拉", "BRUSH_DATA"),
            ("builtin_brush.Smooth", "Smooth 平滑", "MOD_SMOOTH"),
            ("builtin_brush.Grab", "Grab 拖动", "ORIENTATION_GLOBAL"),
            ("builtin_brush.Clay", "Clay 黏土", "BRUSH_DATA"),
            ("builtin_brush.Crease", "Crease 沟槽", "BRUSH_DATA"),
        ):
            op = brushes.operator("dafeiyu.set_native_brush", text=label, icon=icon)
            op.brush = brush

        if obj.mode == "SCULPT":
            sculpt = context.tool_settings.sculpt
            row = layout.row()
            row.label(
                text="X 轴对称: " + ("开启" if sculpt.use_symmetry_x else "关闭"),
                icon="MOD_MIRROR",
            )
            layout.operator("dafeiyu.toggle_x_symmetry", icon="MOD_MIRROR")
            layout.label(text="在真实 3D 视口中拖动鼠标进行雕刻", icon="MOUSE_LMB")
        else:
            layout.label(text="进入雕刻模式后可直接使用鼠标笔迹", icon="INFO")

        note = layout.box()
        note.label(text="DSH 本地命令桥接：运行时自动连接", icon="LINKED")
        note.label(text="当前面板直接调用 BlenderDA 原生工具")


_CLASSES = (
    DAFEIYU_OT_enter_sculpt,
    DAFEIYU_OT_set_native_brush,
    DAFEIYU_OT_toggle_x_symmetry,
    DAFEIYU_PT_native_modeling,
)


def register():
    for cls in _CLASSES:
        try:
            bpy.utils.register_class(cls)
        except ValueError:
            pass
    INBOX.mkdir(parents=True, exist_ok=True)
    OUTBOX.mkdir(parents=True, exist_ok=True)
    if not bpy.app.timers.is_registered(_poll_bridge_commands):
        bpy.app.timers.register(
            _poll_bridge_commands, first_interval=BRIDGE_POLL_INTERVAL, persistent=True
        )
    _write_bridge_status()


def unregister():
    if bpy.app.timers.is_registered(_poll_bridge_commands):
        bpy.app.timers.unregister(_poll_bridge_commands)
    for cls in reversed(_CLASSES):
        try:
            bpy.utils.unregister_class(cls)
        except RuntimeError:
            pass


if __name__ == "__main__":
    register()
