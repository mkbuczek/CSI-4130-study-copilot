import csv
import random
from pathlib import Path

SEED = 42
EXCLUDE = "software_cheat_sheet"  # old cheat-sheet questions no longer exist
D = Path("data/questions")

def read(path, encoding):
    with path.open(encoding=encoding, newline="") as f:
        return list(csv.DictReader(f))

with (D / "review_blind_KEY.csv").open(encoding="utf-8", newline="") as f:
    setup_of = {r["question_id"]: r["setup"] for r in csv.DictReader(f)}

rows = []
for r in read(D / "review_sample_chunked_v3.csv", "utf-8-sig"):
    r["setup"] = "chunked"
    rows.append(r)
for r in read(D / "review_blind.csv", "utf-8-sig"):
    r["setup"] = setup_of[r["question_id"]]
    rows.append(r)

rows = [r for r in rows if EXCLUDE not in r["question_id"]]

rng = random.Random(SEED)
dev, held = [], []
for setup in ("baseline", "chunked"):
    group = [r for r in rows if r["setup"] == setup]
    rng.shuffle(group)
    half = (len(group) + 1) // 2
    dev += group[:half]
    held += group[half:]

fields = list(rows[0].keys())
for name, part in (("rated_dev.csv", dev), ("rated_heldout.csv", held)):
    with (D / name).open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(part)
    print(f"{name}: {len(part)} questions "
          f"({sum(r['setup'] == 'baseline' for r in part)} baseline)")