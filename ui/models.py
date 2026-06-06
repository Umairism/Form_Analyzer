from pydantic import BaseModel
from typing import List, Optional, Any, Dict


class UIQuestion(BaseModel):
    """UI-friendly question model. Decoupled from backend Question."""
    id: str
    text: str
    display_type: str  # "likert", "paragraph", "short_answer", "radio", "checkbox"
    input_widget_type: str  # "radio_group", "text_entry", "text_area", "radio_options", "checkbox_options"
    options: List[str] = []
    scale_labels: Optional[List[str]] = None
    scale_min: Optional[int] = None
    scale_max: Optional[int] = None
    confidence: float = 0.5
    confidence_level: str = "low"  # "low", "medium", "high"
    validation_rules: Dict[str, Any] = {}
    required: bool = False
    google_form_id: Optional[str] = None


class UIForm(BaseModel):
    """UI-friendly form model."""
    title: Optional[str] = None
    url: Optional[str] = None
    questions: List[UIQuestion] = []
