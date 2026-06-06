import os
from typing import Dict
from .models import Form


def generate_answers(form: Form, persona: dict = None) -> Dict[str, object]:
    """Generate answers for a Form. If a Gemini/LLM client is available,
    this function can be extended to call the API. Currently uses simple
    heuristics so the app works offline by default.
    """
    answers = {}
    for q in form.questions:
        if q.type in ("radio", "dropdown"):
            ans = q.options[0] if q.options else ""
        elif q.type in ("checkbox",):
            ans = [q.options[0]] if q.options else []
        elif q.type in ("scale", "linear_scale"):
            ans = 4
        elif q.type in ("paragraph", "long_answer"):
            ans = "The instructor covered the material well and explanations were clear."
        else:
            ans = "No comment"
        answers[q.id] = ans
    return answers
