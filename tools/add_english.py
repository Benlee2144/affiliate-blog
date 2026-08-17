#!/usr/bin/env python3
"""
add_english.py — add a public-domain English layer to bible.db.

Purpose: you ask questions in English. This layer lets a search in English find
the relevant verses, which are then pulled in Hebrew or Greek with full
morphology. English is the *index*, never the authority — answers are always
checked against the original text.

Source: King James Version (1769), public domain worldwide.

    python3 tools/add_english.py
"""

import os
import re
import sqlite3
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB = os.path.join(ROOT, "bible.db")
SRC = os.path.join(ROOT, "texts", "kjv", "KJV.txt")

# KJV header -> our book code (must match the codes used in build_index.py)
BOOKS = {
    "Genesis": "Gen", "Exodus": "Exod", "Leviticus": "Lev", "Numbers": "Num",
    "Deuteronomy": "Deut", "Joshua": "Josh", "Judges": "Judg", "Ruth": "Ruth",
    "1 Samuel": "1Sam", "2 Samuel": "2Sam", "1 Kings": "1Kgs",
    "2 Kings": "2Kgs", "1 Chronicles": "1Chr", "2 Chronicles": "2Chr",
    "Ezra": "Ezra", "Nehemiah": "Neh", "Esther": "Esth", "Job": "Job",
    "Psalms": "Ps", "Proverbs": "Prov", "Ecclesiastes": "Eccl",
    "Song of Solomon": "Song", "Isaiah": "Isa", "Jeremiah": "Jer",
    "Lamentations": "Lam", "Ezekiel": "Ezek", "Daniel": "Dan", "Hosea": "Hos",
    "Joel": "Joel", "Amos": "Amos", "Obadiah": "Obad", "Jonah": "Jonah",
    "Micah": "Mic", "Nahum": "Nah", "Habakkuk": "Hab", "Zephaniah": "Zeph",
    "Haggai": "Hag", "Zechariah": "Zech", "Malachi": "Mal",
    "Matthew": "Mt", "Mark": "Mk", "Luke": "Lk", "John": "Jn",
    "Acts of the Apostles": "Ac", "Acts": "Ac", "Romans": "Ro",
    "1 Corinthians": "1Co", "2 Corinthians": "2Co", "Galatians": "Ga",
    "Ephesians": "Eph", "Philippians": "Php", "Colossians": "Col",
    "1 Thessalonians": "1Th", "2 Thessalonians": "2Th", "1 Timothy": "1Ti",
    "2 Timothy": "2Ti", "Titus": "Tit", "Philemon": "Phm", "Hebrews": "Heb",
    "James": "Jas", "1 Peter": "1Pe", "2 Peter": "2Pe", "1 John": "1Jn",
    "2 John": "2Jn", "3 John": "3Jn", "Jude": "Jud",
    "Revelation of John": "Re", "Revelation": "Re",
}

# This KJV edition numbers books with Roman numerals in its headers.
for _roman, _arabic in (("I", "1"), ("II", "2"), ("III", "3")):
    for _name, _code in list(BOOKS.items()):
        if _name.startswith(_arabic + " "):
            BOOKS[_roman + " " + _name[2:]] = _code


def main():
    if not os.path.exists(DB):
        sys.exit("bible.db not found — run tools/build_index.py first")
    if not os.path.exists(SRC):
        sys.exit("KJV source not found at " + SRC)

    con = sqlite3.connect(DB)
    cur = con.cursor()
    cur.executescript("""
        DROP TABLE IF EXISTS english;
        DROP TABLE IF EXISTS english_fts;
        CREATE TABLE english(
            id INTEGER PRIMARY KEY, book TEXT, chapter INTEGER,
            verse INTEGER, ref TEXT, text TEXT
        );
        CREATE INDEX idx_en_bcv ON english(book, chapter, verse);
        CREATE INDEX idx_en_ref ON english(ref);
    """)

    book = None
    unmapped = set()
    rows = []
    n = 0
    for line in open(SRC, encoding="utf-8"):
        line = line.rstrip("\n")
        h = re.match(r"^###\s+(.*)$", line)
        if h:
            name = h.group(1).strip()
            book = BOOKS.get(name)
            if not book:
                unmapped.add(name)
            continue
        m = re.match(r"^\[(\d+):(\d+)\]\s*(.*)$", line)
        if m and book:
            ch, vs, txt = int(m.group(1)), int(m.group(2)), m.group(3).strip()
            n += 1
            rows.append((n, book, ch, vs, "{} {}:{}".format(book, ch, vs), txt))

    cur.executemany("INSERT INTO english VALUES(?,?,?,?,?,?)", rows)
    cur.executescript("""
        CREATE VIRTUAL TABLE english_fts USING fts5(
            ref, text, content='english', content_rowid='id'
        );
        INSERT INTO english_fts(rowid, ref, text)
            SELECT id, ref, text FROM english;
    """)
    con.commit()

    if unmapped:
        print("UNMAPPED BOOK HEADERS:", sorted(unmapped))
    total = cur.execute("SELECT COUNT(*) FROM english").fetchone()[0]
    books = cur.execute("SELECT COUNT(DISTINCT book) FROM english").fetchone()[0]
    # How many English verses line up with an original-language verse?
    linked = cur.execute("""
        SELECT COUNT(*) FROM english e
        JOIN verses v ON v.book=e.book AND v.chapter=e.chapter AND v.verse=e.verse
    """).fetchone()[0]
    print("english layer added")
    print("  verses:  {:>6} across {} books".format(total, books))
    print("  linked to an original-language verse: {} ({:.1f}%)".format(
        linked, 100.0 * linked / total))
    con.close()


if __name__ == "__main__":
    main()
