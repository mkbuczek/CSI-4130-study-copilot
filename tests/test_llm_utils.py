import pytest
from pydantic import ValidationError

from src.generate.schemas import GeneratedQuestion
from src.llm import extract_json


def test_extract_plain_json():
    assert extract_json('{"a": 1}') == {"a": 1}


def test_extract_fenced_json():
    assert extract_json('Sure!\n```json\n{"a": 1}\n```\nHope that helps') == {"a": 1}


def test_extract_ignores_think_block():
    text = '<think>maybe {"x": 0} first</think>{"a": 1}'
    assert extract_json(text) == {"a": 1}


def test_extract_with_chatter():
    assert extract_json('Here you go: [1, 2, 3] done') == [1, 2, 3]


def test_extract_fails_cleanly():
    with pytest.raises(ValueError):
        extract_json("no json here")


def _q(**overrides):
    base = dict(
        question="What does a data hazard involve?",
        choices=["A) one", "B) two", "C) three", "D) four"],
        answer="B",
        explanation="Because of dependencies.",
        source_quote="A data hazard occurs when an instruction depends on a result.",
    )
    base.update(overrides)
    return GeneratedQuestion(**base)


def test_letter_prefixes_stripped():
    assert _q().choices == ["one", "two", "three", "four"]


def test_wrong_number_of_choices_rejected():
    with pytest.raises(ValidationError):
        _q(choices=["a", "b", "c"])


def test_bad_answer_letter_rejected():
    with pytest.raises(ValidationError):
        _q(answer="E")


def test_extract_skips_bracketed_thinking():
    text = 'Slide [8: Paging] says things. Draft: [x]. Final: {"questions": [{"a": 1}]} Done.'
    assert extract_json(text) == {"questions": [{"a": 1}]}