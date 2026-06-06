from typing import Dict, Any
from core.models import Form, Question
from .models import UIQuestion, UIForm


def confidence_to_level(confidence: float) -> str:
    """Convert numeric confidence (0.0-1.0) to UI level."""
    if confidence >= 0.8:
        return "high"
    elif confidence >= 0.5:
        return "medium"
    else:
        return "low"


def question_to_ui_question(q: Question) -> UIQuestion:
    """Convert a backend Question to a UI-friendly UIQuestion.
    
    Maps question types to appropriate input widgets.
    Confidence determines visual highlighting/warnings.
    """
    confidence_level = confidence_to_level(q.confidence)
    
    # Determine input widget type based on question type
    widget_type_map = {
        "likert": "radio_group",
        "scale": "radio_group",
        "radio": "radio_options",
        "multiple_choice": "radio_options",
        "checkbox": "checkbox_options",
        "paragraph": "text_area",
        "long_answer": "text_area",
        "short_answer": "text_entry",
    }
    
    input_widget = widget_type_map.get(q.type, "text_entry")
    
    # For likert/scale questions, use scale labels as options
    options = q.options
    if q.type in ("likert", "scale") and q.scale_labels:
        options = q.scale_labels
    
    # Validation rules
    validation_rules = {}
    if q.required:
        validation_rules["required"] = True
    if q.type in ("short_answer", "paragraph"):
        validation_rules["max_length"] = 2000
    if q.type in ("likert", "scale"):
        validation_rules["min"] = q.scale_min or 1
        validation_rules["max"] = q.scale_max or 5
    
    return UIQuestion(
        id=q.id,
        text=q.text,
        display_type=q.type,
        input_widget_type=input_widget,
        options=options,
        scale_labels=q.scale_labels,
        scale_min=q.scale_min,
        scale_max=q.scale_max,
        confidence=q.confidence,
        confidence_level=confidence_level,
        validation_rules=validation_rules,
        required=q.required,
        google_form_id=q.google_form_id,
    )


def form_to_ui_form(form: Form) -> UIForm:
    """Convert a backend Form to a UI-friendly UIForm."""
    ui_questions = [question_to_ui_question(q) for q in form.questions]
    return UIForm(
        title=form.title,
        url=form.url,
        questions=ui_questions,
    )
