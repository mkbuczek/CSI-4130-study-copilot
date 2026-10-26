from src.ingest.chunker import chunk_paged, remove_repeated_lines

def test_repeated_footer_removed():
    topics = ["alpha", "beta", "gamma", "delta", "epsilon", "zeta", "eta", "theta"]
    texts = [f"{t} explanation here\nCS101 Lecture - Page {i}" for i, t in enumerate(topics)]
    cleaned = remove_repeated_lines(texts)
    assert all("CS101" not in t for t in cleaned)
    assert all("explanation" in t for t in cleaned)


def _items(n=10):
    return [{"number": i, "title": f"T{i}",
             "text": chr(96 + i) * 5 + " " + "word " * 100, "notes": ""}
            for i in range(1, n + 1)]

def test_chunk_ids_unique_and_located():
    chunks = chunk_paged(_items(), "demo.pptx", "test", "slide", max_words=250)
    ids = [c["chunk_id"] for c in chunks]
    assert len(ids) == len(set(ids))
    assert chunks[0]["location"].startswith("slide")

def test_chunks_respect_max_words():
    chunks = chunk_paged(_items(), "demo.pptx", "test", "slide", max_words=250)
    assert all(len(c["text"].split()) <= 250 for c in chunks)

def test_questions_slide_skipped():
    items = _items(3)
    items.append({"number": 4, "title": "Questions?",
                  "text": "Questions?\n" + "contact info " * 10, "notes": ""})
    chunks = chunk_paged(items, "demo.pptx", "test", "slide")
    assert all("Questions?" not in c["text"] for c in chunks)

def test_oversized_page_is_split():
    text = "\n".join(f"term{i}: " + "word " * 10 for i in range(120))
    items = [{"number": 1, "title": "", "text": text, "notes": ""}]
    chunks = chunk_paged(items, "guide.pdf", "test", "page", max_words=200)
    ids = [c["chunk_id"] for c in chunks]
    assert len(chunks) > 1
    assert len(ids) == len(set(ids))
    assert all(len(c["text"].split()) <= 260 for c in chunks)

def test_short_document_stays_single_chunk():
    items = [{"number": n, "title": f"Topic {n}", "text": "word " * 100, "notes": ""}
             for n in range(1, 5)]
    chunks = chunk_paged(items, "cheat.pdf", "test", "page", max_words=150)
    assert len(chunks) == 1