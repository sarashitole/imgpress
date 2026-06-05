import os, uuid, shutil, zipfile, threading, json, time
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor, as_completed
from flask import Flask, request, jsonify, Response, send_file, render_template
from flask_cors import CORS
from core.processor import is_image, compress, out_ext

BASE   = Path(__file__).parent
TEMP   = BASE / "temp";   TEMP.mkdir(exist_ok=True)
OUTPUT = BASE / "output"; OUTPUT.mkdir(exist_ok=True)
WORKERS = max(1, (os.cpu_count() or 2) - 1)

app = Flask(__name__, template_folder="templates", static_folder="static")
app.config["MAX_CONTENT_LENGTH"] = 4096 * 1024 * 1024
CORS(app)

JOBS: dict[str, dict] = {}

# ── helpers ───────────────────────────────────────────────────────────────────
def human(b):
    for u in ("B","KB","MB","GB"):
        if b < 1024: return f"{b:.1f} {u}"
        b /= 1024
    return f"{b:.1f} TB"

def _compress_one(args):
    src, dst = Path(args[0]), Path(args[1])
    return compress(src, dst)

# ── pipeline (background thread) ──────────────────────────────────────────────
def run_pipeline(job_id, src_dir, out_dir):
    job = JOBS[job_id]
    try:
        job["status"] = "scanning"
        all_files = [f for f in sorted(src_dir.rglob("*")) if f.is_file()]
        images    = [f for f in all_files if is_image(f)]
        others    = [f for f in all_files if not is_image(f)]

        job["total_files"]  = len(all_files)
        job["total_images"] = len(images)

        # copy non-images
        for f in others:
            rel = f.relative_to(src_dir)
            dst = out_dir / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(f, dst)

        job["status"] = "processing"

        # build task list
        tasks = []
        for f in images:
            rel     = f.relative_to(src_dir)
            new_name = f.stem + out_ext(f.suffix)
            dst     = out_dir / rel.parent / new_name
            dst.parent.mkdir(parents=True, exist_ok=True)
            tasks.append((str(f), str(dst)))

        orig_total = comp_total = 0
        done = 0

        with ProcessPoolExecutor(max_workers=WORKERS) as pool:
            futures = {pool.submit(_compress_one, t): t for t in tasks}
            for fut in as_completed(futures):
                orig, comp, err = fut.result()
                orig_total += orig
                comp_total += comp
                done += 1
                job["processed"]        = done
                job["original_bytes"]   = orig_total
                job["compressed_bytes"] = comp_total
                job["failed"]          += (1 if err else 0)

        # zip
        job["status"] = "packaging"
        zip_path = OUTPUT / f"{out_dir.name}.zip"
        with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED, allowZip64=True) as zf:
            for f in sorted(out_dir.rglob("*")):
                if f.is_file():
                    zf.write(f, f.relative_to(out_dir.parent))
        job["zip_path"] = str(zip_path)
        job["status"]   = "done"

    except Exception as e:
        job["status"] = "error"
        job["error"]  = str(e)

# ── routes ────────────────────────────────────────────────────────────────────
@app.route("/")
def index():
    return render_template("index.html")

@app.route("/api/upload", methods=["POST"])
def upload():
    files = request.files.getlist("files")
    if not files:
        return jsonify(error="No files"), 400

    job_id  = uuid.uuid4().hex
    src_dir = TEMP / job_id / "input"; src_dir.mkdir(parents=True)
    out_dir = OUTPUT / f"{job_id}_Compressed"; out_dir.mkdir(parents=True)

    for f in files:
        rel  = f.filename or "file"
        dest = src_dir / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        f.save(dest)

    JOBS[job_id] = {
        "status":"pending","total_files":0,"total_images":0,
        "processed":0,"failed":0,"original_bytes":0,"compressed_bytes":0,
        "zip_path":None,"error":""
    }
    threading.Thread(target=run_pipeline, args=(job_id, src_dir, out_dir), daemon=True).start()
    return jsonify(job_id=job_id), 202

@app.route("/api/jobs/<job_id>/stream")
def stream(job_id):
    if job_id not in JOBS:
        return jsonify(error="Not found"), 404
    def gen():
        terminal = {"done","error"}
        while True:
            j = JOBS[job_id]
            ob, cb = j["original_bytes"], j["compressed_bytes"]
            saved  = max(0, ob - cb)
            pct    = round(saved/ob*100,1) if ob else 0
            prog   = round(j["processed"]/j["total_images"]*100,1) if j["total_images"] else 0
            data   = {**j, "saved_bytes":saved,"saved_pct":pct,"progress_pct":prog,
                      "original_human":human(ob),"compressed_human":human(cb),"saved_human":human(saved),
                      "zip_ready": bool(j["zip_path"] and Path(j["zip_path"]).exists())}
            data.pop("zip_path", None)
            yield f"data: {json.dumps(data)}\n\n"
            if j["status"] in terminal: break
            time.sleep(0.35)
    return Response(gen(), mimetype="text/event-stream",
                    headers={"Cache-Control":"no-cache","X-Accel-Buffering":"no"})

@app.route("/api/jobs/<job_id>/download")
def download(job_id):
    j = JOBS.get(job_id)
    if not j or j["status"] != "done": return jsonify(error="Not ready"), 409
    zp = Path(j["zip_path"])
    return send_file(zp, as_attachment=True, download_name=zp.name, mimetype="application/zip")

@app.route("/api/jobs/<job_id>", methods=["DELETE"])
def cleanup(job_id):
    j = JOBS.pop(job_id, None)
    if j and j.get("zip_path"):
        Path(j["zip_path"]).unlink(missing_ok=True)
    shutil.rmtree(TEMP / job_id, ignore_errors=True)
    shutil.rmtree(OUTPUT / f"{job_id}_Compressed", ignore_errors=True)
    return jsonify(ok=True)

if __name__ == "__main__":
    print("IMGPRESS → http://localhost:5000")
    app.run(host="0.0.0.0", port=5000, debug=False, threaded=True)
