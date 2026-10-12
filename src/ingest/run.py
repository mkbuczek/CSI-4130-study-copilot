import json
import sys
from pathlib import Path

import yaml

from src.ingest.chunker import MIN_CHUNK_WORDS, chunk_paged, chunk_text
from src.ingest.pdf import extract_pdf
from src.ingest.pptx import extract_pptx
from src.ingest.txt import extract_txt

def load_subjects() -> dict:
    with open("config.yaml", encoding="utf-8") as f:
        return (yaml.safe_load(f) or {}).get("subjects", {})

def process(path: "Path", subject: str):
    ext = path.suffix.lower()
    if ext == ".pptx":
        items = [{"number": s["slide_number"], "title": s["title"],
                  "text": s["text"], "notes": s["notes"]} for s in extract_pptx(str(path))]
        return chunk_paged(items, path.name, subject, "slide")
    if ext == ".pdf":
        items = [{"number": p["page_number"], "title": "",
                  "text": p["text"], "notes": ""} for p in extract_pdf(str(path))]
        return chunk_paged(items, path.name, subject, "page")
    if ext in (".txt", ".md"):
        return chunk_text(extract_txt(str(path)), path.name, subject)
    return None # unsupported file type

def main():
    raw_dir = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("data/raw")
    out_dir = Path("data/chunks")
    out_dir.mkdir(parents=True, exist_ok=True)
    subjects = load_subjects()

    for path in sorted(raw_dir.iterdir()):
        subject = subjects.get(path.name, "unknown")
        chunks = process(path, subject)
        if chunks is None:
            continue
        kept = [c for c in chunks if len(c["text"].split()) >= MIN_CHUNK_WORDS]
        out_path = out_dir / f"{path.stem}.json"
        out_path.write_text(json.dumps(kept, indent=2, ensure_ascii=False), encoding="utf-8")

        words = [len(c["text"].split()) for c in kept]
        if words:
            print(f"{path.name} [{subject}]: {len(kept)} chunks | avg {sum(words)//len(words)} "
                f"words | max {max(words)} | dropped {len(chunks) - len(kept)}")
        else:
            print(f"{path.name}: no chunks produced")

if __name__ == "__main__":
    main()