import argparse
import json
import os
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

from src.generate.prompts import PROMPT_VERSION

CHUNK_DIR = Path("data/chunks")
Q_DIR = Path("data/questions")
ARCHIVE = Q_DIR / "archive"
LOG = Path("run_all.log")
MAX_PASSES = 5
WAIT_SECONDS = 60
SETUPS = ("chunked", "baseline")


def log(msg: str) -> None:
    line = f"[{datetime.now():%H:%M:%S}] {msg}"
    print(line, flush=True)
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(line + "\n")


def run(module_args: list[str]) -> int:
    """Run `python -m <module> ...`, echoing its output to the screen and the log."""
    env = {**os.environ, "PYTHONUNBUFFERED": "1", "PYTHONIOENCODING": "utf-8"}
    proc = subprocess.Popen(
        [sys.executable, "-m", *module_args],
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
        text=True, encoding="utf-8", errors="replace", env=env,
    )
    with open(LOG, "a", encoding="utf-8") as f:
        for line in proc.stdout:
            print(line, end="", flush=True)
            f.write(line)
    return proc.wait()


def load_questions(name: str) -> list[dict]:
    path = Q_DIR / f"{name}.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else []


def archive_existing() -> None:
    ARCHIVE.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M")
    for name in SETUPS:
        path = Q_DIR / f"{name}.json"
        if path.exists():
            qs = load_questions(name)
            version = qs[0]["prompt_version"] if qs else "empty"
            target = ARCHIVE / f"{name}_{version}_{stamp}.json"
            path.rename(target)
            log(f"archived {path} -> {target}")


def check_versions() -> None:
    """Refuse to resume on top of questions made with a different prompt version."""
    for name in SETUPS:
        old = {q["prompt_version"] for q in load_questions(name)} - {PROMPT_VERSION}
        if old:
            raise SystemExit(
                f"{name}.json has {sorted(old)} questions but the current prompt is "
                f"{PROMPT_VERSION}. Rerun with --fresh to archive them first."
            )


def remaining() -> tuple[set, set]:
    """(chunk IDs without questions, documents without baseline questions)."""
    docs = {}
    for p in sorted(CHUNK_DIR.glob("*.json")):
        chunks = json.loads(p.read_text(encoding="utf-8"))
        if chunks:
            docs[p.stem] = chunks
    all_chunks = {c["chunk_id"] for cs in docs.values() for c in cs}
    chunked_done = {q["chunk_id"] for q in load_questions("chunked")}
    baseline_done = {q["chunk_id"] for q in load_questions("baseline")}
    return all_chunks - chunked_done, {d for d in docs if f"{d}_full" not in baseline_done}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--fresh", action="store_true",
                    help="archive existing question files first (use only on the first launch)")
    args = ap.parse_args()

    start = time.time()
    log(f"=== run_all started | prompt {PROMPT_VERSION} | fresh={args.fresh} ===")
    if args.fresh:
        archive_existing()
    else:
        check_versions()

    for pass_no in range(1, MAX_PASSES + 1):
        chunks_left, docs_left = remaining()
        if not chunks_left and not docs_left:
            break
        log(f"--- pass {pass_no}/{MAX_PASSES}: {len(chunks_left)} chunks and "
            f"{len(docs_left)} documents to go ---")
        if docs_left:
            run(["src.generate.baseline"])
        if chunks_left:
            run(["src.generate.generator"])
        chunks_left, docs_left = remaining()
        if (chunks_left or docs_left) and pass_no < MAX_PASSES:
            log(f"work left, waiting {WAIT_SECONDS}s before the next pass")
            time.sleep(WAIT_SECONDS)

    chunks_left, docs_left = remaining()
    if chunks_left or docs_left:
        log(f"STOPPED WITH WORK LEFT. chunks: {sorted(chunks_left)} | documents: {sorted(docs_left)}")
    else:
        log("all generation finished")

    run(["src.eval.recheck_quotes"])
    run(["src.eval.metrics", "data/questions/chunked.json", "data/questions/baseline.json"])
    log(f"=== done in {(time.time() - start) / 60:.0f} minutes ===")


if __name__ == "__main__":
    main()