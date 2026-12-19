#!/usr/bin/env python3
"""Private HTTP bridge between Corner Bot's Worker and headless Blender.

The bridge accepts a constrained scene description, never arbitrary Python.
Blender is launched as a separate process for each job and writes a .blend file
plus a PNG preview. The Worker persists both artifacts in R2.
"""

import base64
import json
import logging
import os
import subprocess
import tempfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

HOST = "0.0.0.0"
PORT = 8788
MAX_BODY_BYTES = 18 * 1024 * 1024
MAX_PROJECT_BYTES = 12 * 1024 * 1024
MAX_OBJECTS = 64
ALLOWED_TYPES = {"cube", "cylinder", "sphere", "cone", "torus", "plane", "text"}
APP_DIR = Path("/app")
WORK_DIR = Path("/tmp/cornerbot-blender")

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")


def send_json(handler, status, payload):
    raw = json.dumps(payload, separators=(",", ":")).encode("utf-8")
    handler.send_response(status)
    handler.send_header("Content-Type", "application/json; charset=utf-8")
    handler.send_header("Content-Length", str(len(raw)))
    handler.send_header("Cache-Control", "no-store")
    handler.end_headers()
    handler.wfile.write(raw)


def finite_vector(value, length, label, low=-1000.0, high=1000.0):
    if not isinstance(value, list) or len(value) != length:
        raise ValueError(f"{label} must contain {length} numbers")
    result = []
    for item in value:
        if isinstance(item, bool) or not isinstance(item, (int, float)):
            raise ValueError(f"{label} must contain only numbers")
        number = float(item)
        if number != number or number in (float("inf"), float("-inf")) or number < low or number > high:
            raise ValueError(f"{label} contains an out-of-range number")
        result.append(number)
    return result


def validate_plan(plan):
    if not isinstance(plan, dict):
        raise ValueError("Scene plan must be an object")

    title = plan.get("title", "Corner Bot model")
    if not isinstance(title, str) or not title.strip() or len(title) > 100:
        raise ValueError("Scene title is invalid")

    objects = plan.get("objects")
    if not isinstance(objects, list) or not objects or len(objects) > MAX_OBJECTS:
        raise ValueError(f"Scene must contain between 1 and {MAX_OBJECTS} objects")

    cleaned = []
    for index, item in enumerate(objects):
        if not isinstance(item, dict):
            raise ValueError(f"Object {index + 1} is invalid")
        kind = item.get("type")
        if kind not in ALLOWED_TYPES:
            raise ValueError(f"Object {index + 1} has an unsupported type")

        name = item.get("name", f"Object {index + 1}")
        if not isinstance(name, str) or not name.strip() or len(name) > 64:
            raise ValueError(f"Object {index + 1} has an invalid name")

        location = finite_vector(item.get("location", [0, 0, 0]), 3, "location")
        rotation = finite_vector(item.get("rotation_degrees", [0, 0, 0]), 3, "rotation", -3600, 3600)
        scale = finite_vector(item.get("scale", [1, 1, 1]), 3, "scale", 0.001, 100)

        material = item.get("material", {})
        if not isinstance(material, dict):
            raise ValueError(f"Object {index + 1} material is invalid")
        color = finite_vector(material.get("color", [0.35, 0.48, 0.7, 1]), 4, "material color", 0, 1)
        metallic = material.get("metallic", 0.0)
        roughness = material.get("roughness", 0.45)
        for label, value in (("metallic", metallic), ("roughness", roughness)):
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not 0 <= float(value) <= 1:
                raise ValueError(f"{label} must be between 0 and 1")

        bevel = item.get("bevel", 0.0)
        if isinstance(bevel, bool) or not isinstance(bevel, (int, float)) or not 0 <= float(bevel) <= 0.5:
            raise ValueError("bevel must be between 0 and 0.5")

        text = item.get("text", "")
        if kind == "text" and (not isinstance(text, str) or not text.strip() or len(text) > 120):
            raise ValueError("Text objects need text between 1 and 120 characters")

        cleaned.append({
            "type": kind,
            "name": name.strip(),
            "location": location,
            "rotation_degrees": rotation,
            "scale": scale,
            "material": {
                "color": color,
                "metallic": float(metallic),
                "roughness": float(roughness),
            },
            "bevel": float(bevel),
            "text": text,
        })

    camera = plan.get("camera", {})
    if not isinstance(camera, dict):
        raise ValueError("Camera settings are invalid")
    camera_location = finite_vector(camera.get("location", [7, -9, 7]), 3, "camera location")
    camera_target = finite_vector(camera.get("target", [0, 0, 0]), 3, "camera target")
    background = finite_vector(plan.get("background_color", [0.018, 0.022, 0.03, 1]), 4, "background color", 0, 1)

    return {
        "title": title.strip(),
        "description": str(plan.get("description", ""))[:500],
        "objects": cleaned,
        "camera": {"location": camera_location, "target": camera_target},
        "background_color": background,
        "ground": bool(plan.get("ground", True)),
    }


class Handler(BaseHTTPRequestHandler):
    server_version = "CornerBotBlender/1.0"

    def log_message(self, fmt, *args):
        logging.info("%s - %s", self.address_string(), fmt % args)

    def do_GET(self):
        if self.path == "/health":
            send_json(self, 200, {"ok": True, "service": "cornerbot-blender-renderer"})
            return
        send_json(self, 404, {"error": "Not found"})

    def do_POST(self):
        if self.path != "/generate":
            send_json(self, 404, {"error": "Not found"})
            return

        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            send_json(self, 400, {"error": "Invalid Content-Length"})
            return
        if length <= 0 or length > MAX_BODY_BYTES:
            send_json(self, 413, {"error": "Request body is empty or too large"})
            return

        try:
            body = json.loads(self.rfile.read(length))
            plan = validate_plan(body.get("scene"))
            existing_encoded = body.get("existingProjectBase64")
            with tempfile.TemporaryDirectory(prefix="job-", dir=str(WORK_DIR)) as temp_dir:
                temp = Path(temp_dir)
                plan_path = temp / "scene.json"
                blend_path = temp / "project.blend"
                preview_path = temp / "preview.png"
                plan_path.write_text(json.dumps(plan), encoding="utf-8")

                command = ["blender", "-b"]
                if existing_encoded:
                    if not isinstance(existing_encoded, str) or len(existing_encoded) > ((MAX_PROJECT_BYTES + 2) // 3) * 4:
                        raise ValueError("Existing Blender project is too large")
                    existing_bytes = base64.b64decode(existing_encoded, validate=True)
                    if len(existing_bytes) > MAX_PROJECT_BYTES:
                        raise ValueError("Existing Blender project is too large")
                    input_path = temp / "existing.blend"
                    input_path.write_bytes(existing_bytes)
                    command.append(str(input_path))
                else:
                    command.append("--factory-startup")

                command.extend([
                    "--python", str(APP_DIR / "render_scene.py"),
                    "--",
                    "--plan", str(plan_path),
                    "--blend-out", str(blend_path),
                    "--preview-out", str(preview_path),
                ])

                logging.info("Starting Blender job for %d objects", len(plan["objects"]))
                result = subprocess.run(
                    command,
                    capture_output=True,
                    text=True,
                    timeout=300,
                    check=False,
                )
                if result.returncode != 0:
                    details = (result.stderr or result.stdout or "Blender exited unexpectedly")[-3500:]
                    logging.error("Blender failed: %s", details)
                    send_json(self, 502, {"error": "Blender could not render this scene", "details": details})
                    return

                if not blend_path.is_file() or not preview_path.is_file():
                    send_json(self, 502, {"error": "Blender did not produce both project and preview files"})
                    return

                blend_bytes = blend_path.read_bytes()
                preview_bytes = preview_path.read_bytes()
                if len(blend_bytes) > MAX_PROJECT_BYTES:
                    send_json(self, 413, {"error": "Generated Blender project exceeded the storage limit"})
                    return

                send_json(self, 200, {
                    "title": plan["title"],
                    "description": plan["description"],
                    "previewPngBase64": base64.b64encode(preview_bytes).decode("ascii"),
                    "blendFileBase64": base64.b64encode(blend_bytes).decode("ascii"),
                    "previewBytes": len(preview_bytes),
                    "blendBytes": len(blend_bytes),
                })
        except json.JSONDecodeError:
            send_json(self, 400, {"error": "Request body must be valid JSON"})
        except subprocess.TimeoutExpired:
            send_json(self, 504, {"error": "Blender rendering exceeded the 5-minute job limit"})
        except (ValueError, TypeError) as error:
            send_json(self, 400, {"error": str(error)})
        except Exception:
            logging.exception("Unexpected renderer error")
            send_json(self, 500, {"error": "Unexpected renderer error"})

    def do_HEAD(self):
        if self.path == "/health":
            self.send_response(200)
            self.send_header("Content-Length", "0")
            self.end_headers()
        else:
            self.send_response(404)
            self.end_headers()


if __name__ == "__main__":
    WORK_DIR.mkdir(parents=True, exist_ok=True)
    ThreadingHTTPServer((HOST, PORT), Handler).serve_forever()
