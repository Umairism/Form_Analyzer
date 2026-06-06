import sys
import json
import logging
from typing import Optional

# Load environment variables from .env file
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

from core.extractor import extract_google_form
from core.normalizer import normalize_form
from core.prompt import build_prompt
from core.gemini_service import GeminiService
from core.generator import generate_answers as fallback_generate
from core.validator import validate_answers
from core.confidence import score_confidence
from storage.database import init as db_init, save_form, save_response
from storage.cache import init_cache, get_cached_response, set_cached_response
from ui.adapter import form_to_ui_form
from core.output_adapter import convert_to_submission
import argparse
import asyncio


logger = logging.getLogger("formpilot")
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")


def load_persona(path: Optional[str] = None) -> dict:
    path = path or "personas/average.json"
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        logger.warning("Could not load persona %s, using default empty persona", path)
        return {}


async def run_autofill(submission, headless: bool):
    """Run Playwright autofill asynchronously."""
    from automation.autofill_engine import PlaywrightAutofill
    autofill = PlaywrightAutofill(headless=headless)
    
    print(f"\nLaunching browser to autofill form at: {submission.form.url}")
    opened = await autofill.open_form(submission.form.url)
    if not opened:
        logger.error("Could not open form in browser.")
        return
        
    result = await autofill.fill_form(submission)
    print(result["pause_message"])
    
    print("\n[PAUSED] Please review the filled answers in the browser window.")
    input("Press Enter to close browser and exit...")
    
    # Export fill report
    report_path = "tests/autofill_report.json"
    autofill.export_fill_report(report_path)
    print(f"✓ Autofill report saved to: {report_path}")
    
    await autofill.close()


def main():
    parser = argparse.ArgumentParser(description="FormPilot AI - Google Forms AI Processor & Autofiller.")
    parser.add_argument("url", help="Public Google Form URL")
    parser.add_argument("--persona", default="personas/average.json", help="Path to persona JSON config (default: personas/average.json)")
    parser.add_argument("--autofill", action="store_true", help="Launch Playwright browser and autofill generated answers")
    parser.add_argument("--headless", action="store_true", help="Run browser in headless mode (default: False)")
    
    args = parser.parse_args()
    
    url = args.url
    persona_path = args.persona

    logger.info("Fetching and extracting form: %s", url)
    form = extract_google_form(url)
    form = normalize_form(form)

    persona = load_persona(persona_path)

    # Initialize DB + cache
    conn = db_init()
    init_cache(conn)

    gem = GeminiService()
    prompt_text = build_prompt(form.questions, persona, instructions=None)
    cache_key = gem.compute_cache_key(form, persona, prompt_text)

    generation_method = "gemini_api"
    cached = get_cached_response(conn, cache_key)
    if cached:
        logger.info("Cache hit for %s", cache_key)
        answers = cached
    else:
        logger.info("Cache miss for %s. Generating answers via GeminiService", cache_key)
        try:
            answers = gem.generate_answers(form, persona, prompt_text)
        except Exception as e:
            logger.exception("GeminiService failed, falling back to local generator: %s", e)
            answers = fallback_generate(form, persona)
            generation_method = "fallback_heuristic"
        set_cached_response(conn, cache_key, answers)
        logger.info("Stored cache for %s", cache_key)

    issues = validate_answers(form, answers)
    conf = score_confidence(form, answers)

    # persist form and response
    try:
        save_form(conn, form)
    except Exception:
        logger.exception("Failed to save form to DB")
    try:
        save_response(conn, form.url, answers)
    except Exception:
        logger.exception("Failed to save response to DB")

    output = {"form": form.model_dump(), "answers": answers, "issues": issues, "confidence": conf}
    print(json.dumps(output, indent=2, ensure_ascii=False))

    if args.autofill:
        # Convert to FormSubmission for Playwright autofill
        ui_form = form_to_ui_form(form)
        submission = convert_to_submission(
            ui_form=ui_form,
            answers=answers,
            confidence=conf,
            form_url=url,
            persona_name=persona.get("name", "Average CS Student"),
            persona_data=persona,
            generation_method=generation_method
        )
        asyncio.run(run_autofill(submission, args.headless))


if __name__ == '__main__':
    main()
