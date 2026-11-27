@'
# Village Voter Search

A fast, local web application for searching village electoral rolls by **EPIC (Voter ID)**, **House Number**, **Telugu script**, or **English phonetic transliteration** with fuzzy matching fallback.

## Features

- **Multi-Mode Search:**
  - Exact lookup by 10-character EPIC / Voter ID (`ABC1234567`).
  - Exact house number filtering with household member grouping.
  - Native Telugu script search with normalized character keys.
  - English phonetic transliteration (`textutil.py`) + fuzzy matching (`RapidFuzz`) for spelling variations.
- **Ward Filtering:** Filter results by specific ward numbers.
- **Excel Export:** Export filtered search results directly to `.xlsx`.
- **Original Page Verification:** View rendered PNG snapshots of the source PDF page for any voter record.

---

## Project Structure

```text
VillageVoterSearch/
├── app.py              # Flask web server and routes
├── build_db.py         # PDF parser & SQLite database builder
├── search_engine.py    # Multi-stage search & household lookup logic
├── textutil.py         # Telugu normalization & phonetic skeleton helpers
├── requirements.txt    # Python dependencies
├── templates/
│   └── index.html      # Search interface
├── database/           # Generated SQLite DB (ignored by Git)
└── uploads/            # Source electoral roll PDFs (ignored by Git)
