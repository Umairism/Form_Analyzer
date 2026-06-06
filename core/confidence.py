from typing import Dict


def score_confidence(form, answers) -> Dict[str, float]:
    scores = {}
    for q in form.questions:
        base = 0.7
        a = answers.get(q.id)
        if q.options:
            match = False
            if isinstance(a, list):
                match = all(x in q.options for x in a)
            elif isinstance(a, str):
                match = a in q.options
            scores[q.id] = 0.95 if match else 0.6
        else:
            # short answers: use length heuristics
            if isinstance(a, str) and len(a) > 20:
                scores[q.id] = 0.85
            else:
                scores[q.id] = 0.6
    return scores
