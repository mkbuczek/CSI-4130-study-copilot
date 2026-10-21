import json

PROMPT_VERSION = "v2"

SYSTEM_PROMPT = (
    "You are an expert university instructor who writes accurate, clear exam "
    "questions. You reply with valid JSON only: no commentary, no code fences."
)

_EXAMPLE_TEXT = (
    "A mutex is a synchronization primitive that allows only one thread at a time "
    "to enter a critical section. A thread that locks a mutex must be the one to "
    "unlock it. If a second thread tries to lock a mutex that is already held, it "
    "blocks until the mutex is released."
)

_EXAMPLE_OUTPUT = {
    "questions": [
        {
            "question": "Thread A holds a mutex. Thread B tries to lock the same mutex. What happens to Thread B?",
            "choices": [
                "It acquires the mutex and both threads enter the critical section",
                "It blocks until Thread A releases the mutex",
                "It unlocks the mutex on Thread A's behalf",
                "It is terminated by the operating system",
            ],
            "answer": "B",
            "explanation": "A thread that tries to lock a held mutex blocks until it is released, which keeps the critical section exclusive.",
            "source_quote": "If a second thread tries to lock a mutex that is already held, it blocks until the mutex is released.",
        },
        {
            "question": "Which description best matches the purpose of a mutex?",
            "choices": [
                "It lets many threads read shared data at the same time",
                "It guarantees that threads run in a fixed order",
                "It allows only one thread at a time into a critical section",
                "It speeds up a program by copying data into a cache",
            ],
            "answer": "C",
            "explanation": "A mutex is a synchronization primitive that admits one thread at a time into a critical section.",
            "source_quote": "A mutex is a synchronization primitive that allows only one thread at a time to enter a critical section.",
        },
    ]
}

_TEMPLATE = """Write {{N}} multiple-choice practice questions for a student studying the material below.

RULES
1. Base every question ONLY on the material. Do not use outside knowledge.
2. Each question must have exactly 4 choices and exactly ONE correct answer. Give the answer as a letter (A, B, C, or D).
3. Write the choices WITHOUT letter prefixes ("A)", "B.") and never use "all of the above" or "none of the above".
4. Wrong choices must be plausible, such as common misconceptions or mix-ups, but clearly wrong according to the material. No two choices may both be defensible.
5. Make all four choices similar in length and detail. Write the wrong choices first, then write the correct choice so it is NOT longer than the longest wrong choice.
6. Mix recall questions (what is X?) with application questions (given a situation, what happens? predict, compare, or choose).
7. Write each question as a self-contained exam question. Never mention "the material", "the text", "the passage", "the authors", "the book", or a slide or page number.
8. "source_quote" must be ONE complete sentence copied word for word, starting at its first word and ending at its final punctuation. Never start or stop mid-sentence.
9. In "explanation", say why the correct answer is right in one or two sentences. Do not refer to choices by letter.
10. Ignore headers like "[Slide 12: ...]" and "[Speaker notes]". They are not content to quote.
11. If the material cannot support {{N}} good questions, return fewer. Never invent content.
12. Test concepts a student must understand or apply. Avoid trivia such as dates, statistics, and what the authors believe.
13. Use plain wording. Keep technical terms the material teaches, but rephrase rare general words (like "pedagogic") in simpler language.
14. Include at least one application question (a scenario, calculation, or prediction) when the material allows it.

Reply with only JSON in exactly this shape. Example for a different topic:

EXAMPLE MATERIAL:
{{EXAMPLE_TEXT}}

EXAMPLE REPLY:
{{EXAMPLE_OUTPUT}}

MATERIAL:
{{TEXT}}
"""


def build_prompt(text: str, n: int) -> str:
    return (
        _TEMPLATE
        .replace("{{N}}", str(n))
        .replace("{{EXAMPLE_TEXT}}", _EXAMPLE_TEXT)
        .replace("{{EXAMPLE_OUTPUT}}", json.dumps(_EXAMPLE_OUTPUT, indent=1))
        .replace("{{TEXT}}", text)
    )