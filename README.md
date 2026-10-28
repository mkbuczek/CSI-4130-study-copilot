# CSI-4130-study-copilot
A project for CSI-4130: a study copilot that ingests course material (lecture slides, powerpoints, pdfs, raw text, etc.) and generates practice questions to help learn the concepts.

## What it does

1. **Ingest** PPTX, text PDF and TXT/MD files into chunks (DOCX planned as well).
2. **Generate** questions from each chunk with an LLM, using a fixed prompt.
3. **Evaluate** the questions with automatic checks and hand review.
4. **Validate** with a second model that filters bad questions.
