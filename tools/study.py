#!/usr/bin/env python3
"""
study.py — exhaustive concept retrieval for deep theological questions.

THE PROBLEM THIS SOLVES
    English keyword search misses verses because of translation word-choice.
    Semantic search (tools/semantic.py) helps but ranks and truncates, so it
    can still drop a decisive verse.

THE METHOD
    Work in LEMMAS, not English. A Greek or Hebrew lemma is the same lemma no
    matter how any translation renders it, so lemma retrieval is immune to word
    choice. Decompose the question into its constituent concepts, give each
    concept its FULL lemma set, and retrieve EVERY verse containing ANY of them
    — no ranking, no top-N, nothing dropped.

    The result is a dossier of every verse in the Bible that bears on the
    question's vocabulary. You then read all of it.

    The one weak link is concept selection: a concept nobody listed is a concept
    nobody retrieves. Mitigate by (a) running semantic.py as a backstop net,
    (b) reading the first sweep and adding concepts it reveals, then re-running.
    Iterate until a sweep surfaces nothing new.

USAGE
    # define a study plan (JSON), then run it
    python3 tools/study.py run studies/baptism.json
    python3 tools/study.py run studies/baptism.json --full   # print every verse

    # quick ad-hoc sweep over lemmas
    python3 tools/study.py sweep 907 908 4982 4991 3056

PLAN FORMAT (studies/*.json)
    {
      "question": "Is baptism required for salvation?",
      "concepts": {
        "baptism":   {"greek": ["βαπτίζω","βάπτισμα"], "hebrew": []},
        "salvation": {"greek": ["σῴζω","σωτηρία"],     "hebrew": ["3467"]}
      }
    }
    Greek concepts take lemma strings; Hebrew takes Strong's numbers.
"""

import json
import os
import re
import sqlite3
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB = os.path.join(ROOT, "bible.db")


def db():
    if not os.path.exists(DB):
        sys.exit("bible.db missing — run tools/build_index.py")
    c = sqlite3.connect(DB)
    c.row_factory = sqlite3.Row
    return c


def lemma_where(lemmas):
    """Build a WHERE clause matching any of these lemmas.
    Hebrew Strong's may carry a/b/c suffixes and sit inside slash-chains."""
    clauses, params = [], []
    for L in lemmas:
        L = str(L).strip()
        if not L:
            continue
        if re.match(r"^\d+$", L):
            clauses.append(
                "(w.lemma=? OR w.lemma LIKE ? OR w.lemma LIKE ? OR w.lemma LIKE ? "
                "OR w.lemma LIKE ? OR w.lemma LIKE ?)")
            params += [L, L + " %", "%/" + L, "%/" + L + " %",
                       L + "/%", "%/" + L + "/%"]
        else:
            clauses.append("w.lemma=?")
            params.append(L)
    if not clauses:
        return "0", []
    return "(" + " OR ".join(clauses) + ")", params


def fetch(con, lemmas):
    where, params = lemma_where(lemmas)
    rows = con.execute(
        "SELECT DISTINCT v.id, v.ref, v.book, v.book_name, v.chapter, v.verse "
        "FROM words w JOIN verses v ON v.id=w.verse_id WHERE " + where +
        " ORDER BY v.id", params).fetchall()
    return rows


def english_map(con):
    return {r["ref"]: r["text"] for r in con.execute("SELECT ref, text FROM english")}


def cmd_run(args):
    plan_path = args[0]
    full = "--full" in args
    plan = json.load(open(plan_path, encoding="utf-8"))
    con = db()
    en = english_map(con)

    print("=" * 78)
    print("STUDY: " + plan.get("question", "(no question stated)"))
    print("=" * 78)

    all_refs = {}
    per_concept = {}
    for name, spec in plan["concepts"].items():
        lemmas = list(spec.get("greek", [])) + list(spec.get("hebrew", []))
        rows = fetch(con, lemmas)
        per_concept[name] = rows
        for r in rows:
            all_refs.setdefault(r["ref"], set()).add(name)
        print("\n  {:<24} {:>5} verses   ({} lemmas)".format(
            name, len(rows), len(lemmas)))
        books = {}
        for r in rows:
            books[r["book_name"]] = books.get(r["book_name"], 0) + 1
        top = sorted(books.items(), key=lambda x: -x[1])[:6]
        print("      " + ", ".join("{} {}".format(b, n) for b, n in top))

    print("\n" + "-" * 78)
    print("TOTAL DISTINCT VERSES RETRIEVED: {}".format(len(all_refs)))
    print("(every verse in the Bible containing any listed lemma — nothing ranked,")
    print(" nothing truncated, no dependence on English word choice)")

    # Verses hit by multiple concepts are where the question actually lives.
    multi = {r: c for r, c in all_refs.items() if len(c) > 1}
    print("\nVERSES AT THE INTERSECTION OF 2+ CONCEPTS: {}".format(len(multi)))
    print("-" * 78)
    order = sorted(multi.items(), key=lambda x: (-len(x[1]), x[0]))
    for ref, concepts in order[:80]:
        print("\n  {}  [{}]".format(ref, " + ".join(sorted(concepts))))
        print("    {}".format(en.get(ref, "")))
    if len(order) > 80:
        print("\n  ... {} more intersection verses".format(len(order) - 80))

    if full:
        print("\n" + "=" * 78)
        print("FULL SWEEP — every retrieved verse, by concept")
        print("=" * 78)
        for name, rows in per_concept.items():
            print("\n### {} ({} verses)".format(name.upper(), len(rows)))
            for r in rows:
                print("  {:<12} {}".format(r["ref"], en.get(r["ref"], "")))


def cmd_sweep(args):
    lemmas = [a for a in args if not a.startswith("--")]
    con = db()
    en = english_map(con)
    rows = fetch(con, lemmas)
    print("lemmas {} -> {} verses".format(", ".join(lemmas), len(rows)))
    for r in rows:
        print("\n  {}\n    {}".format(r["ref"], en.get(r["ref"], "")))


CMDS = {"run": cmd_run, "sweep": cmd_sweep}


def main():
    if len(sys.argv) < 3 or sys.argv[1] not in CMDS:
        print(__doc__)
        sys.exit(0)
    CMDS[sys.argv[1]](sys.argv[2:])


if __name__ == "__main__":
    main()
