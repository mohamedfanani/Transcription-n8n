"""
Climatrack Audio Analysis API
Backend-only Flask API for n8n integration.
n8n sends audio via POST -> processes with analyze_audio -> saves & returns JSON.
"""

import os
import json
import uuid
from datetime import datetime
from flask import Flask, request, jsonify, send_from_directory
from werkzeug.utils import secure_filename
from analyze_audio import analyze_audio

# ─── Configuration ───────────────────────────────────────
app = Flask(__name__)

# Folders
UPLOAD_FOLDER = os.path.join(os.path.dirname(os.path.abspath(__file__)), "uploads")
OUTPUT_FOLDER = os.path.join(os.path.dirname(os.path.abspath(__file__)), "output")

os.makedirs(UPLOAD_FOLDER, exist_ok=True)
os.makedirs(OUTPUT_FOLDER, exist_ok=True)

# Allowed audio extensions
ALLOWED_EXTENSIONS = {"wav", "mp3", "ogg", "flac", "m4a", "webm", "aac", "wma"}

# API Key for security (change this in production!)
API_KEY = os.environ.get("API_KEY", "changez-moi-en-production")

# Max file size: 50 MB
app.config["MAX_CONTENT_LENGTH"] = 50 * 1024 * 1024


# ─── Helpers ─────────────────────────────────────────────
def allowed_file(filename):
    """Check if uploaded file has an allowed extension."""
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS


def verify_api_key():
    """Verify the API key from the request header."""
    key = request.headers.get("X-API-Key", "")
    if key != API_KEY:
        return False
    return True


def generate_unique_filename(original_filename):
    """Generate a unique filename using timestamp + UUID."""
    ext = original_filename.rsplit(".", 1)[1].lower() if "." in original_filename else "wav"
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    unique_id = str(uuid.uuid4())[:8]
    return f"audio_{timestamp}_{unique_id}.{ext}"


# ─── Routes ──────────────────────────────────────────────

@app.route("/health", methods=["GET"])
def health_check():
    """Health check endpoint for monitoring."""
    return jsonify({
        "status": "ok",
        "service": "Climatrack Audio Analysis API",
        "timestamp": datetime.now().isoformat()
    }), 200


@app.route("/analyze", methods=["POST"])
def analyze():
    """
    Main endpoint: receive audio file, analyze it, return JSON result.
    
    Usage from n8n (HTTP Request node):
        Method: POST
        URL: https://your-domain.com/analyze
        Headers: X-API-Key: your-api-key
        Body: multipart/form-data with field "audio" containing the audio file
    """
    # 1. Verify API key
    if not verify_api_key():
        return jsonify({"error": "Unauthorized. Invalid API key."}), 401

    # 2. Check if audio file is present
    if "audio" not in request.files:
        return jsonify({"error": "No audio file provided. Use field name 'audio'."}), 400

    audio_file = request.files["audio"]

    if audio_file.filename == "":
        return jsonify({"error": "Empty filename."}), 400

    if not allowed_file(audio_file.filename):
        return jsonify({
            "error": f"File type not allowed. Allowed types: {', '.join(ALLOWED_EXTENSIONS)}"
        }), 400

    # 3. Save uploaded file temporarily
    safe_name = generate_unique_filename(secure_filename(audio_file.filename))
    upload_path = os.path.join(UPLOAD_FOLDER, safe_name)
    audio_file.save(upload_path)

    try:
        # 4. Run audio analysis
        print(f"[API] Processing: {safe_name}")
        result = analyze_audio(upload_path, OUTPUT_FOLDER)

        # 5. Save result as unique JSON file
        json_filename = safe_name.rsplit(".", 1)[0] + ".json"
        json_path = os.path.join(OUTPUT_FOLDER, json_filename)
        with open(json_path, "w", encoding="utf-8") as f:
            json.dump(result, f, indent=4, ensure_ascii=False)

        print(f"[API] Result saved: {json_filename}")

        # 6. Return the JSON result
        return jsonify({
            "success": True,
            "result_file": json_filename,
            "data": result
        }), 200

    except Exception as e:
        import traceback
        traceback.print_exc()
        return jsonify({
            "error": f"Analysis failed: {str(e)}"
        }), 500

    finally:
        # 7. Clean up uploaded audio file to save disk space
        if os.path.exists(upload_path):
            os.remove(upload_path)
            print(f"[API] Cleaned up: {safe_name}")


@app.route("/results", methods=["GET"])
def list_results():
    """List all saved JSON result files."""
    if not verify_api_key():
        return jsonify({"error": "Unauthorized."}), 401

    files = []
    for f in os.listdir(OUTPUT_FOLDER):
        if f.endswith(".json"):
            filepath = os.path.join(OUTPUT_FOLDER, f)
            files.append({
                "filename": f,
                "size_bytes": os.path.getsize(filepath),
                "created": datetime.fromtimestamp(os.path.getctime(filepath)).isoformat()
            })

    # Sort by creation date, newest first
    files.sort(key=lambda x: x["created"], reverse=True)

    return jsonify({
        "count": len(files),
        "results": files
    }), 200


@app.route("/results/<filename>", methods=["GET"])
def get_result(filename):
    """Download a specific JSON result file."""
    if not verify_api_key():
        return jsonify({"error": "Unauthorized."}), 401

    safe_name = secure_filename(filename)
    if not safe_name.endswith(".json"):
        return jsonify({"error": "Only JSON files can be retrieved."}), 400

    filepath = os.path.join(OUTPUT_FOLDER, safe_name)
    if not os.path.exists(filepath):
        return jsonify({"error": f"File '{safe_name}' not found."}), 404

    return send_from_directory(OUTPUT_FOLDER, safe_name, mimetype="application/json")


@app.route("/results/<filename>", methods=["DELETE"])
def delete_result(filename):
    """Delete a specific JSON result file."""
    if not verify_api_key():
        return jsonify({"error": "Unauthorized."}), 401

    safe_name = secure_filename(filename)
    filepath = os.path.join(OUTPUT_FOLDER, safe_name)
    if not os.path.exists(filepath):
        return jsonify({"error": f"File '{safe_name}' not found."}), 404

    os.remove(filepath)
    return jsonify({"success": True, "message": f"Deleted {safe_name}"}), 200


# ─── Run ─────────────────────────────────────────────────
if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    debug = os.environ.get("FLASK_DEBUG", "false").lower() == "true"
    print(f"🚀 Climatrack Audio API starting on port {port}")
    print(f"   POST /analyze      — Send audio for analysis")
    print(f"   GET  /results      — List all results")
    print(f"   GET  /results/<f>  — Download a result")
    print(f"   GET  /health       — Health check")
    app.run(host="0.0.0.0", port=port, debug=debug)
