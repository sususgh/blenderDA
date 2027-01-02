# DSH Bilingual UI Switch

A small Blender add-on that adds a **简体中文 / English** switch to the 3D View header.

## Install

1. Open Blender.
2. Go to **Edit → Preferences → Add-ons**.
3. Choose **Install from Disk** (or install the add-on folder as an extension, depending on your Blender version).
4. Select this add-on's `__init__.py`, enable **DSH Bilingual UI Switch**.
5. Find the language button in the **3D Viewport header**.

## Behavior

- Switches Blender's language preference between `zh_HANS` (or legacy `zh_CN`) and `en_US`.
- Enables Blender's interface, tooltip, and new-data translations for Simplified Chinese.
- Disables those translations for English.
- Saves the user preferences after switching.

## Important

This add-on changes Blender's language preferences; it does not contain a full Chinese translation catalog. The Blender build must include the official `zh_CN` translation data for translated menus and labels to appear. If the language is unavailable in a custom build, add the official Blender localization resources and rebuild Blender.

The add-on does not modify Blender's modeling, rendering, file formats, or other core behavior.
