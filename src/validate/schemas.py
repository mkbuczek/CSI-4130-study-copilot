from typing import Literal
from pydantic import BaseModel

Letter = Literal["A", "B", "C", "D"]

# what the blind solver returns
class BlindSolve(BaseModel):
    reason: str # brief reasoning for qualitative analysis
    best: Letter # single best answer
    defensible: list[Letter] # every choice that could be defensible

# what the grounding check returns
class GroundCheck(BaseModel):
    reason: str # brief reasoning for qualitative analysis
    supported: bool # true if the quote directly supports the keyed answer

# what the stem-leak check v2 returns
class StemLeakV2(BaseModel):
    evidence: str # exact words from the question that point to the keyed answer, or "none"
    reason: str # brief reasoning for qualitative analysis
    leaks: bool # true only if evidence quotes specific words that give the answer away