import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.generate.generator import generate_for_chunk
from src.generate.run_validated import (
    MAX_RETRIES, RETRY_TEMPERATURE, SETUP, k_of, stem_key, validate
)
from src.llm import get_model
from store import LIBRARY

MAX_CONSECUTIVE_FAILURES = 3

def _save(path: Path, data) -> None:
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")

# generate, validate, and regenerate failures once for one chunk
def run_chunk(chunk: dict, model: str) -> tuple[list[dict], list[dict]]:
    cid = chunk["chunk_id"]
    first = generate_for_chunk(chunk, model)
    target = len(first)
    ok, bad = [], []

    for gq in first:
        q = gq.model_dump()
        q["question_id"] = f"{SETUP}_{cid}_q{k_of(q['question_id'])}"
        q["setup"] = SETUP
        (ok if validate(q, chunk, 1) else bad).append(q)

    for attempt in range(2, 2 + MAX_RETRIES):
        needed = target - len(ok)
        if needed <= 0:
            break
        seen = {stem_key(q["question"]) for q in ok + bad}
        new = generate_for_chunk(chunk, model, n=needed, temperature=RETRY_TEMPERATURE,
                                k0=max(k_of(q["question_id"]) for q in ok + bad),
                                setup=SETUP, skip=seen)
        for nq in new:
            q = nq.model_dump()
            (ok if validate(q, chunk, attempt) else bad).append(q)

    errs = sorted({f for q in ok + bad for f in q["validation"]["failures"]
                   if f.startswith("error_")})
    if errs:
        raise RuntimeError(f"validator API problem: {errs}")
    return ok, bad

# a whole document. saves nothing unless every chunk finished
def build_doc(doc_id: str, name: str, chunks: list[dict], on_progress=None) -> dict:
    model = get_model("generator")
    kept, rejected, failed = [], [], []
    streak = 0
    stopped = False

    for i, chunk in enumerate(chunks, start=1):
        if on_progress:
            on_progress(i, len(chunks), chunk["chunk_id"])
        try:
            ok, bad = run_chunk(chunk, model)
        except Exception as e:
            failed.append((chunk["chunk_id"], f"{type(e).__name__}: {str(e)[:150]}"))
            streak += 1
            if streak >= MAX_CONSECUTIVE_FAILURES:
                stopped = True
                break
            continue
        streak = 0
        kept.extend(ok)
        rejected.extend(bad)

    if failed:
        return {"saved": False, "failed": failed, "stopped": stopped}

    folder = LIBRARY / doc_id
    folder.mkdir(parents=True, exist_ok=True)
    _save(folder / "chunks.json", chunks)
    _save(folder / "rejected.json", rejected)
    _save(folder / "questions.json", kept)
    _save(folder / "meta.json", {"name": name})
    reasons = Counter(f for q in rejected for f in q["validation"]["failures"])
    return {"saved": True, "kept": len(kept), "rejected": len(rejected), "reasons": dict(reasons)}