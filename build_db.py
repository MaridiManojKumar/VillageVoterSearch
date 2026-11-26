import pymupdf, re, sqlite3, os
from tqdm import tqdm
from textutil import clean_tel, tel_key, latin, skeleton

PDF, DB = "uploads/voter_list.pdf", "database/voters.db"
LBL = (r"(?=ఓటరు పేరు|(?:భర్త|తండ్రి+|తల్లి+)\s*పేరు|ఇంటి సంఖ్య|ఓటరు ఐడి"
       r"|వయస్సు|లింగము|గ్రా|$)")
EPIC = re.compile(r"[A-Z]{3}\d{7}")

def parse_page(text, page_no):
    t = re.sub(r"\s+", " ", text.replace("\xa0", " "))
    ward = re.search(r"వార్డు నె.{0,3}బరు\s*:\s*(\d+)", t)
    out = []
    for b in re.split(r"(?=గ్రా+\s*\.\s*పం\.ఓ\.జా\.వ\.సం\.\s*\d+)", t):
        m = re.match(r"గ్రా+\s*\.\s*పం\.ఓ\.జా\.వ\.సం\.\s*(\d+)\s*"
                     r"అ\.ఓ\.జా\.వ\.సం\.\s*([\d\s\-]+)", b)
        if not m: continue
        def g(label):
            x = re.search(label + r"\s*:\s*(.*?)\s*" + LBL, b)
            return x[1].strip() if x else ""
        rel = re.search(r"(భర్త|తండ్రి+|తల్లి+)\s*పేరు\s*:\s*(.*?)\s*" + LBL, b)
        sex = re.sub(r"\s", "", g("లింగము"))
        name, relname = clean_tel(g("ఓటరు పేరు")), clean_tel(rel[2] if rel else "")
        epic = g(r"కార్డు నెం\.").replace(" ", "")
        age = g("వయస్సు")
        flags = []                                   # fields needing a human check
        if not relname: flags.append("no_relative")
        if not EPIC.fullmatch(epic): flags.append("bad_epic")
        if not age.isdigit(): flags.append("bad_age")
        if sex not in ("పు", "స్త్రీ"): flags.append("bad_gender")
        out.append((
            int(m[1]), re.sub(r"\s", "", m[2]), int(ward[1]) if ward else None,
            name, tel_key(name), latin(name), skeleton(latin(name)),
            {"భర్త": "Husband", "తల్లి": "Mother"}.get(rel[1][:4] if rel else "", "Father") if rel else "",
            relname, tel_key(relname), skeleton(latin(relname)),
            g("ఇంటి సంఖ్య"), int(age) if age.isdigit() else None,
            "F" if sex == "స్త్రీ" else "M" if sex == "పు" else "",
            epic, page_no, ",".join(flags)))
    return out

def main():
    os.makedirs("database", exist_ok=True)
    if os.path.exists(DB): os.remove(DB)
    db = sqlite3.connect(DB)
    db.executescript("""
    CREATE TABLE voters(
      id INTEGER PRIMARY KEY, serial INTEGER, ac_part TEXT, ward INTEGER,
      name_telugu TEXT, name_key TEXT, name_latin TEXT, name_skel TEXT,
      relation_type TEXT, relative_name TEXT, rel_key TEXT, rel_skel TEXT,
      house_number TEXT, age INTEGER, gender TEXT, epic_number TEXT,
      page_number INTEGER, flags TEXT, verified INTEGER DEFAULT 0);
    CREATE INDEX i_epic  ON voters(epic_number);
    CREATE INDEX i_house ON voters(house_number);
    CREATE INDEX i_ward  ON voters(ward);""")
    doc = pymupdf.open(PDF)
    for i in tqdm(range(len(doc)), desc="Pages"):
        text = doc[i].get_text("text")
        if "ఓటరు పేరు" not in text: continue        # skip cover/summary/blank pages
        db.executemany("""INSERT INTO voters(serial,ac_part,ward,name_telugu,name_key,
          name_latin,name_skel,relation_type,relative_name,rel_key,rel_skel,house_number,
          age,gender,epic_number,page_number,flags) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
          parse_page(text, i + 1))
    db.commit()
    n  = db.execute("SELECT COUNT(*) FROM voters").fetchone()[0]
    m  = db.execute("SELECT SUM(gender='M'), SUM(gender='F') FROM voters").fetchone()
    fl = db.execute("SELECT COUNT(*) FROM voters WHERE flags!=''").fetchone()[0]
    print(f"Records: {n} | Male: {m[0]} | Female: {m[1]} | Need review: {fl}")

if __name__ == "__main__":
    main()