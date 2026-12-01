# Study Copilot (CSI-4130)

A study tool that turns course material (lecture slides, PDFs, text notes) into multiple-choice practice questions. A validator model filters out bad questions before you see them.

Built for CSI-4130. The core experiment compares three ways of generating questions.

## Presentation Video
[Link](https://drive.google.com/file/d/1zaS1LZWbUrl2VUlVcnYk3Ktg7Bm9Ynoc/view?usp=sharing)

## What it does

- Upload text-based PDF, PPTX, TXT or MD files. Each upload gets a display name and becomes a document in a sidebar library.
- Each document is split into chunks, and questions are generated, validated, regenerated once if they fail, and rejected if they still fail.
- Tick one or more documents, choose how many questions you want, and take a quiz. Choices are reshuffled each time. After each answer you see the explanation, the source quote, and the document it came from.
- At the end you get a score, a full review, and a button to retry the questions you missed.
- Documents can be renamed or deleted from the sidebar. Uploading a name that already exists replaces it, and the old version is deleted only after the new one is saved.

## Setup

Requires Python 3.10 or newer and an [OpenRouter](https://openrouter.ai) API key.

Clone the repo and create the virtual environment:

```
git clone https://github.com/mkbuczek/CSI-4130-study-copilot
cd CSI-4130-study-copilot
python -m venv .venv
```

Activate the environment:

```
# Windows PowerShell
.venv\Scripts\Activate.ps1

# macOS / Linux
source .venv/bin/activate
```

Then install the dependencies and add your key:

```
pip install -r requirements.txt

# Windows
copy .env.example .env

# macOS / Linux
cp .env.example .env
```

Open `.env` and replace `your-key-here` with your OpenRouter key.

The models are set in `config.yaml` (`generator` and `validator`). The generator is a free OpenRouter endpoint, which has request limits. The validator is not a free endpoint, so the account needs a small credit balance. Check OpenRouter's documentation for current limits and pricing. The validator model used in the testing of this repo charged only about 14 cents total throughout multiple days of use.

## Run the app

From the repository root:

```
streamlit run app/app.py
```

The app must be launched from the repo root, because several modules read `config.yaml` and `.cache/` relative to the working directory.

Processing a document takes a few minutes. The upload screen shows the chunk count and a rough time estimate first, and asks for an extra confirmation for large documents (documents larger than 25 chunks). Model replies are cached in `.cache/llm`, so re-uploading the same file replays them instead of calling the API again. The sidebar's Cache section has a reset button, which renames the folder to `.cache/llm_backup_<timestamp>` and deletes nothing.

The free model used in generation may log prompts, so don't upload confidential material.

## The three setups

1. **Baseline:** the whole document goes into one request.
2. **Chunked:** the document is split into chunks (about 350 words each, with repeated slide headers and closing slides removed; documents under 1,000 words stay as one chunk) and questions are generated per chunk.
3. **Chunked + validator:** each question goes through four checks in order:
   1. Free rule checks: the question doesn't refer to "the text" or "the source", the distractors don't echo the question stem, and the quote is found in the chunk.
   2. A grounding check by the validator model.
   3. A blind solve: the validator answers the question without seeing the key, and the question is rejected if its answer differs.
   4. A stem-leak check: rejected only if the quoted evidence appears verbatim in the question stem.

   Questions that fail are regenerated once at a higher temperature and rejected if they fail again.

The app runs setup 3. Results and analysis are in the written report, and working notes are in `NOTES.md`.

## Experiment scripts (for reference)

The scripts that produced the experimental results are included so the code can be read. The source documents, chunks, question files and ratings live in `data/`, which is not part of the repository, so these scripts are not meant to be re-run from a clean clone. Run them from the repo root, as modules.

| Command | What it does |
|---|---|
| `python -m src.ingest.run [raw_dir]` | Chunks every file in `data/raw` (or `raw_dir`) into `data/chunks/` |
| `python -m src.generate.generator` | Setup 2: generates questions per chunk into `data/questions/chunked.json` |
| `python -m experiments.baseline` | Setup 1: one request per document into `data/questions/baseline.json` |
| `python -m src.generate.run_validated` | Setup 3: validates the setup 2 questions, regenerates failures once, writes `chunked_validated.json` and `chunked_validated_rejected.json` |
| `python -m src.eval.metrics <files> [--exclude PREFIX]` | Automatic metrics (mentions source, distractor echoes stem, would reject, correct-is-longest, quote found) |

The `generator`, `baseline`, and `run_validated` scripts accept `--dry-run` (plan only, no API calls), `--files` and, for the first and third, `--limit`.

Hand-review helpers in `experiments/`: `review_sheet.py` (writes a CSV of questions to rate), `split_rated.py` (splits the rated questions into a dev half and a held-out half), `try_pipeline.py` (runs the validator on the dev half), `diagnose_quotes.py` (compares quotes that weren't found against the closest source lines) and `smoke_test.py` (one-chunk check of the model's reply format). The rating rubric is in `src/RUBRIC.md`.

## Project layout

```
app/          Streamlit app (app.py, store.py, runner.py, ingest_doc.py, style.css)
src/ingest/   PPTX, PDF and TXT readers and the chunker
src/generate/ prompts, schemas, question generation, setup 3 runner
src/validate/ validator prompts and the question checks
src/eval/     automatic metrics
src/llm.py    model calls, cache, JSON extraction
experiments/  scripts behind the experiment results
config.yaml   model names and settings
NOTES.md      working notes
data/library/ documents uploaded through the app (created at runtime)
tests/        unit tests from an earlier version of the code (currently failing, see limitations)
```

## Known limitations

- Supported formats are PDF (text-based), PPTX, TXT and MD. DOCX and scanned PDFs are not supported. Math and tables are flattened to text.
- Editing a file and re-uploading it re-runs most validator calls, because chunk IDs depend on the hash of the whole file. This costs a few cents.
- A replacement upload that ends with zero questions passing validation is still saved, and it deletes the old document.
- Indentation and `|` characters inside source quotes are not preserved.
- Uploads are all-or-nothing: nothing is saved unless every chunk finishes. An abandoned run can leave up to 3 chunks finishing in the background (their calls are cached).
- Quiz progress is lost on a browser refresh.
- Single user, no authentication, and one shared `.cache` folder.
- The validator cannot catch a plausible wrong key that the blind solver agrees with, or an ambiguous question. The experiment results were hand-rated by a single person, so treat them as small-sample evidence.
- The unit tests in `tests/` were written for an earlier version of the code and currently fail under `pytest`. Due to a lack of time they were not updated, so they don't check the current pipeline. The app itself was checked manually (uploading, library management, quizzes, and a run from a fresh clone).

## Acknowledgements

[Claude](https://claude.ai) (Anthropic, Opus 5.5) was used to review the project's report for errors and clarity. It was also used to help with parts of the code, such as the document ingest pipeline and the Streamlit user interface. All experiments, results, and conclusions drawn are the author's own.
