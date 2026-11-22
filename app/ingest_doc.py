import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.ingest.chunker import MIN_CHUNK_WORDS
from src.ingest.run import process

SUPPORTED = ["pdf", "pptx", "txt", "md"]

def _to_utf8(data: bytes, ext: str) -> bytes:
    if ext not in (".txt", ".md"):
        return data
    if data.startswith((b"\xff\xfe", b"\xfe\xff")):
        text = data.decode("utf-16")
    else:
        try:
            text = data.decode("utf-8-sig")
        except UnicodeDecodeError:
            try:
                text = data.decode("cp1252")
            except UnicodeDecodeError:
                raise ValueError("This text file isn't in a readable encoding. "
                                 "Try saving it as UTF-8.")
    return text.encode("utf-8")

def chunk_upload(data: bytes, filename: str, doc_id: str) -> tuple[list[dict], int]:
    ext = Path(filename).suffix.lower()
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        path = Path(tmp) / f"{doc_id}{ext}"
        path.write_bytes(_to_utf8(data, ext))
        chunks = process(path, "unknown")
    if chunks is None:
        raise ValueError(f"Unsupported file type: {ext}")
    kept = [c for c in chunks if len(c["text"].split()) >= MIN_CHUNK_WORDS]
    return kept, len(chunks) - len(kept)
