import argparse
import json

from src.eval.metrics import quote_in_text
from src.generate.generator import (CHUNK_DIR, OUT_DIR, TEMPERATURE, finalize,
                                    n_questions, save)
from src.generate.prompts import PROMPT_VERSION, SYSTEM_PROMPT, build_prompt
from src.generate.schemas import GeneratedBatch
from src.llm import ask_json, get_model

SETUP = "baseline"
MAX_QUESTIONS = 40

# one document per chunk file
def load_docs(only):
    docs = {}
    for path in sorted(CHUNK_DIR.glob("*.json")):
        if only and path.stem not in only:
            continue
        chunks = json.loads(path.read_text(encoding="utf-8"))
        if len(chunks) == 1:
            print(f"Skipping {path.stem}: single chunk, baseline would match chunked")
            continue
        if chunks:
            docs[path.stem] = chunks
    return docs

# whole-document text, and how many questions to ask for
def plan(chunks, cap):
    text = "\n\n".join(c["text"] for c in chunks)
    target = sum(n_questions(len(c["text"].split())) for c in chunks)
    return text, min(target, cap)

# which chunk contains this quote? (none if no chunk does)
def locate(quote, chunks):
    for c in chunks:
        if quote_in_text(quote, c["text"]):
            return c["chunk_id"]
    return None

def generate_baseline(doc_id, chunks, model, cap):
    text, n = plan(chunks, cap)
    doc = {"chunk_id": f"{doc_id}_full", "text": text}
    batch = ask_json(
        build_prompt(text, n), GeneratedBatch, model=model,
        temperature=TEMPERATURE, system=SYSTEM_PROMPT,
        max_tokens=min(32000, max(8000, 1500 + 450 * n)),
    )
    seen, out = set(), []
    for gq in batch.questions[:n]:
        key = " ".join(gq.question.lower().split())
        if key in seen:
            continue
        seen.add(key)
        q = finalize(gq, doc, len(out) + 1, model, setup=SETUP)
        q.validation["found_in_chunk"] = locate(gq.source_quote, chunks)
        out.append(q)
    return out

def summarize(questions, docs):
    for doc_id, chunks in docs.items():
        qs = [q for q in questions if q["chunk_id"] == f"{doc_id}_full"]
        if not qs:
            continue
        found = sum(q["validation"]["quote_found"] for q in qs)
        hit = {q["validation"]["found_in_chunk"] for q in qs} - {None}
        print(f"{doc_id}: {len(qs)} questions | quote found {found}/{len(qs)} | "
              f"touches {len(hit)}/{len(chunks)} chunks")

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--files", nargs="*", help="only these chunk files (names without .json)")
    ap.add_argument("--max-questions", type=int, default=MAX_QUESTIONS)
    ap.add_argument("--dry-run", action="store_true", help="plan only: no API calls")
    args = ap.parse_args()

    model = get_model("generator")
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    out_path = OUT_DIR / f"{SETUP}.json"
    questions = json.loads(out_path.read_text(encoding="utf-8")) if out_path.exists() else []
    done = {q["chunk_id"] for q in questions}

    docs = load_docs(args.files)
    todo = {d: c for d, c in docs.items() if f"{d}_full" not in done}
    print(f"Model: {model} | prompt {PROMPT_VERSION} | {len(docs)} documents, "
          f"{len(docs) - len(todo)} done, {len(todo)} to run now")

    if args.dry_run:
        for doc_id, chunks in todo.items():
            text, n = plan(chunks, args.max_questions)
            print(f"  {doc_id}: {len(chunks)} chunks, {len(text.split())} words "
                  f"-> {n} questions in one request")
        return

    for i, (doc_id, chunks) in enumerate(todo.items(), start=1):
        print(f"[{i}/{len(todo)}] {doc_id} ...", end=" ", flush=True)
        try:
            new = generate_baseline(doc_id, chunks, model, args.max_questions)
        except Exception as e:
            print(f"FAILED ({type(e).__name__}: {str(e)[:150]})")
            continue
        questions.extend(q.model_dump() for q in new)
        save(out_path, questions)
        print(f"{len(new)} questions")

    summarize(questions, docs)

if __name__ == "__main__":
    main()
