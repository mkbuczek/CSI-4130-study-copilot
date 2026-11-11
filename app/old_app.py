import json
import random
import re
from pathlib import Path

import streamlit as st

DATA = Path(__file__).resolve().parent.parent / "data" / "questions" / "chunked_validated.json"

# chunk_id like "computer_org_c1" or "Memory_Management_Lecture_s2-7" -> document name
def doc_of(chunk_id: str) -> str:
    return re.sub(r"_(c\d+|s[\d-]+|p\d+.*|full)$", "", chunk_id)

@st.cache_data
def load_questions() -> list[dict]:
    qs = json.loads(DATA.read_text(encoding="utf-8"))
    for q in qs:
        q["doc"] = doc_of(q["chunk_id"])
    return qs

questions = load_questions()
docs = sorted({q["doc"] for q in questions})

st.title("Study Copilot")

# sidebar: choose what to practice
choice = st.sidebar.selectbox("Document", ["All documents"] + docs)
pool = [q for q in questions if choice == "All documents" or q["doc"] == choice]
n = st.sidebar.number_input("Number of questions", 1, len(pool), min(10, len(pool)))

if st.sidebar.button("Start quiz"):
    st.session_state.quiz = random.sample(pool, int(n))
    st.session_state.run = st.session_state.get("run", 0) + 1  # new widget keys for each quiz
    st.session_state.idx = 0
    st.session_state.score = 0
    st.session_state.submitted = False

quiz = st.session_state.get("quiz")
if not quiz:
    st.info("Pick a document in the sidebar and press Start quiz.")
    st.stop()

idx = st.session_state.idx
if idx >= len(quiz):
    st.header("Quiz complete")
    st.write(f"Score: {st.session_state.score} / {len(quiz)}")
    st.stop()

q = quiz[idx]
st.progress(idx / len(quiz), text=f"Question {idx + 1} of {len(quiz)}")
st.subheader(q["question"])

labels = [f"{l}. {c}" for l, c in zip("ABCD", q["choices"])]
pick = st.radio("Your answer", labels, index=None,
                key=f"pick_{st.session_state.run}_{idx}",
                disabled=st.session_state.submitted)

if not st.session_state.submitted:
    if st.button("Submit", disabled=pick is None):
        st.session_state.submitted = True
        if pick[0] == q["answer"]:
            st.session_state.score += 1
        st.rerun()
else:
    correct_text = q["choices"]["ABCD".index(q["answer"])]
    if pick[0] == q["answer"]:
        st.success("Correct")
    else:
        st.error(f"Not quite. Correct answer: {q['answer']}. {correct_text}")
    st.write(q["explanation"])
    st.markdown(f"> {q['source_quote']}")
    if st.button("Next"):
        st.session_state.idx += 1
        st.session_state.submitted = False
        st.rerun()