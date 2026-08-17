#!/usr/bin/env python3
"""
semantic.py — meaning-based retrieval across all 31,102 verses.

WHY THIS EXISTS
    Keyword search fails on real theological questions. Ask whether baptism is
    required for salvation and a keyword search returns verses containing
    "baptism" — missing the thief on the cross, missing Cornelius receiving the
    Spirit before water, missing Abraham justified before circumcision. The
    connections are conceptual; the shared vocabulary is near zero.

HOW IT WORKS
    Each verse is represented by BOTH:
      - its English wording (KJV), and
      - its original-language LEMMAS (Hebrew Strong's numbers / Greek lemmas)
    Lemma features are translation-independent: baptizo is baptizo no matter how
    any English version renders it. English features carry the conceptual sense.
    The combined matrix is reduced with SVD (latent semantic analysis), so
    verses land near each other by *meaning overlap*, not word matching.

    This is built from the corpus itself. No external model, no network.

LIMITS — READ THESE
    LSA over 31k short verses is real semantic retrieval but it is not a modern
    neural embedding. It reliably finds topically related verses; it will miss
    some subtle typological or narrative links (a story that illustrates a
    doctrine without sharing its vocabulary or subject matter).
    Treat its output as a WIDE NET for recall, never as a final answer set, and
    always combine it with exhaustive lemma retrieval (tools/ask.py lemma).

USAGE
    python3 tools/semantic.py build                 # build the index (~1-2 min)
    python3 tools/semantic.py q "is baptism required for salvation" -n 40
    python3 tools/semantic.py like "Rom 4:3" -n 25  # verses like a given verse
    python3 tools/semantic.py q "..." --orig        # show original text too
    python3 tools/semantic.py q "..." --books NT    # restrict corpus
"""

import os
import pickle
import re
import sqlite3
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB = os.path.join(ROOT, "bible.db")
IDX = os.path.join(ROOT, "semantic.pkl")


def db():
    if not os.path.exists(DB):
        sys.exit("bible.db missing — run tools/build_index.py and add_english.py")
    c = sqlite3.connect(DB)
    c.row_factory = sqlite3.Row
    return c


def load_docs(con):
    """One document per verse: English words + original-language lemma tokens."""
    en = {r["ref"]: r["text"] for r in con.execute("SELECT ref, text FROM english")}
    lem = {}
    q = con.execute("""
        SELECT v.ref, w.lemma FROM words w JOIN verses v ON v.id = w.verse_id
    """)
    for ref, lemma in q:
        if not lemma:
            continue
        toks = lem.setdefault(ref, [])
        for part in re.split(r"[/ ]", lemma):
            part = part.strip()
            if part and part not in ("c", "d", "b", "l", "m", "i", "k"):
                # prefix lemma tokens so they never collide with English words
                toks.append("LEM_" + re.sub(r"[^\wͰ-Ͽἀ-῿]", "", part))
    refs, docs = [], []
    for ref, text in en.items():
        refs.append(ref)
        docs.append(text.lower() + " " + " ".join(lem.get(ref, [])))
    return refs, docs


def cmd_build(args):
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.decomposition import TruncatedSVD
    from sklearn.preprocessing import Normalizer
    import numpy as np

    con = db()
    print("loading verses ...")
    refs, docs = load_docs(con)
    print("  {} documents".format(len(docs)))

    print("vectorising (English words + original lemmas) ...")
    # KJV-era function words must be stripped or they dominate the space.
    STOP = set("""a about above after again against all am an and any are art as at
    be because been before being beneath beside between both but by came can cannot
    come could did do doth dost down each else even ever every for from had hast hath
    have he hence her here hereby herein hers herself him himself his how howbeit i if
    in indeed into is it its itself let like may me might mine more most much must my
    myself nay neither never nevertheless no nor not now o of off on once one only or
    other others ought our ours ourselves out over own peradventure perhaps put same
    saith say sayest saying shall shalt she should since so some
    such than that the thee their theirs them themselves then thence there thereby
    therefore therein thereof thereon thereto thereupon these they thine thing things
    this thither those thou though thus thy thyself till to together too toward under
    unto up upon us verily very was wast we were what whatsoever when whence where
    whereby wherefore wherein whereof whereon whereto whereupon wherewith whether
    which while whither who whom whose why will wilt with within without would ye yea
    yet you your yours yourselves""".split())
    vec = TfidfVectorizer(
        sublinear_tf=True, min_df=2, max_df=0.20,
        ngram_range=(1, 1), token_pattern=r"[^\s]+",
        stop_words=list(STOP),
    )
    X = vec.fit_transform(docs)
    print("  matrix {} x {}".format(*X.shape))

    dims = 320
    print("reducing to {} latent dimensions ...".format(dims))
    svd = TruncatedSVD(n_components=dims, random_state=42)
    Z = svd.fit_transform(X)
    Z = Normalizer(copy=False).fit_transform(Z)
    print("  explained variance: {:.1%}".format(svd.explained_variance_ratio_.sum()))

    meta = {r["ref"]: (r["book"], r["chapter"], r["verse"])
            for r in con.execute("SELECT ref, book, chapter, verse FROM english")}
    with open(IDX, "wb") as f:
        pickle.dump({"refs": refs, "Z": Z.astype("float32"),
                     "vec": vec, "svd": svd, "meta": meta}, f)
    print("\nsemantic.pkl written ({:.0f} MB)".format(os.path.getsize(IDX) / 1e6))


def _load():
    if not os.path.exists(IDX):
        sys.exit("semantic.pkl missing — run: python3 tools/semantic.py build")
    with open(IDX, "rb") as f:
        return pickle.load(f)


NT_BOOKS = {"Mt", "Mk", "Lk", "Jn", "Ac", "Ro", "1Co", "2Co", "Ga", "Eph",
            "Php", "Col", "1Th", "2Th", "1Ti", "2Ti", "Tit", "Phm", "Heb",
            "Jas", "1Pe", "2Pe", "1Jn", "2Jn", "3Jn", "Jud", "Re"}


def _report(hits, args, con, D):
    show_orig = "--orig" in args
    en = {r["ref"]: r["text"] for r in con.execute("SELECT ref, text FROM english")}
    orig = {}
    if show_orig:
        orig = {r["ref"]: r["text"] for r in con.execute("SELECT ref, text FROM verses")}
    for score, ref in hits:
        print("\n  [{:.3f}] {}".format(score, ref))
        print("    {}".format(en.get(ref, "")))
        if show_orig and ref in orig:
            print("    >> {}".format(orig[ref]))


def cmd_q(args):
    import numpy as np
    from sklearn.preprocessing import normalize
    query = args[0]
    n = 30
    if "-n" in args:
        n = int(args[args.index("-n") + 1])
    scope = None
    if "--books" in args:
        scope = args[args.index("--books") + 1].upper()

    D = _load()
    qv = D["svd"].transform(D["vec"].transform([query.lower()]))
    qv = normalize(qv)
    sims = (D["Z"] @ qv[0]).astype("float32")
    order = np.argsort(-sims)

    hits = []
    for i in order:
        ref = D["refs"][i]
        bk = D["meta"][ref][0]
        if scope == "NT" and bk not in NT_BOOKS:
            continue
        if scope == "OT" and bk in NT_BOOKS:
            continue
        hits.append((float(sims[i]), ref))
        if len(hits) >= n:
            break

    con = db()
    print('SEMANTIC SEARCH: "{}"'.format(query))
    print("searched all {} verses; showing top {}".format(len(D["refs"]), len(hits)))
    print("(recall net — combine with exhaustive lemma retrieval before concluding)")
    _report(hits, args, con, D)


def cmd_like(args):
    import numpy as np
    ref = args[0]
    n = 25
    if "-n" in args:
        n = int(args[args.index("-n") + 1])
    D = _load()
    try:
        i = D["refs"].index(ref)
    except ValueError:
        sys.exit("Reference not in index: {} (format like 'Rom 4:3' -> 'Ro 4:3')".format(ref))
    sims = (D["Z"] @ D["Z"][i]).astype("float32")
    order = np.argsort(-sims)
    hits = [(float(sims[j]), D["refs"][j]) for j in order if j != i][:n]
    con = db()
    print("VERSES SEMANTICALLY NEAREST TO {}".format(ref))
    _report(hits, args, con, D)


CMDS = {"build": cmd_build, "q": cmd_q, "like": cmd_like}


def main():
    if len(sys.argv) < 2 or sys.argv[1] not in CMDS:
        print(__doc__)
        sys.exit(0)
    CMDS[sys.argv[1]](sys.argv[2:])


if __name__ == "__main__":
    main()
