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


def summarize(path: str) -> None:
    qs = json.loads(open(path, encoding="utf-8").read())
    n = len(qs)
    src = sum(mentions_source(q["question"]) for q in qs)
    longest = sum(correct_is_longest(q["choices"], q["answer"]) for q in qs)
    found = sum(q["validation"]["quote_found"] for q in qs)
    print(f"{path}: {n} questions | mentions source {src} | "
          f"correct is longest {longest} | quote found {found}")


if __name__ == "__main__":
    for p in sys.argv[1:]:
        summarize(p)