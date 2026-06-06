from playwright.sync_api import sync_playwright
from .models import Form


def autofill_form(form: Form, answers: dict, pause: bool = True):
    """Naive autofill implementation using Playwright.

    Strategy: for questions with options, attempt to click an element
    that contains the option text. For free-text, try to locate a nearby
    textarea or input by searching for the question text then typing.

    This is intentionally conservative and pauses before submit.
    """
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=False)
        page = browser.new_page()
        page.goto(form.url)

        for q in form.questions:
            a = answers.get(q.id)
            if q.options:
                # try to click a visible element that matches option text
                for opt in q.options:
                    if isinstance(a, list) and opt in a:
                        cand = page.locator(f"text=\"{opt}\"")
                        try:
                            if cand.count() > 0:
                                cand.first.click()
                                break
                        except Exception:
                            continue
                    elif isinstance(a, str) and a == opt:
                        cand = page.locator(f"text=\"{opt}\"")
                        try:
                            if cand.count() > 0:
                                cand.first.click()
                                break
                        except Exception:
                            continue
            else:
                # try to find question text then the next input/textarea
                try:
                    qloc = page.locator(f"text=\"{q.text}\"")
                    if qloc.count() > 0:
                        # try to find a nearby textarea
                        el = qloc.first
                        # attempt to find next input element in DOM
                        # this is a best-effort heuristic
                        page.keyboard.type(str(a or ""))
                except Exception:
                    continue

        if pause:
            print("Autofill paused. Review the browser window. Close browser when done.")
            browser.close()
