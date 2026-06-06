import sys
import os

# Add parent directory to path so imports work from tests/
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core.models import Form, Question
from core.normalizer import normalize_form
from core.prompt import build_prompt
from core.gemini_service import GeminiService
from storage.database import init as db_init
from storage.cache import init_cache, get_cached_response, set_cached_response


def run_mock_e2e():
    # Build a simple in-memory form
    form = Form(title="Sample Form", url="http://example.local/form", questions=[
        Question(id="q1", text="Teacher punctuality", type="radio", options=["Excellent", "Good", "Poor"]),
        Question(id="q2", text="Comments", type="paragraph", options=[]),
    ])

    form = normalize_form(form)

    persona = {
        "name": "Average CS Student",
        "tone": "casual",
        "formality": 4,
        "positivity": 6,
        "criticalness": 5,
        "verbosity": "medium",
        "grammar_accuracy": 8,
        "certainty": 6,
    }

    # Create GeminiService but mock the network call
    gem = GeminiService(api_key="test", endpoint="http://mock")

    def mock_call(payload):
        # Simulate a Gemini-format response with candidates + content + parts
        return {
            "candidates": [
                {
                    "content": {
                        "parts": [
                            {
                                "text": '{"answers": {"q1": "Good", "q2": "The instructor explained concepts clearly."}}'
                            }
                        ]
                    }
                }
            ]
        }

    gem._call_api = mock_call

    prompt = build_prompt(form.questions, persona, instructions="Answer briefly in persona voice.")

    # Use an in-memory SQLite DB for cache
    conn = db_init(":memory:")
    init_cache(conn)

    cache_key = gem.compute_cache_key(form, persona, prompt)
    assert get_cached_response(conn, cache_key) is None

    answers = gem.generate_answers(form, persona, prompt)
    print("Generated answers:", answers)

    # Validate answers
    issues = gem._validate_answers(answers, form)
    print("Validation issues:", issues)
    assert issues == {}, f"Expected no validation issues, got: {issues}"

    set_cached_response(conn, cache_key, answers)
    cached = get_cached_response(conn, cache_key)
    assert cached == answers

    print("✓ E2E mock test passed: parsing, validation, cache store/hit all working.")


if __name__ == '__main__':
    run_mock_e2e()
