import json
import sys
from pathlib import Path
from src.generate.schemas import GeneratedBatch
from src.llm import ask, ask_json, extract_json

PROMPT = """Write 2 multiple-choice questions based ONLY on the text below.
Each question needs exactly 4 choices (without letter prefixes), one correct answer given as a letter, \
a short explanation, and a source_quote copied word for word from the text.

Reply with only JSON in this shape:
{{"questions": [{{"question": "...", "choices": ["...", "...", "...", "..."], "answer": "B", "explanation": "...", "source_quote": "..."}}]}}

TEXT:
{text}
"""

def main():
    chunk_file = Path(sys.argv[1]) if len(sys.argv) > 1 else sorted(Path("data/chunks").glob("*.json"))[0]
    chunk = json.loads(chunk_file.read_text(encoding="utf-8"))[2]
    print(f"Chunk: {chunk['chunk_id']} ({len(chunk['text'].split())} words)\n")

    prompt = PROMPT.format(text=chunk["text"])
    raw = ask(prompt) # raw reply: see how the model formats it
    print("=== RAW REPLY (first 800 chars) ===")
    print(raw[:800], "\n")

    extract_json(raw)
    batch = ask_json(prompt, GeneratedBatch) # cache hit: no second API call
    for q in batch.questions:
        in_chunk = " ".join(q.source_quote.split()).lower() in " ".join(chunk["text"].split()).lower()
        print(f"Q: {q.question}")
        for letter, choice in zip("ABCD", q.choices):
            print(f" {letter}. {choice}")
        print(f" answer: {q.answer} | quote found in chunk: {in_chunk}\n")

if __name__ == "__main__":
    main()