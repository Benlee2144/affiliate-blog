# Original-Language Bible Study Database

A verse-by-verse study database of the Hebrew Bible and Greek New Testament,
built directly from tagged critical source texts rather than from recall.

**Scope:** 1,189 chapters — 929 Tanakh + 260 New Testament (counts derived from
the source files, not assumed).

---

## The rule this project runs on

**Every note is grounded in the files under `/texts/`.** Before writing any
chapter, dump its source text with `tools/extract.py` and work from that output.
Where the morphological tagging conflicts with recall, **the tagging wins** and
the conflict is recorded in the note.

---

## Layout

```
texts/                      source repos (git clones, see below)
  morphhb/                  Westminster Leningrad Codex + OSHB morphology
  morphgnt-sblgnt/          SBLGNT text + MorphGNT morphological analysis
notes/
  tanakh/<Book>/<n>.md      one file per chapter
  nt/<Book>/<n>.md          one file per chapter
indexes/
  rare-words.md             hapax legomena and rare words
  themes.md                 thematic index keyed to actual vocabulary
  translation-issues.md     where English versions diverge from the original
tools/
  extract.py                verse extractor + morphology decoder
  verify.py                 checks notes cover every verse in the source
  progress.py               regenerates PROGRESS.md from the filesystem
  canon.json                book → chapter counts, derived from the sources
PROGRESS.md                 resume point (auto-generated)
ANSWERS-GUIDE.md            how to answer questions from this database
```

---

## Tools

```bash
# Dump a chapter's source text with decoded morphology (do this FIRST)
python3 tools/extract.py Gen 1
python3 tools/extract.py Jn 1 --verse 1
python3 tools/extract.py --books            # list available books

# Check that written notes cover every verse in the source
python3 tools/verify.py Gen 1
python3 tools/verify.py                     # check everything written so far

# Regenerate PROGRESS.md and find the resume point
python3 tools/progress.py
python3 tools/progress.py --next
```

`extract.py` decodes both tagging systems in full: Hebrew verb stems
(Qal/Niphal/Piel/Pual/Hiphil/Hophal/Hithpael and the rarer stems, plus the
Aramaic stems for Daniel and Ezra), conjugation types (qatal, yiqtol, wayyiqtol,
weqatal, jussive, cohortative, imperative, participles, infinitives), noun
gender/number/state, and the full MorphGNT parsing code. It also preserves
ketiv/qere variants, paragraph markers (petuchah/setumah), paseq, maqqef, and
the WLC editorial notes.

---

## What every chapter note contains

For **every verse**, without skipping — genealogies and law codes included:

1. The original text, copied from the source file (Hebrew with vowel points,
   or Greek)
2. A word-by-word table: surface form, lemma, parsing, gloss
3. A literal gloss and a smooth translation
4. Grammar notes where they matter — verb stems, unusual syntax, wordplay,
   textual variants
5. Where the original differs meaningfully from typical English renderings,
   exactly how and why

---

## Working method

Order: Genesis → Malachi (Hebrew canon order), then Matthew → Revelation.
One chapter at a time: extract, write, verify, update `PROGRESS.md`, continue.

**On any restart, read `PROGRESS.md` first** and resume from the next unfinished
chapter. `PROGRESS.md` is generated from the filesystem, so it cannot drift out
of sync with what has actually been written.

---

## Sources

| Corpus | Text | Repository | License |
|---|---|---|---|
| Hebrew Bible | Westminster Leningrad Codex | [openscriptures/morphhb](https://github.com/openscriptures/morphhb) | WLC text **public domain**; OSHB morphology **CC BY 4.0** |
| Greek NT | SBLGNT | [morphgnt/sblgnt](https://github.com/morphgnt/sblgnt) | MorphGNT parsing **CC BY-SA 3.0**; SBLGNT text under the [SBLGNT EULA](http://sblgnt.com/license/) |

Both were cloned and verified at project start (morphhb at `3d15126`,
morphgnt-sblgnt at `aaed91e`). The underlying Hebrew and Greek texts are ancient
and in the public domain; the licenses above cover the modern editorial and
morphological work layered on them.

**Attribution required by the licenses:**
- Open Scriptures Hebrew Bible (OSHB), CC BY 4.0 — morphological tagging by
  Daniel Owens, David Troidl, and contributors.
- MorphGNT: SBLGNT Edition, ed. J. K. Tauber, CC BY-SA 3.0.
  DOI: 10.5281/zenodo.376200

**One thing to know before making this repository public:** the SBLGNT EULA
permits quotation of up to 1,000 verses, provided the quoted material does not
constitute a complete New Testament book and does not exceed 50% of the work
quoting it. A complete verse-by-verse NT database will exceed that limit. The
Greek text itself is ancient and public domain — the restriction attaches to
SBL's critical edition. Options if this becomes a concern: switch the NT source
to a public-domain critical edition (Tischendorf, Westcott-Hort, or the
Byzantine Majority Text, all freely available and taggable), or contact SBL for
permission. The Hebrew half has no such constraint.

---

## Status

See `PROGRESS.md`. It is regenerated from the filesystem by `tools/progress.py`
and always names the next unfinished chapter.
