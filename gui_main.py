#!/usr/bin/env python3
"""
FormPilot GUI Entrypoint

Loads a form, extracts questions, generates answers, and displays review interface.
"""

import sys
import os
import json
import logging
from typing import Dict, Any, Tuple

# Add parent directory to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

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
from core.persona import normalize_persona
from core.output_schema import FormSubmission
from core.output_adapter import convert_to_submission
from storage.database import init as db_init, save_form, save_response
from storage.cache import init_cache, get_cached_response, set_cached_response
from ui.adapter import form_to_ui_form
from ui.dashboard import ReviewDashboard


logger = logging.getLogger("formpilot")
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")


def load_persona_from_file(persona_name: str) -> dict:
    """Load persona from file."""
    paths = [
        f"personas/{persona_name.lower().replace(' ', '_')}.json",
        f"personas/{persona_name.lower()}.json",
        f"personas/average.json",
    ]
    
    for path in paths:
        if os.path.exists(path):
            try:
                with open(path, "r", encoding="utf-8") as f:
                    return json.load(f)
            except Exception:
                pass
    
    return {}


def process_form(url: str, persona_name: str = "Average CS Student") -> Tuple[Any, Dict[str, Any], Dict[str, float], Dict[str, Any]]:
    """Process a form: extract, classify, generate answers."""
    logger.info("Processing form: %s", url)
    
    # Extract
    form = extract_google_form(url)
    form = normalize_form(form)
    
    # Load persona and normalize
    raw_persona = load_persona_from_file(persona_name)
    persona = normalize_persona(raw_persona)
    
    # Initialize DB + cache
    conn = db_init()
    init_cache(conn)
    
    # Generate answers
    gem = GeminiService()
    prompt_text = build_prompt(form.questions, persona, instructions=None)
    cache_key = gem.compute_cache_key(form, persona, prompt_text)
    
    cached = get_cached_response(conn, cache_key)
    if cached:
        logger.info("Cache hit")
        answers = cached
    else:
        logger.info("Generating answers via GeminiService")
        try:
            answers = gem.generate_answers(form, persona, prompt_text)
        except Exception as e:
            logger.exception("GeminiService failed, falling back: %s", e)
            answers = fallback_generate(form, persona)
        set_cached_response(conn, cache_key, answers)
    
    # Validate and score
    issues = validate_answers(form, answers)
    confidence = score_confidence(form, answers)
    
    # Persist
    try:
        save_form(conn, form)
        save_response(conn, form.url, answers)
    except Exception as e:
        logger.exception("Failed to persist to DB: %s", e)
    
    return form, answers, confidence, persona


def export_submission_to_json(form: Any, answers: Dict[str, Any], confidence: Dict[str, float], 
                              url: str, persona_name: str, persona_data: Dict[str, Any],
                              output_dir: str = "./exports") -> str:
    """
    Convert answers to FormSubmission and save as JSON.
    
    Returns:
        Path to saved JSON file
    """
    # Create export directory if needed
    os.makedirs(output_dir, exist_ok=True)
    
    # Convert to UI form for the adapter
    ui_form = form_to_ui_form(form)
    
    # Convert to FormSubmission
    submission = convert_to_submission(
        ui_form=ui_form,
        answers=answers,
        confidence=confidence,
        form_url=url,
        persona_name=persona_name,
        persona_data=persona_data,
        generation_method="gemini_api"  # or "fallback_heuristic" if no API
    )
    
    # Generate filename from form title
    form_title = (form.title or "form").replace(" ", "_").lower()[:30]
    filename = f"{form_title}_answers_{int(__import__('time').time())}.json"
    filepath = os.path.join(output_dir, filename)
    
    # Save to disk
    submission.to_json_file(filepath)
    logger.info("Answers exported to: %s", filepath)
    
    return filepath


class GUIApp:
    """Main GUI application."""
    
    def __init__(self, url: str):
        self.url = url
        self.form = None
        self.answers = {}
        self.confidence = {}
        self.persona_name = "Average CS Student"
        self.dashboard = None
    
    def load_form(self, persona_name: str = "Average CS Student"):
        """Load and process form with given persona."""
        self.persona_name = persona_name
        self.form, self.answers, self.confidence, _ = process_form(self.url, persona_name)
    
    def show_dashboard(self):
        """Show the review dashboard."""
        if not self.form:
            logger.error("No form loaded")
            return
        
        # Convert to UI form
        ui_form = form_to_ui_form(self.form)
        
        # Close previous dashboard if exists
        if self.dashboard:
            self.dashboard.close()
        
        # Create and run dashboard
        self.dashboard = ReviewDashboard(
            ui_form=ui_form,
            answers=self.answers,
            on_save=self.on_save_answers,
            on_regenerate=self.on_regenerate_with_persona,
        )
        self.dashboard.run()
    
    def on_save_answers(self, answers: Dict[str, Any]):
        """Handle save event and export JSON."""
        logger.info("Saving answers...")
        self.answers = answers
        
        # Export to JSON
        try:
            raw_persona = load_persona_from_file(self.persona_name)
            export_path = export_submission_to_json(
                form=self.form,
                answers=answers,
                confidence=self.confidence,
                url=self.url,
                persona_name=self.persona_name,
                persona_data=raw_persona
            )
            logger.info("Answers exported to JSON: %s", export_path)
        except Exception as e:
            logger.exception("Failed to export JSON: %s", e)
    
    def on_regenerate_with_persona(self, persona_name: str):
        """Handle persona change + regeneration."""
        logger.info("Regenerating with persona: %s", persona_name)
        self.load_form(persona_name)
        self.show_dashboard()
    
    def export_current_answers(self) -> str:
        """Export current answers to JSON file."""
        if not self.form:
            logger.error("No form loaded")
            return None
        
        raw_persona = load_persona_from_file(self.persona_name)
        return export_submission_to_json(
            form=self.form,
            answers=self.answers,
            confidence=self.confidence,
            url=self.url,
            persona_name=self.persona_name,
            persona_data=raw_persona
        )


def main():
    if len(sys.argv) < 2:
        print("Usage: python gui_main.py <public_google_form_url>")
        return
    
    url = sys.argv[1]
    
    # Load and show
    app = GUIApp(url)
    app.load_form()
    app.show_dashboard()


if __name__ == '__main__':
    main()
