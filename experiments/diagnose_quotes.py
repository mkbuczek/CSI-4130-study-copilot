import json
from difflib import SequenceMatcher
from pathlib import Path

from src.eval.metrics import _norm

chunks = {}
for p in Path("data/chunks").glob("*.json"):
    for c in json.loads(p.read_text(encoding="utf-8")):
        chunks[c["chunk_id"]] = c

qs = json.loads(Path("data/questions/chunked.json").read_text(encoding="utf-8"))
for q in qs:
    if q["validation"]["quote_found"]:
        continue
    lines = [l for l in chunks[q["chunk_id"]]["text"].splitlines() if l.strip()]
    nq = _norm(q["source_quote"])
    scored = sorted(((SequenceMatcher(None, nq, _norm(l)).ratio(), l) for l in lines),
                    reverse=True)[:2]
    print(f"\n{q['question_id']}\n  QUOTE: {q['source_quote']}")
    for ratio, line in scored:
        print(f"  {ratio:.2f}  SOURCE LINE: {line}")