
import io
import os
import threading
import time
from pathlib import Path

import pymupdf
import openpyxl
import requests

from flask import Flask, render_template, request, send_file, abort
from search_engine import search, household
from tracker import bp as tracker_bp

BASE_DIR = Path(__file__).resolve().parent
PDF = BASE_DIR / "uploads" / "voter_list.pdf"

app = Flask(__name__)
application = app
app.register_blueprint(tracker_bp)

def keep_alive():
    url = os.environ.get("RENDER_EXTERNAL_URL")
    while url:
        try:
            requests.get(f"{url}/health", timeout=10)
        except Exception:
            pass
        time.sleep(600)


threading.Thread(target=keep_alive, daemon=True).start()


@app.route("/health")
def health():
    return "ok", 200


@app.route("/")
def home():
    q = request.args.get("q", "")
    ward = request.args.get("ward", "")

    results = search(q, ward or None)

    return render_template(
        "index.html",
        q=q,
        ward=ward,
        results=results
    )


@app.route("/house/<int:ward>/<path:house>")
def house(ward, house):
    return render_template(
        "index.html",
        q=house,
        ward=str(ward),
        results=household(house, ward),
        title=f"Ward {ward} · House {house} (all family members)"
    )


@app.route("/page/<int:n>.png")
def page_image(n):
    if not PDF.exists():
        abort(404, description="Voter PDF not found")

    doc = pymupdf.open(str(PDF))

    if not 1 <= n <= len(doc):
        doc.close()
        abort(404)

    png = doc[n - 1].get_pixmap(dpi=110).tobytes("png")
    doc.close()

    return send_file(
        io.BytesIO(png),
        mimetype="image/png"
    )


@app.route("/export")
def export():
    wb = openpyxl.Workbook()
    ws = wb.active

    ws.append([
        "Serial", "Ward", "Name", "Relation", "Relative",
        "House", "Age", "Gender", "EPIC", "PDF page"
    ])

    for r in search(
        request.args.get("q", ""),
        request.args.get("ward") or None,
        limit=5000
    ):
        ws.append([
            r["serial"], r["ward"], r["name_telugu"],
            r["relation_type"], r["relative_name"],
            r["house_number"], r["age"], r["gender"],
            r["epic_number"], r["page_number"]
        ])

    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)

    return send_file(
        buf,
        as_attachment=True,
        download_name="voters.xlsx"
    )


if __name__ == "__main__":
    app.run(
        host="0.0.0.0",
        port=int(os.environ.get("PORT", 5000)),
        debug=False
    )
