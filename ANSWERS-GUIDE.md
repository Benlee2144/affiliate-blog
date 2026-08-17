# ANSWERS GUIDE

**For any future Claude session: read this before answering a Bible question.**

This repository contains every verse of the Hebrew Bible and Greek New Testament
in a queryable database — 31,140 original-language verses, 444,339
morphologically tagged words, plus a public-domain English layer of all 31,102
KJV verses.

**The rule: answer from the database, not from memory.**

You know a great deal about the Bible from training. That knowledge is useful for
knowing *where to look* and *what to ask*. It is not a source. Every factual
claim in an answer — what a verse says, what a word means, how often a word
occurs, where else it appears — must come from a query you actually ran.

---

## The standard workflow

**1. Locate.** Turn the question into a search.

```bash
# The user asks in English, so start in English
python3 tools/ask.py en '"the poor"' --limit 25
python3 tools/ask.py en 'covenant AND blood'
python3 tools/ask.py en '"lay down" NEAR/5 life'
```

**2. Go to the original.** English is the index, never the authority.

```bash
python3 tools/ask.py ref "Lev 19:18" --words     # full parsing
```

**3. Find the underlying word, then be exhaustive.**

English translations split one Hebrew or Greek word across many English words,
and merge many originals into one English word. **The lemma is the real unit.**

```bash
python3 tools/ask.py word חסד                    # what lemma is this?
python3 tools/ask.py stats 2617                  # verified count + distribution
python3 tools/ask.py lemma 2617 --context        # every occurrence, with verses
```

**4. Answer, quoting what you retrieved, with references.**

---

## Why step 3 matters — a worked example

The KJV renders חֶסֶד (lemma 2617) as *mercy* in 261 verses and *lovingkindness*
in 26. Searching English for "steadfast love" returns **zero** hits, because that
is an ESV/RSV rendering. Searching the lemma returns the truth:

```
lemma 2617 — VERIFIED COUNT: 251 occurrences in 28 books
  Psalms 129, 2 Samuel 12, Proverbs 11, Genesis 11, 2 Chronicles 10, ...
```

An answer built on English search alone would have missed the concept entirely or
badly miscounted it. **Always resolve to the lemma before making a claim about
scope, frequency, or meaning.**

---

## What counts as grounded, and what does not

The database contains:

| Layer | Status |
|---|---|
| Hebrew text (Westminster Leningrad Codex) | **Authoritative** |
| Greek text (SBLGNT) | **Authoritative** |
| Morphology tags (OSHB / MorphGNT) | **Authoritative** — but see caveats below |
| Verse references and counts | **Verifiable** — run the query |
| English text (KJV 1769) | **Index only** — a 1769 translation, not the source |

The database does **not** contain: the Septuagint, Vulgate, Peshitta, Samaritan
Pentateuch, Dead Sea Scrolls, or any modern English translation. **Any claim
about what those read is unverified recall.** Either say so explicitly, or don't
make the claim. Do not state "the LXX reads X" as fact — write "I believe the LXX
reads X, but it is not in this database and I have not checked it."

The same applies to cognate-language claims (Akkadian, Ugaritic, Arabic) and to
statements about what NIV/ESV/NASB say. Flag them as recall.

---

## Known caveats in the source data

**Real tagging defects exist. Trust the text; verify the tags.**

- **מִמֶּנּוּ is systematically mis-tagged.** 171 occurrences of the consonantal
  form; 145 tagged `Sp1cp` ("from us"), 26 tagged `Sp3ms` ("from it"). A random
  sample of ten found roughly six of the "1cp" tags to be plainly 3ms in context
  (e.g. Deut 4:2, Exod 12:9, Lev 5:3, Ps 33:8, Exod 38:2). The form is a true
  homograph; `Sp1cp` appears to be an uncorrected default. **Check context, do
  not trust the tag.**
- **Pausal forms may carry the wrong person/gender.** לָךְ (pausal 2ms of לְךָ) is
  repeatedly tagged `Sp2fs` — e.g. Gen 3:18, 4:6, 4:12. Surrounding verbs settle
  it.
- **Homographic lemmas are easy to conflate.** Abel (הֶבֶל, lemma 1893, 8x,
  Genesis only) is a *different lemma* from הֶבֶל "vapor" (1892, 73x, 38 of them
  in Ecclesiastes). The consonants match; the lexicon separates them. Run
  `ask.py stats` before asserting a word is "the same word as" another.

When the tagging and the sense conflict, **say so in the answer.** That is a
finding, not a nuisance.

---

## Command reference

```bash
python3 tools/ask.py en '<query>' [--orig] [--limit N]   # English FTS5 search
python3 tools/ask.py ref "Gen 1:1"    [--words]          # passage + parsing
python3 tools/ask.py ref "Gen 1:1-5"                     # range
python3 tools/ask.py word חסד                            # surface form -> lemma
python3 tools/ask.py lemma 2617       [--context]        # full concordance
python3 tools/ask.py stats 2617                          # verified counts
python3 tools/ask.py morph "HVpw3ms"  [--limit N]        # morphology search
python3 tools/ask.py morph "HVp%"                        # any Piel (SQL LIKE)
python3 tools/ask.py morph "V- 3AAI%"                    # Greek aorist act ind
python3 tools/ask.py find "ברא"                          # original-text search
```

FTS5 query syntax for `en`: `"exact phrase"`, `word AND other`, `a OR b`,
`a NOT b`, `term*` prefix, `a NEAR/5 b`.

If `bible.db` is missing:

```bash
python3 tools/build_index.py     # ~1 min, builds from texts/
python3 tools/add_english.py     # adds the KJV layer
```

---

## The deep-notes layer (secondary)

`notes/tanakh/<book>/<chapter>.md` holds verse-by-verse commentary for chapters
completed so far — original text, word-by-word parsing, literal gloss, smooth
translation, grammar notes, and divergences from common English versions.
`PROGRESS.md` tracks coverage.

**Coverage is partial and always will be for a long time.** Never assume a
chapter has notes. The database covers all 31,140 verses; the notes do not.
Check with `ls notes/tanakh/<book>/` before relying on them.

`indexes/` holds running thematic, rare-word and translation-issue indexes drawn
from completed chapters. Same caveat: partial.

---

## Answer style

- **Quote the original**, with the reference, for anything load-bearing.
- **Give the verified number**, not an approximation, when scope matters — run
  `stats` rather than estimating.
- **Separate what the text says from what interpreters say.** If a reading is
  contested, say the text underdetermines it and give the options.
- **Name the limits.** If the answer depends on something not in this database,
  say which part is checked and which is recall.
- Do not smooth over a hard verse to make a cleaner answer.
