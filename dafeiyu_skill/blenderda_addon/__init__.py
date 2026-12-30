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
        note.label(text="AI 接口状态：待接入 DSH 控制通道", icon="TIME")
        note.label(text="当前面板直接调用 BlenderDA 原生工具")


_CLASSES = (
    DAFEIYU_OT_enter_sculpt,
    DAFEIYU_OT_set_native_brush,
    DAFEIYU_OT_toggle_x_symmetry,
    DAFEIYU_PT_native_modeling,
)


def register():
    for cls in _CLASSES:
        bpy.utils.register_class(cls)


def unregister():
    for cls in reversed(_CLASSES):
        bpy.utils.unregister_class(cls)


if __name__ == "__main__":
    register()
