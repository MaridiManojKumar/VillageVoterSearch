import re
from indic_transliteration import sanscript

def clean_tel(s):
    """Fix PDF glitches: NBSP, doubled vowel signs, extra spaces."""
    if not s: return ""
    s = s.replace("\xa0", " ").replace("\u200c", "").replace("\u200d", "")
    s = re.sub(r"([\u0C3E-\u0C4C])\1+", r"\1", s)      # శ్రీీ -> శ్రీ
    return re.sub(r"\s+", " ", s).strip()

def tel_key(s):
    """Search key for Telugu: no spaces at all (PDF often splits words)."""
    return re.sub(r"\s+", "", clean_tel(s))

def latin(s):
    t = sanscript.transliterate(clean_tel(s), sanscript.TELUGU, sanscript.ITRANS)
    return t.replace("M", "n")          # anusvara: తుంగా -> tunga (people type n)
def skeleton(s):
    """Loose phonetic key used for BOTH Telugu-derived and typed English text."""
    s = s.lower()
    s = re.sub(r"[^a-z]", "", s.replace("è", "e").replace("ò", "o"))
    for a, b in (("sh", "s"), ("w", "v"), ("th", "t"), ("dh", "d"),
                 ("kh", "k"), ("gh", "g"), ("bh", "b"), ("ph", "p"),
                 ("ch", "c"), ("z", "j"), ("y", "i")):
        s = s.replace(a, b)
    s = re.sub(r"[aeiou]+", "a", s)                     # vowels are unreliable
    return re.sub(r"(.)\1+", r"\1", s)                  # collapse doubles