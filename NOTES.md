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
- Generator: `nvidia/nemotron-3-ultra-550b-a55b:free`. Validator: `deepseek/deepseek-v4-flash-0731` (must differ from the generator; `inclusionai/ling-3.0-flash` was tried first, see the comparison below).

**Filter gates**
- `mentions_source`, `distractor_echoes_stem` and `quote_not_found` reject or regenerate a question.
- `correct_is_longest` is a measurement only (about 25% occurs just by chance).
- An LLM validator handles the rest.

### Validator

**Design**: two separate checks so each prompt stays short
1. Blind solve (`src/validate/`): the model sees the passage, the question, and the four choices, but not the key. We compare its answer with the key in code, and it also lists every defensible choice, matching the rubric's definition of ambiguous.

2. Grounding check: the model sees only the quote, the question, the choices, and the key. It decides whether the quote as written supports the key without outside knowledge. It does not see the passage, matching the rubric's definition of grounded.

**Split**
49 hand-rated questions are split into a dev half (25) and a held-out half (24), within each setup: seed 42.

**Validator comparison**
(grounding check, dev half, temp 0, reasoning_effort: none): Ling 3.0 Flash vs DeepSeek (deepseek-v4-flash-0731). Rated not grounded flagged: 1/2 vs 2/2. False alarms: 0/23 both. Synthetic swapped key: 19/21 vs 21/21. Wrong quote: 21/21 both. Difference on real data is one question. Cost of DeepSeek is about $0.0026 per run.

**Stem-leak check**
(does the question stem give away the answer; dev half, plus synthetic cases made from 21 clean base questions)
- v1: flagged 7/25 real questions (by eye, probably 0 or 1 are real leaks). Synthetic: clean 4/21 flagged, verbatim leak 21/21, partial leak 20/21.
- v2 (must quote the evidence from the stem; rejects only if the quote is verbatim in the stem): clean 0/21, verbatim 18/21, partial 7/21, real dev 0/25.

**Pipeline**
The pipeline (chunked + validator) starts from chunked.json, validates each question, regenerates failures once at temp 0.8, then rejects.
- Gate order: free gates (`mentions_source`, `distractor_echoes_stem`, `quote_not_found`), grounding check, blind solve, stem-leak v2. API errors count as `error_*` failures.
- On the dev half: 19/25 passed, 6 rejected (the 2 rated not grounded, plus 4 computer_org questions that hit `mentions_source`).

**Setup 3 results** (full run: 76 source questions in 29 chunks, cheat sheet included)
- First pass: 59 kept, 17 rejected (mentions_source 11, distractor_echoes_stem 4, not_grounded 2, quote_not_found 1, solver_disagrees 1).
- Replacements: 16 generated, 12 kept, 4 rejected. The frozen prompt makes some retries fail the same gate again (4 of 16).
- Final: 71 kept (66 without the cheat sheet), 21 rejected. 4 chunks ended short by 5 questions in total.
- Final rejection reasons across both attempts: mentions_source 14, distractor_echoes_stem 5, not_grounded 2, quote_not_found 1, solver_disagrees 1.

**Limitations**
Across the 49 rated questions there is 1 wrong key, 1 ambiguous question, and 4 non-grounded ones (2 in each half). The held-out half has no wrong keys and no ambiguous questions, so detection of those cannot be measured there.