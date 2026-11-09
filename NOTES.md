# Notes

### Question Errors
- Ambiguous distractor questions
- Mangled quotes
- Longest-answer is correct
- Possible A/B correct answer bias

### Prompt iterations
| Version | What changed | Result |
|---|---|---|
| v1 | "Write N practice questions for a student studying the material" | Questions mentioned the text, the correct answer was typically the longest, vocab was difficult. |
| v2 | Test content, skip trivia, dates, and opinions; don't mention the source material | Better distractors, less mention of the sources. |
| v3 | No reasoning, no "all of the above," reply is only the JSON object | Less reasoning, but not much difference from v2. |

- v3 is the main dataset. The prompt is frozen (`src/generate/prompts.py`, `PROMPT_VERSION`).
- Stricter rules did not reduce source references or the longest-answer tell for the chunked setup.

### Pipeline and decisions

**Ingestion and chunking** (`src/ingest/`)
- Reads PPTX, text PDF, TXT/MD.
- Removes lines that repeat on at least 30% of slides or pages (headers, footers, slide numbers).
- Skips closing slides by title (questions, thank you, references, agenda, outline) and units under 15 words.
- Target of 350 words per chunk. An oversized page is split into roughly equal parts.
- Single-chunk rule: a document under 1,000 words stays as one chunk. Reason: the cheat sheet used as sample data was split into 3 chunks, which cut a definition in half.

**Generation** (`src/generate/`)
- Chunked: about 1 question per 125 words per chunk, clamped to 2-5, seeded choice shuffle, and resumable.
- Baseline: whole document in one request, same prompt and model. Question count = sum of per-chunk targets, capped at 40.
- Single-chunk documents are skipped in the baseline because the chunked request would be identical.
- Generator: `nvidia/nemotron-3-ultra-550b-a55b:free`. Validator: `inclusionai/ling-3.0-flash` (must differ from the generator).

**Filter gates**
- `mentions_source` and `distractor_echoes_stem` reject or regenerate a question.
- `correct_is_longest` is a measurement only (about 25% occurs just by chance).
- An LLM validator handles the rest.

### Validator

**Design**: two separate checks so each prompt stays short
1. Blind solve (`src/validate/`): the model sees the passage, the question, and the four choices, but not the key. We compare its answer with the key in code, and it also lists every defensible choice, matching the rubric's definition of ambiguous.

2. Grounding check: the model sees only the quote, the question, the choices, and the key. It decides whether the quote as written supports the key without outside knowledge. It does not see the passage, matching the rubric's definition of grounded.

**Split**
49 hand-rated questions are split into a dev half (25) and a held-out half (24), withing each setup, seed 42.

**Validator comparison**
(grounding check, dev half, temp 0, reasoning_effort: none): Ling 3.0 Flash vs DeepSeek (deepseek-v4-flash-0731). Rated not grounded flagged: 1/2 vs 2/2. False alarms: 0/23 both. Synthetic swapped key: 19/21 vs 21/21. Wrong quote: 21/21 both. Difference on real data is one question. Cost of DeepSeek is about $0.0026 per run.

**Pipeline**
The pipeline (chunked + validator) starts from chunked.json, validates each question, regenerates failures once at temp 0.8, then rejects.

**Limitations**
Across the 49 rated questions there is 1 wrong key, 1 ambiguous question, and 4 non-grounded ones (2 in each half). The held-out half has no wrong keys and no ambiguous questions, so detection of those cannot be measured there.
