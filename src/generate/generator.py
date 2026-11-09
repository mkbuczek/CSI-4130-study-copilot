import argparse
import json
import random
from pathlib import Path

from src.eval.metrics import quote_in_text
from src.generate.prompts import PROMPT_VERSION, SYSTEM_PROMPT, build_prompt
from src.generate.schemas import GeneratedBatch, GeneratedQuestion, Question
from src.llm import ask_json, get_model

SETUP = "chunked"
TEMPERATURE = 0.7
CHUNK_DIR = Path("data/chunks")
OUT_DIR = Path("data/questions")
MAX_CONSECUTIVE_FAILURES = 3

# about one question per 125 words, between 2 and 5
def n_questions(words: int) -> int:
    return max(2, min(5, round(words / 125)))

# shuffle the choices (seeded) and attach metadata
def finalize(gq: GeneratedQuestion, chunk: dict, k: int, model: str, setup: str = SETUP,
             temperature: float = TEMPERATURE) -> Question:
    correct_text = gq.choices["ABCD".index(gq.answer)]
    shuffled = gq.choices[:]
    random.Random(f"{chunk['chunk_id']}-{k}").shuffle(shuffled)
    return Question(
        question_id=f"{setup}_{chunk['chunk_id']}_q{k}",
        chunk_id=chunk["chunk_id"],
        setup=setup,
        model=model,
        prompt_version=PROMPT_VERSION,
        temperature=temperature,
        question=gq.question,
        choices=shuffled,
        answer="ABCD"[shuffled.index(correct_text)],
        explanation=gq.explanation,
        source_quote=gq.source_quote,
        validation={"quote_found": quote_in_text(gq.source_quote, chunk["text"])},
    )

# n: how many to ask for (default by chunk length); k0: numbering offset;
# skip: normalized question texts to drop as duplicates
def generate_for_chunk(chunk: dict, model: str, n: int | None = None,
                       temperature: float = TEMPERATURE, k0: int = 0,
                       setup: str = SETUP, skip=()) -> list[Question]:
    n = n or n_questions(len(chunk["text"].split()))
    batch = ask_json(
        build_prompt(chunk["text"], n), GeneratedBatch,
        model=model, temperature=temperature, system=SYSTEM_PROMPT,
        max_tokens=8000,
    )
    seen, out = set(skip), []
    for gq in batch.questions[:n]:
        key = " ".join(gq.question.lower().split())
        if key in seen:
            continue
        seen.add(key)
        out.append(finalize(gq, chunk, k0 + len(out) + 1, model, setup, temperature))
    return out

def load_chunks(only: list[str] | None) -> list[dict]:
    chunks = []
    for path in sorted(CHUNK_DIR.glob("*.json")):
        if only and path.stem not in only:
            continue
        chunks.extend(json.loads(path.read_text(encoding="utf-8")))
    return chunks

def save(path: Path, questions: list[dict]) -> None:
    path.write_text(json.dumps(questions, indent=2, ensure_ascii=False), encoding="utf-8")


def summarize(questions: list[dict]) -> None:
    if not questions:
        print("No questions yet.")
        return
    found = sum(q["validation"]["quote_found"] for q in questions)
    letters = {l: sum(q["answer"] == l for q in questions) for l in "ABCD"}
    print(f"\nTotal questions: {len(questions)} across "
          f"{len({q['chunk_id'] for q in questions})} chunks")
    print(f"Quote found in chunk: {found}/{len(questions)} ({found / len(questions):.0%})")
    print(f"Answer letters: {letters}")

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=None, help="max chunks to process this run")
    ap.add_argument("--files", nargs="*", help="only these chunk files (names without .json)")
    ap.add_argument("--dry-run", action="store_true", help="plan only: no API calls")
    args = ap.parse_args()

    model = get_model("generator")
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    out_path = OUT_DIR / f"{SETUP}.json"
    questions = json.loads(out_path.read_text(encoding="utf-8")) if out_path.exists() else []
    done = {q["chunk_id"] for q in questions}

    chunks = load_chunks(args.files)
    todo = [c for c in chunks if c["chunk_id"] not in done]
    if args.limit is not None:
        todo = todo[: args.limit]

    print(f"Model: {model} | prompt {PROMPT_VERSION} | {len(chunks)} chunks total, "
          f"{len(done)} done, {len(todo)} to run now")

    if args.dry_run:
        for c in todo:
            print(f"  {c['chunk_id']}: {len(c['text'].split())} words -> "
                  f"{n_questions(len(c['text'].split()))} questions")
        if todo:
            print("\n===== PROMPT FOR FIRST CHUNK =====\n")
            print(build_prompt(todo[0]["text"], n_questions(len(todo[0]["text"].split()))))
        return

    failures = 0
    for i, chunk in enumerate(todo, start=1):
        print(f"[{i}/{len(todo)}] {chunk['chunk_id']} ...", end=" ", flush=True)
        try:
            new = generate_for_chunk(chunk, model)
        except Exception as e:
            failures += 1
            print(f"FAILED ({type(e).__name__}: {str(e)[:150]})")
            if failures >= MAX_CONSECUTIVE_FAILURES:
                print(f"\nStopping after {failures} failures in a row. This is probably a "
                      "rate limit. Progress is saved: rerun later to continue.")
                break
            continue
        failures = 0
        questions.extend(q.model_dump() for q in new)
        save(out_path, questions)
        print(f"{len(new)} questions")

    summarize(questions)


if __name__ == "__main__":
    main()