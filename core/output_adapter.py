"""
Convert internal data structures to FormSubmission for export/autofill.

Pipeline: UIForm + answers dict + confidence dict → FormSubmission
"""

from datetime import datetime
from typing import Dict, Any
from core.output_schema import FormSubmission, FormMetadata, SubmissionContext, AnswerWithConfidence
from ui.models import UIForm, UIQuestion


def convert_to_submission(
    ui_form: UIForm,
    answers: Dict[str, Any],
    confidence: Dict[str, float],
    form_url: str,
    persona_name: str,
    persona_data: Dict[str, Any],
    generation_method: str = "gemini_api"
) -> FormSubmission:
    """
    Convert UI state to submission-ready FormSubmission.
    
    Args:
        ui_form: UIForm with questions
        answers: Dict[question_id] = answer_value
        confidence: Dict[question_id] = confidence_score
        form_url: Original form URL
        persona_name: Name of persona used
        persona_data: Full persona dict with style vectors
        generation_method: How answers were generated
    
    Returns:
        FormSubmission ready for export or Playwright mapping
    """
    
    # Build answer objects with confidence
    answer_list = []
    for question in ui_form.questions:
        q_id = question.id
        answer_value = answers.get(q_id)
        conf_score = confidence.get(q_id, 0.0)
        conf_level = question.confidence_level  # from UIQuestion adapter
        
        # Get form element selector hints
        form_element_id = q_id  # We use question ID as the selector hint
        # In real forms, this would be the actual HTML element ID
        
        answer_obj = AnswerWithConfidence(
            question_id=q_id,
            question_text=question.text,
            question_type=question.display_type,
            answer_value=answer_value,
            confidence_score=conf_score,
            confidence_level=conf_level,
            form_element_id=form_element_id,
            fallback_selector=f".goog-custom-input:has-text('{question.text[:30]}...')",
            google_form_id=question.google_form_id
        )
        answer_list.append(answer_obj)
    
    # Build form metadata
    form_meta = FormMetadata(
        url=form_url,
        title=ui_form.title,
        description="Form extracted and AI-answered via FormPilot",
        total_questions=len(ui_form.questions),
        extracted_at=datetime.now()
    )
    
    # Build generation context
    context = SubmissionContext(
        persona_name=persona_name,
        persona_data=persona_data,
        generation_method=generation_method,
        generated_at=datetime.now(),
        model_version="v1"
    )
    
    # Create and return submission
    return FormSubmission(
        form=form_meta,
        context=context,
        answers=answer_list,
        review_status="pending_review"
    )
