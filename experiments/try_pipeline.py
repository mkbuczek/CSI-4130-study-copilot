import csv
from collections import Counter
from pathlib import Path

from src.validate.pipeline import check_question

DEV = Path("data/questions/rated_dev.csv")
rows = list(csv.DictReader(DEV.open(encoding="utf-8-sig", newline="")))

results = []
for i, r in enumerate(rows, start=1):
    q = {"question": r["question"], "choices": [r["A"], r["B"], r["C"], r["D"]],
         "answer": r["keyed_answer"], "source_quote": r["source_quote"]}
    res = check_question(q, r["chunk_text"], short_circuit=False)
    results.append((r, res))

rejected = [(r, res) for r, res in results if not res["passed"]]
print(f"\npassed {len(results) - len(rejected)}/{len(results)}, rejected {len(rejected)}")
print("failure reasons:", dict(Counter(f for _, res in rejected for f in res["failures"])))
for r, res in rejected:
    print(f"\n REJECTED {r['question_id']}: {res['failures']} "
          f"(your labels: grounded={r['grounded_yn']!r}, correct={r['correct_yn']!r}, "
          f"flaw_tags={r.get('flaw_tags', '')!r})")
print("\nmulti-defensible (measurement only):",
      [r["question_id"] for r, res in results if res["details"].get("solve", {}).get("multi_defensible")])
print("loose quote matches:", [r["question_id"] for r, res in results if res["details"].get("quote_match") == "loose"])