import sqlite3, time
from flask import Blueprint, render_template, request, jsonify
from search_engine import conn, search

bp = Blueprint("tracker", __name__)

STATUS_DB = "database/status.db"          # separate file: rebuilding voters.db never erases your marks

# (code, label, colour). Add or rename options here only.
STATUSES = [
    ("confirmed",  "Confirmed voter",        "#1e8e3e"),
    ("pending",    "Not yet confirmed",      "#8a8f98"),
    ("no_contact", "Unable to contact",      "#e08a00"),
    ("not_attend", "Will not attend / dead", "#c5221f"),
]
CODES = [s[0] for s in STATUSES]

with sqlite3.connect(STATUS_DB) as _c:
    _c.execute("""CREATE TABLE IF NOT EXISTS voter_status(
        serial INTEGER PRIMARY KEY, status TEXT NOT NULL, updated_at INTEGER)""")

def _db():
    c = conn(); c.execute("ATTACH DATABASE ? AS s", [STATUS_DB]); return c

def counts(ward=None):
    w, a = (" WHERE v.ward=?", [ward]) if ward else ("", [])
    rows = _db().execute(
        "SELECT COALESCE(s.status,'pending') st, COUNT(*) n FROM voters v "
        "LEFT JOIN s.voter_status s ON s.serial=v.serial" + w + " GROUP BY st", a).fetchall()
    out = {k: 0 for k in CODES}
    for r in rows: out[r["st"]] = r["n"]
    out["total"] = sum(out[k] for k in CODES)
    return out

@bp.route("/tracker")
def tracker():
    ward = int(request.args.get("ward", 1))
    q, flt = request.args.get("q", ""), request.args.get("status", "")
    rows = search(q, ward, limit=1000) if q else _db().execute(
        "SELECT * FROM voters WHERE ward=? ORDER BY serial", [ward]).fetchall()
    st = {r["serial"]: r["status"] for r in _db().execute("SELECT serial,status FROM s.voter_status")}
    voters = [dict(r, status=st.get(r["serial"], "pending")) for r in rows]
    if flt: voters = [v for v in voters if v["status"] == flt]
    return render_template("tracker.html", voters=voters, ward=ward, q=q, flt=flt,
                           statuses=STATUSES, ward_counts=counts(ward), all_counts=counts())

@bp.route("/api/status", methods=["POST"])
def set_status():
    d = request.get_json(force=True)
    serial, status = int(d["serial"]), d["status"]
    if status not in CODES: return jsonify(error="bad status"), 400
    c = _db()
    v = c.execute("SELECT ward FROM voters WHERE serial=?", [serial]).fetchone()
    if not v: return jsonify(error="unknown voter"), 404
    with sqlite3.connect(STATUS_DB) as sc:
        sc.execute("INSERT INTO voter_status(serial,status,updated_at) VALUES(?,?,?) "
                   "ON CONFLICT(serial) DO UPDATE SET status=excluded.status, updated_at=excluded.updated_at",
                   [serial, status, int(time.time())])
    return jsonify(ward=counts(v["ward"]), overall=counts())