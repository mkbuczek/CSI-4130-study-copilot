import random
import re
import hashlib
from pathlib import Path

import streamlit as st

from ingest_doc import SUPPORTED, chunk_upload
from runner import build_doc, cache_size, stash_cache
from store import (delete_doc, find_by_name, list_docs, load_questions,
                   name_error, new_id, rename_doc)

st.set_page_config(page_title="Study Copilot", page_icon="🎓", layout="centered")

# styling lives in its own file so this one stays readable
_css = (Path(__file__).parent / "style.css").read_text(encoding="utf-8")
st.markdown(f"<style>{_css}</style>", unsafe_allow_html=True)

# --- making generated text safe to show ---
_SPECIAL = set("$[]<") # math, links, images, raw HTML
_LITERAL_EXTRA = set("*_~`") # bold, italic, strikethrough, code (literal mode only)
_FENCE = re.compile(r"^\s*(`{3,}|~{3,})")
_LINE_START = re.compile(r"^(\s*)(#|>|[*+\-](?=\s)|[-*_=]{3,}|[-=]+\s*$)")
_NUMBERED = re.compile(r"^(\s*\d+)([.)])")

def _unlink(text: str) -> str:
    # an invisible zero-width space stops URLs from being detected as links
    text = re.sub(r"(?i)\b(https?):(?=//)", "\\1:\u200b", text)
    return re.sub(r"(?i)\bwww(?=\.)", "www\u200b", text)

def _esc_inline(text: str, literal: bool) -> str:
    text = _unlink(text)
    if literal:
        text = text.replace("\\", "\\\\")
    else:
        text = re.sub(r"\\(?=\$)", r"\\\\", text)
    special = _SPECIAL | _LITERAL_EXTRA if literal else _SPECIAL
    return "".join("\\" + c if c in special else c for c in text)

def _esc_line(line: str, literal: bool) -> str:
    if not literal and _FENCE.match(line):
        return line.replace("`", "\\`").replace("~", "\\~")
    if literal:
        line = _esc_inline(line, True)
    else:
        parts = re.split(r"(`[^`]+`)", line)
        for i in range(0, len(parts), 2):
            parts[i] = _esc_inline(parts[i], False)
        line = "".join(parts)
    line = _LINE_START.sub(r"\1\\\2", line)
    return _NUMBERED.sub(r"\1\\\2", line)

def _esc_md(text: str, literal: bool) -> str:
    lines = [_esc_line(l, literal) for l in str(text).replace("\r", "").split("\n")]
    out = []
    for i, l in enumerate(lines):
        nxt = lines[i + 1] if i + 1 < len(lines) else ""
        out.append(l + ("  " if l.strip() and nxt.strip() else ""))
    return "\n".join(out)

def esc_text(text: str) -> str:  # model-written text: bold, italic and `code` still format
    return _esc_md(text, literal=False)

def esc_literal(text: str) -> str:  # choices, quotes, names: show exactly what was written
    return _esc_md(text, literal=True)

def esc_name(text: str) -> str:
    return esc_literal(text)

def md_quote(text: str) -> str:
    return "\n".join("> " + line for line in esc_literal(text).split("\n"))

# --- callbacks: these run BEFORE the script reruns ---
def ask_delete(doc_id: str) -> None:
    st.session_state.pending_delete = doc_id
    st.session_state.pending_rename = None

def cancel_delete() -> None:
    st.session_state.pending_delete = None

def confirm_delete(doc_id: str) -> None:
    delete_doc(doc_id)
    st.session_state.pending_delete = None
    st.session_state.pop(f"sel_{doc_id}", None)

def ask_rename(doc_id: str) -> None:
    st.session_state.pending_rename = doc_id
    st.session_state.pending_delete = None
    st.session_state.rename_error = None
    st.session_state.pop(f"rename_text_{doc_id}", None)  # start from the current name

def cancel_rename() -> None:
    st.session_state.pending_rename = None
    st.session_state.rename_error = None

def confirm_rename(doc_id: str) -> None:
    new_name = st.session_state.get(f"rename_text_{doc_id}", "")
    try:
        rename_doc(doc_id, new_name)
    except ValueError as e:
        st.session_state.rename_error = str(e)  # stay open and show the message
        return
    st.session_state.pending_rename = None
    st.session_state.rename_error = None

def ask_cache_reset() -> None:
    st.session_state.pending_cache = True
    st.session_state.cache_msg = None

def cancel_cache_reset() -> None:
    st.session_state.pending_cache = False

def confirm_cache_reset() -> None:
    st.session_state.pending_cache = False
    try:
        backup = stash_cache()
    except OSError as e:
        st.session_state.cache_msg = ("error", f"Couldn't reset the cache: {e}")
        return
    if backup is None:
        st.session_state.cache_msg = ("info", "The cache was already empty.")
    else:
        st.session_state.cache_msg = (
            "ok", f"Cache reset. The old one is saved as `{backup.name}` inside `.cache/`.")

def shuffled(q: dict) -> dict:
    correct_text = q["choices"]["ABCD".index(q["answer"])]
    choices = q["choices"][:]
    random.shuffle(choices)
    return {**q, "choices": choices, "answer": "ABCD"[choices.index(correct_text)]}

def start_quiz(pool: list[dict], n: int, retry: bool = False) -> None:
    if retry:
        # bank the right answers so far; the round's total stays the original size
        st.session_state.banked = st.session_state.get("banked", 0) + st.session_state.score
    else:
        st.session_state.banked = 0
        st.session_state.round_total = int(n)
    st.session_state.quiz = [shuffled(q) for q in random.sample(pool, int(n))]
    st.session_state.answers = []
    st.session_state.idx = 0
    st.session_state.score = 0
    st.session_state.submitted = False
    st.session_state.run = st.session_state.get("run", 0) + 1
    st.session_state.screen = "quiz"

def leave_quiz() -> None:
    st.session_state.screen = "setup"

def queue_upload(data: bytes, filename: str, name: str) -> None:
    st.session_state.upload_job = {"data": data, "filename": filename, "name": name}

def submit_answer(q: dict, pick: str) -> None:
    correct = pick[0] == q["answer"]
    st.session_state.submitted = True
    if correct:
        st.session_state.score += 1
    st.session_state.answers.append({"q": q, "picked": pick, "correct": correct})

def next_question() -> None:
    st.session_state.idx += 1
    st.session_state.submitted = False

# --- setup and quiz screens ---
def show_setup(selected: list[dict]) -> None:
    if not selected:
        with st.container(border=True):
            st.subheader("Pick what to study", anchor=False)
            st.write("Pick one or more documents in the sidebar, then choose "
                     "how many questions you want.")
        return

    pool = []
    for d in selected:
        for q in load_questions(d["id"]):
            pool.append({**q, "doc": d["name"]})

    left, right = st.columns(2)
    left.metric("Documents selected", len(selected))
    right.metric("Questions available", len(pool))

    if not pool:
        st.warning("The selected documents have no questions.")
        return

    with st.container(border=True):
        st.subheader("Start a quiz", anchor=False)
        narrow, _ = st.columns([2, 3])
        n = narrow.number_input("Number of questions", min_value=1,
                                max_value=len(pool), value=min(10, len(pool)))
        st.button("Start quiz", type="primary", on_click=start_quiz, args=(pool, n))

def show_quiz() -> None:
    quiz = st.session_state.quiz
    idx = st.session_state.idx

    st.button("← Back", on_click=leave_quiz)

    if idx >= len(quiz):
        answers = st.session_state.answers
        missed = [a["q"] for a in answers if not a["correct"]]
        score = st.session_state.score
        round_total = st.session_state.get("round_total", len(quiz))

        with st.container(border=True):
            st.header("Quiz complete", anchor=False)
            c1, c2 = st.columns(2)
            c1.metric("Score", f"{score} / {len(quiz)}")
            if round_total != len(quiz):  # only true on a retry round
                c2.metric("Overall", f"{st.session_state.banked + score} / {round_total}")
            if missed:
                st.button("Retry missed questions", type="primary",
                          on_click=start_quiz, args=(missed, len(missed), True))
            else:
                st.success("No missed questions.")

        st.subheader("Review", anchor=False)
        for a in answers:
            aq = a["q"]
            mark = ":green[✓]" if a["correct"] else ":red[✗]"
            with st.expander(f"{mark} {esc_text(aq['question'])}"):
                correct_text = aq["choices"]["ABCD".index(aq["answer"])]
                if a["correct"]:
                    st.success(f"Your answer: {a['picked']}")  # already escaped in the radio label
                else:
                    st.error(f"Your answer: {a['picked']}")
                    st.write(f"Correct answer: {aq['answer']}. {esc_literal(correct_text)}")
                st.write(esc_text(aq["explanation"]))
                st.markdown(md_quote(aq["source_quote"]))
                st.caption(f"From: {esc_name(aq['doc'])}")
        return

    q = quiz[idx]
    submitted = st.session_state.submitted

    with st.container(border=True):
        st.progress(idx / len(quiz),
                    text=f"Question {idx + 1} of {len(quiz)}  ·  Score {st.session_state.score}")
        st.subheader(esc_text(q["question"]), anchor=False)

        labels = [f"{letter}. {esc_literal(choice)}"
                  for letter, choice in zip("ABCD", q["choices"])]
        pick = st.radio("Your answer:", labels, index=None,
                        key=f"pick_{st.session_state.run}_{idx}", disabled=submitted)

        if not submitted:
            st.button("Submit", type="primary", disabled=pick is None,
                      on_click=submit_answer, args=(q, pick))
            return

        correct_text = q["choices"]["ABCD".index(q["answer"])]
        if pick[0] == q["answer"]:
            st.success("Correct")
        else:
            st.error(f"Not quite. Correct answer: {q['answer']}. {esc_literal(correct_text)}")
        st.write(esc_text(q["explanation"]))
        st.markdown(md_quote(q["source_quote"]))
        st.caption(f"From: {esc_name(q['doc'])}")

        last = idx == len(quiz) - 1
        st.button("See results" if last else "Next", type="primary",
                  on_click=next_question)

# --- uploading ---
def explain_error(raw: str) -> str:
    low = raw.lower()
    if "AuthenticationError" in raw or "Error code: 401" in raw:
        return ("The API key was missing or rejected. Check OPENROUTER_API_KEY "
                "in your .env file, then restart the app.")
    if "Error code: 429" in raw or "ratelimit" in low or "rate limit" in low:
        return "The model service is rate limiting requests. Try again later."
    if "timeout" in low or "connection" in low:
        return "Couldn't reach the model service. Check your internet connection and try again."
    return "Something went wrong while generating questions. Try again later."

SECONDS_PER_CHUNK = 6 # rough estimate of timing for upload warning
LARGE_DOC_CHUNKS = 25 # above this amount, ask for an extra confirmation

# chunking is local and fast, but the cache keeps the preview from redoing it on every rerun
@st.cache_data(show_spinner=False)
def preview_chunks(data: bytes, filename: str) -> tuple[int, str | None]:
    try:
        chunks, _ = chunk_upload(data, filename, "preview")
    except Exception as e:
        return 0, str(e)
    return len(chunks), None

def process_upload(data: bytes, filename: str, name: str) -> None:
    doc_id = new_id()
    old_id = find_by_name(name)
    st.session_state.pop("upload_msg", None)

    content_key = hashlib.sha256(data).hexdigest()[:8]
    try:
        chunks, _ = chunk_upload(data, filename, content_key)
    except Exception as e:
        st.session_state.upload_msg = ("error", f"Couldn't read that file: {e}")
        return
    if not chunks:
        st.session_state.upload_msg = ("error", "No usable text was found in that file.")
        return

    st.warning("Processing...")
    bar = st.progress(0.0, text=f"Working on {len(chunks)} chunks...")

    def on_progress(done: int, n: int) -> None:
        bar.progress(done / n, text=f"{done} of {n} chunks finished")

    result = build_doc(doc_id, name, chunks, on_progress)

    if result["saved"]:
        if old_id:
            delete_doc(old_id)
            st.session_state.pop(f"sel_{old_id}", None)
        verb = "Replaced" if old_id else "Added"
        st.session_state.upload_msg = (
            "ok", f"{verb} **{esc_name(name)}**: {result['kept']} questions kept, "
                  f"{result['rejected']} rejected by the validator.")
        st.session_state.upload_n = st.session_state.get("upload_n", 0) + 1
    else:
        failed = result["failed"]
        if result["stopped"]:
            lead = "Stopped early after 3 chunks failed in a row."
        else:
            lead = f"{len(failed)} of {len(chunks)} chunks failed."
        outcome = ("Your existing document is unchanged."
                   if old_id else "Nothing was added.")
        details = "\n".join(f"{cid}: {err}" for cid, err in failed)
        st.session_state.upload_msg = (
            "error",
            f"{lead} {explain_error(failed[0][1])} {outcome} "
            "Finished calls are cached, so retrying is cheap.",
            details,
        )
    st.rerun()

def show_upload(expanded: bool, busy: bool = False) -> None:
    msg = st.session_state.get("upload_msg")
    if msg:
        kind, text, *rest = msg
        (st.success if kind == "ok" else st.error)(text)
        if rest and rest[0]:
            with st.expander("Technical details"):
                st.code(rest[0], language=None)

    with st.expander("Add a document", expanded=expanded):
        st.caption("Free models may log prompts, so don't upload confidential material.")
        f = st.file_uploader("PDF, PowerPoint, text, or Markdown", type=SUPPORTED,
                             key=f"uploader_{st.session_state.get('upload_n', 0)}",
                             disabled=busy)
        if f is None:
            return
        data = f.getvalue()
        n_chunks, read_error = preview_chunks(data, f.name)

        name = st.text_input("Document name", value=Path(f.name).stem, disabled=busy)
        error = name_error(name, allow_existing=True)
        if error:
            st.warning(error)
        exists = error is None and find_by_name(name) is not None
        if exists:
            st.info(f"**{esc_name(name.strip())}** already exists. It will be replaced "
                    "once the new version finishes.")

        blocked = error is not None
        if read_error:
            st.error(f"Couldn't read that file: {read_error}")
            blocked = True
        elif n_chunks == 0:
            st.warning("No usable text was found in that file.")
            blocked = True
        else:
            minutes = max(1, round(n_chunks * SECONDS_PER_CHUNK / 60))
            st.caption(f"{n_chunks} chunks · roughly {minutes} min with nothing cached")
            if n_chunks > LARGE_DOC_CHUNKS:
                ok = st.checkbox(f"This is a large document. Process all {n_chunks} "
                                 "chunks anyway?", key=f"big_ok_{f.name}_{f.size}",
                                 disabled=busy)
                blocked = blocked or not ok

        st.button("Replace document" if exists else "Add document",
                  type="primary", disabled=blocked or busy,
                  on_click=queue_upload, args=(data, f.name, name.strip()))

# --- sidebar: choose which docs to quiz on ---
docs = list_docs()
ids = {d["id"] for d in docs}

# an upload waiting to run: take it out right away, so a refresh can never re-run it
job = st.session_state.pop("upload_job", None)
on_quiz = st.session_state.get("screen") == "quiz" and bool(st.session_state.get("quiz"))
busy = on_quiz or job is not None

for key in ("pending_delete", "pending_rename"):
    if busy or st.session_state.get(key) not in ids:
        st.session_state[key] = None
if busy:
    st.session_state.pending_cache = False
pending_delete = st.session_state.pending_delete
pending_rename = st.session_state.pending_rename

st.sidebar.subheader("Documents", anchor=False)
if not docs:
    st.sidebar.caption("No documents yet.")

selected = []
for d in docs:
    with st.sidebar.container(border=True, gap="xxsmall"):
        with st.container(horizontal=True, vertical_alignment="center", gap="xsmall"):
            if st.checkbox(esc_name(d["name"]), key=f"sel_{d['id']}", disabled=busy):
                selected.append(d)
            st.button("✎", key=f"edit_{d['id']}", type="tertiary",
                      on_click=ask_rename, args=(d["id"],), disabled=busy)
            st.button(":red[✕]", key=f"ask_{d['id']}", type="tertiary",
                      on_click=ask_delete, args=(d["id"],), disabled=busy)
        n = d["count"]
        st.caption(f"{n} question{'' if n == 1 else 's'}")

        if d["id"] == pending_rename:
            st.text_input("New name", value=d["name"], key=f"rename_text_{d['id']}",
                          label_visibility="collapsed")
            if st.session_state.get("rename_error"):
                st.error(st.session_state.rename_error)
            with st.container(horizontal=True):
                st.button("Save", key="rename_yes", on_click=confirm_rename,
                          args=(d["id"],))
                st.button("Cancel", key="rename_no", on_click=cancel_rename)

        if d["id"] == pending_delete:
            st.warning(f"Delete **{esc_name(d['name'])}**?")
            with st.container(horizontal=True):
                st.button("Delete", key="confirm_yes", on_click=confirm_delete,
                          args=(d["id"],))
                st.button("Cancel", key="confirm_no", on_click=cancel_delete)

with st.sidebar.expander("Cache"):
    st.caption(f"{cache_size()} saved model replies. Re-uploading a file replays "
               "these instead of spending tokens.")
    cache_msg = st.session_state.get("cache_msg")
    if cache_msg:
        kind, text = cache_msg
        {"ok": st.success, "info": st.info, "error": st.error}[kind](text)
    if st.session_state.get("pending_cache"):
        st.warning("Start with an empty cache? The current one is kept as a "
                   "backup folder, so nothing is deleted.")
        with st.container(horizontal=True):
            st.button("Reset", key="cache_yes", on_click=confirm_cache_reset)
            st.button("Cancel", key="cache_no", on_click=cancel_cache_reset)
    else:
        st.button("Reset cache", key="cache_ask", on_click=ask_cache_reset, disabled=busy)
    st.caption("To regenerate a document's questions: reset the cache, then upload "
               "the file again.")

# --- main area: pick a screen ---
st.title("Study Copilot", anchor=False)
st.html('<p class="tagline">Upload your notes and practice with multiple-choice questions.</p>')

if on_quiz:
    show_quiz()
else:
    show_upload(expanded=not docs, busy=busy)
    if job:
        process_upload(**job)
        st.rerun()
    show_setup(selected)