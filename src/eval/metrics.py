import re
import json
import sys

_REPLACEMENTS = {
    "\u2018": "'", "\u2019": "'", "\u201c": '"', "\u201d": '"',
    "\u2013": "-", "\u2014": "-", "\u00a0": " ",
}

_SOURCE_REF = re.compile(
    r"\b(according to|as (described|stated|shown|mentioned|noted)|"
    r"(is|are|was|were) (noted|stated|described|outlined|mentioned|discussed)|"
    r"(the|this) (material|passage|authors?|book|chapter|slides?|lecture|notes)|"
    r"(the|this) text(?! segment)|(slide|page) \d+)\b",
    re.IGNORECASE,
)

def _norm(s: str) -> str:
    for old, new in _REPLACEMENTS.items():
        s = s.replace(old, new)
    return re.sub(r"\s+", " ", s.lower()).strip()

# true if the quote appears verbatim in the text, ignoring case, whitespace, and different quotation mark types
def quote_in_text(quote: str, text: str) -> bool:
    return _norm(quote).rstrip(" .;:,!?") in _norm(text)

def mentions_source(question: str) -> bool:
    return bool(_SOURCE_REF.search(question))

def correct_is_longest(choices: list[str], answer: str) -> bool:
    lengths = [len(c) for c in choices]
    n = lengths["ABCD".index(answer)]
    return n == max(lengths) and lengths.count(n) == 1

def _tokens(text: str) -> list[str]:
    return re.findall(r"[a-z0-9]+", _norm(text))

# true if a wrong choice appears word for word inside the question
# numeric choices are skipped because they can be valid distractors
def distractor_echoes_stem(question: str, choices: list[str], answer: str) -> bool:
    stem = " " + " ".join(_tokens(question)) + " "
    for letter, choice in zip("ABCD", choices):
        if letter == answer:
            continue
        toks = _tokens(choice)
        if not toks or all(t.isdigit() for t in toks):
            continue
        if " " + " ".join(toks) + " " in stem:
            return True
    return False

# reasons a question fails the hard filters
def filter_reasons(q: dict) -> list[str]:
    reasons = []
    if mentions_source(q["question"]):
        reasons.append("mentions_source")
    if distractor_echoes_stem(q["question"], q["choices"], q["answer"]):
        reasons.append("distractor_echoes_stem")
    return reasons

def summarize(path: str, exclude: str | None = None) -> None:
    qs = json.loads(open(path, encoding="utf-8").read())
    if exclude:
        qs = [q for q in qs if not q["chunk_id"].startswith(exclude)]
    n = len(qs)
    reasons = [filter_reasons(q) for q in qs]
    src = sum("mentions_source" in r for r in reasons)
    echo = sum("distractor_echoes_stem" in r for r in reasons)
    rejected = sum(bool(r) for r in reasons)
    longest = sum(correct_is_longest(q["choices"], q["answer"]) for q in qs)
    found = sum(q["validation"]["quote_found"] for q in qs)
    print(f"{path}: {n} questions | mentions source {src} | distractor echoes stem {echo} | "
          f"would reject {rejected} ({rejected / n:.0%}) | correct is longest {longest} | "
          f"quote found {found}")

if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("paths", nargs="+")
    ap.add_argument("--exclude", help="drop questions whose chunk_id starts with this")
    args = ap.parse_args()
    for p in args.paths:
        summarize(p, args.exclude)