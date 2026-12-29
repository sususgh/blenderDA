# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 DSH contributors

bl_info = {
    "name": "DSH Bilingual UI Switch",
    "author": "DSH",
    "version": (1, 0, 0),
    "blender": (3, 6, 0),
    "location": "View3D Header > Language / 语言",
    "description": "Switch Blender's translated interface between Simplified Chinese and English",
    "category": "Interface",
}

import bpy

LANG_ENGLISH = "en_US"
# Blender's current API uses zh_HANS; older releases may expose zh_CN.
LANG_SIMPLIFIED_CHINESE_IDS = ("zh_HANS", "zh_CN")


def _simplified_chinese_id(view):
    available = {item.identifier for item in view.bl_rna.properties["language"].enum_items}
    return next((code for code in LANG_SIMPLIFIED_CHINESE_IDS if code in available), None)


def _set_language(context, language):
    view = context.preferences.view
    view.language = language
    # Enable Blender's own translation system for Chinese; disable it for English.
    translated = language != LANG_ENGLISH
    view.use_translate_interface = translated
    view.use_translate_tooltips = translated
    view.use_translate_new_dataname = translated

    # Persist the preference so the selection survives restarting Blender.
    bpy.ops.wm.save_userpref()


class DSH_OT_toggle_bilingual_ui(bpy.types.Operator):
    """Toggle Blender's interface between Simplified Chinese and English"""

    bl_idname = "dsh.toggle_bilingual_ui"
    bl_label = "中文 / English"
    bl_options = {"REGISTER"}

    def execute(self, context):
        view = context.preferences.view
        chinese_id = _simplified_chinese_id(view)
        if chinese_id is None:
            self.report({"ERROR"}, "This Blender build does not provide Simplified Chinese (zh_HANS/zh_CN).")
            return {"CANCELLED"}
        current = view.language
        target = LANG_ENGLISH if current == chinese_id else chinese_id
        try:
            _set_language(context, target)
        except Exception as exc:
            self.report({"ERROR"}, f"Language switch failed: {exc}")
            return {"CANCELLED"}

        label = "English" if target == LANG_ENGLISH else "简体中文"
        self.report({"INFO"}, f"Interface language: {label}")
        return {"FINISHED"}


def draw_language_button(self, context):
    layout = self.layout
    view = context.preferences.view
    chinese_id = _simplified_chinese_id(view)
    current = view.language
    label = "切换到 English" if chinese_id and current == chinese_id else "切换到简体中文"
    layout.operator(
        DSH_OT_toggle_bilingual_ui.bl_idname,
        text=label,
        icon="WORLD",
    )


class DSH_PT_bilingual_ui_preferences(bpy.types.AddonPreferences):
    bl_idname = __package__

    def draw(self, context):
        layout = self.layout
        layout.label(text="界面语言 / Interface language")
        layout.operator(DSH_OT_toggle_bilingual_ui.bl_idname, text="中文 / English", icon="WORLD")
        layout.label(text="中文显示依赖 Blender 构建中包含 zh_HANS/zh_CN 翻译资源。")
        layout.label(text="Chinese UI requires zh_HANS/zh_CN translation data in the Blender build.")


classes = (
    DSH_OT_toggle_bilingual_ui,
    DSH_PT_bilingual_ui_preferences,
)


def register():
    for cls in classes:
        bpy.utils.register_class(cls)
    bpy.types.VIEW3D_HT_header.append(draw_language_button)


def unregister():
    bpy.types.VIEW3D_HT_header.remove(draw_language_button)
    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)


if __name__ == "__main__":
    register()
