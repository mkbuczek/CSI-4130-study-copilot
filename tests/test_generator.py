from src.eval.metrics import quote_in_text
from src.generate.generator import finalize, n_questions
from src.generate.prompts import build_prompt
from src.generate.schemas import GeneratedQuestion

CHOICES = ["wrong one", "right one", "wrong two", "wrong three"]
CHUNK = {"chunk_id": "demo_c1", "text": "The right one is right and quoted."}


def _gq():
    return GeneratedQuestion(
        question="Which choice is the correct one here?",
        choices=CHOICES, answer="B",
        explanation="Because it is right.",
        source_quote="The right one is right and quoted.",
    )


def test_shuffle_keeps_correct_answer():
    q = finalize(_gq(), CHUNK, 1, "m")
    assert q.choices["ABCD".index(q.answer)] == "right one"
    assert sorted(q.choices) == sorted(CHOICES)
    assert q.validation["quote_found"] is True


def test_shuffle_is_deterministic():
    assert finalize(_gq(), CHUNK, 1, "m").choices == finalize(_gq(), CHUNK, 1, "m").choices


def test_n_questions_bounds():
    assert n_questions(50) == 2
    assert n_questions(5000) == 5


def test_prompt_contains_text_and_count():
    p = build_prompt("MY UNIQUE MATERIAL", 3)
    assert "MY UNIQUE MATERIAL" in p and "Write 3 multiple-choice" in p
    assert "{{" not in p


def test_quote_check_normalizes():
    assert quote_in_text("It\u2019s  fine", "it's fine here")
    assert not quote_in_text("not there at all", "something else")

def test_finalize_setup_label():
    q = finalize(_gq(), CHUNK, 1, "m", setup="baseline")
    assert q.setup == "baseline"
    assert q.question_id.startswith("baseline_")

def test_quote_check_ignores_trailing_period():
    assert quote_in_text("Compaction needs dynamic relocation.", "compaction needs dynamic relocation")
    assert not quote_in_text("Compaction needs static relocation.", "compaction needs dynamic relocation")