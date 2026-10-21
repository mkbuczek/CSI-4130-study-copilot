import re

_REPLACEMENTS = {
    "\u2018": "'", "\u2019": "'", "\u201c": '"', "\u201d": '"',
    "\u2013": "-", "\u2014": "-", "\u00a0": " ",
}

def _norm(s: str) -> str:
    for old, new in _REPLACEMENTS.items():
        s = s.replace(old, new)
    return re.sub(r"\s+", " ", s.lower()).strip()

# true if the quote appears verbatim in the text, ignoring case, whitespace, and different quotation mark types
def quote_in_text(quote: str, text: str) -> bool:
    return _norm(quote).rstrip(" .;:,!?") in _norm(text)