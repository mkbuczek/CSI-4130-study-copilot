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