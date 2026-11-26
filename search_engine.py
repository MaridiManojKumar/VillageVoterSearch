import re, sqlite3
from rapidfuzz import fuzz
from textutil import tel_key, skeleton

DB = "database/voters.db"
EPIC = re.compile(r"^[A-Za-z]{3}\d{7}$")


def conn():
    c = sqlite3.connect(DB)
    c.row_factory = sqlite3.Row
    return c


def search(q, ward=None, limit=100):
    q = (q or "").strip()
    if not q:
        return []
    c, w, args = conn(), "", []
    if ward:
        w, args = " AND ward=?", [int(ward)]

    # 1. Exact voter ID
    if EPIC.match(q):
        rows = c.execute(
            "SELECT * FROM voters WHERE epic_number=?" + w, [q.upper()] + args
        ).fetchall()
        if rows:
            return rows

    # 2. Exact house number
    if re.fullmatch(r"[\d/\-A-Za-z]{1,10}", q) and any(ch.isdigit() for ch in q):
        rows = c.execute(
            "SELECT * FROM voters WHERE house_number=?" + w + " ORDER BY serial",
            [q] + args,
        ).fetchall()
        if rows:
            return rows

    # 3. Telugu text
    if re.search(r"[\u0C00-\u0C7F]", q):
        k = tel_key(q)
        return c.execute(
            "SELECT * FROM voters WHERE (name_key LIKE ? OR rel_key LIKE ?)"
            + w
            + " ORDER BY (name_key LIKE ?) DESC, serial LIMIT ?",
            [f"%{k}%", f"%{k}%"] + args + [f"{k}%", limit],
        ).fetchall()

    # 4. English / phonetic
    words = [skeleton(x) for x in q.split()]
    words = [x for x in words if len(x) >= 2]
    if not words:
        return []

    cond = " AND ".join("(name_skel LIKE ? OR rel_skel LIKE ?)" for _ in words)
    params = [p for x in words for p in (f"%{x}%", f"%{x}%")]
    first = " AND ".join("name_skel LIKE ?" for _ in words)

    rows = c.execute(
        f"SELECT * FROM voters WHERE {cond}{w} ORDER BY ({first}) DESC, serial LIMIT ?",
        params + args + [f"%{x}%" for x in words] + [limit],
    ).fetchall()
    if rows:
        return rows

    # 5. Fuzzy fallback ONLY when nothing matched
    out = []
    for r in c.execute("SELECT * FROM voters WHERE 1=1" + w, args):
        hay = r["name_skel"] + " " + r["rel_skel"]
        sc = [fuzz.partial_ratio(x, hay) if len(x) >= 4 else 0 for x in words]
        if min(sc) >= 88:
            out.append((sum(sc), r))
    return [r for _, r in sorted(out, key=lambda t: -t[0])[:limit]]


def household(house, ward):
    return conn().execute(
        "SELECT * FROM voters WHERE house_number=? AND ward=? ORDER BY serial",
        [house, ward],
    ).fetchall()