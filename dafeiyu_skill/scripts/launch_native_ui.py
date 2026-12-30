#!/usr/bin/env python3
"""Load the Dafeiyu integration panel into the real BlenderDA desktop UI."""
from pathlib import Path
import sys

SKILL_ROOT = Path(__file__).resolve().parents[1]
if str(SKILL_ROOT) not in sys.path:
    sys.path.insert(0, str(SKILL_ROOT))

import blenderda_addon

blenderda_addon.register()
print("DAFEIYU_NATIVE_UI_READY: BlenderDA native 3D View panel registered")
