import csv
import random
import re
from pathlib import Path

from src.llm import ask_json, get_model
from src.validate.prompts import GROUND_SYSTEM, build_ground_prompt
from src.validate.schemas import GroundCheck

SEED = 42
DEV = Path("data/questions/rated_dev.csv")

def yes(v: str) -> bool:
    return v.strip().lower() in ("y", "yes")

# document name from a question id, ex. chunked_computer_org_c5_q1 -> computer_org
def doc_of(qid: str) -> str:
    m = re.match(r"^(?:chunked|baseline)_(.+)_(?:c\d+|s[\d-]+|full|p\d+.*)_q\d+$", qid)
    return m.group(1) if m else qid

with DEV.open(encoding="utf-8-sig", newline="") as f:
    rows = [r for r in csv.DictReader(f)
            if yes(r["grounded_yn"]) and yes(r["correct_yn"]) and not yes(r["ambiguous_yn"])]

model = get_model("validator")
slug = re.sub(r"[^a-z0-9]+", "_", model.lower()).strip("_")
rng = random.Random(SEED)
print(f"Validator: {model} | {len(rows)} clean base questions")
if len({doc_of(r["question_id"]) for r in rows}) < 2:
    print("note: only one document in the base set, so no wrong_quote variants")

results = []
for i, r in enumerate(rows, start=1):
    choices = [r["A"], r["B"], r["C"], r["D"]]
    key = r["keyed_answer"]
    variants = [("swapped_key", rng.choice([l for l in "ABCD" if l != key]), r["source_quote"])]
    others = [o for o in rows if doc_of(o["question_id"]) != doc_of(r["question_id"])]
    if others:
        variants.append(("wrong_quote", key, rng.choice(others)["source_quote"]))
    for name, k, quote in variants:
        try:
            out = ask_json(
                build_ground_prompt(quote, r["question"], choices, k),
                GroundCheck, model=model, temperature=0,
                system=GROUND_SYSTEM, max_tokens=4000,
            )
        except Exception as e:
            print(f"[{i}/{len(rows)}] {r['question_id']} {name} FAILED ({type(e).__name__}: {str(e)[:100]})")
            continue
        results.append({"question_id": r["question_id"], "variant": name,
                        "supported": out.supported, "reason": out.reason,
                        "question": r["question"], "key_used": k,
                        "key_text": choices["ABCD".index(k)], "quote": quote})

out_path = Path(f"data/questions/ground_synth_{slug}.csv")
with out_path.open("w", newline="", encoding="utf-8-sig") as f:
    w = csv.DictWriter(f, fieldnames=list(results[0].keys()))
    w.writeheader()
    w.writerows(results)

for name in ("swapped_key", "wrong_quote"):
    group = [x for x in results if x["variant"] == name]
    if not group:
        continue
    flagged = [x for x in group if not x["supported"]]
    print(f"\n{name}: checker said unsupported on {len(flagged)}/{len(group)}")
    for x in group:
        if x["supported"]:
            print(f" ACCEPTED {x['question_id']}\nquestion: {x['question']}\n"
                  f" swapped key {x['key_used']}: {x['key_text']}\n"
                  f" quote: {x['quote']}\nreason: {x['reason']}\n")
print(f"\nsaved to {out_path}")