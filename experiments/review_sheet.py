import csv
import json
import random
from pathlib import Path

SEED = 42
N = 30

chunks = {}
for p in Path("data/chunks").glob("*.json"):
    for c in json.loads(p.read_text(encoding="utf-8")):
        chunks[c["chunk_id"]] = c

qs = json.loads(Path("data/questions/chunked.json").read_text(encoding="utf-8"))
sample = random.Random(SEED).sample(qs, min(N, len(qs)))

out = Path("data/questions/review_sample_chunked_v3.csv")
with out.open("w", newline="", encoding="utf-8-sig") as f:
    w = csv.writer(f)
    w.writerow(["question_id", "question", "A", "B", "C", "D", "keyed_answer",
                "source_quote", "grounded_yn", "correct_yn", "ambiguous_yn",
                "clarity_1to5", "flaw_tags", "notes", "chunk_text"])
    for q in sample:
        w.writerow([q["question_id"], q["question"], *q["choices"], q["answer"],
                    q["source_quote"], "", "", "", "", "", "",
                    chunks[q["chunk_id"]]["text"]])
print(f"wrote {len(sample)} questions to {out}")