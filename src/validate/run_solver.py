import csv
import re
from pathlib import Path

from src.llm import ask_json, get_model
from src.validate.prompts import SOLVER_SYSTEM, build_solver_prompt
from src.validate.schemas import BlindSolve

# dev half only
DEV = Path("data/questions/rated_dev.csv")

def yes(v: str) -> bool:
    return v.strip().lower() in ("y", "yes")

model = get_model("validator")
slug = re.sub(r"[^a-z0-9]+", "_", model.lower()).strip("_")
out_path = Path(f"data/questions/solver_dev_{slug}.csv")

rows = list(csv.DictReader(DEV.open(encoding="utf-8-sig", newline="")))
print(f"Validator: {model} | {len(rows)} development questions")

results = []
for i, r in enumerate(rows, start=1):
    choices = [r["A"], r["B"], r["C"], r["D"]]
    try:
        out = ask_json(
            build_solver_prompt(r["chunk_text"], r["question"], choices),
            BlindSolve, model=model, temperature=0,
            system=SOLVER_SYSTEM, max_tokens=4000,
        )
    except Exception as e:
        print(f"[{i}/{len(rows)}] {r['question_id']} FAILED ({type(e).__name__}: {str(e)[:120]})")
        continue
    results.append({
        "question_id": r["question_id"], "key": r["keyed_answer"],
        "solver_best": out.best, "defensible": "".join(out.defensible),
        "reason": out.reason,
        "label_correct": r["correct_yn"], "label_ambiguous": r["ambiguous_yn"],
    })
with out_path.open("w", newline="", encoding="utf-8-sig") as f:
    w = csv.DictWriter(f, fieldnames=list(results[0].keys()))
    w.writeheader()
    w.writerows(results)

# solver vs key
agree = [x for x in results if x["solver_best"] == x["key"]]
print(f"\nsolver agrees with key: {len(agree)}/{len(results)}")
for x in results:
    if x["solver_best"] != x["key"]:
         print(f" DISAGREES {x['question_id']}: key {x['key']}, solver {x['solver_best']}, "
              f"correct label = {x['label_correct']!r}\n {x['reason'][:200]}")

# more than one defensible choice, against ambiguous label
flagged = [x for x in results if len(x["defensible"]) > 1]
print(f"\nsolver flags more than one defensible choice: {len(flagged)}/{len(results)}")
for x in flagged:
    print(f" FLAGGED {x['question_id']}: defensible {x['defensible']}, "
          f"ambiguous label = {x['label_ambiguous']!r}")
for x in results:
    if yes(x["label_ambiguous"]) and len(x["defensible"]) == 1:
        print(f" MISSED {x['question_id']}: rated it ambiguous, solver lists only {x['defensible']}")
print(f"\nsaved to {out_path}")