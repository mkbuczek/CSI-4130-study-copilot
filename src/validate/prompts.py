SOLVER_SYSTEM = (
    "You are a careful student who has studied the passage below. "
    "You answer multiple-choice questions using only the passage."
)

GROUND_SYSTEM = (
    "You check whether a quote from course material supports the answer key "
    "of a multiple-choice question. You judge the quote only, not the question."
)

def build_ground_prompt(quote: str, question: str, choices: list[str], key: str) -> str:
    opts = "\n".join(f"{l}. {c}" for l, c in zip("ABCD", choices))
    keyed = choices["ABCD".index(key)]
    return f"""Quote from the course material:
    "{quote}"

    Question:
    {question}

    {opts}

    Keyed answer: {key}. {keyed}

    Does the quote, as written, directly support the keyed answer, without needing outside knowledge? A quote that is only loosely related, or is cut off so that it does not state the claim, does NOT support it. Return JSON with exactly these fields:
    - "reason": one or two sentences explaining your decision
    - "supported": true or false

    Return only the JSON."""

def build_solver_prompt(passage: str, question: str, choices: list[str]) -> str:
    opts = "\n".join(f"{l}. {c}" for l, c in zip("ABCD", choices))
    return f"""Passage:
    {passage}

    Question:
    {question}

    {opts}

    Answer using only the passage. Return JSON with exactly these fields:
    - "reason": one or two sentences explaining your choice
    - "best": the single letter of the best answer
    - "defensible": a list of the letters of EVERY choice that a student who knows this material could reasonably defend. It must include your best answer. If only one choice is defensible, list only that one.

    Return only the JSON."""