from typing import Dict


def validate_answers(form, answers) -> Dict[str, str]:
    issues = {}
    for q in form.questions:
        a = answers.get(q.id)
        if a is None or (isinstance(a, str) and a.strip() == ""):
            issues[q.id] = "empty"
        elif isinstance(a, list) and len(a) == 0:
            issues[q.id] = "empty"
        # character limit check (example)
        if isinstance(a, str) and len(a) > 2000:
            issues[q.id] = "too_long"
    return issues
