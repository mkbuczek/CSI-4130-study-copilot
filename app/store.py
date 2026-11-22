import json
import shutil
import uuid
import sys
from pathlib import Path

LIBRARY = Path(__file__).resolve().parent.parent / "data" / "library"
MAX_NAME = 50

def new_id() -> str:
    return uuid.uuid4().hex[:8]

def _folder(doc_id: str) -> Path:
    target = (LIBRARY / doc_id).resolve()
    # only library folder
    if target.parent != LIBRARY.resolve() or not target.exists():
        raise ValueError(f"not a library document: {doc_id!r}")
    return target

def list_docs() -> list[dict]:
    docs = []
    if not LIBRARY.exists():
        return docs
    for p in LIBRARY.iterdir():
        if not (p / "questions.json").exists() or not (p / "meta.json").exists():
            continue
        try:
            meta = json.loads((p / "meta.json").read_text(encoding="utf-8-sig"))
            questions = json.loads((p / "questions.json").read_text(encoding="utf-8-sig"))
            name = meta["name"]
            if not isinstance(name, str) or not isinstance(questions, list):
                raise ValueError("unexpected file contents")
        except (OSError, ValueError, KeyError, TypeError) as e:
            print(f"skipping unreadable library folder {p.name}: {e}",
                  file=sys.stderr)
            continue
        docs.append({"id": p.name, "name": name, "count": len(questions)})
    return sorted(docs, key=lambda d: d["name"].lower())

def load_questions(doc_id: str) -> list[dict]:
    path = _folder(doc_id) / "questions.json"
    return json.loads(path.read_text(encoding="utf-8-sig"))

def find_by_name(name: str) -> str | None:
    wanted = name.strip().lower()
    for d in list_docs():
        if d["name"].strip().lower() == wanted:
            return d["id"]
    return None

def name_taken(name: str, ignore_id: str | None = None) -> bool:
    wanted = name.strip().lower()
    return any(d["name"].strip().lower() == wanted and d["id"] != ignore_id
               for d in list_docs())

def name_error(name: str, ignore_id: str | None = None,
               allow_existing: bool = False) -> str | None:
    name = name.strip()
    if not name:
        return "The name can't be empty."
    if len(name) > MAX_NAME:
        return f"Keep the name under {MAX_NAME} characters."
    if not allow_existing and name_taken(name, ignore_id):
        return "Another document already has that name."
    return None

def rename_doc(doc_id: str, new_name: str) -> None:
    error = name_error(new_name, ignore_id=doc_id)
    if error:
        raise ValueError(error)
    meta_path = _folder(doc_id) / "meta.json"
    meta_path.write_text(json.dumps({"name": new_name.strip()}, ensure_ascii=False),
                         encoding="utf-8")

def delete_doc(doc_id: str) -> None:
    shutil.rmtree(_folder(doc_id))