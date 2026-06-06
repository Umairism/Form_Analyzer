"""
FormPilot Playwright Layer

Handles browser automation for form filling with:
- Stable selector strategies with fallbacks
- Retry logic with exponential backoff
- Pause-before-submit safety mechanism
- Detailed logging and reporting

This layer is independent of the backend pipeline.
It takes FormSubmission JSON and fills forms in a browser.
"""

from automation.selector_mapping import (
    QuestionSelector,
    build_selectors_for_form_html,
    PlaywrightSelectorStrategy,
)
from automation.autofill_engine import (
    PlaywrightAutofill,
    FillAttempt,
)

__all__ = [
    "QuestionSelector",
    "build_selectors_for_form_html",
    "PlaywrightSelectorStrategy",
    "PlaywrightAutofill",
    "FillAttempt",
]
