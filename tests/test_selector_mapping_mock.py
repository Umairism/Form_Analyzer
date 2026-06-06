import asyncio
import os
import sys
from datetime import datetime

# Add parent directory to path so imports work
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core.output_schema import FormSubmission, FormMetadata, SubmissionContext, AnswerWithConfidence
from automation.autofill_engine import PlaywrightAutofill


async def run_mock_test():
    # 1. Define mock questions matching elements in tests/mock_form.html
    answers_list = [
        AnswerWithConfidence(
            question_id="q1",
            question_text="Full Name",
            question_type="short_answer",
            answer_value="Jane Doe",
            confidence_score=0.95,
            confidence_level="high"
        ),
        AnswerWithConfidence(
            question_id="q2",
            question_text="Email Address",
            question_type="short_answer",
            answer_value="jane@example.com",
            confidence_score=0.92,
            confidence_level="high"
        ),
        AnswerWithConfidence(
            question_id="q3",
            question_text="Please describe your experience",
            question_type="paragraph",
            answer_value="FormPilot mock form filling is working perfectly!",
            confidence_score=0.88,
            confidence_level="high"
        ),
        AnswerWithConfidence(
            question_id="q4",
            question_text="How did you hear about us?",
            question_type="radio",
            answer_value="Social Media",
            confidence_score=0.90,
            confidence_level="high"
        ),
        AnswerWithConfidence(
            question_id="q5",
            question_text="Which features do you use?",
            question_type="checkbox",
            answer_value=["Dashboard", "Autofill"],
            confidence_score=0.85,
            confidence_level="high"
        ),
        AnswerWithConfidence(
            question_id="q6",
            question_text="Rate the responsiveness of the interface",
            question_type="likert",
            answer_value="4",
            confidence_score=0.87,
            confidence_level="high"
        )
    ]

    # Convert tests/mock_form.html path to file URL
    html_path = os.path.abspath(os.path.join(os.path.dirname(__file__), "mock_form.html"))
    form_url = f"file:///{html_path.replace(os.sep, '/')}"

    form_meta = FormMetadata(
        url=form_url,
        title="Mock Form Testing",
        total_questions=len(answers_list),
        extracted_at=datetime.now()
    )

    context = SubmissionContext(
        persona_name="Tester",
        persona_data={},
        generation_method="fallback_heuristic",
        generated_at=datetime.now()
    )

    submission = FormSubmission(
        form=form_meta,
        context=context,
        answers=answers_list
    )

    # 2. Initialize Autofill Engine (showing browser window)
    autofill = PlaywrightAutofill(headless=False, timeout_ms=5000)
    
    print(f"Opening local mock form at: {form_url}")
    opened = await autofill.open_form(form_url)
    if not opened:
        print("Error: Could not open mock form.")
        sys.exit(1)
        
    print("Form opened. Filling inputs...")
    result = await autofill.fill_form(submission)
    
    # Print the fill results
    print(result["pause_message"])
    
    # 3. Assert and verify values on the live DOM
    page = autofill.page
    
    # Assert Textbox inputs
    fullname_val = await page.input_value("#input-fullname")
    assert fullname_val == "Jane Doe", f"Full name mismatch: got {fullname_val}"
    
    email_val = await page.input_value("#input-email")
    assert email_val == "jane@example.com", f"Email mismatch: got {email_val}"
    
    desc_val = await page.input_value("#text-experience")
    assert desc_val == "FormPilot mock form filling is working perfectly!", f"Description mismatch: got {desc_val}"
    
    # Assert Radio choice
    radio_checked = await page.is_checked("#hear-social")
    assert radio_checked, "Expected 'Social Media' radio option to be selected"
    
    # Assert Checkboxes
    dashboard_checked = await page.is_checked("#feature-dashboard")
    autofill_checked = await page.is_checked("#feature-autofill")
    export_checked = await page.is_checked("#feature-export")
    assert dashboard_checked, "Expected 'Dashboard' checkbox to be selected"
    assert autofill_checked, "Expected 'Autofill' checkbox to be selected"
    assert not export_checked, "Expected 'Export' checkbox to remain unselected"
    
    # Assert Likert rating
    rate4_checked = await page.is_checked("#rate-4")
    assert rate4_checked, "Expected rating '4' to be selected"
    
    print("\n✓ Verification successful! All DOM inputs have correct values.")
    
    # Export fill report
    autofill.export_fill_report("tests/autofill_report.json")
    print("✓ Fill report saved to tests/autofill_report.json")
    
    # Pause to allow visual confirmation
    print("\n[PAUSED] Browser will stay open for 3 seconds for visual review...")
    await asyncio.sleep(3)
    
    await autofill.close()
    print("Test finished successfully.")


if __name__ == "__main__":
    asyncio.run(run_mock_test())
