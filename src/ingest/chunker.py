import re
import math
from collections import Counter
from pathlib import Path

MAX_WORDS = 350 # target chunk size
MIN_UNIT_WORDS = 15 # skip slides/pages with less text than this
MIN_CHUNK_WORDS = 40 # dropped later in run.py if a final chunk is smaller
SINGLE_CHUNK_WORDS = 1000 # docs shorter than this stay as one chunk
SKIP_TITLE_PATTERN = re.compile(
    r"^\s*(any\s+)?(questions\??|q\s*&\s*a|thank\s*you.*|thanks.*|references?|agenda|outline)\s*$",
    re.IGNORECASE,
)

# lowercase and replace digits so "Page 3" and "Page 15" look the same
def _normalize(line: str) -> str:
    return re.sub(r"\d+", "#", line.strip().lower())

# remove footers, headers, and slide numbers
# any line that shows up on at least "threshold" of the slides/pages
def remove_repeated_lines(texts: list[str], threshold: float = 0.3, min_units: int = 5) -> list[str]:
    if len(texts) < min_units:
        return texts
    counts = Counter()
    for t in texts:
        counts.update({_normalize(l) for l in t.splitlines() if l.strip()})
    repeated = {line for line, c in counts.items() if c / len(texts) >= threshold}
    cleaned = []
    for t in texts:
        kept = [l for l in t.splitlines() if _normalize(l) not in repeated]
        cleaned.append("\n".join(kept).strip())
    return cleaned

def _make_chunk(chunk_id, source_file, subject, location, title, text) -> dict:
    return {
        "chunk_id": chunk_id,
        "source_file": source_file,
        "subject": subject,
        "location": location,
        "title": title,
        "text": text,
    }

# pack consecutive units into groups of up to max_words
# units marked "solo" (pieces of an oversized page) always get their own group
def _group(units: list[dict], max_words: int) -> list[list[dict]]:
    groups, current, count = [], [], 0
    for u in units:
        if u.get("solo"):
            if current:
                groups.append(current)
                current, count = [], 0
            groups.append([u])
            continue
        w = len(u["text"].split())
        if current and count + w > max_words:
            groups.append(current)
            current, count = [], 0
        current.append(u)
        count += w
    if current:
        groups.append(current)
    return groups

# chunk slides or pages. each item needs: number, title, text, notes
# "kind" is "slide" or "page" and is used in locations and chunk IDs
def _chunk_paged(items: list[dict], source_file: str, subject: str, kind: str, max_words: int = MAX_WORDS) -> list[dict]:
    stem = Path(source_file).stem
    bodies = remove_repeated_lines([it["text"] for it in items])

    units = []
    for it, body in zip(items, bodies):
        first_line = body.splitlines()[0] if body else ""
        if SKIP_TITLE_PATTERN.match(it["title"] or first_line):
            continue  # closing/agenda/reference slides are skipped

        text = body
        if it["notes"]:
            text += f"\n[Speaker notes] {it['notes']}"
        n_words = len(text.split())
        if n_words < MIN_UNIT_WORDS:
            continue

        label = f"{kind.capitalize()} {it['number']}"
        base = f"{label}: {it['title']}" if it["title"] else label

        if n_words > max_words:
            # oversized page: split into roughly equal parts, each its own chunk
            n_parts = math.ceil(n_words / max_words)
            target = math.ceil(n_words / n_parts) + 20
            for k, part in enumerate(_split_by_size(text, target), start=1):
                units.append({"num": it["number"], "title": it["title"],
                              "solo": True, "part": k,
                              "text": f"[{base}, part {k}]\n{part}"})
        else:
            units.append({"num": it["number"], "title": it["title"],
                          "text": f"[{base}]\n{text}"})

    chunks = []
    for group in _group(units, max_words):
        first, last = group[0]["num"], group[-1]["num"]
        span = str(first) if first == last else f"{first}-{last}"
        part = group[0].get("part") if len(group) == 1 else None
        title = next((u["title"] for u in group if u["title"]), "")
        chunks.append(_make_chunk(
            chunk_id=f"{stem}_{kind[0]}{span}" + (f"_part{part}" if part else ""),
            source_file=source_file,
            subject=subject,
            location=f"{kind}{'' if first == last else 's'} {span}" + (f" (part {part})" if part else ""),
            title=title,
            text="\n\n".join(u["text"] for u in group),
        ))
    return chunks

# short docs stay as one chunk if everything fits under SINGLE_CHUNK_WORDS
def chunk_paged(items: list[dict], source_file: str, subject: str, kind: str, max_words: int = MAX_WORDS) -> list[dict]:
    chunks = _chunk_paged(items, source_file, subject, kind, max_words)
    total = sum(len(c["text"].split()) for c in chunks)
    if len(chunks) > 1 and total < SINGLE_CHUNK_WORDS:
        chunks = _chunk_paged(items, source_file, subject, kind, SINGLE_CHUNK_WORDS)
    return chunks

# split plaintext into ~max_words parts, line by line, repeating the last short line
# at the start of the next part as a small overlap
def _split_by_size(text: str, max_words: int) -> list[str]:
    lines = [l.strip() for l in text.splitlines() if l.strip()]
    parts, current, count = [], [], 0
    for line in lines:
        w = len(line.split())
        if current and count + w > max_words:
            parts.append("\n".join(current))
            tail = current[-1] if len(current[-1].split()) < 60 else None
            current = [tail] if tail else []
            count = len(tail.split()) if tail else 0
        current.append(line)
        count += w
    if current:
        parts.append("\n".join(current))
    return parts

# chunk plaintext/markdown sections
def chunk_text(sections: list[dict], source_file: str, subject: str, max_words: int = MAX_WORDS) -> list[dict]:
    stem = Path(source_file).stem
    chunks = []
    for sec in sections:
        for part in _split_by_size(sec["text"], max_words):
            n = len(chunks) + 1
            chunks.append(_make_chunk(
                chunk_id=f"{stem}_c{n}",
                source_file=source_file,
                subject=subject,
                location=f"part {n}",
                title=sec["title"],
                text=part,
            ))
    return chunks