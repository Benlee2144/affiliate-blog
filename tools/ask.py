#!/usr/bin/env python3
"""
ask.py — query every verse in the Bible.

This is the retrieval front end for bible.db. It exists so that Bible questions
are answered from the actual text of all 31,140 verses rather than from memory.

USAGE

  Look up a passage
    python3 tools/ask.py ref "Gen 1:1"
    python3 tools/ask.py ref "Gen 1:1-5"
    python3 tools/ask.py ref "Jn 3:16" --words      # with full parsing

  Concordance — every occurrence of a lemma, anywhere in the Bible
    python3 tools/ask.py lemma 2617                 # Hebrew Strong's (chesed)
    python3 tools/ask.py lemma ἀγάπη                # Greek lemma
    python3 tools/ask.py lemma 2617 --context       # print the whole verse

  Find the lemma behind a word you can see
    python3 tools/ask.py word חסד
    python3 tools/ask.py word αγαπη

  Morphology search — every word matching a parsing pattern
    python3 tools/ask.py morph "HVpw3ms"            # exact Hebrew code
    python3 tools/ask.py morph "HVp%" --limit 40    # any Piel (SQL LIKE)
    python3 tools/ask.py morph "V- 3AAI%"           # Greek aorist act ind 3s

  Text search across the whole corpus
    python3 tools/ask.py find "ברא"
    python3 tools/ask.py find "λογος"

  Corpus statistics for a lemma (verified counts — never quote from memory)
    python3 tools/ask.py stats 6763
    python3 tools/ask.py stats ἀγάπη

Every result carries its reference, so any claim can be checked.
"""

import os
import re
import sqlite3
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB = os.path.join(ROOT, "bible.db")

BOOK_ALIASES = {
    "genesis": "Gen", "gen": "Gen", "exodus": "Exod", "exod": "Exod",
    "ex": "Exod", "leviticus": "Lev", "lev": "Lev", "numbers": "Num",
    "num": "Num", "deuteronomy": "Deut", "deut": "Deut", "dt": "Deut",
    "joshua": "Josh", "josh": "Josh", "judges": "Judg", "judg": "Judg",
    "1samuel": "1Sam", "1sam": "1Sam", "2samuel": "2Sam", "2sam": "2Sam",
    "1kings": "1Kgs", "1kgs": "1Kgs", "2kings": "2Kgs", "2kgs": "2Kgs",
    "isaiah": "Isa", "isa": "Isa", "jeremiah": "Jer", "jer": "Jer",
    "ezekiel": "Ezek", "ezek": "Ezek", "hosea": "Hos", "hos": "Hos",
    "joel": "Joel", "amos": "Amos", "obadiah": "Obad", "obad": "Obad",
    "jonah": "Jonah", "micah": "Mic", "mic": "Mic", "nahum": "Nah",
    "nah": "Nah", "habakkuk": "Hab", "hab": "Hab", "zephaniah": "Zeph",
    "zeph": "Zeph", "haggai": "Hag", "hag": "Hag", "zechariah": "Zech",
    "zech": "Zech", "malachi": "Mal", "mal": "Mal", "psalms": "Ps",
    "psalm": "Ps", "ps": "Ps", "proverbs": "Prov", "prov": "Prov",
    "job": "Job", "song": "Song", "songofsongs": "Song", "ruth": "Ruth",
    "lamentations": "Lam", "lam": "Lam", "ecclesiastes": "Eccl",
    "eccl": "Eccl", "esther": "Esth", "esth": "Esth", "daniel": "Dan",
    "dan": "Dan", "ezra": "Ezra", "nehemiah": "Neh", "neh": "Neh",
    "1chronicles": "1Chr", "1chr": "1Chr", "2chronicles": "2Chr",
    "2chr": "2Chr",
    "matthew": "Mt", "matt": "Mt", "mt": "Mt", "mark": "Mk", "mk": "Mk",
    "luke": "Lk", "lk": "Lk", "john": "Jn", "jn": "Jn", "acts": "Ac",
    "ac": "Ac", "romans": "Ro", "rom": "Ro", "ro": "Ro",
    "1corinthians": "1Co", "1cor": "1Co", "1co": "1Co",
    "2corinthians": "2Co", "2cor": "2Co", "2co": "2Co",
    "galatians": "Ga", "gal": "Ga", "ga": "Ga", "ephesians": "Eph",
    "eph": "Eph", "philippians": "Php", "phil": "Php", "php": "Php",
    "colossians": "Col", "col": "Col", "1thessalonians": "1Th",
    "1th": "1Th", "2thessalonians": "2Th", "2th": "2Th",
    "1timothy": "1Ti", "1tim": "1Ti", "1ti": "1Ti", "2timothy": "2Ti",
    "2tim": "2Ti", "2ti": "2Ti", "titus": "Tit", "tit": "Tit",
    "philemon": "Phm", "phm": "Phm", "hebrews": "Heb", "heb": "Heb",
    "james": "Jas", "jas": "Jas", "1peter": "1Pe", "1pet": "1Pe",
    "1pe": "1Pe", "2peter": "2Pe", "2pet": "2Pe", "2pe": "2Pe",
    "1john": "1Jn", "1jn": "1Jn", "2john": "2Jn", "2jn": "2Jn",
    "3john": "3Jn", "3jn": "3Jn", "jude": "Jud", "jud": "Jud",
    "revelation": "Re", "rev": "Re", "re": "Re",
}


def db():
    if not os.path.exists(DB):
        sys.exit("bible.db not found — run: python3 tools/build_index.py")
    c = sqlite3.connect(DB)
    c.row_factory = sqlite3.Row
    return c


def norm_book(b):
    return BOOK_ALIASES.get(b.lower().replace(" ", "").replace(".", ""), b)


def parse_ref(s):
    """'Gen 1:1', 'Gen 1:1-5', 'Gen 1' -> (book, chapter, v_start, v_end)"""
    m = re.match(r"^\s*([1-3]?\s*[A-Za-z]+)\s*(\d+)(?::(\d+)(?:\s*-\s*(\d+))?)?\s*$", s)
    if not m:
        sys.exit("Cannot parse reference: " + s)
    book = norm_book(m.group(1))
    ch = int(m.group(2))
    v1 = int(m.group(3)) if m.group(3) else None
    v2 = int(m.group(4)) if m.group(4) else v1
    return book, ch, v1, v2


def cmd_ref(args):
    show_words = "--words" in args
    ref = args[0]
    book, ch, v1, v2 = parse_ref(ref)
    con = db()
    if v1:
        rows = con.execute(
            "SELECT * FROM verses WHERE book=? AND chapter=? AND verse BETWEEN ? AND ? ORDER BY verse",
            (book, ch, v1, v2)).fetchall()
    else:
        rows = con.execute(
            "SELECT * FROM verses WHERE book=? AND chapter=? ORDER BY verse",
            (book, ch)).fetchall()
    if not rows:
        sys.exit("No verses found for " + ref)
    for r in rows:
        print("\n{}  ({} {}:{})".format(r["ref"], r["book_name"], r["chapter"], r["verse"]))
        print("  " + r["text"])
        if show_words:
            ws = con.execute(
                "SELECT * FROM words WHERE verse_id=? ORDER BY pos", (r["id"],)).fetchall()
            for w in ws:
                print("    {:>3}. {:<20} lemma={:<14} {:<14} {}".format(
                    w["pos"], w["surface"], w["lemma"], w["morph"], w["parsed"]))


def _lemma_clause(q):
    """Match a lemma robustly: Strong's numbers may carry a/b/c suffixes and
    appear inside slash-joined prefix chains (e.g. 'c/d/776')."""
    if re.match(r"^\d+$", q):
        return ("(lemma = ? OR lemma LIKE ? OR lemma LIKE ? OR lemma LIKE ? "
                "OR lemma LIKE ? OR lemma LIKE ?)",
                (q, q + " %", "%/" + q, "%/" + q + " %", q + "/%", "%/" + q + "/%"))
    return ("lemma = ?", (q,))


def cmd_lemma(args):
    q = args[0]
    ctx = "--context" in args
    limit = 60
    if "--limit" in args:
        limit = int(args[args.index("--limit") + 1])
    con = db()
    where, params = _lemma_clause(q)
    rows = con.execute(
        "SELECT v.ref, v.book_name, v.text, w.surface, w.parsed, w.lemma "
        "FROM words w JOIN verses v ON v.id = w.verse_id "
        "WHERE " + where + " ORDER BY w.verse_id, w.pos", params).fetchall()
    print("lemma {}: {} occurrence(s)".format(q, len(rows)))
    books = {}
    for r in rows:
        books[r["book_name"]] = books.get(r["book_name"], 0) + 1
    print("distribution:", ", ".join(
        "{} {}".format(k, v) for k, v in sorted(books.items(), key=lambda x: -x[1])))
    print()
    for r in rows[:limit]:
        print("  {:<14} {:<18} {}".format(r["ref"], r["surface"], r["parsed"]))
        if ctx:
            print("      " + r["text"])
    if len(rows) > limit:
        print("  ... {} more (use --limit)".format(len(rows) - limit))


def cmd_word(args):
    q = args[0]
    con = db()
    rows = con.execute(
        "SELECT lemma, parsed, surface, COUNT(*) n FROM words "
        "WHERE surface_bare LIKE ? OR surface LIKE ? "
        "GROUP BY lemma ORDER BY n DESC LIMIT 25",
        ("%" + q + "%", "%" + q + "%")).fetchall()
    if not rows:
        sys.exit("No match for " + q)
    print("Lemmas matching '{}':".format(q))
    for r in rows:
        print("  lemma={:<14} {:>5}x   e.g. {:<18} {}".format(
            r["lemma"], r["n"], r["surface"], r["parsed"]))


def cmd_morph(args):
    pat = args[0]
    limit = 40
    if "--limit" in args:
        limit = int(args[args.index("--limit") + 1])
    con = db()
    n = con.execute("SELECT COUNT(*) FROM words WHERE morph LIKE ?", (pat,)).fetchone()[0]
    rows = con.execute(
        "SELECT v.ref, w.surface, w.lemma, w.morph, w.parsed "
        "FROM words w JOIN verses v ON v.id=w.verse_id "
        "WHERE w.morph LIKE ? ORDER BY w.verse_id, w.pos LIMIT ?",
        (pat, limit)).fetchall()
    print("morph LIKE '{}': {} match(es)".format(pat, n))
    for r in rows:
        print("  {:<14} {:<20} lemma={:<12} {}".format(
            r["ref"], r["surface"], r["lemma"], r["parsed"]))
    if n > limit:
        print("  ... {} more".format(n - limit))


def cmd_find(args):
    q = args[0]
    limit = 40
    if "--limit" in args:
        limit = int(args[args.index("--limit") + 1])
    con = db()
    rows = con.execute(
        "SELECT ref, book_name, text FROM verses "
        "WHERE text LIKE ? OR text_bare LIKE ? LIMIT ?",
        ("%" + q + "%", "%" + q + "%", limit)).fetchall()
    n = con.execute(
        "SELECT COUNT(*) FROM verses WHERE text LIKE ? OR text_bare LIKE ?",
        ("%" + q + "%", "%" + q + "%")).fetchone()[0]
    print("'{}' appears in {} verse(s)".format(q, n))
    for r in rows:
        print("\n  {}\n    {}".format(r["ref"], r["text"]))
    if n > limit:
        print("\n  ... {} more".format(n - limit))


def cmd_stats(args):
    q = args[0]
    con = db()
    where, params = _lemma_clause(q)
    rows = con.execute(
        "SELECT v.book_name, v.corpus, COUNT(*) n FROM words w "
        "JOIN verses v ON v.id=w.verse_id WHERE " + where +
        " GROUP BY v.book_name ORDER BY n DESC", params).fetchall()
    total = sum(r["n"] for r in rows)
    print("lemma {} — VERIFIED COUNT: {} occurrences in {} book(s)".format(
        q, total, len(rows)))
    for r in rows:
        print("  {:<20} {:>5}".format(r["book_name"], r["n"]))
    forms = con.execute(
        "SELECT surface, COUNT(*) n FROM words WHERE " + where +
        " GROUP BY surface ORDER BY n DESC LIMIT 12", params).fetchall()
    print("\ncommonest forms:")
    for f in forms:
        print("  {:<22} {:>5}".format(f["surface"], f["n"]))


def cmd_en(args):
    """Search the English layer, then pull each hit's ORIGINAL-language verse.

    This is the bridge for English questions. English is the index; the
    original text is the authority. Every hit is shown in both.
    """
    q = args[0]
    limit = 25
    if "--limit" in args:
        limit = int(args[args.index("--limit") + 1])
    orig = "--orig" in args
    con = db()
    # FTS5 handles phrase queries, AND/OR/NOT, and prefix* matching.
    try:
        rows = con.execute(
            "SELECT e.ref, e.book, e.chapter, e.verse, e.text "
            "FROM english_fts f JOIN english e ON e.id = f.rowid "
            "WHERE english_fts MATCH ? ORDER BY rank LIMIT ?",
            (q, limit)).fetchall()
        n = con.execute(
            "SELECT COUNT(*) FROM english_fts WHERE english_fts MATCH ?",
            (q,)).fetchone()[0]
    except sqlite3.OperationalError as e:
        sys.exit("FTS query error: {}\nTry quoting a phrase, e.g. \"steadfast love\"".format(e))

    print('English search: {}  —  {} verse(s) match'.format(q, n))
    for r in rows:
        print("\n  {}".format(r["ref"]))
        print("    EN: {}".format(r["text"]))
        if orig:
            o = con.execute(
                "SELECT text FROM verses WHERE book=? AND chapter=? AND verse=?",
                (r["book"], r["chapter"], r["verse"])).fetchone()
            if o:
                print("    OR: {}".format(o["text"]))
    if n > limit:
        print("\n  ... {} more (use --limit N)".format(n - limit))
    print("\nNext step: `ask.py ref \"<ref>\" --words` for full parsing of any hit.")


CMDS = {"ref": cmd_ref, "lemma": cmd_lemma, "word": cmd_word,
        "morph": cmd_morph, "find": cmd_find, "stats": cmd_stats,
        "en": cmd_en}


def main():
    if len(sys.argv) < 3 or sys.argv[1] not in CMDS:
        print(__doc__)
        sys.exit(0)
    CMDS[sys.argv[1]](sys.argv[2:])


if __name__ == "__main__":
    main()
