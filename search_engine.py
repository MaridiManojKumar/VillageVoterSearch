
import re
import sqlite3
from pathlib import Path

from rapidfuzz import fuzz
from textutil import tel_key, skeleton


# --------------------------------------------------
# DATABASE CONFIGURATION
# --------------------------------------------------

BASE_DIR = Path(__file__).resolve().parent
DB = BASE_DIR / "database" / "voters.db"

EPIC = re.compile(r"^[A-Za-z]{3}\d{7}$")


def conn():
    """
    Create a database connection.
    Uses an absolute path so it works on Windows and Render.
    """

    if not DB.exists():
        raise FileNotFoundError(
            f"Database file not found: {DB}"
        )

    connection = sqlite3.connect(str(DB))
    connection.row_factory = sqlite3.Row

    return connection


# --------------------------------------------------
# VOTER SEARCH
# --------------------------------------------------

def search(q, ward=None, limit=100):

    q = (q or "").strip()

    if not q:
        return []

    connection = conn()

    try:
        cursor = connection.cursor()

        # Ward filter
        ward_condition = ""
        args = []

        if ward:
            try:
                ward = int(ward)
            except (ValueError, TypeError):
                return []

            ward_condition = " AND ward=?"
            args = [ward]

        # --------------------------------------------------
        # 1. EXACT EPIC NUMBER SEARCH
        # --------------------------------------------------

        if EPIC.fullmatch(q):

            rows = cursor.execute(
                "SELECT * FROM voters WHERE epic_number=?"
                + ward_condition,
                [q.upper()] + args
            ).fetchall()

            if rows:
                return rows

        # --------------------------------------------------
        # 2. EXACT HOUSE NUMBER SEARCH
        # --------------------------------------------------

        if (
            re.fullmatch(r"[\d/\-A-Za-z]{1,10}", q)
            and any(ch.isdigit() for ch in q)
        ):

            rows = cursor.execute(
                """
                SELECT *
                FROM voters
                WHERE house_number=?
                """
                + ward_condition
                + " ORDER BY serial",

                [q] + args
            ).fetchall()

            if rows:
                return rows

        # --------------------------------------------------
        # 3. TELUGU NAME SEARCH
        # --------------------------------------------------

        if re.search(r"[\u0C00-\u0C7F]", q):

            k = tel_key(q)

            rows = cursor.execute(
                """
                SELECT *
                FROM voters
                WHERE (name_key LIKE ? OR rel_key LIKE ?)
                """
                + ward_condition
                + """
                ORDER BY (name_key LIKE ?) DESC, serial
                LIMIT ?
                """,

                [
                    f"%{k}%",
                    f"%{k}%"
                ]
                + args
                + [
                    f"{k}%",
                    limit
                ]
            ).fetchall()

            return rows

        # --------------------------------------------------
        # 4. ENGLISH / PHONETIC SEARCH
        # --------------------------------------------------

        words = [
            skeleton(word)
            for word in q.split()
        ]

        words = [
            word for word in words
            if len(word) >= 2
        ]

        if not words:
            return []

        conditions = " AND ".join(
            "(name_skel LIKE ? OR rel_skel LIKE ?)"
            for _ in words
        )

        params = [
            pattern
            for word in words
            for pattern in (
                f"%{word}%",
                f"%{word}%"
            )
        ]

        first_name_conditions = " AND ".join(
            "name_skel LIKE ?"
            for _ in words
        )

        rows = cursor.execute(
            f"""
            SELECT *
            FROM voters
            WHERE {conditions}
            """
            + ward_condition
            + f"""
            ORDER BY ({first_name_conditions}) DESC, serial
            LIMIT ?
            """,

            params
            + args
            + [f"%{word}%" for word in words]
            + [limit]
        ).fetchall()

        if rows:
            return rows

        # --------------------------------------------------
        # 5. FUZZY SEARCH FALLBACK
        # --------------------------------------------------

        output = []

        rows = cursor.execute(
            "SELECT * FROM voters WHERE 1=1"
            + ward_condition,
            args
        ).fetchall()

        for row in rows:

            name = row["name_skel"] or ""
            relative = row["rel_skel"] or ""

            haystack = name + " " + relative

            scores = [
                fuzz.partial_ratio(word, haystack)
                if len(word) >= 4
                else 0
                for word in words
            ]

            if scores and min(scores) >= 88:

                output.append(
                    (sum(scores), row)
                )

        output.sort(
            key=lambda item: -item[0]
        )

        return [
            row
            for score, row in output[:limit]
        ]

    finally:
        connection.close()


# --------------------------------------------------
# HOUSEHOLD SEARCH
# --------------------------------------------------

def household(house, ward):

    connection = conn()

    try:
        rows = connection.execute(
            """
            SELECT *
            FROM voters
            WHERE house_number=? AND ward=?
            ORDER BY serial
            """,

            [house, ward]
        ).fetchall()

        return rows

    finally:
        connection.close()
