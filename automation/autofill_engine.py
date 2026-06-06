"""
Playwright autofill engine with smart selector fallbacks and pause-before-submit.

CRITICAL: Never auto-submit. Always pause and show user what will be sent.
"""

from typing import Dict, Any, Optional, List
from dataclasses import dataclass
import logging
from datetime import datetime
import asyncio

try:
    from playwright.async_api import async_playwright, Page, Browser
except ImportError:
    Browser = None
    Page = None

from core.output_schema import FormSubmission


logger = logging.getLogger("formpilot.autofill")


@dataclass
class FillAttempt:
    """Record of attempting to fill a question."""
    question_id: str
    question_type: str
    value: Any
    attempted_selectors: List[str]
    selected_selector: Optional[str]
    success: bool
    error_message: Optional[str] = None
    timestamp: datetime = None
    
    def __post_init__(self):
        if self.timestamp is None:
            self.timestamp = datetime.now()


class PlaywrightAutofill:
    """
    Handles browser automation with robustness:
    - Multiple selector strategies
    - Dynamic selector mapping based on live DOM
    - Detailed logging of what worked
    - PAUSE before submit
    """
    
    def __init__(self, headless: bool = False, timeout_ms: int = 30000):
        """
        Initialize autofill engine.
        
        Args:
            headless: Run browser hidden (False = show browser)
            timeout_ms: Timeout for each operation in milliseconds
        """
        if not Browser:
            raise ImportError("Playwright not installed. Install with: pip install playwright")
        
        self.headless = headless
        self.timeout_ms = timeout_ms
        self.playwright = None
        self.browser: Optional[Browser] = None
        self.page: Optional[Page] = None
        self.fill_attempts: List[FillAttempt] = []
        self.submission: Optional[FormSubmission] = None
        self.selector_map = {}
    
    async def open_form(self, form_url: str) -> bool:
        """
        Open form in browser.
        
        Returns:
            True if successful
        """
        try:
            self.playwright = await async_playwright().start()
            self.browser = await self.playwright.chromium.launch(headless=self.headless)
            self.page = await self.browser.new_page()
            
            logger.info(f"Navigating to {form_url}")
            await self.page.goto(form_url, wait_until="networkidle")
            
            # Wait for form to load (flexible selector to support Google Forms and generic HTML forms)
            await self.page.wait_for_selector("div[role='listitem'], form, input, textarea", timeout=self.timeout_ms)
            logger.info("Form loaded successfully")
            
            return True
        except Exception as e:
            logger.error(f"Failed to open form: {e}")
            await self.close()
            return False
    
    async def fill_form(self, submission: FormSubmission) -> Dict[str, Any]:
        """
        Fill form with answers from submission, supporting multi-page pagination.
        
        Returns:
            Dict with fill_attempts, summary, and pause_before_submit message
        """
        import asyncio
        self.submission = submission
        self.fill_attempts = []
        
        logger.info(f"Starting to fill form: {submission.form.url}")
        
        # We will loop filling pages until all questions are filled,
        # or we cannot proceed further.
        unfilled_answers = list(submission.answers)
        max_pages = 10
        page_index = 0
        
        while unfilled_answers and page_index < max_pages:
            page_index += 1
            logger.info(f"--- Processing Form Page {page_index} (Remaining: {len(unfilled_answers)}) ---")
            
            # Dynamically build selectors from the live page HTML
            try:
                html_content = await self.page.content()
                from automation.selector_mapping import build_selectors_for_form_html
                self.selector_map = build_selectors_for_form_html(html_content, unfilled_answers)
                logger.info(f"Mapped {len(self.selector_map)} question selectors from live HTML")
            except Exception as e:
                logger.error(f"Failed to compute selector map from live HTML: {e}")
                self.selector_map = {}
            
            # Identify questions present on the current page (those with label/proximity matches)
            present_answers = []
            future_answers = []
            
            for answer in unfilled_answers:
                sel_obj = self.selector_map.get(answer.question_id)
                if sel_obj and (sel_obj.label_selector or sel_obj.proximity_selector):
                    present_answers.append(answer)
                else:
                    future_answers.append(answer)
            
            # If no questions matched with label/proximity, check if we can click "Next"
            if not present_answers:
                next_clicked = await self._click_next_button()
                if next_clicked:
                    continue
                else:
                    # No Next button found, we must be on the final page. Fill remaining using heuristics.
                    logger.info("No 'Next' button found. Filling remaining questions using heuristic fallbacks.")
                    present_answers = unfilled_answers
                    future_answers = []
            
            # Fill the present questions
            for answer in present_answers:
                await self._fill_question(answer)
                
            unfilled_answers = future_answers
            
            # If we still have questions, click Next to navigate
            if unfilled_answers:
                next_clicked = await self._click_next_button()
                if not next_clicked:
                    logger.warning("Remaining questions exist, but 'Next' button was not found or clickable. Stopping.")
                    break
        
        # Return summary before submit
        summary = self._generate_summary()
        return {
            "fill_attempts": self.fill_attempts,
            "summary": summary,
            "ready_for_submit": all(att.success for att in self.fill_attempts),
            "pause_message": self._generate_pause_message(summary)
        }
        
    async def _click_next_button(self) -> bool:
        """Find and click the 'Next' button in a multi-page form."""
        next_selectors = [
            "div[role='button'] >> text='Next'",
            "span:has-text('Next')",
            "button:has-text('Next')",
            "text='Next'",
            "div[role='button'][aria-label*='Next']",
        ]
        
        for selector in next_selectors:
            try:
                locator = self.page.locator(selector)
                if await locator.count() > 0 and await locator.first.is_visible():
                    logger.info(f"Found 'Next' button with selector: {selector}. Clicking...")
                    try:
                        await locator.first.click(timeout=2000)
                    except Exception as click_err:
                        logger.warning(f"Standard click failed, attempting JS click: {click_err}")
                        await locator.first.evaluate("el => el.click()")
                    # Wait for transition animation (Google Forms does ajax DOM pagination without reload)
                    await asyncio.sleep(2.0)
                    return True
            except Exception as e:
                logger.debug(f"Next button selector {selector} failed: {e}")
                continue
        return False
    
    async def _fill_question(self, answer):
        """Fill a single question with retry logic."""
        q_id = answer.question_id
        q_type = answer.question_type
        value = answer.answer_value
        
        # Get selector strategies computed from live DOM
        selector_obj = self.selector_map.get(q_id)
        
        # Build priority queue of selectors to try
        selectors_to_try = []
        if selector_obj:
            for sel, strategy_name in selector_obj.get_selectors_in_order():
                selectors_to_try.append((sel, strategy_name))
        
        # Legacy fallbacks if not mapped
        if not selectors_to_try:
            if answer.form_element_id:
                selectors_to_try.append((answer.form_element_id, "legacy_id"))
            if answer.fallback_selector:
                selectors_to_try.append((answer.fallback_selector, "legacy_fallback"))
            selectors_to_try.append((f"[aria-label*='{answer.question_text[:30]}']", "legacy_aria"))
            
        attempt = FillAttempt(
            question_id=q_id,
            question_type=q_type,
            value=value,
            attempted_selectors=[s[0] for s in selectors_to_try if s[0]],
            selected_selector=None,
            success=False
        )
        
        for selector, strategy in selectors_to_try:
            if not selector:
                continue
            try:
                await self._fill_with_selector(selector, value, q_type)
                attempt.selected_selector = selector
                attempt.success = True
                logger.info(f"✓ Filled {q_id} using {strategy} selector: {selector}")
                break
            except Exception as e:
                logger.warning(f"✗ Failed to fill {q_id} using {strategy} selector {selector}: {e}")
                attempt.error_message = str(e)
                continue
        
        self.fill_attempts.append(attempt)
    
    async def _fill_with_selector(self, selector: str, value: Any, question_type: str):
        """Fill a single question element using Playwright."""
        is_gform = "data-params" in selector or "role=" in selector or "Qr7Oae" in selector or "geS5n" in selector
        
        # For short answer or paragraph text inputs
        if question_type in ["short_answer", "paragraph"]:
            if is_gform:
                # Find input or textarea inside the Google Form container
                target_sel = f"{selector} input, {selector} textarea"
                await self.page.click(target_sel, timeout=2000)
                await self.page.fill(target_sel, str(value), timeout=2000)
            else:
                await self.page.click(selector, timeout=2000)
                await self.page.fill(selector, str(value), timeout=2000)
        
        # For multiple choice (radio buttons) or Likert scale rows
        elif question_type in ["radio", "likert"]:
            if is_gform:
                option_selectors = [
                    f"{selector} div[role='radio'][data-value='{value}']",
                    f"{selector} div[role='radio'][aria-label='{value}']",
                    f"{selector} div[role='radio'][aria-label*='{value}']",
                    f"{selector} div[role='radio']:has-text('{value}')",
                    f"{selector} label:has-text('{value}')",
                    f"{selector} span:has-text('{value}')"
                ]
                # If value is a digit, we can also try index-based selection inside the container
                if str(value).isdigit():
                    idx = int(value) - 1
                    option_selectors.append(f"{selector} div[role='radio'] >> nth={idx}")
                
                success = False
                for opt_sel in option_selectors:
                    try:
                        locator = self.page.locator(opt_sel)
                        if await locator.count() > 0:
                            await locator.first.click(timeout=2000)
                            success = True
                            break
                    except Exception:
                        continue
                if not success:
                    raise ValueError(f"Could not find radio option '{value}' within {selector}")
            else:
                try:
                    # Try clicking f"{selector}[value='{value}']" first
                    if "[value=" not in selector:
                        radio_selector = f"{selector}[value='{value}']"
                        await self.page.click(radio_selector, timeout=2000)
                    else:
                        await self.page.click(selector, timeout=2000)
                except Exception:
                    # Fallback to direct click
                    await self.page.click(selector, timeout=2000)
        
        # For multi-select checkbox grids or groups
        elif question_type == "checkbox":
            vals = value if isinstance(value, list) else [value]
            for val in vals:
                if is_gform:
                    option_selectors = [
                        f"{selector} div[role='checkbox'][data-value='{val}']",
                        f"{selector} div[role='checkbox'][aria-label='{val}']",
                        f"{selector} div[role='checkbox'][aria-label*='{val}']",
                        f"{selector} div[role='checkbox']:has-text('{val}')",
                        f"{selector} label:has-text('{val}')",
                        f"{selector} span:has-text('{val}')"
                    ]
                    success = False
                    for opt_sel in option_selectors:
                        try:
                            locator = self.page.locator(opt_sel)
                            if await locator.count() > 0:
                                aria_checked = await locator.first.get_attribute("aria-checked")
                                if aria_checked != "true":
                                    await locator.first.click(timeout=2000)
                                success = True
                                break
                        except Exception:
                            continue
                    if not success:
                        raise ValueError(f"Could not find checkbox option '{val}' within {selector}")
                else:
                    try:
                        if "[value=" not in selector:
                            checkbox_selector = f"{selector}[value='{val}']"
                            await self.page.click(checkbox_selector, timeout=2000)
                        else:
                            await self.page.click(selector, timeout=2000)
                    except Exception:
                        await self.page.click(selector, timeout=2000)
        
        # For select boxes
        elif question_type == "dropdown":
            await self.page.select_option(selector, str(value), timeout=2000)
    
    def _generate_summary(self) -> Dict[str, Any]:
        """Generate summary of what was filled."""
        total = len(self.fill_attempts)
        successful = sum(1 for att in self.fill_attempts if att.success)
        failed = total - successful
        
        return {
            "total_questions": total,
            "successfully_filled": successful,
            "failed": failed,
            "success_rate": successful / total if total > 0 else 0.0,
            "filled_answers": [
                {
                    "question_id": att.question_id,
                    "value": att.value,
                    "success": att.success
                }
                for att in self.fill_attempts
            ]
        }
    
    def _generate_pause_message(self, summary: Dict[str, Any]) -> str:
        """
        Generate message to show user before submitting.
        
        CRITICAL: This is the safety check. User must review and approve.
        """
        success_rate = summary["success_rate"]
        
        if success_rate == 1.0:
            color = "🟢"
            confidence_msg = "All questions successfully filled!"
        elif success_rate >= 0.8:
            color = "🟡"
            confidence_msg = f"Most questions filled ({summary['successfully_filled']}/{summary['total_questions']})"
        else:
            color = "🔴"
            confidence_msg = f"Some questions failed to fill ({summary['failed']} errors)"
        
        return f"""
{color} REVIEW BEFORE SUBMITTING

Form: {self.submission.form.title or 'Untitled'}
Questions: {summary['total_questions']}
Success Rate: {success_rate:.0%}

{confidence_msg}

Questions filled:
{chr(10).join(f"  • {ans['question_id']}: {str(ans['value'])[:50] if ans['value'] else 'empty'} {'✓' if ans['success'] else '✗'}" for ans in summary['filled_answers'][:5])}
{f"  ... and {len(summary['filled_answers']) - 5} more" if len(summary['filled_answers']) > 5 else ""}

👉 NEXT STEP: 
   Review the form in your browser to ensure answers are correct.
   If satisfied, click the SUBMIT button.
   If not satisfied, close the browser and make edits.
"""
    
    async def close(self):
        """Clean up browser."""
        try:
            if self.browser:
                await self.browser.close()
        except Exception:
            pass
        finally:
            self.browser = None
            self.page = None
            
        try:
            if self.playwright:
                await self.playwright.stop()
        except Exception:
            pass
        finally:
            self.playwright = None
    
    def export_fill_report(self, filepath: str):
        """Export detailed report of what was filled and what failed."""
        import json
        
        report = {
            "timestamp": datetime.now().isoformat(),
            "form_url": self.submission.form.url if self.submission else None,
            "total_attempts": len(self.fill_attempts),
            "successful": sum(1 for att in self.fill_attempts if att.success),
            "failed": sum(1 for att in self.fill_attempts if not att.success),
            "attempts": [
                {
                    "question_id": att.question_id,
                    "type": att.question_type,
                    "value": str(att.value)[:100],
                    "selected_selector": att.selected_selector,
                    "success": att.success,
                    "error": att.error_message,
                    "timestamp": att.timestamp.isoformat()
                }
                for att in self.fill_attempts
            ]
        }
        
        with open(filepath, 'w') as f:
            json.dump(report, f, indent=2)
        
        logger.info(f"Fill report exported to {filepath}")
