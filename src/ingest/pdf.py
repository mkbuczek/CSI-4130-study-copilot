import sys
import pymupdf

# return one dict per page: page_number, text
def extract_pdf(path: str) -> list[dict]:
    pages = []
    with pymupdf.open(path) as doc:
        for i, page in enumerate(doc, start=1):
            text = page.get_text("text", sort=True).strip()
            pages.append({"page_number": i, "text": text})
        return pages

if __name__ == "__main__":
    pages = extract_pdf(sys.argv[1])
    empty = [p["page_number"] for p in pages if len(p["text"]) < 20]
    for p in pages:
        print(f"--- Page {p['page_number']} ({len(p['text'].split())} words) ---")
        print(p["text"])
    print(f"\nTotal pages: {len(pages)} | near-empty pages: {empty}")