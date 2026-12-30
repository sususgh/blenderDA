#!/usr/bin/env python3
"""Load Dafeiyu controls and the command queue inside the real BlenderDA UI."""
from pathlib import Path
import sys

SKILL_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = SKILL_ROOT / "scripts"
for path in (SKILL_ROOT, SCRIPTS):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

import blenderda_addon
import dafeiyu_blender_ui

blenderda_addon.register()
dafeiyu_blender_ui.register()
print("DAFEIYU_NATIVE_UI_READY: native panel and DSH command bridge registered")
