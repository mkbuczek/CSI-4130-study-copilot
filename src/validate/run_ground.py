import csv
import re
from pathlib import Path

from src.llm import ask_json, get_model
from src.validate.prompts import GROUND_SYSTEM, build_ground_prompt
from src.validate.schemas import GroundCheck

# dev half only
DEV = Path("data/questions/rated_dev.csv")

def yes(v: str) -> bool:
    return v.strip().lower() in ("y", "yes")

def no(v: str) -> bool:
    return v.strip().lower() in ("n", "no")

model = get_model("validator")
slug = re.sub(r"[^a-z0-9]+", "_", model.lower()).strip("_")
out_path = Path(f"data/questions/ground_dev_{slug}.csv")

with DEV.open(encoding="utf-8-sig", newline="") as f:
    rows = list(csv.DictReader(f))
print(f"Validator: {model} | {len(rows)} development questions")

results = []
for i, r in enumerate(rows, start=1):
    choices = [r["A"], r["B"], r["C"], r["D"]]
    try:
        out = ask_json(
            build_ground_prompt(r["source_quote"], r["question"], choices, r["keyed_answer"]),
            GroundCheck, model=model, temperature=0,
            system=GROUND_SYSTEM, max_tokens=4000,
        )
    except Exception as e:
        print(f"[{i}/{len(rows)}] {r['question_id']} FAILED ({type(e).__name__}: {str(e)[:120]})")
        continue
    results.append({
        "question_id": r["question_id"], "label_grounded": r["grounded_yn"],
        "supported": out.supported, "reason": out.reason,
    })

with out_path.open("w", newline="", encoding="utf-8-sig") as f:
    w = csv.DictWriter(f, fieldnames=list(results[0].keys()))
    w.writeheader()
    w.writerows(results)

rated_n = [x for x in results if no(x["label_grounded"])]
rated_y = [x for x in results if yes(x["label_grounded"])]
caught = [x for x in rated_n if not x["supported"]]
false_alarms = [x for x in rated_y if not x["supported"]]

print(f"\nrated NOT grounded: checker flagged {len(caught)}/{len(rated_n)}")
for x in rated_n:
    if x["supported"]:
        print(f" MISSED {x['question_id']}: {x['reason'][:200]}")
print(f"rated grounded: checker said unsupported on {len(false_alarms)}/{len(rated_y)} (false alarms)")
for x in false_alarms:
    print(f" FALSE ALARM {x['question_id']}: {x['reason'][:200]}")
print(f"\nsaved to {out_path}")