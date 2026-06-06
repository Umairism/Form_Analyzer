from .models import Form, Question
from .classifier import classify_question_with_confidence


def normalize_form(form: Form) -> Form:
    """Normalize form and question fields to a consistent internal shape.

    Uses the classifier to detect proper question types (likert, radio, etc.)
    and assigns scale metadata for survey questions.
    """
    for q in form.questions:
        if q.text:
            q.text = q.text.strip()
        else:
            q.text = ""

        # Classify the question
        best_type, confidence = classify_question_with_confidence(q.text, q.options)
        q.type = best_type
        q.confidence = confidence

        # ensure options list
        if q.options is None:
            q.options = []

        # Set scale metadata for likert/scale questions
        if best_type == "likert":
            # Default to 1-5 Likert scale
            q.scale_min = q.scale_min or 1
            q.scale_max = q.scale_max or 5
            q.scale_labels = q.scale_labels or [
                "Strongly Disagree",
                "Disagree",
                "Neutral",
                "Agree",
                "Strongly Agree"
            ]

    if form.title:
        form.title = form.title.strip()
    return form
