import streamlit as st
import random

from store import delete_doc, list_docs, load_questions, rename_doc

st.set_page_config(page_title="Study Copilot", layout="centered")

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
    st.session_state.pop(f"rename_text_{doc_id}", None) # start from the current name

def cancel_rename() -> None:
    st.session_state.pending_rename = None
    st.session_state.rename_error = None

def confirm_rename(doc_id: str) -> None:
    new_name = st.session_state.get(f"rename_text_{doc_id}", "")
    try:
        rename_doc(doc_id, new_name)
    except ValueError as e:
        st.session_state.rename_error = str(e) # stay open and show the message
        return
    st.session_state.pending_rename = None
    st.session_state.rename_error = None

def start_quiz(pool: list[dict], n: int) -> None:
    st.session_state.quiz = random.sample(pool, int(n))
    st.session_state.idx = 0
    st.session_state.score = 0
    st.session_state.submitted = False
    st.session_state.run = st.session_state.get("run", 0) + 1
    st.session_state.screen = "quiz"

def leave_quiz() -> None:
    st.session_state.screen = "setup"

def submit_answer(q: dict, pick: str) -> None:
    st.session_state.submitted = True
    if pick[0] == q["answer"]:
        st.session_state.score += 1

def next_question() -> None:
    st.session_state.idx += 1
    st.session_state.submitted = False

# setup and quiz screens
def show_setup(selected: list[str]) -> None:
    if not selected:
        st.info("Select at least one document from the sidebar.")
        return

    pool = []
    for d in selected:
        for q in load_questions(d["id"]):
            pool.append({**q, "doc": d["name"]})

    if not pool:
        st.warning("The selected documents have no questions.")
        return

    st.write(f"{len(pool)} questions available.")
    narrow, _ = st.columns([1, 4])
    n = narrow.number_input("Number of questions", min_value=1, max_value=len(pool), value=min(10, len(pool)))
    st.button("Start quiz", on_click=start_quiz, args=(pool, n))

def show_quiz() -> None:
    quiz = st.session_state.quiz
    idx = st.session_state.idx

    st.button("← Back", on_click=leave_quiz)

    if idx >= len(quiz):
        st.header("Quiz complete")
        st.write(f"Score: {st.session_state.score} / {len(quiz)}")
        return

    q = quiz[idx]
    submitted = st.session_state.submitted

    st.progress(idx / len(quiz), text=f"Question {idx + 1} of {len(quiz)}")
    st.subheader(q["question"])

    labels = [f"{letter}. {choice}" for letter, choice in zip("ABCD", q["choices"])]
    pick = st.radio("Your answer:", labels, index=None, key=f"pick_{st.session_state.run}_{idx}", disabled=submitted)

    if not submitted:
        st.button("Submit", disabled=pick is None, on_click=submit_answer, args=(q, pick))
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
    st.button("See results" if last else "Next", on_click=next_question)

# sidebar: choose which docs to quiz on
docs = list_docs()
ids = {d["id"] for d in docs}
for key in ("pending_delete", "pending_rename"):
    if st.session_state.get(key) not in ids:
        st.session_state[key] = None
pending_delete = st.session_state.pending_delete
pending_rename = st.session_state.pending_rename

st.sidebar.header("Documents")
if not docs:
    st.sidebar.caption("No documents yet.")

selected = []
for d in docs:
    with st.sidebar.container(horizontal=True, vertical_alignment="center", gap="xsmall"):
        if st.checkbox(d["name"], key=f"sel_{d['id']}"):
            selected.append(d)
        st.button("✎", key=f"edit_{d['id']}", type="tertiary",
                  on_click=ask_rename, args=(d["id"],))
        st.button(":red[✕]", key=f"ask_{d['id']}", type="tertiary",
                  on_click=ask_delete, args=(d["id"],))

    if d["id"] == pending_rename:
        st.sidebar.text_input("New name", value=d["name"],
                              key=f"rename_text_{d['id']}",
                              label_visibility="collapsed")
        if st.session_state.get("rename_error"):
            st.sidebar.error(st.session_state.rename_error)
        with st.sidebar.container(horizontal=True):
            st.button("Save", key="rename_yes", on_click=confirm_rename, args=(d["id"],))
            st.button("Cancel", key="rename_no", on_click=cancel_rename)

    if d["id"] == pending_delete:
        st.sidebar.warning(f"Delete **{d['name']}**?")
        with st.sidebar.container(horizontal=True):
            st.button("Delete", key="confirm_yes", on_click=confirm_delete, args=(d["id"],))
            st.button("Cancel", key="confirm_no", on_click=cancel_delete)

# main area: pick a screen
st.title("Study Copilot")

if st.session_state.get("screen") == "quiz" and st.session_state.get("quiz"):
    show_quiz()
else:
    show_setup(selected)