import re
from typing import Dict, Tuple


# Likert-scale detection patterns
LIKERT_PATTERNS = [
    r"\bagree\b",
    r"\bdisagree\b",
    r"\bstrongly\b",
    r"\bcompletely\b",
    r"\bpartially\b",
    r"\bmoderately\b",
    r"\bsomewhat\b",
    r"\bhow often\b",
    r"\bhow frequently\b",
    r"\bfrequency\b",
    r"\bto what extent\b",
    r"\brate\b",
    r"\b(I feel|I believe|I think)\b",
    r"\b(fear|worry|anxious|bother|trouble)\b",
    r"\b(important|matters|bothers|interfere)\b",
]

# Multiple-choice patterns (radio / dropdown)
RADIO_PATTERNS = [
    r"\bchoose one\b",
    r"\bselect one\b",
    r"\bwhich of\b",
    r"\bpick one\b",
]

# Checkbox patterns
CHECKBOX_PATTERNS = [
    r"\bselect all\b",
    r"\bchoose all\b",
    r"\ball that apply\b",
    r"\bmultiple\b",
]

# Paragraph patterns
PARAGRAPH_PATTERNS = [
    r"\bexplain\b",
    r"\bdescribe\b",
    r"\bcomments?\b",
    r"\badditional thoughts\b",
    r"\belaborate\b",
    r"\bfeedback\b",
]


def score_likert(text: str, options: list) -> float:
    """Score how likely this is a Likert/scale question."""
    score = 0.0
    text_lower = text.lower()
    
    # Pattern matches (high weight)
    for pattern in LIKERT_PATTERNS:
        if re.search(pattern, text_lower, re.IGNORECASE):
            score += 0.35
    
    # No options (scales don't usually have predefined options)
    if not options:
        score += 0.05
    
    # Opinion/sentiment language
    sentiment_words = [
        "feel", "believe", "think", "agree", "disagree",
        "worried", "anxious", "afraid", "concerned", "matter",
        "important", "bother", "trouble", "interfere"
    ]
    for word in sentiment_words:
        if word in text_lower:
            score += 0.15
    
    # First-person language (psychological surveys) - high weight
    if re.search(r"\bI\s+(feel|am|have|get|become)", text_lower):
        score += 0.25
    
    # Clamp to [0, 1]
    return min(1.0, score)


def score_radio(text: str, options: list) -> float:
    """Score how likely this is a multiple-choice (radio) question."""
    score = 0.0
    text_lower = text.lower()
    
    if not options:
        return 0.0
    
    # Base score for having options
    score += 0.3
    
    # Pattern matches
    for pattern in RADIO_PATTERNS:
        if re.search(pattern, text_lower, re.IGNORECASE):
            score += 0.3
    
    # Number of options (typical MCQ range)
    if 2 <= len(options) <= 5:
        score += 0.2
    elif len(options) > 5:
        score += 0.1  # might be dropdown
    
    # Simple, direct questions (not sentiment-heavy)
    if not re.search(r"(feel|believe|worry|anxious|fear)", text_lower):
        score += 0.1
    
    return min(1.0, score)


def score_checkbox(text: str, options: list) -> float:
    """Score how likely this is a checkbox (multiple select) question."""
    score = 0.0
    text_lower = text.lower()
    
    if not options:
        return 0.0
    
    # Base score for having options
    score += 0.2
    
    # Pattern matches
    for pattern in CHECKBOX_PATTERNS:
        if re.search(pattern, text_lower, re.IGNORECASE):
            score += 0.4
    
    # Many options suggest checkboxes
    if len(options) > 5:
        score += 0.2
    
    return min(1.0, score)


def score_paragraph(text: str, options: list) -> float:
    """Score how likely this is a paragraph/long-answer question."""
    score = 0.0
    text_lower = text.lower()
    
    if options:
        return 0.0  # paragraphs don't have predefined options
    
    # Pattern matches
    for pattern in PARAGRAPH_PATTERNS:
        if re.search(pattern, text_lower, re.IGNORECASE):
            score += 0.3
    
    # Question length and complexity
    if len(text) > 50:
        score += 0.1
    
    # Words like "describe", "comment", "feedback"
    if re.search(r"\b(describe|comment|explain|feedback|thoughts?)\b", text_lower):
        score += 0.2
    
    return min(1.0, score)


def score_short_answer(text: str, options: list) -> float:
    """Score how likely this is a short-answer question."""
    score = 0.0
    text_lower = text.lower()
    
    if options:
        return 0.0  # short answers don't have predefined options
    
    # Base score (but don't let it dominate opinion/frequency questions)
    score += 0.1
    
    # Questions with simple, factual language
    if re.search(r"^(what|where|when|who|which|why|name|email|phone|address|age|birth|year)", text_lower):
        score += 0.4
    
    # Short question length (but frequency/opinion questions are often short too)
    if len(text) < 20:
        score += 0.1
    
    return min(1.0, score)


def classify_question(text: str, options: list = None) -> Tuple[str, Dict[str, float]]:
    """Classify a question by scoring all types and returning the highest.
    
    Returns:
        (best_type, scores_dict)
    """
    options = options or []
    
    scores = {
        "likert": score_likert(text, options),
        "scale": score_likert(text, options),  # scale and likert are synonymous
        "radio": score_radio(text, options),
        "multiple_choice": score_radio(text, options),
        "checkbox": score_checkbox(text, options),
        "paragraph": score_paragraph(text, options),
        "long_answer": score_paragraph(text, options),
        "short_answer": score_short_answer(text, options),
    }
    
    # Find best match
    best_type = max(scores, key=scores.get)
    
    # Normalize synonyms to canonical names
    if best_type == "scale":
        best_type = "likert"
    elif best_type == "long_answer":
        best_type = "paragraph"
    elif best_type == "multiple_choice":
        best_type = "radio"
    
    return best_type, scores


def classify_question_with_confidence(text: str, options: list = None) -> Tuple[str, float]:
    """Classify and return (type, confidence_score)."""
    qtype, scores = classify_question(text, options)
    confidence = scores.get(qtype, 0.5)
    return qtype, confidence
