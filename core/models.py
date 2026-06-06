from pydantic import BaseModel
from typing import List, Optional

class Question(BaseModel):
    id: str
    text: str
    type: str  # radio, checkbox, likert, paragraph, short_answer, etc.
    options: List[str] = []
    required: bool = False
    confidence: float = 0.5  # confidence score from classifier
    # Scale metadata (for likert/scale questions)
    scale_min: Optional[int] = None
    scale_max: Optional[int] = None
    scale_labels: Optional[List[str]] = None  # e.g., ["Strongly Disagree", "Disagree", "Neutral", "Agree", "Strongly Agree"]
    google_form_id: Optional[str] = None      # Google Form internal ID (e.g. 1876687647)

class Form(BaseModel):
    title: Optional[str] = None
    url: Optional[str] = None
    questions: List[Question] = []
