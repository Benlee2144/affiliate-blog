#!/usr/bin/env python3
"""
verify.py — check that written chapter notes cover every verse in the source.

Guards against the main failure mode of this project: silently skipping verses
or summarizing a chapter instead of doing it verse by verse.

    python3 tools/verify.py                 # check every note file on disk
    python3 tools/verify.py Gen 1           # check one chapter
    python3 tools/verify.py --corpus tanakh # check one corpus
"""
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import extract as E

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CANON = json.load(open(os.path.join(ROOT, "tools", "canon.json")))

# Minimum bytes per verse before we suspect a stub rather than real notes.
MIN_BYTES_PER_VERSE = 400


def source_verses(book, chapter):
    if book in E.HEB_BOOKS:
        return [n for n, _ in E.load_hebrew_chapter(book, chapter)]
    return [n for n, _ in E.load_greek_chapter(book, chapter)]


def check(corpus, book, chapter):
    path = os.path.join(ROOT, "notes", corpus, book, "{}.md".format(chapter))
    if not os.path.exists(path):
        return None  # not yet written; not an error
    text = open(path, encoding="utf-8").read()
    written = {int(m) for m in re.findall(
        r"^##\s+{}:(\d+)".format(chapter), text, re.M)}
    expected = set(source_verses(book, chapter))
    problems = []
    missing = sorted(expected - written)
    extra = sorted(written - expected)
    if missing:
        problems.append("missing verses: " + ", ".join(map(str, missing)))
    if extra:
        problems.append("verses not in source: " + ", ".join(map(str, extra)))
    if expected:
        per = len(text) / len(expected)
        if per < MIN_BYTES_PER_VERSE:
            problems.append(
                "thin: {:.0f} bytes/verse (expected >= {})".format(
                    per, MIN_BYTES_PER_VERSE))
    return problems


def main():
    args = sys.argv[1:]
    targets = []
    if len(args) >= 2 and not args[0].startswith("--"):
        book, chapter = args[0], int(args[1])
        corpus = "tanakh" if book in E.HEB_BOOKS else "nt"
        targets = [(corpus, book, chapter)]
    else:
        only = None
        if "--corpus" in args:
            only = args[args.index("--corpus") + 1]
        for corpus, key in (("tanakh", "tanakh"), ("nt", "nt")):
            if only and corpus != only:
                continue
            for book, total in CANON[key].items():
                for ch in range(1, total + 1):
                    p = os.path.join(ROOT, "notes", corpus, book,
                                     "{}.md".format(ch))
                    if os.path.exists(p):
                        targets.append((corpus, book, ch))

    bad = 0
    checked = 0
    for corpus, book, ch in targets:
        res = check(corpus, book, ch)
        if res is None:
            print("{} {} — not written yet".format(book, ch))
            continue
        checked += 1
        if res:
            bad += 1
            print("FAIL  {} {}".format(book, ch))
            for p in res:
                print("        - " + p)
        else:
            n = len(source_verses(book, ch))
            print("ok    {} {}  ({} verses)".format(book, ch, n))

    print("\n{} chapter(s) checked, {} with problems".format(checked, bad))
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
