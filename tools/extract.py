#!/usr/bin/env python3
"""
extract.py — Ground-truth verse extractor for the Bible study database.

Pulls verses directly from the source repos in /texts/ and decodes the
morphological tagging. NOTHING in the notes should be written from memory:
run this first, work from its output.

Usage:
    python3 tools/extract.py Gen 1              # Hebrew chapter
    python3 tools/extract.py Mt 1               # Greek chapter
    python3 tools/extract.py Gen 1 --verse 3    # single verse
    python3 tools/extract.py --books            # list available books
    python3 tools/extract.py Gen --chapters     # chapter count for a book

Sources:
  Hebrew : Westminster Leningrad Codex via OpenScriptures morphhb
           (WLC public domain; morphology CC BY 4.0)
  Greek  : MorphGNT / SBLGNT
           (morphology CC BY-SA 3.0; SBLGNT text per SBL EULA)
"""

import os
import re
import sys
import glob

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HEB_DIR = os.path.join(ROOT, "texts", "morphhb", "wlc")
GRK_DIR = os.path.join(ROOT, "texts", "morphgnt-sblgnt")

# --------------------------------------------------------------------------
# HEBREW MORPHOLOGY DECODING  (OSHB / Westminster codes)
# --------------------------------------------------------------------------

HEB_POS = {
    "A": "adjective", "C": "conjunction", "D": "adverb", "N": "noun",
    "P": "pronoun", "R": "preposition", "S": "suffix", "T": "particle",
    "V": "verb",
}

HEB_SUBPOS = {
    "A": {"a": "adjective", "c": "cardinal number", "g": "gentilic", "o": "ordinal number"},
    "N": {"c": "common", "g": "gentilic", "p": "proper name"},
    "P": {"d": "demonstrative", "f": "indefinite", "i": "interrogative",
          "p": "personal", "r": "relative"},
    "S": {"d": "directional he", "h": "paragogic he", "n": "paragogic nun",
          "p": "pronominal suffix"},
    "T": {"a": "affirmation", "d": "definite article", "e": "exhortation",
          "i": "interrogative", "j": "interjection", "m": "demonstrative",
          "n": "negative", "o": "direct object marker", "r": "relative"},
}

# Verb stems — Hebrew
HEB_STEM_H = {
    "q": "Qal", "N": "Niphal", "p": "Piel", "P": "Pual", "h": "Hiphil",
    "H": "Hophal", "t": "Hithpael", "o": "Polel", "O": "Polal",
    "r": "Hithpolel", "m": "Poel", "M": "Poal", "k": "Palel", "K": "Pulal",
    "Q": "Qal passive", "l": "Pilpel", "L": "Polpal", "f": "Hithpalpel",
    "D": "Nithpael", "j": "Pealal", "i": "Pilel", "u": "Hothpaal",
    "c": "Tiphil", "v": "Hishtaphel", "w": "Nithpalel", "y": "Nithpoel",
    "z": "Hithpoel",
}
# Verb stems — Aramaic
HEB_STEM_A = {
    "q": "Peal", "Q": "Peil", "u": "Hithpeel", "p": "Pael", "P": "Ithpaal",
    "M": "Hithpaal", "a": "Aphel", "h": "Haphel", "s": "Saphel",
    "e": "Shaphel", "H": "Hophal", "i": "Ithpeel", "t": "Hishtaphel",
    "v": "Ishtaphel", "w": "Hithaphel", "o": "Polel", "z": "Ithpoel",
    "r": "Hithpolel", "f": "Hithpalpel", "b": "Hephal", "c": "Tiphel",
    "m": "Poel", "l": "Palpel", "L": "Ithpalpel", "O": "Ithpolel",
    "G": "Ittaphal",
}

HEB_VERB_TYPE = {
    "p": "perfect (qatal)",
    "q": "sequential perfect (weqatal)",
    "i": "imperfect (yiqtol)",
    "w": "sequential imperfect (wayyiqtol)",
    "h": "cohortative",
    "j": "jussive",
    "v": "imperative",
    "r": "participle active",
    "s": "participle passive",
    "a": "infinitive absolute",
    "c": "infinitive construct",
}

HEB_PERSON = {"1": "1st", "2": "2nd", "3": "3rd"}
HEB_GENDER = {"b": "common(both)", "c": "common", "f": "fem", "m": "masc"}
HEB_NUMBER = {"s": "sg", "p": "pl", "d": "dual"}
HEB_STATE = {"a": "absolute", "c": "construct", "d": "determined"}


def decode_heb_morph(code):
    """Decode one OSHB morph code (already stripped of the H/A language prefix)."""
    if not code:
        return ""
    pos = code[0]
    rest = code[1:]
    name = HEB_POS.get(pos, "?" + pos)

    if pos == "V":
        # V + stem + type + (person/gender/number | gender/number/state)
        if not rest:
            return "verb"
        stem = HEB_STEM_H.get(rest[0], rest[0])
        vtype = HEB_VERB_TYPE.get(rest[1], rest[1]) if len(rest) > 1 else ""
        tail = rest[2:]
        parts = [stem, vtype]
        if vtype.startswith("participle") or vtype.startswith("infinitive"):
            # gender, number, state
            if len(tail) > 0:
                parts.append(HEB_GENDER.get(tail[0], tail[0]))
            if len(tail) > 1:
                parts.append(HEB_NUMBER.get(tail[1], tail[1]))
            if len(tail) > 2:
                parts.append(HEB_STATE.get(tail[2], tail[2]))
        else:
            if len(tail) > 0:
                parts.append(HEB_PERSON.get(tail[0], tail[0]))
            if len(tail) > 1:
                parts.append(HEB_GENDER.get(tail[1], tail[1]))
            if len(tail) > 2:
                parts.append(HEB_NUMBER.get(tail[2], tail[2]))
        return " ".join(p for p in parts if p)

    sub = ""
    tail = rest
    if pos in HEB_SUBPOS and rest:
        sub = HEB_SUBPOS[pos].get(rest[0], "")
        if sub:
            tail = rest[1:]

    parts = [name]
    if sub:
        parts.append(sub)

    if pos in ("N", "A"):
        if len(tail) > 0:
            parts.append(HEB_GENDER.get(tail[0], tail[0]))
        if len(tail) > 1:
            parts.append(HEB_NUMBER.get(tail[1], tail[1]))
        if len(tail) > 2:
            parts.append(HEB_STATE.get(tail[2], tail[2]))
    elif pos in ("P", "S"):
        if len(tail) > 0:
            parts.append(HEB_PERSON.get(tail[0], tail[0]))
        if len(tail) > 1:
            parts.append(HEB_GENDER.get(tail[1], tail[1]))
        if len(tail) > 2:
            parts.append(HEB_NUMBER.get(tail[2], tail[2]))
    return " ".join(p for p in parts if p)


def decode_heb_full(morph):
    """Decode a full morph attribute, e.g. 'HC/Td/Ncmpa' -> per-morpheme list."""
    if not morph:
        return []
    lang = "Aramaic" if morph[0] == "A" else "Hebrew"
    body = morph[1:] if morph[0] in "HA" else morph
    out = []
    for seg in body.split("/"):
        if lang == "Aramaic" and seg.startswith("V") and len(seg) > 1:
            stem = HEB_STEM_A.get(seg[1], seg[1])
            vtype = HEB_VERB_TYPE.get(seg[2], seg[2]) if len(seg) > 2 else ""
            out.append(("verb " + stem + " " + vtype).strip())
        else:
            out.append(decode_heb_morph(seg))
    return out


# --------------------------------------------------------------------------
# HEBREW TEXT EXTRACTION
# --------------------------------------------------------------------------

HEB_BOOKS = {
    "Gen": "Genesis", "Exod": "Exodus", "Lev": "Leviticus", "Num": "Numbers",
    "Deut": "Deuteronomy", "Josh": "Joshua", "Judg": "Judges", "1Sam": "1 Samuel",
    "2Sam": "2 Samuel", "1Kgs": "1 Kings", "2Kgs": "2 Kings", "Isa": "Isaiah",
    "Jer": "Jeremiah", "Ezek": "Ezekiel", "Hos": "Hosea", "Joel": "Joel",
    "Amos": "Amos", "Obad": "Obadiah", "Jonah": "Jonah", "Mic": "Micah",
    "Nah": "Nahum", "Hab": "Habakkuk", "Zeph": "Zephaniah", "Hag": "Haggai",
    "Zech": "Zechariah", "Mal": "Malachi", "Ps": "Psalms", "Prov": "Proverbs",
    "Job": "Job", "Song": "Song of Songs", "Ruth": "Ruth", "Lam": "Lamentations",
    "Eccl": "Ecclesiastes", "Esth": "Esther", "Dan": "Daniel", "Ezra": "Ezra",
    "Neh": "Nehemiah", "1Chr": "1 Chronicles", "2Chr": "2 Chronicles",
}


def strip_tags(s):
    return re.sub(r"<[^>]+>", "", s)


def parse_hebrew_verse(vxml):
    """Return list of token dicts for one <verse> block."""
    tokens = []
    # Walk elements in document order.
    pattern = re.compile(
        r'<w\b([^>]*)>(.*?)</w>|<seg type="([^"]+)"[^>]*>(.*?)</seg>|'
        r'<note\b([^>]*)>(.*?)</note>',
        re.S,
    )
    for m in pattern.finditer(vxml):
        if m.group(2) is not None and m.group(1) is not None:
            attrs = m.group(1)
            text = m.group(2)
            lemma = re.search(r'lemma="([^"]*)"', attrs)
            morph = re.search(r'morph="([^"]*)"', attrs)
            wtype = re.search(r'type="([^"]*)"', attrs)
            tokens.append({
                "kind": "ketiv" if (wtype and "ketiv" in wtype.group(1)) else "word",
                "text": strip_tags(text),
                "lemma": lemma.group(1) if lemma else "",
                "morph": morph.group(1) if morph else "",
            })
        elif m.group(3) is not None:
            t = m.group(3)
            label = {
                "x-maqqef": "maqqef", "x-sof-pasuq": "sof-pasuq",
                "x-paseq": "paseq", "x-samekh": "setumah (ס)",
                "x-pe": "petuchah (פ)", "x-reversednun": "reversed nun",
                "x-large": "large letter", "x-small": "small letter",
                "x-suspended": "suspended letter",
            }.get(t, t)
            tokens.append({"kind": "seg", "text": strip_tags(m.group(4)),
                           "label": label, "lemma": "", "morph": ""})
        elif m.group(6) is not None:
            note = m.group(6)
            qere = re.search(r'<rdg type="x-qere">(.*?)</rdg>', note, re.S)
            if qere:
                qw = re.findall(r'<w\b([^>]*)>(.*?)</w>', qere.group(1), re.S)
                for attrs, text in qw:
                    lemma = re.search(r'lemma="([^"]*)"', attrs)
                    morph = re.search(r'morph="([^"]*)"', attrs)
                    tokens.append({
                        "kind": "qere", "text": strip_tags(text),
                        "lemma": lemma.group(1) if lemma else "",
                        "morph": morph.group(1) if morph else "",
                    })
            else:
                tokens.append({"kind": "note", "text": strip_tags(note).strip(),
                               "lemma": "", "morph": ""})
    return tokens


def load_hebrew_chapter(book, chapter):
    path = os.path.join(HEB_DIR, book + ".xml")
    if not os.path.exists(path):
        sys.exit("No such Hebrew book file: " + path)
    data = open(path, encoding="utf-8").read()
    verses = []
    for m in re.finditer(
        r'<verse osisID="' + re.escape(book) + r'\.' + str(chapter) + r'\.(\d+)">(.*?)</verse>',
        data, re.S,
    ):
        verses.append((int(m.group(1)), parse_hebrew_verse(m.group(2))))
    verses.sort(key=lambda x: x[0])
    return verses


def hebrew_chapter_count(book):
    path = os.path.join(HEB_DIR, book + ".xml")
    data = open(path, encoding="utf-8").read()
    return len(re.findall(r'<chapter osisID="' + re.escape(book) + r'\.\d+"', data))


def render_hebrew(book, chapter, only_verse=None):
    verses = load_hebrew_chapter(book, chapter)
    if not verses:
        sys.exit("No verses found for {} {}".format(book, chapter))
    out = []
    out.append("SOURCE: Westminster Leningrad Codex (OpenScriptures morphhb)")
    out.append("BOOK: {} ({})   CHAPTER: {}   VERSES: {}".format(
        HEB_BOOKS.get(book, book), book, chapter, len(verses)))
    out.append("=" * 74)
    for num, toks in verses:
        if only_verse and num != only_verse:
            continue
        # Reconstructed running text
        line = ""
        for t in toks:
            if t["kind"] == "word":
                line += t["text"] + " "
            elif t["kind"] == "ketiv":
                line += t["text"] + " "
            elif t["kind"] == "seg":
                if t["label"] == "maqqef":
                    line = line.rstrip() + t["text"]
                else:
                    line = line.rstrip() + t["text"] + " "
        out.append("")
        out.append("--- {} {}:{} ---".format(book, chapter, num))
        out.append("TEXT: " + line.strip())
        out.append("WORDS:")
        i = 0
        for t in toks:
            if t["kind"] in ("word", "ketiv", "qere"):
                i += 1
                morphs = decode_heb_full(t["morph"])
                # Align morpheme pieces with the slash-separated surface form
                surface_parts = t["text"].split("/")
                pieces = []
                for j, mp in enumerate(morphs):
                    sp = surface_parts[j] if j < len(surface_parts) else ""
                    pieces.append("{} = {}".format(sp, mp) if sp else mp)
                tag = ""
                if t["kind"] == "ketiv":
                    tag = "  [KETIV — written]"
                elif t["kind"] == "qere":
                    tag = "  [QERE — read]"
                out.append("  {:>3}. {:<22} lemma={:<12} {}{}".format(
                    i, t["text"], t["lemma"], t["morph"], tag))
                for p in pieces:
                    out.append("        - " + p)
            elif t["kind"] == "seg" and t["label"] not in ("maqqef",):
                out.append("       [{}] {}".format(t["label"], t["text"]))
            elif t["kind"] == "note":
                out.append("       [NOTE] " + t["text"][:200])
    return "\n".join(out)


# --------------------------------------------------------------------------
# GREEK MORPHOLOGY DECODING  (MorphGNT)
# --------------------------------------------------------------------------

GRK_POS = {
    "A-": "adjective", "C-": "conjunction", "D-": "adverb", "I-": "interjection",
    "N-": "noun", "P-": "preposition", "RA": "article", "RD": "demonstrative pron",
    "RI": "interrog/indef pron", "RP": "personal pron", "RR": "relative pron",
    "V-": "verb", "X-": "particle",
}
GRK_PERSON = {"1": "1st", "2": "2nd", "3": "3rd"}
GRK_TENSE = {"P": "present", "I": "imperfect", "F": "future", "A": "aorist",
             "X": "perfect", "Y": "pluperfect"}
GRK_VOICE = {"A": "active", "M": "middle", "P": "passive"}
GRK_MOOD = {"I": "indicative", "D": "imperative", "S": "subjunctive",
            "O": "optative", "N": "infinitive", "P": "participle"}
GRK_CASE = {"N": "nom", "G": "gen", "D": "dat", "A": "acc", "V": "voc"}
GRK_NUM = {"S": "sg", "P": "pl"}
GRK_GEN = {"M": "masc", "F": "fem", "N": "neut"}
GRK_DEG = {"C": "comparative", "S": "superlative"}


def decode_grk(pos, parse):
    """Decode MorphGNT pos + 8-char parsing code."""
    p = list(parse.ljust(8, "-"))
    bits = []
    name = GRK_POS.get(pos, pos)
    bits.append(name)
    if p[0] != "-":
        bits.append(GRK_PERSON.get(p[0], p[0]))
    if p[1] != "-":
        bits.append(GRK_TENSE.get(p[1], p[1]))
    if p[2] != "-":
        bits.append(GRK_VOICE.get(p[2], p[2]))
    if p[3] != "-":
        bits.append(GRK_MOOD.get(p[3], p[3]))
    if p[4] != "-":
        bits.append(GRK_CASE.get(p[4], p[4]))
    if p[5] != "-":
        bits.append(GRK_NUM.get(p[5], p[5]))
    if p[6] != "-":
        bits.append(GRK_GEN.get(p[6], p[6]))
    if p[7] != "-":
        bits.append(GRK_DEG.get(p[7], p[7]))
    return " ".join(bits)


GRK_FILES = {}
for _f in glob.glob(os.path.join(GRK_DIR, "*-morphgnt.txt")):
    _b = os.path.basename(_f).split("-")[1]
    GRK_FILES[_b] = _f

GRK_BOOKS = {
    "Mt": "Matthew", "Mk": "Mark", "Lk": "Luke", "Jn": "John", "Ac": "Acts",
    "Ro": "Romans", "1Co": "1 Corinthians", "2Co": "2 Corinthians",
    "Ga": "Galatians", "Eph": "Ephesians", "Php": "Philippians",
    "Col": "Colossians", "1Th": "1 Thessalonians", "2Th": "2 Thessalonians",
    "1Ti": "1 Timothy", "2Ti": "2 Timothy", "Tit": "Titus", "Phm": "Philemon",
    "Heb": "Hebrews", "Jas": "James", "1Pe": "1 Peter", "2Pe": "2 Peter",
    "1Jn": "1 John", "2Jn": "2 John", "3Jn": "3 John", "Jud": "Jude",
    "Re": "Revelation",
}


def load_greek_chapter(book, chapter):
    path = GRK_FILES.get(book)
    if not path:
        sys.exit("No such Greek book: {} (have: {})".format(
            book, ", ".join(sorted(GRK_FILES))))
    verses = {}
    order = []
    for line in open(path, encoding="utf-8"):
        parts = line.split()
        if len(parts) < 7:
            continue
        bcv = parts[0]
        ch = int(bcv[2:4])
        vs = int(bcv[4:6])
        if ch != chapter:
            continue
        if vs not in verses:
            verses[vs] = []
            order.append(vs)
        verses[vs].append({
            "pos": parts[1], "parse": parts[2], "text": parts[3],
            "word": parts[4], "norm": parts[5], "lemma": parts[6],
        })
    return [(v, verses[v]) for v in sorted(order)]


def greek_chapter_count(book):
    path = GRK_FILES.get(book)
    chs = set()
    for line in open(path, encoding="utf-8"):
        if len(line) > 6 and line[:6].isdigit():
            chs.add(int(line[2:4]))
    return max(chs) if chs else 0


def render_greek(book, chapter, only_verse=None):
    verses = load_greek_chapter(book, chapter)
    if not verses:
        sys.exit("No verses found for {} {}".format(book, chapter))
    out = []
    out.append("SOURCE: SBLGNT with MorphGNT morphological analysis")
    out.append("BOOK: {} ({})   CHAPTER: {}   VERSES: {}".format(
        GRK_BOOKS.get(book, book), book, chapter, len(verses)))
    out.append("=" * 74)
    for num, toks in verses:
        if only_verse and num != only_verse:
            continue
        out.append("")
        out.append("--- {} {}:{} ---".format(book, chapter, num))
        out.append("TEXT: " + " ".join(t["text"] for t in toks))
        out.append("WORDS:")
        for i, t in enumerate(toks, 1):
            out.append("  {:>3}. {:<18} lemma={:<16} {} {}".format(
                i, t["text"], t["lemma"], t["pos"], t["parse"]))
            out.append("        - " + decode_grk(t["pos"], t["parse"]))
    return "\n".join(out)


# --------------------------------------------------------------------------

def main():
    args = [a for a in sys.argv[1:]]
    if not args or "--books" in args:
        print("HEBREW (order: Torah, Nevi'im, Ketuvim):")
        print("  " + " ".join(sorted(HEB_BOOKS)))
        print("GREEK:")
        print("  " + " ".join(sorted(GRK_FILES)))
        return
    book = args[0]
    if "--chapters" in args:
        if book in HEB_BOOKS:
            print(hebrew_chapter_count(book))
        else:
            print(greek_chapter_count(book))
        return
    chapter = int(args[1])
    only = None
    if "--verse" in args:
        only = int(args[args.index("--verse") + 1])
    if book in HEB_BOOKS:
        print(render_hebrew(book, chapter, only))
    elif book in GRK_FILES:
        print(render_greek(book, chapter, only))
    else:
        sys.exit("Unknown book: " + book)


if __name__ == "__main__":
    main()
