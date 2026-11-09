import argparse
import json
from collections import Counter
from pathlib import Path

from src.generate.generator import generate_for_chunk, load_chunks, save
from src.llm import get_model
from src.validate.pipeline import check_question

SETUP = "chunked_validated"
SRC = Path("data/questions/chunked.json")
OUT = Path("data/questions/chunked_validated.json")
REJ = Path("data/questions/chunked_validated_rejected.json")
RETRY_TEMPERATURE = 0.8  # different from 0.7 so the cache can't replay the first reply
MAX_RETRIES = 1

def stem_key(s: str) -> str:
    return " ".join(s.lower().split())

def k_of(qid: str) -> int:
    return int(qid.rsplit("_q", 1)[1])

def load(path: Path) -> list[dict]:
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else []

def validate(q: dict, chunk: dict, attempt: int) -> bool:
    res = check_question(q, chunk["text"])
    q["validation"] = {**(q.get("validation") or {}), "attempt": attempt,
                       "failures": res["failures"], "checks": res["details"]}
    return res["passed"]

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=None, help="max chunks to process this run")
    ap.add_argument("--files", nargs="*", help="only these chunk files (names without .json)")
    ap.add_argument("--dry-run", action="store_true", help="plan only: no API calls")
    args = ap.parse_args()

    model = get_model("generator")
    source = load(SRC)
    by_chunk: dict[str, list[dict]] = {}
    for q in source:
        by_chunk.setdefault(q["chunk_id"], []).append(q)

    kept, rejected = load(OUT), load(REJ)
    done = {q["chunk_id"] for q in kept} | {q["chunk_id"] for q in rejected}
    chunks = [c for c in load_chunks(args.files) if c["chunk_id"] in by_chunk]
    todo = [c for c in chunks if c["chunk_id"] not in done]
    if args.limit is not None:
        todo = todo[: args.limit]
    print(f"Generator: {model} | {len(source)} source questions in {len(by_chunk)} chunks | "
          f"{len(done)} chunks done, {len(todo)} to run now")
    if args.dry_run:
        for c in todo:
            print(f"  {c['chunk_id']}: {len(by_chunk[c['chunk_id']])} questions to validate")
        return

    for i, chunk in enumerate(todo, start=1):
        cid = chunk["chunk_id"]
        src_qs = by_chunk[cid]
        target = len(src_qs)
        ok, bad = [], []
        gen_failed = False

        # attempt 1: validate the existing chunked questions as they are
        for q in src_qs:
            q = json.loads(json.dumps(q))
            q["question_id"] = f"{SETUP}_{cid}_q{k_of(q['question_id'])}"
            q["setup"] = SETUP
            (ok if validate(q, chunk, 1) else bad).append(q)
        first_pass = len(ok)

        # regenerate only as many as failed, then reject whatever still fails
        for attempt in range(2, 2 + MAX_RETRIES):
            needed = target - len(ok)
            if needed <= 0:
                break
            seen = {stem_key(q["question"]) for q in ok + bad}
            try:
                new = generate_for_chunk(chunk, model, n=needed, temperature=RETRY_TEMPERATURE,
                                         k0=max(k_of(q["question_id"]) for q in ok + bad),
                                         setup=SETUP, skip=seen)
            except Exception as e:
                print(f"   retry generation FAILED ({type(e).__name__}: {str(e)[:100]})")
                gen_failed = True
                break
            for nq in new:
                q = nq.model_dump()
                (ok if validate(q, chunk, attempt) else bad).append(q)

        errs = sorted({f for q in ok + bad for f in q["validation"]["failures"] if f.startswith("error_")})
        if errs or gen_failed:
            print(f"[{i}/{len(todo)}] {cid}: API problem ({errs or 'retry generation'}), "
                  "chunk NOT saved; rerun to retry it")
            continue

        kept.extend(ok)
        rejected.extend(bad)
        save(OUT, kept)
        save(REJ, rejected)
        print(f"[{i}/{len(todo)}] {cid}: target {target}, kept {len(ok)} "
              f"({first_pass} first pass, {len(ok) - first_pass} from retry), rejected {len(bad)}")

    print(f"\nkept {len(kept)} | rejected {len(rejected)}")
    print("rejection reasons:", dict(Counter(f for q in rejected for f in q["validation"]["failures"])))
    done_ids = {q["chunk_id"] for q in kept} | {q["chunk_id"] for q in rejected}
    short = Counter(q["chunk_id"] for q in kept)
    print("processed chunks with fewer kept than source:",
          [c for c in by_chunk if c in done_ids and short.get(c, 0) < len(by_chunk[c])])

if __name__ == "__main__":
    main()