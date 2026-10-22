import json

PROMPT_VERSION = "v3"

SYSTEM_PROMPT = (
    "You are an expert university instructor who writes accurate, clear exam "
    "questions. You reply with valid JSON only: no commentary, no reasoning, "
    "no code fences."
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
                "It guarantees that threads always run in a fixed order",
                "Only one thread at a time enters a critical section",
                "It speeds up a program by copying data into a cache",
            ],
            "answer": "C",
            "explanation": "A mutex is a synchronization primitive that admits one thread at a time into a critical section.",
            "source_quote": "A mutex is a synchronization primitive that allows only one thread at a time to enter a critical section.",
        },
    ]
}

_TEMPLATE = """Write {{N}} multiple-choice questions for a closed-book practice exam. The student will see ONLY your question and its choices, never the CONTENT below, so every question must make sense on its own.

RULES
1. Base every question only on the CONTENT, but write as if testing the subject itself.
2. Give exactly 4 choices and exactly ONE correct answer. Give the answer as a letter (A, B, C, or D).
3. Write choices WITHOUT letter prefixes ("A)", "B."). Never use "all of the above", "none of the above", or "both A and B".
4. Wrong choices must be plausible mistakes: a specific misconception, or a mix-up with a related concept in the CONTENT. They must be wrong according to the CONTENT, must not be true statements about the subject, and must not be a broader or narrower version of the correct answer (for example, a whole family of things versus one member of it).
5. Make all four choices similar in length and style. Write the wrong choices first, then write the correct choice so that it is NOT the longest.
6. Mix recall questions (what is X?) with application questions (a scenario, calculation, or prediction). Include at least one application question when the CONTENT allows it.
7. Never refer to the CONTENT. Do not write "the material", "the text", "the passage", "the slides", "the lecture", "the notes", "the authors", or "the book". Do not write "described", "outlined", "mentioned", or "discussed" about it, and never cite slide or page numbers. BAD: "According to the material, what does a TLB cache?" GOOD: "What does a TLB cache?" Name every concept explicitly. Never write "the approach outlined" or "the goal described".
8. Test concepts, mechanisms, definitions, trade-offs, and procedures. Skip trivia (dates, sales figures, who said what), opinions, jokes, and rhetorical phrases.
9. Use plain wording. Keep technical terms the course teaches, but replace rare general words with simpler ones.
10. "source_quote" must be ONE sentence or bullet line copied exactly from the CONTENT: identical words, spelling, and punctuation. Do not add or remove words or ending punctuation, do not use "...", and do not join two lines. Quote the sentence or bullet that states the fact, not a heading or a bare label.
11. In "explanation", say why the correct answer is right in one or two sentences. Do not refer to choices by letter.
12. Ignore headers like "[Slide 12: ...]" and "[Speaker notes]". They are not content to quote.
13. If the CONTENT cannot support {{N}} good questions, return fewer. Never invent content.
14. Your reply must be only the JSON object, beginning with { and ending with }. Do not write your reasoning, drafts, or any other text.

EXAMPLE CONTENT (for a different topic):
{{EXAMPLE_TEXT}}

EXAMPLE REPLY:
{{EXAMPLE_OUTPUT}}

CONTENT:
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