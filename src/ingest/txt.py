import re
import sys

# return one dict per section. splits on markdown headings (# ...)
# if there are none, the whole file is one section
def extract_txt(path: str) -> list[dict]:
    with open(path, encoding="utf-8") as f:
        content = f.read()

    sections = []
    title, buffer = "", []

    def flush():
        text = "\n".join(buffer).strip()
        if text:
            sections.append({
                "section_number": len(sections) + 1,
                "title": title,
                "text": text,
            })

    for line in content.splitlines():
        match = re.match(r"^#{1,6}\s+(.*)", line)
        if match:
            flush()
            title, buffer = match.group(1).strip(), []
        else:
            buffer.append(line)
    flush()
    return sections

if __name__ == "__main__":
    for s in extract_txt(sys.argv[1]):
        print(f"--- Section {s['section_number']}: {s['title']} ({len(s['text'].split())} words) ---")
        print(s["text"])