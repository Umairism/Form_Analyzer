"""
Output schema for form answers with Playwright mapping metadata.

This is the final submission format that includes:
- Full question context (ID, text, type)
- User answers
- Confidence scores
- Selector hints for Playwright automation
- Form metadata (URL, title, persona used)
"""

from pydantic import BaseModel
from typing import List, Dict, Optional, Any, Literal
from datetime import datetime


class AnswerWithConfidence(BaseModel):
    """A single answer with confidence and metadata."""
    question_id: str
    question_text: str
    question_type: Literal["likert", "radio", "checkbox", "paragraph", "short_answer"]
    answer_value: Any  # str for short/paragraph, int/str for radio/likert, List[str] for checkbox
    confidence_score: float  # 0.0-1.0
    confidence_level: Literal["low", "medium", "high"]
    
    # Selector hints for Playwright mapping (question element ID or fallback selector)
    form_element_id: Optional[str] = None  # e.g., "questionId_1_text"
    fallback_selector: Optional[str] = None  # e.g., ".question-text:has-text('...')"
    google_form_id: Optional[str] = None


class FormMetadata(BaseModel):
    """Original form information."""
    url: str
    title: Optional[str] = None
    description: Optional[str] = None
    total_questions: int
    extracted_at: datetime


class SubmissionContext(BaseModel):
    """Context about who/how answers were generated."""
    persona_name: str
    persona_data: Dict[str, Any]  # Full persona with style vectors
    generation_method: Literal["gemini_api", "fallback_heuristic", "user_manual"]
    generated_at: datetime
    model_version: str = "v1"


class FormSubmission(BaseModel):
    """Complete submission package ready for autofill or manual review."""
    form: FormMetadata
    context: SubmissionContext
    answers: List[AnswerWithConfidence]
    
    # Optional review/override status
    review_status: Literal["pending_review", "approved", "partial_edits", "rejected"] = "pending_review"
    reviewer_notes: Optional[str] = None
    edits_made: Dict[str, Any] = {}  # Track which questions were edited by user
    
    class Config:
        json_encoders = {
            datetime: lambda v: v.isoformat()
        }
    
    def to_playwright_format(self) -> Dict[str, Any]:
        """Convert to format optimized for Playwright autofill."""
        return {
            "form_url": self.form.url,
            "answers_by_id": {
                ans.question_id: {
                    "value": ans.answer_value,
                    "selector_hint": ans.form_element_id or ans.fallback_selector,
                    "type": ans.question_type,
                    "confidence": ans.confidence_score
                }
                for ans in self.answers
            },
            "metadata": {
                "generated_at": self.context.generated_at.isoformat(),
                "persona": self.context.persona_name,
                "review_status": self.review_status,
            }
        }
    
    def to_json_file(self, filepath: str):
        """Save to JSON file with human-readable formatting."""
        import json
        with open(filepath, 'w') as f:
            json.dump(self.model_dump(mode='json'), f, indent=2, default=str)
    
    @classmethod
    def from_json_file(cls, filepath: str) -> "FormSubmission":
        """Load from JSON file."""
        import json
        with open(filepath, 'r') as f:
            data = json.load(f)
        return cls(**data)
