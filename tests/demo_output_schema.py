#!/usr/bin/env python3
"""
Demo: Export form answers to JSON with Playwright-ready metadata.

Shows what the final output looks like before sending to autofill.
"""

import sys
import os
import json
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core.models import Form, Question
from core.output_schema import FormSubmission
from core.output_adapter import convert_to_submission
from ui.adapter import form_to_ui_form
from ui.models import UIForm


def demo_output_schema():
    """Show example FormSubmission JSON."""
    
    # Create a sample form
    form = Form(
        url="https://docs.google.com/forms/d/e/test",
        title="Customer Satisfaction Survey",
        questions=[
            Question(
                id="q1",
                text="How satisfied are you?",
                type="likert",
                options=["Strongly Disagree", "Disagree", "Neutral", "Agree", "Strongly Agree"],
                required=True,
                confidence=0.85,
                scale_min=1,
                scale_max=5,
                scale_labels=["Strongly Disagree", "Disagree", "Neutral", "Agree", "Strongly Agree"]
            ),
            Question(
                id="q2",
                text="What's your name?",
                type="short_answer",
                options=[],
                required=False,
                confidence=0.92
            ),
            Question(
                id="q3",
                text="Please describe your experience",
                type="paragraph",
                options=[],
                required=False,
                confidence=0.70
            ),
        ]
    )
    
    # Sample answers
    answers = {
        "q1": "Agree",  # user selected the "Agree" option
        "q2": "John Doe",
        "q3": "Overall good experience, but could improve support."
    }
    
    confidence = {
        "q1": 0.85,
        "q2": 0.92,
        "q3": 0.70
    }
    
    persona_data = {
        "name": "Average CS Student",
        "tone": "casual",
        "formality": 4,
        "positivity": 6,
        "criticalness": 5
    }
    
    # Convert to UI form (what dashboard sees)
    ui_form = form_to_ui_form(form)
    
    # Convert to FormSubmission (what gets exported)
    submission = convert_to_submission(
        ui_form=ui_form,
        answers=answers,
        confidence=confidence,
        form_url=form.url,
        persona_name="Average CS Student",
        persona_data=persona_data,
        generation_method="fallback_heuristic"
    )
    
    print("=" * 80)
    print("FORM SUBMISSION STRUCTURE")
    print("=" * 80)
    
    # Show the JSON
    json_str = json.dumps(submission.model_dump(mode='json'), indent=2, default=str)
    print(json_str)
    
    print("\n" + "=" * 80)
    print("PLAYWRIGHT-READY FORMAT")
    print("=" * 80)
    
    # Show Playwright format
    playwright_format = submission.to_playwright_format()
    print(json.dumps(playwright_format, indent=2))
    
    print("\n" + "=" * 80)
    print("KEY INSIGHTS")
    print("=" * 80)
    print(f"""
✓ Each answer includes:
  - question_id (stable reference to form element)
  - answer_value (what Playwright will fill in)
  - confidence_score (user should verify low-confidence answers)
  - form_element_id + fallback_selector (Playwright tries both for robustness)

✓ Form metadata preserved:
  - Original URL (for re-opening form)
  - Title + description
  - Generated timestamp and persona used

✓ Ready for Playwright:
  - to_playwright_format() returns optimized structure
  - Selectors pre-computed (element ID first, fallback selector second)
  - Confidence helps Playwright decide retry strategy

✓ Track edits:
  - review_status: pending_review → approved → partial_edits → rejected
  - edits_made: Dict of which questions user changed after AI generation
    """)


if __name__ == "__main__":
    demo_output_schema()
