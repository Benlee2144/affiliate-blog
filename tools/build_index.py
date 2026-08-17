#!/usr/bin/env python3
"""
build_index.py — build a queryable database of every verse in the Bible.

One pass over the source repos in /texts/ produces bible.db, a SQLite database
containing every verse of the Hebrew Bible and Greek New Testament, with every
word's lemma and morphology.

This is the retrieval layer. The point is that Bible questions get answered by
querying the actual text of all 31,140 verses, not from memory.

    python3 tools/build_index.py          # build (or rebuild) bible.db

Schema:
    verses(id, corpus, book, book_name, chapter, verse, ref, text, text_bare)
    words(verse_id, pos, surface, surface_bare, lemma, morph, parsed)
    verses_fts  -- full-text search over verse text
"""

import os
import re
import sqlite3
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import extract as E

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB = os.path.join(ROOT, "bible.db")

# Hebrew vowel points, accents, and marks — stripped to make a searchable
# consonantal form alongside the fully pointed text.
NIQQUD = re.compile(r"[֑-ׇ]")
# Greek diacritics
GREEK_STRIP = str.maketrans("", "", "̀́̄̆̈̓̔͂ͅ")


def bare_heb(s):
    return NIQQUD.sub("", s).replace("־", " ").strip()


def bare_grk(s):
    import unicodedata
    d = unicodedata.normalize("NFD", s)
    d = d.translate(GREEK_STRIP)
    d = unicodedata.normalize("NFC", d)
    return re.sub(r"[^\w\s]", "", d).lower().strip()


def main():
    if os.path.exists(DB):
        os.remove(DB)
    con = sqlite3.connect(DB)
    cur = con.cursor()
    cur.executescript("""
        PRAGMA journal_mode=OFF;
        CREATE TABLE verses(
            id INTEGER PRIMARY KEY,
            corpus TEXT, book TEXT, book_name TEXT,
            chapter INTEGER, verse INTEGER, ref TEXT,
            text TEXT, text_bare TEXT
        );
        CREATE TABLE words(
            verse_id INTEGER, pos INTEGER,
            surface TEXT, surface_bare TEXT,
            lemma TEXT, morph TEXT, parsed TEXT
        );
        CREATE INDEX idx_words_lemma ON words(lemma);
        CREATE INDEX idx_words_morph ON words(morph);
        CREATE INDEX idx_words_bare  ON words(surface_bare);
        CREATE INDEX idx_verses_ref  ON verses(ref);
        CREATE INDEX idx_verses_bc   ON verses(book, chapter, verse);
    """)

    vid = 0
    # ---------------- Hebrew ----------------
    for book in E.HEB_BOOKS:
        total = E.hebrew_chapter_count(book)
        for ch in range(1, total + 1):
            for vnum, toks in E.load_hebrew_chapter(book, ch):
                vid += 1
                line = ""
                words = []
                p = 0
                for t in toks:
                    if t["kind"] in ("word", "ketiv", "qere"):
                        line += t["text"].replace("/", "") + " "
                        p += 1
                        morphs = E.decode_heb_full(t["morph"])
                        words.append((
                            vid, p, t["text"].replace("/", ""),
                            bare_heb(t["text"].replace("/", "")),
                            t["lemma"], t["morph"], "; ".join(morphs),
                        ))
                    elif t["kind"] == "seg" and t.get("label") == "maqqef":
                        line = line.rstrip() + " "
                text = line.strip()
                ref = "{} {}:{}".format(book, ch, vnum)
                cur.execute(
                    "INSERT INTO verses VALUES(?,?,?,?,?,?,?,?,?)",
                    (vid, "tanakh", book, E.HEB_BOOKS[book], ch, vnum, ref,
                     text, bare_heb(text)))
                cur.executemany(
                    "INSERT INTO words VALUES(?,?,?,?,?,?,?)", words)
        print("  hebrew:", book, "done")

    # ---------------- Greek ----------------
    for book in sorted(E.GRK_FILES):
        total = E.greek_chapter_count(book)
        for ch in range(1, total + 1):
            for vnum, toks in E.load_greek_chapter(book, ch):
                vid += 1
                text = " ".join(t["text"] for t in toks)
                words = []
                for p, t in enumerate(toks, 1):
                    words.append((
                        vid, p, t["text"], bare_grk(t["word"]),
                        t["lemma"], t["pos"] + " " + t["parse"],
                        E.decode_grk(t["pos"], t["parse"]),
                    ))
                ref = "{} {}:{}".format(book, ch, vnum)
                cur.execute(
                    "INSERT INTO verses VALUES(?,?,?,?,?,?,?,?,?)",
                    (vid, "nt", book, E.GRK_BOOKS[book], ch, vnum, ref,
                     text, bare_grk(text)))
                cur.executemany(
                    "INSERT INTO words VALUES(?,?,?,?,?,?,?)", words)
        print("  greek:", book, "done")

    con.commit()

    # Full-text search over the searchable forms
    cur.executescript("""
        CREATE VIRTUAL TABLE verses_fts USING fts5(
            ref, text_bare, content='verses', content_rowid='id'
        );
        INSERT INTO verses_fts(rowid, ref, text_bare)
            SELECT id, ref, text_bare FROM verses;
    """)
    con.commit()

    v = cur.execute("SELECT COUNT(*) FROM verses").fetchone()[0]
    w = cur.execute("SELECT COUNT(*) FROM words").fetchone()[0]
    l = cur.execute("SELECT COUNT(DISTINCT lemma) FROM words").fetchone()[0]
    print("\nbible.db built")
    print("  verses:          {:>7}".format(v))
    print("  tagged words:    {:>7}".format(w))
    print("  distinct lemmas: {:>7}".format(l))
    print("  size:            {:>7} KB".format(os.path.getsize(DB) // 1024))
    con.close()


if __name__ == "__main__":
    main()
