from src.eval.metrics import distractor_echoes_stem, filter_reasons

def test_distractor_repeating_stem_is_flagged():
    q = "Which set has 32-bit addresses rather than the 64-bit addresses of ARMv8?"
    assert distractor_echoes_stem(q, ["ARMv8", "MIPS", "LEGv8", "ARMv7"], "D")


def test_numeric_distractor_is_fine():
    q = "The base register is 2000 and the limit is 500. Which address faults?"
    assert not distractor_echoes_stem(q, ["2500", "2250", "2499", "2000"], "A")


def test_correct_choice_echo_is_not_flagged():
    q = "At which level of the story hierarchy is relative estimating done?"
    assert not distractor_echoes_stem(q, ["Theme", "Task", "Story", "Epic"], "C")


def test_filter_reasons():
    bad = {"question": "According to the text, what is X?",
           "choices": ["a", "b", "c", "d"], "answer": "A"}
    good = {"question": "What does a TLB cache?",
            "choices": ["page translations", "disk blocks", "registers", "files"],
            "answer": "A"}
    assert filter_reasons(bad) == ["mentions_source"]
    assert filter_reasons(good) == []