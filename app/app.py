import random
from pathlib import Path

import streamlit as st

from ingest_doc import SUPPORTED, chunk_upload
from runner import build_doc
from store import (delete_doc, find_by_name, list_docs, load_questions,
                   name_error, new_id, rename_doc)

st.set_page_config(page_title="Study Copilot", page_icon="🎓", layout="centered")

# styling lives in its own file so this one stays readable
_css = (Path(__file__).parent / "style.css").read_text(encoding="utf-8")
st.markdown(f"<style>{_css}</style>", unsafe_allow_html=True)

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
            st.write("Choose one or more documents in the sidebar, then choose how many questions you want.")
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
        narrow, _ = st.columns([1, 3])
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
            with st.expander(f"{mark} {aq['question']}"):
                correct_text = aq["choices"]["ABCD".index(aq["answer"])]
                if a["correct"]:
                    st.success(f"Your answer: {a['picked']}")
                else:
                    st.error(f"Your answer: {a['picked']}")
                    st.write(f"Correct answer: {aq['answer']}. {correct_text}")
                st.write(aq["explanation"])
                st.markdown(f"> {aq['source_quote']}")
                st.caption(f"From: {aq['doc']}")
        return

    q = quiz[idx]
    submitted = st.session_state.submitted

    with st.container(border=True):
        st.progress(idx / len(quiz),
                    text=f"Question {idx + 1} of {len(quiz)}  ·  Score {st.session_state.score}")
        st.subheader(q["question"], anchor=False)

        labels = [f"{letter}. {choice}" for letter, choice in zip("ABCD", q["choices"])]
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
            st.error(f"Not quite. Correct answer: {q['answer']}. {correct_text}")
        st.write(q["explanation"])
        st.markdown(f"> {q['source_quote']}")
        st.caption(f"From: {q['doc']}")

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

def process_upload(data: bytes, filename: str, name: str) -> None:
    doc_id = new_id()
    old_id = find_by_name(name)
    st.session_state.pop("upload_msg", None)

    try:
        chunks, _ = chunk_upload(data, filename, doc_id)
    except Exception as e:
        st.session_state.upload_msg = ("error", f"Couldn't read that file: {e}")
        return
    if not chunks:
        st.session_state.upload_msg = ("error", "No usable text was found in that file.")
        return

    bar = st.progress(0.0, text="Starting...")

    def on_progress(i: int, n: int, chunk_id: str) -> None:
        bar.progress((i - 1) / n, text=f"Chunk {i} of {n}: {chunk_id}")

    result = build_doc(doc_id, name, chunks, on_progress)

    if result["saved"]:
        if old_id:
            delete_doc(old_id)
            st.session_state.pop(f"sel_{old_id}", None)
        verb = "Replaced" if old_id else "Added"
        st.session_state.upload_msg = (
            "ok", f"{verb} **{name}**: {result['kept']} questions kept, "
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

def show_upload(expanded: bool) -> None:
    msg = st.session_state.get("upload_msg")
    if msg:
        kind, text, *rest = msg
        (st.success if kind == "ok" else st.error)(text)
        if rest and rest[0]:
            with st.expander("Technical details"):
                st.code(rest[0], language=None)

    with st.expander("Add a document", expanded=expanded):
        st.caption("Free models may log prompts, so don't upload confidential material.")
        f = st.file_uploader("PDF, PowerPoint, text or Markdown", type=SUPPORTED,
                             key=f"uploader_{st.session_state.get('upload_n', 0)}")
        if f is None:
            return
        name = st.text_input("Document name", value=Path(f.name).stem)
        error = name_error(name, allow_existing=True)
        if error:
            st.warning(error)
        exists = error is None and find_by_name(name) is not None
        if exists:
            st.info(f"**{name.strip()}** already exists. It will be replaced once "
                    "the new version finishes.")
        if st.button("Replace document" if exists else "Add document",
                     type="primary", disabled=error is not None):
            process_upload(f.getvalue(), f.name, name.strip())

# --- sidebar: choose which docs to quiz on ---
docs = list_docs()
ids = {d["id"] for d in docs}
for key in ("pending_delete", "pending_rename"):
    if st.session_state.get(key) not in ids:
        st.session_state[key] = None
pending_delete = st.session_state.pending_delete
pending_rename = st.session_state.pending_rename

st.sidebar.subheader("Documents", anchor=False)
if not docs:
    st.sidebar.caption("No documents yet.")

selected = []
for d in docs:
    with st.sidebar.container(border=True, gap="xxsmall"):
        with st.container(horizontal=True, vertical_alignment="center", gap="xsmall"):
            if st.checkbox(d["name"], key=f"sel_{d['id']}"):
                selected.append(d)
            st.button("✎", key=f"edit_{d['id']}", type="tertiary",
                      on_click=ask_rename, args=(d["id"],))
            st.button(":red[✕]", key=f"ask_{d['id']}", type="tertiary",
                      on_click=ask_delete, args=(d["id"],))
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
            st.warning(f"Delete **{d['name']}**?")
            with st.container(horizontal=True):
                st.button("Delete", key="confirm_yes", on_click=confirm_delete,
                          args=(d["id"],))
                st.button("Cancel", key="confirm_no", on_click=cancel_delete)

# --- main area: pick a screen ---
st.title("Study Copilot", anchor=False)
st.html('<p class="tagline">Upload your notes and practice with multiple-choice questions.</p>')

if st.session_state.get("screen") == "quiz" and st.session_state.get("quiz"):
    show_quiz()
else:
    show_upload(expanded=not docs)
    show_setup(selected)