import re
from typing import Literal, Optional
from pydantic import BaseModel, Field, field_validator

# what the LLM returns for one question
class GeneratedQuestion(BaseModel):
    question: str = Field(min_length=10)
    choices: list[str]
    answer: Literal["A", "B", "C", "D"]
    explanation: str = Field(min_length=5)
    source_quote: str = Field(min_length=10)

    @field_validator("choices")
    @classmethod
    def check_choices(cls, v: list[str]) -> list[str]:
        # models sometimes write a prefix when told not to
        cleaned = [re.sub(r"^\(?[A-Da-d][\).:]\s+", "", c.strip()) for c in v]
        if len(cleaned) != 4:
            raise ValueError("need exactly 4 choices")
        if any(not c for c in cleaned):
            raise ValueError("empty choice")
        if len({c.lower() for c in cleaned}) != 4:
            raise ValueError("choices must be distinct")
        return cleaned

# the LLM's full reply for one chunk
class GeneratedBatch(BaseModel):
    questions: list[GeneratedQuestion]

# a stored question: the LLM output plus its origin for reproducibility
class Question(GeneratedQuestion):
    question_id: str
    chunk_id: str
    type: Literal["multiple_choice"] = "multiple_choice"
    setup: Literal["baseline", "chunked", "chunked_validated"]
    model: str
    prompt_version: str
    temperature: float
    validation: Optional[dict] = None # to be filled in by validator