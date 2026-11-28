
import sqlite3
import time
from pathlib import Path

from flask import Blueprint, render_template, request, jsonify
from search_engine import conn, search

bp = Blueprint("tracker", __name__)

# --------------------------------------------------
# DATABASE CONFIGURATION
# --------------------------------------------------

BASE_DIR = Path(__file__).resolve().parent
DATABASE_DIR = BASE_DIR / "database"
STATUS_DB = DATABASE_DIR / "status.db"

DATABASE_DIR.mkdir(parents=True, exist_ok=True)


# --------------------------------------------------
# VOTER STATUSES
# --------------------------------------------------

STATUSES = [
    ("confirmed", "Confirmed voter", "#1e8e3e"),
    ("pending", "Not yet confirmed", "#8a8f98"),
    ("no_contact", "Unable to contact", "#e08a00"),
    ("not_attend", "Will not attend / dead", "#c5221f"),
]

CODES = [s[0] for s in STATUSES]


# --------------------------------------------------
# CREATE STATUS TABLE
# --------------------------------------------------

with sqlite3.connect(str(STATUS_DB)) as c:
    c.execute("""
        CREATE TABLE IF NOT EXISTS voter_status (
            serial INTEGER PRIMARY KEY,
            status TEXT NOT NULL,
            updated_at INTEGER
        )
    """)


# --------------------------------------------------
# DATABASE CONNECTION
# --------------------------------------------------

def _db():
    c = conn()
    c.execute("ATTACH DATABASE ? AS s", [str(STATUS_DB)])
    return c


# --------------------------------------------------
# STATUS COUNTS
# --------------------------------------------------

def counts(ward=None):

    w, args = (
        (" WHERE v.ward=?", [ward])
        if ward is not None else ("", [])
    )

    c = _db()

    try:
        rows = c.execute(
            """
            SELECT
                COALESCE(s.status, 'pending') AS st,
                COUNT(*) AS n
            FROM voters v
            LEFT JOIN s.voter_status s
                ON s.serial = v.serial
            """
            + w +
            " GROUP BY st",
            args
        ).fetchall()

        out = {k: 0 for k in CODES}

        for r in rows:
            out[r["st"]] = r["n"]

        out["total"] = sum(out[k] for k in CODES)

        return out

    finally:
        c.close()


# --------------------------------------------------
# TRACKER PAGE
# --------------------------------------------------

@bp.route("/tracker")
def tracker():

    try:
        ward = int(request.args.get("ward", 1))
    except ValueError:
        ward = 1

    q = request.args.get("q", "")
    flt = request.args.get("status", "")

    c = _db()

    try:
        if q:
            rows = search(q, ward, limit=1000)
        else:
            rows = c.execute(
                """
                SELECT *
                FROM voters
                WHERE ward=?
                ORDER BY serial
                """,
                [ward]
            ).fetchall()

        st = {
            r["serial"]: r["status"]
            for r in c.execute(
                "SELECT serial, status FROM s.voter_status"
            ).fetchall()
        }

        voters = [
            dict(r, status=st.get(r["serial"], "pending"))
            for r in rows
        ]

    finally:
        c.close()

    if flt:
        voters = [
            v for v in voters
            if v["status"] == flt
        ]

    return render_template(
        "tracker.html",
        voters=voters,
        ward=ward,
        q=q,
        flt=flt,
        statuses=STATUSES,
        ward_counts=counts(ward),
        all_counts=counts()
    )


# --------------------------------------------------
# UPDATE VOTER STATUS
# --------------------------------------------------

@bp.route("/api/status", methods=["POST"])
def set_status():

    d = request.get_json(silent=True) or {}

    try:
        serial = int(d["serial"])
        status = d["status"]
    except (KeyError, TypeError, ValueError):
        return jsonify(error="Invalid request"), 400

    if status not in CODES:
        return jsonify(error="Bad status"), 400

    c = _db()

    try:
        v = c.execute(
            "SELECT ward FROM voters WHERE serial=?",
            [serial]
        ).fetchone()

        if not v:
            return jsonify(error="Unknown voter"), 404

        c.execute(
            """
            INSERT INTO s.voter_status
                (serial, status, updated_at)
            VALUES (?, ?, ?)
            ON CONFLICT(serial)
            DO UPDATE SET
                status=excluded.status,
                updated_at=excluded.updated_at
            """,
            [serial, status, int(time.time())]
        )

        c.commit()

        ward = v["ward"]

    finally:
        c.close()

    return jsonify(
        ward=counts(ward),
        overall=counts()
    )
