#!/usr/bin/env python3
"""Local Dafeiyu session bridge. Run with the bundled BlenderDA Python runtime."""
import json
import math
import os
import subprocess
import sys
import threading
import time
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

sys.path.insert(0, str(Path(__file__).resolve().parent))
from desktop_input import execute_visible_input

ROOT = Path(__file__).resolve().parents[1]
ENGINE = Path(os.environ.get("DAFEIYU_ENGINE", str(ROOT / "runtime" / "windows-x64" / "blender.exe"))).resolve()
WORKER = ROOT / "scripts" / "blenderda_worker.py"
UI = ROOT / "workstation" / "index.html"
DATA = ROOT / "workspace" / "sessions"
BRIDGE = ROOT / "workspace" / "bridge"
INBOX = BRIDGE / "inbox"
OUTBOX = BRIDGE / "outbox"
STATUS_FILE = BRIDGE / "status.json"
UI_COMMANDS = {"PING", "CREATE_PRIMITIVE", "SET_TRANSFORM", "ENTER_SCULPT",
               "EXIT_SCULPT", "SET_SCULPT_BRUSH", "SET_SCULPT_SYMMETRY",
               "SET_SCULPT_BRUSH_SETTINGS", "SCULPT_STROKE", "SAVE_PROJECT", "UNDO", "REDO"}
UI_PRIMITIVES = {"CUBE", "UV_SPHERE", "ICO_SPHERE", "CYLINDER", "CONE", "TORUS", "PLANE"}
UI_BRUSHES = {"Draw", "Smooth", "Grab", "Clay", "Crease"}
TASKS = {}
LOCK = threading.RLock()
HOST = "127.0.0.1"
PORT = int(os.environ.get("DAFEIYU_PORT", "8765"))


def _finite_vector(value, key):
    if not isinstance(value, list) or len(value) != 3:
        raise ValueError(key + " must contain exactly three numbers")
    result = [float(item) for item in value]
    if not all(math.isfinite(item) for item in result):
        raise ValueError(key + " must contain finite numbers")
    return result


def validate_ui_command(request):
    if not isinstance(request, dict):
        raise ValueError("expected a JSON object")
    command = str(request.get("command", "")).upper()
    if command not in UI_COMMANDS:
        raise ValueError("unsupported native UI command")
    payload = request.get("payload", {})
    if not isinstance(payload, dict):
        raise ValueError("payload must be an object")
    clean = {}
    if command == "CREATE_PRIMITIVE":
        primitive = str(payload.get("primitive", "CUBE")).upper()
        if primitive not in UI_PRIMITIVES:
            raise ValueError("unsupported primitive")
        clean = {"primitive": primitive,
                 "name": str(payload.get("name", "Dafeiyu_Object"))[:96]}
        for key in ("location", "rotation_euler", "scale"):
            if key in payload:
                clean[key] = _finite_vector(payload[key], key)
    elif command == "SET_TRANSFORM":
        obj = payload.get("object")
        if not isinstance(obj, str) or not obj.strip():
            raise ValueError("object is required")
        clean["object"] = obj[:128]
        for key in ("location", "rotation_euler", "scale"):
            if key in payload:
                clean[key] = _finite_vector(payload[key], key)
        if len(clean) == 1:
            raise ValueError("at least one transform value is required")
    elif command == "SET_SCULPT_BRUSH":
        brush = str(payload.get("brush", ""))
        if brush not in UI_BRUSHES:
            raise ValueError("unsupported sculpt brush")
        clean["brush"] = brush
    elif command == "SET_SCULPT_SYMMETRY":
        if not isinstance(payload.get("enabled"), bool):
            raise ValueError("enabled must be boolean")
        clean["enabled"] = payload["enabled"]
    elif command == "SET_SCULPT_BRUSH_SETTINGS":
        if "size" in payload:
            size = int(payload["size"])
            if not 1 <= size <= 5000:
                raise ValueError("brush size must be between 1 and 5000")
            clean["size"] = size
        if "strength" in payload:
            strength = float(payload["strength"])
            if not math.isfinite(strength) or not 0.0 <= strength <= 1.0:
                raise ValueError("brush strength must be between 0 and 1")
            clean["strength"] = strength
        if not clean:
            raise ValueError("size or strength is required")
    elif command == "SCULPT_STROKE":
        points = payload.get("points")
        if not isinstance(points, list) or not 2 <= len(points) <= 256:
            raise ValueError("SCULPT_STROKE requires 2..256 viewport points")
        clean_points = []
        for point in points:
            if not isinstance(point, dict):
                raise ValueError("each stroke point must be an object")
            x, y = float(point.get("x", -1)), float(point.get("y", -1))
            pressure = float(point.get("pressure", 1.0))
            if not all(math.isfinite(v) for v in (x, y, pressure)):
                raise ValueError("stroke coordinates and pressure must be finite")
            if not 0.0 <= x <= 1.0 or not 0.0 <= y <= 1.0:
                raise ValueError("stroke coordinates must be normalized to 0..1")
            if not 0.0 <= pressure <= 1.0:
                raise ValueError("stroke pressure must be between 0 and 1")
            clean_points.append({"x": x, "y": y, "pressure": pressure})
        clean["points"] = clean_points
        if "size" in payload:
            size = int(payload["size"])
            if not 1 <= size <= 5000:
                raise ValueError("stroke size must be between 1 and 5000")
            clean["size"] = size
    elif command == "SAVE_PROJECT":
        path = payload.get("path")
        if not isinstance(path, str) or not path.strip():
            raise ValueError("path is required")
        clean["path"] = path
    elif command == "ENTER_SCULPT" and payload.get("object"):
        clean["object"] = str(payload["object"])[:128]
    return command, clean

def publish(task_id, status, message, **extra):
    event = {"time": time.time(), "status": status, "message": message, **extra}
    with LOCK:
        task = TASKS[task_id]
        task["status"] = status
        task["events"].append(event)
        task.update(extra)


def run_task(task_id, request):
    folder = DATA / task_id
    folder.mkdir(parents=True, exist_ok=True)
    request_path = folder / "request.json"
    request["output_dir"] = str(folder / "output")
    request_path.write_text(json.dumps(request, ensure_ascii=False, indent=2), encoding="utf-8")
    publish(task_id, "running", "BlenderDA 正在执行建模任务")
    command = [str(ENGINE), "--background", "--python", str(WORKER),
               "--", "--request", str(request_path)]
    try:
        proc = subprocess.Popen(command, cwd=str(ROOT), stdout=subprocess.PIPE,
                                stderr=subprocess.STDOUT, text=True, encoding="utf-8",
                                errors="replace")
        output, _ = proc.communicate()
        (folder / "worker.log").write_text(output or "", encoding="utf-8")
        if proc.returncode:
            publish(task_id, "failed", "BlenderDA 执行失败", exit_code=proc.returncode,
                    log_path=str(folder / "worker.log"))
            return
        report_path = folder / "output" / "production-report.json"
        if not report_path.is_file():
            publish(task_id, "failed", "引擎未生成 production-report.json",
                    log_path=str(folder / "worker.log"))
            return
        report = json.loads(report_path.read_text(encoding="utf-8"))
        publish(task_id, "completed", "模型任务已完成", report=report,
                preview=report.get("preview"), project=report.get("blend"),
                log_path=str(folder / "worker.log"))
    except Exception as exc:
        publish(task_id, "failed", "启动 BlenderDA 时发生异常", error=str(exc))


class Handler(BaseHTTPRequestHandler):
    server_version = "DafeiyuLocalBridge/0.1"

    def log_message(self, fmt, *args):
        print("[DafeiyuBridge] " + (fmt % args))

    def send_json(self, status, value):
        body = json.dumps(value, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        path = urlparse(self.path).path
        if path == "/":
            if not UI.is_file():
                return self.send_json(404, {"error": "workstation UI missing"})
            body = UI.read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        if path == "/api/health":
            ui_status = {}
            if STATUS_FILE.is_file():
                try:
                    ui_status = json.loads(STATUS_FILE.read_text(encoding="utf-8"))
                except (OSError, json.JSONDecodeError):
                    ui_status = {}
            ui_connected = bool(ui_status.get("ui_process")) and time.time() - ui_status.get("updated_at", 0) < 10
            return self.send_json(200, {"ok": True, "engine": "BlenderDA",
                                        "engine_exists": ENGINE.is_file(), "ui_connected": ui_connected,
                                        "ui_status": ui_status, "port": PORT})
        if path == "/api/viewport/status":
            if not STATUS_FILE.is_file():
                return self.send_json(503, {"ok": False, "ui_connected": False,
                                            "error": "Interactive BlenderDA UI is not connected"})
            try:
                status = json.loads(STATUS_FILE.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                return self.send_json(503, {"ok": False, "error": "UI status is unavailable"})
            return self.send_json(200, status)
        parts = path.strip("/").split("/")
        if len(parts) == 4 and parts[:3] == ["api", "viewport", "commands"]:
            result_path = OUTBOX / (parts[3] + ".json")
            if not result_path.is_file():
                return self.send_json(202, {"command_id": parts[3], "status": "pending"})
            try:
                return self.send_json(200, json.loads(result_path.read_text(encoding="utf-8")))
            except (OSError, json.JSONDecodeError):
                return self.send_json(500, {"error": "command result is unreadable"})
        if len(parts) == 4 and parts[:2] == ["api", "tasks"] and parts[3] == "preview":
            with LOCK:
                task = TASKS.get(parts[2])
                preview = task.get("preview") if task else None
            if not preview or not Path(preview).is_file():
                return self.send_json(404, {"error": "preview not ready"})
            body = Path(preview).read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", "image/png")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)
            return
        if len(parts) == 3 and parts[0] == "api" and parts[1] == "tasks":
            with LOCK:
                task = TASKS.get(parts[2])
                if task is None:
                    return self.send_json(404, {"error": "task not found"})
                return self.send_json(200, task)
        return self.send_json(404, {"error": "not found"})

    def do_POST(self):
        path = urlparse(self.path).path
        if path not in ("/api/tasks", "/api/viewport/commands", "/api/desktop/input"):
            return self.send_json(404, {"error": "not found"})
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if length <= 0 or length > 2 * 1024 * 1024:
                return self.send_json(413, {"error": "request body must be 1..2097152 bytes"})
            request = json.loads(self.rfile.read(length).decode("utf-8"))
            if path == "/api/desktop/input":
                if not isinstance(request, dict):
                    return self.send_json(400, {"error": "expected a JSON object"})
                actions = request.get("actions")
                if not isinstance(actions, list) or not 1 <= len(actions) <= 128:
                    return self.send_json(400, {"error": "actions must contain 1..128 items"})
                allowed_types = {"move", "button_down", "button_up", "click", "key_down", "key_up", "key_press", "wheel"}
                allowed_keys = {"ENTER", "ESC", "TAB", "SPACE", "CTRL", "SHIFT", "ALT",
                                "G", "R", "S", "X", "Y", "Z", "A", "B", "C", "D", "F",
                                "M", "O", "P", "Q", "W"}
                allowed_buttons = {"left", "right", "middle"}
                for action in actions:
                    if not isinstance(action, dict) or str(action.get("type", "")).lower() not in allowed_types:
                        return self.send_json(400, {"error": "unsupported desktop input action"})
                    kind = str(action["type"]).lower()
                    if kind == "move":
                        try:
                            x, y = float(action["x"]), float(action["y"])
                        except (KeyError, TypeError, ValueError):
                            return self.send_json(400, {"error": "move requires numeric x and y"})
                        if not (math.isfinite(x) and math.isfinite(y) and 0 <= x <= 1 and 0 <= y <= 1):
                            return self.send_json(400, {"error": "move coordinates must be normalized to 0..1"})
                    elif kind in {"button_down", "button_up", "click"}:
                        if str(action.get("button", "left")).lower() not in allowed_buttons:
                            return self.send_json(400, {"error": "unsupported mouse button"})
                    elif kind in {"key_down", "key_up", "key_press"}:
                        if str(action.get("key", "")).upper() not in allowed_keys:
                            return self.send_json(400, {"error": "unsupported keyboard key"})
                    elif kind == "wheel":
                        try:
                            delta = int(action.get("delta", 0))
                        except (TypeError, ValueError):
                            return self.send_json(400, {"error": "wheel delta must be an integer"})
                        if delta == 0 or not -1200 <= delta <= 1200:
                            return self.send_json(400, {"error": "wheel delta must be between -1200 and 1200"})
                if not STATUS_FILE.is_file():
                    return self.send_json(503, {"error": "Interactive BlenderDA UI is not connected"})
                try:
                    ui_status = json.loads(STATUS_FILE.read_text(encoding="utf-8"))
                    if time.time() - float(ui_status.get("updated_at", 0)) > 10:
                        return self.send_json(503, {"error": "BlenderDA UI heartbeat is stale"})
                    pid = int(ui_status.get("pid", 0))
                    if pid <= 0:
                        return self.send_json(503, {"error": "BlenderDA process id is unavailable"})
                except (OSError, ValueError, TypeError, json.JSONDecodeError):
                    return self.send_json(503, {"error": "BlenderDA UI status is unreadable"})
                try:
                    result = execute_visible_input(pid, actions)
                    return self.send_json(200, {"status": "completed", "result": result})
                except (OSError, RuntimeError, ValueError, KeyError) as exc:
                    return self.send_json(409, {"status": "failed", "error": str(exc)})
            if path == "/api/viewport/commands":
                try:
                    command, payload = validate_ui_command(request)
                except (TypeError, ValueError, OverflowError) as exc:
                    return self.send_json(400, {"error": str(exc), "allowed": sorted(UI_COMMANDS)})
                if not STATUS_FILE.is_file():
                    return self.send_json(503, {"error": "Interactive BlenderDA UI is not connected"})
                try:
                    ui_status = json.loads(STATUS_FILE.read_text(encoding="utf-8"))
                    if time.time() - float(ui_status.get("updated_at", 0)) > 10:
                        return self.send_json(503, {"error": "Interactive BlenderDA UI heartbeat is stale"})
                except (OSError, ValueError, json.JSONDecodeError):
                    return self.send_json(503, {"error": "Interactive BlenderDA UI status is unreadable"})
                command_id = uuid.uuid4().hex
                INBOX.mkdir(parents=True, exist_ok=True)
                command_path = INBOX / (command_id + ".json")
                temp_path = command_path.with_suffix(".tmp")
                temp_path.write_text(json.dumps({"command": command, "payload": payload},
                                                ensure_ascii=False), encoding="utf-8")
                os.replace(str(temp_path), str(command_path))
                return self.send_json(202, {"command_id": command_id, "status": "queued",
                                            "result_url": "/api/viewport/commands/" + command_id})
            if not isinstance(request, dict) or not isinstance(request.get("objects", []), list):
                return self.send_json(400, {"error": "expected a scene-request JSON object"})
            if not isinstance(request.get("project_name"), str) or not request["project_name"].strip():
                return self.send_json(400, {"error": "project_name is required"})
            if not ENGINE.is_file() or not WORKER.is_file():
                return self.send_json(503, {"error": "bundled BlenderDA runtime or worker is missing"})
            task_id = uuid.uuid4().hex[:12]
            task = {"task_id": task_id, "status": "queued", "events": [],
                    "created_at": time.time()}
            with LOCK:
                TASKS[task_id] = task
            publish(task_id, "queued", "任务已进入本地队列")
            thread = threading.Thread(target=run_task, args=(task_id, request), daemon=True)
            thread.start()
            return self.send_json(202, {"task_id": task_id, "status": "queued",
                                        "status_url": "/api/tasks/" + task_id})
        except (UnicodeDecodeError, json.JSONDecodeError, ValueError) as exc:
            return self.send_json(400, {"error": "invalid JSON: " + str(exc)})


def main():
    if not ENGINE.is_file():
        raise SystemExit("Bundled BlenderDA runtime not found: " + str(ENGINE))
    DATA.mkdir(parents=True, exist_ok=True)
    INBOX.mkdir(parents=True, exist_ok=True)
    OUTBOX.mkdir(parents=True, exist_ok=True)
    httpd = ThreadingHTTPServer((HOST, PORT), Handler)
    print("DAFEIYU_BRIDGE_READY=http://%s:%s" % (HOST, PORT), flush=True)
    httpd.serve_forever()


if __name__ == "__main__":
    main()
