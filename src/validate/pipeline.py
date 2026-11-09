import re

from src.eval.metrics import filter_reasons, quote_in_text
from src.llm import ask_json, get_model
from src.validate.prompts import (
    GROUND_SYSTEM, LEAK_SYSTEM, SOLVER_SYSTEM,
    build_ground_prompt, build_leak_prompt_v2, build_solver_prompt,
)
from src.validate.schemas import BlindSolve, GroundCheck, StemLeakV2

def _norm(s: str) -> str:
    s = s.replace("\u201c", '"').replace("\u201d", '"').replace("\u2019", "'")
    return re.sub(r"\s+", " ", s).strip().strip('"').lower()

def _run(prompt: str, schema, system: str):
    return ask_json(prompt, schema, model=get_model("validator"),
                    temperature=0, system=system, max_tokens=4000)

# "exact" = metrics.quote_in_text; "loose" = same words in order, ignoring punctuation; "none" = not found
def _quote_match(quote: str, chunk_text: str) -> str:
    if quote_in_text(quote, chunk_text):
        return "exact"
    q = " ".join(re.findall(r"[a-z0-9]+", _norm(quote)))
    t = " ".join(re.findall(r"[a-z0-9]+", _norm(chunk_text)))
    return "loose" if q and f" {q} " in f" {t} " else "none"

# q: a question dict (question, choices, answer, source_quote)
def check_question(q: dict, chunk_text: str, short_circuit: bool = True) -> dict:
    choices, key = q["choices"], q["answer"]
    failures, details = [], {}

    # 0. regex gates (mentions_source, distractor_echoes_stem)
    regex = filter_reasons(q)
    qm = _quote_match(q["source_quote"], chunk_text)
    details["quote_match"] = qm
    if qm == "none":
        regex.append("quote_not_found")
    details["regex"] = regex
    failures.extend(regex)
    if regex and short_circuit:
        return {"passed": False, "failures": failures, "details": details}
    
    # 1. grounding: does the quote support the key?
    try:
        g = _run(build_ground_prompt(q["source_quote"], q["question"], choices, key),
                 GroundCheck, GROUND_SYSTEM)
        details["ground"] = {"supported": g.supported, "reason": g.reason}
        if not g.supported:
            failures.append("not_grounded")
    except Exception as e:
        details["ground"] = {"error": f"{type(e).__name__}: {str(e)[:120]}"}
        failures.append("error_ground")

    # 2. blind solve: does a solver who can't see the key agree with it?
    try:
        s = _run(build_solver_prompt(chunk_text, q["question"], choices),
                 BlindSolve, SOLVER_SYSTEM)
        details["solve"] = {"best": s.best, "defensible": "".join(s.defensible),
                            "multi_defensible": len(s.defensible) > 1, "reason": s.reason}
        if s.best != key:
            failures.append("solver_disagrees")
    except Exception as e:
        details["solve"] = {"error": f"{type(e).__name__}: {str(e)[:120]}"}
        failures.append("error_solve")

    # 3. stem leak: counts only if the quoted evidence is really in the stem
    try:
        l = _run(build_leak_prompt_v2(q["question"], choices, key), StemLeakV2, LEAK_SYSTEM)
        ev = l.evidence.strip()
        real = l.leaks and ev.lower() != "none" and _norm(ev) in _norm(q["question"])
        details["leak"] = {"flagged": l.leaks, "evidence": ev,
                           "evidence_in_stem": real, "reason": l.reason}
        if real:
            failures.append("stem_leak")
    except Exception as e:
        details["leak"] = {"error": f"{type(e).__name__}: {str(e)[:120]}"}
        failures.append("error_leak")

    return {"passed": not failures, "failures": failures, "details": details}