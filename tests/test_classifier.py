import sys
import os

# Add parent directory to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core.classifier import classify_question_with_confidence


def test_classifier():
    """Test the classifier on various question types."""
    
    test_cases = [
        ("I fear others have more rewarding experiences than me.", [], "likert"),
        ("Teacher punctuality", [], "short_answer"),
        ("Name", [], "short_answer"),
        ("Email", [], "short_answer"),
        ("Gender", ["Male", "Female", "Other"], "radio"),
        ("Which of the following do you prefer?", ["Option A", "Option B", "Option C"], "radio"),
        ("Select all that apply", ["Item 1", "Item 2", "Item 3"], "checkbox"),
        ("Please describe your experience", [], "paragraph"),
        ("I had trouble sleeping", [], "likert"),
        ("I get worried when I find out my friends are having fun without me.", [], "likert"),
        ("To what extent do you agree?", [], "likert"),
        ("How often do you use social media?", [], "likert"),
    ]
    
    print("Testing classifier...\n")
    for text, options, expected in test_cases:
        detected_type, conf = classify_question_with_confidence(text, options)
        status = "✓" if detected_type == expected else "✗"
        print(f"{status} '{text[:50]}...' if len > 50 else text")
        print(f"   Expected: {expected}, Got: {detected_type}, Confidence: {conf:.2f}\n")


if __name__ == '__main__':
    test_classifier()
