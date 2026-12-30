"""Visible Windows mouse/keyboard automation scoped to the live BlenderDA window.

This module deliberately refuses to inject input unless the target PID is reported
by the running BlenderDA add-on and its top-level window can be foregrounded.
Coordinates are normalized to the BlenderDA client area (0..1).
"""
import ctypes
import os
import time
from ctypes import wintypes

user32 = ctypes.WinDLL("user32", use_last_error=True) if os.name == "nt" else None
ULONG_PTR = ctypes.c_size_t

class MOUSEINPUT(ctypes.Structure):
    _fields_ = [("dx", wintypes.LONG), ("dy", wintypes.LONG),
                ("mouseData", wintypes.DWORD), ("dwFlags", wintypes.DWORD),
                ("time", wintypes.DWORD), ("dwExtraInfo", ULONG_PTR)]

class KEYBDINPUT(ctypes.Structure):
    _fields_ = [("wVk", wintypes.WORD), ("wScan", wintypes.WORD),
                ("dwFlags", wintypes.DWORD), ("time", wintypes.DWORD),
                ("dwExtraInfo", ULONG_PTR)]

class _INPUTUNION(ctypes.Union):
    _fields_ = [("mi", MOUSEINPUT), ("ki", KEYBDINPUT)]

class INPUT(ctypes.Structure):
    _anonymous_ = ("union",)
    _fields_ = [("type", wintypes.DWORD), ("union", _INPUTUNION)]

INPUT_MOUSE, INPUT_KEYBOARD = 0, 1
MOUSEEVENTF_WHEEL = 0x0800
KEYEVENTF_KEYUP = 0x0002
KEYS = {"ENTER": 0x0D, "ESC": 0x1B, "TAB": 0x09, "SPACE": 0x20,
        "CTRL": 0x11, "SHIFT": 0x10, "ALT": 0x12,
        "G": 0x47, "R": 0x52, "S": 0x53, "X": 0x58, "Y": 0x59, "Z": 0x5A,
        "A": 0x41, "B": 0x42, "C": 0x43, "D": 0x44, "F": 0x46,
        "M": 0x4D, "O": 0x4F, "P": 0x50, "Q": 0x51, "W": 0x57}
BUTTONS = {"LEFT": (0x0002, 0x0004), "RIGHT": (0x0008, 0x0010),
           "MIDDLE": (0x0020, 0x0040)}

def _send(item):
    array = (INPUT * 1)(item)
    if user32.SendInput(1, array, ctypes.sizeof(INPUT)) != 1:
        raise ctypes.WinError(ctypes.get_last_error())

def _find_window(pid):
    found = []
    callback_type = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def visit(hwnd, _):
        process_id = wintypes.DWORD()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(process_id))
        if process_id.value == pid and user32.IsWindowVisible(hwnd):
            rect = wintypes.RECT()
            if user32.GetClientRect(hwnd, ctypes.byref(rect)) and rect.right > rect.left and rect.bottom > rect.top:
                found.append(hwnd)
        return True
    user32.EnumWindows(callback_type(visit), 0)
    if not found:
        raise RuntimeError("No visible BlenderDA window found for the live UI process")
    return found[0]

def _activate(pid):
    hwnd = _find_window(pid)
    user32.ShowWindow(hwnd, 9)  # SW_RESTORE
    user32.SetForegroundWindow(hwnd)
    time.sleep(0.08)
    if user32.GetForegroundWindow() != hwnd:
        raise RuntimeError("Windows did not grant foreground focus to BlenderDA; input was not sent")
    rect = wintypes.RECT()
    if not user32.GetClientRect(hwnd, ctypes.byref(rect)):
        raise ctypes.WinError(ctypes.get_last_error())
    origin = wintypes.POINT(0, 0)
    if not user32.ClientToScreen(hwnd, ctypes.byref(origin)):
        raise ctypes.WinError(ctypes.get_last_error())
    return hwnd, origin.x, origin.y, rect.right - rect.left, rect.bottom - rect.top

def _move(x, y, origin_x, origin_y, width, height):
    if not (0.0 <= x <= 1.0 and 0.0 <= y <= 1.0):
        raise ValueError("mouse coordinates must be normalized to 0..1")
    sx = origin_x + round(x * max(0, width - 1))
    sy = origin_y + round(y * max(0, height - 1))
    if not user32.SetCursorPos(sx, sy):
        raise ctypes.WinError(ctypes.get_last_error())
    return sx, sy

def execute_visible_input(pid, actions):
    """Execute a bounded action list only inside the live BlenderDA window."""
    if os.name != "nt" or user32 is None:
        raise OSError("Dafeiyu desktop mouse/keyboard automation currently requires Windows")
    if not isinstance(pid, int) or pid <= 0:
        raise ValueError("a valid live BlenderDA process id is required")
    if not isinstance(actions, list) or not 1 <= len(actions) <= 128:
        raise ValueError("actions must contain 1..128 items")
    hwnd, ox, oy, width, height = _activate(pid)
    completed = []
    for action in actions:
        if not isinstance(action, dict):
            raise ValueError("each action must be an object")
        kind = str(action.get("type", "")).lower()
        if kind == "move":
            x, y = float(action["x"]), float(action["y"])
            pos = _move(x, y, ox, oy, width, height)
            completed.append({"type": kind, "screen": list(pos)})
        elif kind in ("button_down", "button_up", "click"):
            button = str(action.get("button", "left")).upper()
            if button not in BUTTONS:
                raise ValueError("unsupported mouse button")
            down, up = BUTTONS[button]
            if kind == "click":
                _send(INPUT(type=INPUT_MOUSE, mi=MOUSEINPUT(0, 0, 0, down, 0, 0)))
                _send(INPUT(type=INPUT_MOUSE, mi=MOUSEINPUT(0, 0, 0, up, 0, 0)))
            else:
                flag = down if kind == "button_down" else up
                _send(INPUT(type=INPUT_MOUSE, mi=MOUSEINPUT(0, 0, 0, flag, 0, 0)))
            completed.append({"type": kind, "button": button.lower()})
        elif kind in ("key_down", "key_up", "key_press"):
            key = str(action.get("key", "")).upper()
            if key not in KEYS:
                raise ValueError("unsupported key")
            vk = KEYS[key]
            if kind in ("key_down", "key_press"):
                _send(INPUT(type=INPUT_KEYBOARD, ki=KEYBDINPUT(vk, 0, 0, 0, 0)))
            if kind in ("key_up", "key_press"):
                _send(INPUT(type=INPUT_KEYBOARD, ki=KEYBDINPUT(vk, 0, KEYEVENTF_KEYUP, 0, 0)))
            completed.append({"type": kind, "key": key})
        elif kind == "wheel":
            delta = int(action.get("delta", 0))
            if not -1200 <= delta <= 1200 or delta == 0:
                raise ValueError("wheel delta must be between -1200 and 1200 and non-zero")
            _send(INPUT(type=INPUT_MOUSE, mi=MOUSEINPUT(0, 0, delta & 0xFFFFFFFF, MOUSEEVENTF_WHEEL, 0, 0)))
            completed.append({"type": kind, "delta": delta})
        else:
            raise ValueError("unsupported desktop input action")
        time.sleep(0.015)
        if user32.GetForegroundWindow() != hwnd:
            raise RuntimeError("BlenderDA lost foreground focus; remaining input was cancelled")
    return {"target": "BlenderDA", "pid": pid, "actions_completed": len(completed),
            "visible_os_input": True, "actions": completed}
