#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0
# Copyright (c) 2026 Aryalleh (https://github.com/Aryalleh)
# Required Notice: keep this header in all copies. Noncommercial use only; see LICENSE and NOTICE. [id: 5b9b284c-3659-4689-9f8c-2cfd5542ca9c]

import os, uuid
from pathlib import Path
from datetime import datetime
from flask import Flask, render_template, request, send_from_directory, flash, url_for, jsonify, session
from werkzeug.utils import secure_filename
import importlib.util

# ---------- import g.py dynamically without touching it ----------
def _import_g_module():
    try:
        import g  # type: ignore
        return g
    except Exception:
        here = Path(__file__).resolve().parent
        g_file = here / "g.py"
        spec = importlib.util.spec_from_file_location("g", str(g_file))
        if spec and spec.loader:
            g = importlib.util.module_from_spec(spec)  # type: ignore
            spec.loader.exec_module(g)  # type: ignore
            return g
        raise ImportError("Cannot import g.py")

g = _import_g_module()
CREATE_FN = getattr(g, "create_news_card_iran_layout", None)
if CREATE_FN is None:
    raise RuntimeError("create_news_card_iran_layout not found in g.py")
HAS_RTL_LIBS = getattr(g, "HAS_RTL_LIBS", False)

# ---------- import s.py (overlay compositor) ----------
import s  # our local compositor module

# ---------- paths & config ----------
BASE_DIR = Path(__file__).resolve().parent
UPLOAD_DIR = BASE_DIR / "uploads"
GEN_DIR = BASE_DIR / "generated"
UPLOAD_DIR.mkdir(exist_ok=True)
GEN_DIR.mkdir(exist_ok=True)

ALLOWED_IMG = {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".tif", ".tiff"}

app = Flask(__name__)
app.secret_key = os.environ.get("FLASK_SECRET_KEY", "dev-secret-key")
app.config["UPLOAD_FOLDER"] = str(UPLOAD_DIR)
app.config["GENERATED_FOLDER"] = str(GEN_DIR)

# ---------- helpers ----------
def _save_file(file_storage, allowed_exts, subdir: Path) -> str | None:
    if not file_storage or not getattr(file_storage, "filename", ""):
        return None
    filename = secure_filename(file_storage.filename)
    ext = Path(filename).suffix.lower()
    if ext not in allowed_exts:
        raise ValueError(f"Unsupported file type: {ext}")
    ts = datetime.utcnow().strftime("%Y%m%d-%H%M%S-%f")
    final_name = f"{Path(filename).stem}-{ts}{ext}"
    out_path = subdir / final_name
    file_storage.save(str(out_path))
    return str(out_path)

def _get_or_init_token() -> str:
    tok = session.get("token")
    if not tok:
        tok = uuid.uuid4().hex
        session["token"] = tok
    return tok

def _session_overlay_dir(token: str) -> Path:
    d = UPLOAD_DIR / "sessions" / token
    d.mkdir(parents=True, exist_ok=True)
    return d

def _current_overlay_relpath() -> str | None:
    tok = session.get("token")
    if not tok:
        return None
    token_dir = _session_overlay_dir(tok)
    candidates = sorted(token_dir.glob("*"), key=lambda p: p.stat().st_mtime, reverse=True)
    if not candidates:
        return None
    rel = candidates[0].relative_to(UPLOAD_DIR)
    return str(rel).replace(os.sep, "/")

def _compose_with_overlay_if_any(image_path: str, overlay_file) -> tuple[str, str | None]:
    """Save overlay to session dir if provided; otherwise reuse last.
    If overlay exists, composite and return new image_path; also return overlay relpath for UI.
    """
    tok = _get_or_init_token()
    token_dir = _session_overlay_dir(tok)
    stored_overlay_path = None

    # uploaded this time?
    if overlay_file and getattr(overlay_file, "filename", ""):
        stored_overlay_path = _save_file(overlay_file, ALLOWED_IMG, token_dir)
    else:
        # reuse last if exists
        candidates = sorted(token_dir.glob("*"), key=lambda p: p.stat().st_mtime, reverse=True)
        stored_overlay_path = str(candidates[0]) if candidates else None

    overlay_rel = None
    if stored_overlay_path:
        # build composite
        ts = datetime.utcnow().strftime("%Y%m%d-%H%M%S-%f")
        comp_path = str(UPLOAD_DIR / f"composite-{ts}.png")
        s.overlay_linear_composite(image_path, stored_overlay_path, comp_path)
        image_path = comp_path
        # expose for UI
        try:
            overlay_rel = str(Path(stored_overlay_path).relative_to(UPLOAD_DIR)).replace(os.sep, "/")
        except Exception:
            overlay_rel = None

    return image_path, overlay_rel

def _generate_card(from_request, is_preview=False) -> tuple[str, str | None]:
    title = (from_request.form.get("title") or "").strip()
    body = (from_request.form.get("body") or "").strip()

    bg_file = from_request.files.get("image")
    image_path = _save_file(bg_file, ALLOWED_IMG, UPLOAD_DIR)
    if not image_path:
        raise ValueError("تصویر ۱ (پس‌زمینه) الزامی است.")

    overlay_file = from_request.files.get("overlay_image")
    image_path, overlay_rel = _compose_with_overlay_if_any(image_path, overlay_file)

    if not title:
        raise ValueError("عنوان خبر الزامی است.")

    ts = datetime.utcnow().strftime("%Y%m%d-%H%M%S-%f")
    out_name = f"{'preview' if is_preview else 'card'}-{ts}.png"
    out_path = str(GEN_DIR / out_name)

    # Call g.py (unchanged)
    img = CREATE_FN(image_path=image_path, title=title, body=body, output_path=out_path)
    # Some create fns may already save; if not, we save it here
    if not Path(out_path).exists():
        img.save(out_path)

    return out_path, overlay_rel

# ---------- routes ----------
@app.route("/", methods=["GET"])
def home():
    _get_or_init_token()  # ensure session token exists
    overlay_rel = _current_overlay_relpath()
    overlay_url = url_for('serve_uploads', filename=overlay_rel) if overlay_rel else None
    return render_template("index.html", rtl_ready=HAS_RTL_LIBS, result_url=None, download_url=None, overlay_url=overlay_url)

@app.route("/preview", methods=["POST"])
def preview():
    try:
        out_path, overlay_rel = _generate_card(request, is_preview=True)
        result_url = url_for("serve_generated", filename=Path(out_path).name)
        overlay_url = url_for('serve_uploads', filename=overlay_rel) if overlay_rel else (_build_overlay_url_if_any())
        return jsonify({"url": result_url, "overlay_url": overlay_url})
    except Exception as e:
        return jsonify({"error": str(e)}), 400

@app.route("/generate", methods=["POST"])
def generate():
    try:
        out_path, overlay_rel = _generate_card(request, is_preview=False)
        result_url = url_for("serve_generated", filename=Path(out_path).name)
        overlay_url = url_for('serve_uploads', filename=overlay_rel) if overlay_rel else (_build_overlay_url_if_any())
        return render_template("index.html", rtl_ready=HAS_RTL_LIBS, result_url=result_url, download_url=result_url, overlay_url=overlay_url)
    except Exception as e:
        flash(str(e), "error")
        overlay_url = _build_overlay_url_if_any()
        return render_template("index.html", rtl_ready=HAS_RTL_LIBS, result_url=None, download_url=None, overlay_url=overlay_url), 400

def _build_overlay_url_if_any():
    rel = _current_overlay_relpath()
    return url_for('serve_uploads', filename=rel) if rel else None

@app.route("/generated/<path:filename>")
def serve_generated(filename):
    return send_from_directory(app.config["GENERATED_FOLDER"], filename, as_attachment=False)

@app.route("/uploads/<path:filename>")
def serve_uploads(filename):
    return send_from_directory(app.config["UPLOAD_FOLDER"], filename, as_attachment=False)

if __name__ == "__main__":
    app.run(debug=True, port=2020)
