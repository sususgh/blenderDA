# SPDX-FileCopyrightText: 2026 Dafeiyu Contributors
# SPDX-License-Identifier: GPL-3.0-or-later
"""Authenticated localhost command bridge for the running BlenderDA UI.

HTTP worker threads never touch bpy. They enqueue allow-listed commands; a
persistent Blender timer executes them on Blender's main/UI thread.
"""
from __future__ import annotations
import json, os, queue, secrets, threading, time, uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse
import bpy

HOST = "127.0.0.1"
PORT = int(os.environ.get("DAFEIYU_NATIVE_PORT", "8766"))
_COMMANDS = queue.Queue()
_LOCK = threading.RLock()
_SERVER = None
_THREAD = None
_TOKEN = None
_TOKEN_PATH = None
_STATE = {"running": False, "last_command": None, "last_error": None}
_RESULTS = {}
_ALLOWED_BRUSHES = {"builtin_brush.Draw", "builtin_brush.Smooth", "builtin_brush.Grab", "builtin_brush.Clay", "builtin_brush.Crease"}

def _token_file():
    folder = Path(bpy.utils.user_resource("CONFIG", path="dafeiyu", create=True))
    folder.mkdir(parents=True, exist_ok=True)
    return folder / "native-bridge.token"

def _write_token():
    global _TOKEN, _TOKEN_PATH
    _TOKEN_PATH = _token_file()
    _TOKEN = secrets.token_urlsafe(32)
    _TOKEN_PATH.write_text(_TOKEN, encoding="utf-8")
    try:
        os.chmod(_TOKEN_PATH, 0o600)
    except OSError:
        pass
    return str(_TOKEN_PATH)

def status():
    with _LOCK:
        return {"running": _SERVER is not None, "host": HOST, "port": PORT,
                "token_file": str(_TOKEN_PATH) if _TOKEN_PATH else str(_token_file()),
                "last_command": _STATE.get("last_command"), "last_error": _STATE.get("last_error")}

def _authorized(headers):
    supplied = headers.get("Authorization", "")
    return bool(_TOKEN) and secrets.compare_digest(supplied, "Bearer " + _TOKEN)

def _view3d_context():
    for window in bpy.context.window_manager.windows:
        for area in window.screen.areas:
            if area.type == "VIEW_3D":
                region = next((r for r in area.regions if r.type == "WINDOW"), None)
                if region:
                    return window, area, region
    raise RuntimeError("No active BlenderDA 3D View window was found")

def _in_view3d(callback):
    window, area, region = _view3d_context()
    with bpy.context.temp_override(window=window, area=area, region=region):
        return callback()

def _active_mesh():
    obj = bpy.context.view_layer.objects.active
    if obj is None or obj.type != "MESH":
        raise RuntimeError("Select a mesh object in the BlenderDA Outliner first")
    return obj

def _enter_sculpt():
    obj = _active_mesh()
    if obj.mode != "SCULPT":
        _in_view3d(lambda: bpy.ops.object.mode_set(mode="SCULPT"))
    return obj

def _snapshot():
    obj = bpy.context.view_layer.objects.active
    sculpt = bpy.context.tool_settings.sculpt
    brush = sculpt.brush
    return {"engine": "BlenderDA", "version": bpy.app.version_string,
            "active_object": obj.name if obj else None,
            "active_type": obj.type if obj else None, "mode": obj.mode if obj else None,
            "object_count": len(bpy.data.objects),
            "sculpt": {"symmetry_x": bool(sculpt.use_symmetry_x),
                       "brush": brush.name if brush else None,
                       "size": int(brush.size) if brush else None,
                       "strength": float(brush.strength) if brush else None},
            "timestamp": time.time()}

def _dispatch(payload):
    command = payload.get("command")
    if command == "state":
        return _snapshot()
    if command == "select_object":
        name = payload.get("name")
        if not isinstance(name, str) or not name.strip():
            raise ValueError("name must be a non-empty object name")
        obj = bpy.data.objects.get(name)
        if obj is None:
            raise ValueError("Object not found: " + name)
        for selected in bpy.context.selected_objects:
            selected.select_set(False)
        obj.select_set(True)
        bpy.context.view_layer.objects.active = obj
        return {"active_object": obj.name, "type": obj.type}
    if command == "enter_sculpt":
        obj = _enter_sculpt()
        return {"active_object": obj.name, "mode": obj.mode}
    if command == "set_brush":
        brush = payload.get("brush")
        if brush not in _ALLOWED_BRUSHES:
            raise ValueError("brush is not in the native brush allow-list")
        _enter_sculpt()
        _in_view3d(lambda: bpy.ops.wm.tool_set_by_id(name=brush))
        return {"brush": brush}
    if command == "set_symmetry":
        enabled = payload.get("enabled")
        if not isinstance(enabled, bool):
            raise ValueError("enabled must be a boolean")
        _enter_sculpt()
        bpy.context.tool_settings.sculpt.use_symmetry_x = enabled
        return {"symmetry_x": enabled}
    if command == "set_brush_settings":
        size, strength = payload.get("size"), payload.get("strength")
        brush = bpy.context.tool_settings.sculpt.brush
        if brush is None:
            raise RuntimeError("No active native sculpt brush")
        changed = {}
        if size is not None:
            if not isinstance(size, int) or not 1 <= size <= 5000:
                raise ValueError("size must be an integer from 1 to 5000")
            brush.size = size
            changed["size"] = brush.size
        if strength is not None:
            if not isinstance(strength, (int, float)) or not 0 <= strength <= 1:
                raise ValueError("strength must be between 0 and 1")
            brush.strength = float(strength)
            changed["strength"] = brush.strength
        if not changed:
            raise ValueError("provide size and/or strength")
        return {"brush_settings": changed}
    if command == "undo":
        _in_view3d(lambda: bpy.ops.ed.undo())
        return {"undo": True}
    if command == "redo":
        _in_view3d(lambda: bpy.ops.ed.redo())
        return {"redo": True}
    raise ValueError("Unsupported command: " + str(command))

def _pump_commands():
    if _SERVER is None:
        return None
    try:
        command_id, payload = _COMMANDS.get_nowait()
    except queue.Empty:
        return 0.15
    try:
        result = _dispatch(payload)
        record = {"command_id": command_id, "status": "completed", "result": result}
        with _LOCK:
            _STATE["last_command"], _STATE["last_error"] = payload.get("command"), None
            _RESULTS[command_id] = record
    except Exception as exc:
        record = {"command_id": command_id, "status": "failed", "error": str(exc)}
        with _LOCK:
            _STATE["last_command"], _STATE["last_error"] = payload.get("command"), str(exc)
            _RESULTS[command_id] = record
    finally:
        _COMMANDS.task_done()
    return 0.05

class _Handler(BaseHTTPRequestHandler):
    server_version = "DafeiyuNativeBridge/0.1"
    def log_message(self, fmt, *args):
        print("[DafeiyuNativeBridge] " + (fmt % args))
    def _send(self, code, data):
        body = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)
    def do_GET(self):
        path = urlparse(self.path).path
        if path == "/v1/health":
            return self._send(200, {"ok": True, "service": "DafeiyuNativeBridge",
                                    "engine": "BlenderDA", "host": HOST, "port": PORT})
        if not _authorized(self.headers):
            return self._send(401, {"error": "Bearer token required"})
        if path == "/v1/state":
            with _LOCK:
                state = dict(_STATE)
            try:
                state["scene"] = _snapshot()
            except Exception as exc:
                state["scene_error"] = str(exc)
            return self._send(200, state)
        parts = path.strip("/").split("/")
        if len(parts) == 3 and parts[:2] == ["v1", "commands"]:
            with _LOCK:
                result = _RESULTS.get(parts[2])
            return self._send(200 if result else 404, result or {"error": "command not found"})
        return self._send(404, {"error": "not found"})
    def do_POST(self):
        if urlparse(self.path).path != "/v1/commands":
            return self._send(404, {"error": "not found"})
        if not _authorized(self.headers):
            return self._send(401, {"error": "Bearer token required"})
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if length <= 0 or length > 65536:
                return self._send(413, {"error": "body must be 1..65536 bytes"})
            payload = json.loads(self.rfile.read(length).decode("utf-8"))
            if not isinstance(payload, dict) or not isinstance(payload.get("command"), str):
                return self._send(400, {"error": "JSON object with command is required"})
            command_id = uuid.uuid4().hex[:16]
            with _LOCK:
                _RESULTS[command_id] = {"command_id": command_id, "status": "queued"}
            _COMMANDS.put((command_id, payload))
            return self._send(202, {"command_id": command_id, "status": "queued",
                                    "result_url": "/v1/commands/" + command_id})
        except (UnicodeDecodeError, json.JSONDecodeError, ValueError) as exc:
            return self._send(400, {"error": "invalid request: " + str(exc)})

def start_server():
    global _SERVER, _THREAD
    with _LOCK:
        if _SERVER is not None:
            return status()
        _write_token()
        server = ThreadingHTTPServer((HOST, PORT), _Handler)
        server.daemon_threads = True
        _SERVER = server
        _THREAD = threading.Thread(target=server.serve_forever, name="DafeiyuNativeBridge", daemon=True)
        _THREAD.start()
    if not bpy.app.timers.is_registered(_pump_commands):
        bpy.app.timers.register(_pump_commands, first_interval=0.15, persistent=True)
    return status()

def stop_server():
    global _SERVER, _THREAD, _TOKEN
    with _LOCK:
        server, thread = _SERVER, _THREAD
        _SERVER, _THREAD, _TOKEN = None, None, None
    if server is not None:
        server.shutdown()
        server.server_close()
    if thread is not None and thread.is_alive():
        thread.join(timeout=2.0)
    if bpy.app.timers.is_registered(_pump_commands):
        bpy.app.timers.unregister(_pump_commands)
    return status()
