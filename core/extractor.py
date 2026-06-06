import re
import json
import requests
from bs4 import BeautifulSoup
from .models import Form, Question


def extract_google_form(url: str, timeout: int = 15) -> Form:
    """Extract a public Google Form into a Form model.

    This uses heuristics: prefers parsing the FB_PUBLIC_LOAD_DATA_ JS var,
    falls back to scraping visible question containers.
    """
    if url.startswith("file:///"):
        import urllib.request
        filepath = urllib.request.url2pathname(url.replace("file:///", ""))
        with open(filepath, "r", encoding="utf-8") as f:
            html = f.read()
    else:
        resp = requests.get(url, timeout=timeout)
        html = resp.text

    # Try FB_PUBLIC_LOAD_DATA_ pattern (common in Google Forms pages)
    m = re.search(r"var\s+FB_PUBLIC_LOAD_DATA_\s*=\s*(\[.*?\]);", html, flags=re.S)
    if not m:
        m = re.search(r"window\.__INITIAL_DATA__\s*=\s*(\{.*?\});", html, flags=re.S)

    if m:
        try:
            data = json.loads(m.group(1))
        except Exception:
            data = None
    else:
        data = None

    form = Form(title=None, url=url)

    if data:
        # Heuristic parsing for Google Forms' public data blob
        try:
            # title lives in data[1][8][0] often; questions under data[1][1]
            title = None
            try:
                title = data[1][8][0]
            except Exception:
                try:
                    title = data[0][0]
                except Exception:
                    title = None
            form.title = title

            questions_raw = None
            try:
                questions_raw = data[1][1]
            except Exception:
                # search for arrays that look like questions
                for item in data:
                    if isinstance(item, list) and len(item) > 2:
                        questions_raw = item
                        break

            if questions_raw and isinstance(questions_raw, list):
                for idx, q in enumerate(questions_raw):
                    try:
                        qtype_code = q[3]
                        if qtype_code == 8:
                            # Skip section headers
                            continue
                    except Exception:
                        pass

                    qtext = None
                    google_form_id = None
                    options = []
                    qtype = "unknown"
                    
                    try:
                        google_form_id = str(q[0])
                    except Exception:
                        pass

                    try:
                        if isinstance(q, list) and len(q) > 1 and isinstance(q[1], str):
                            qtext = q[1]
                    except Exception:
                        qtext = str(q)

                    # Extract options if any
                    try:
                        if q[4] and q[4][0] and len(q[4][0]) > 1 and q[4][0][1]:
                            opts_list = q[4][0][1]
                            for opt in opts_list:
                                if opt and len(opt) > 0 and isinstance(opt[0], str):
                                    # Skip the empty string option which is the 'Other:' text input container placeholder
                                    if opt[0] != "":
                                        options.append(opt[0])
                    except Exception:
                        pass

                    # set basic qtype
                    if options:
                        qtype = "radio"

                    qid = f"q{idx+1}"
                    form.questions.append(Question(
                        id=qid,
                        text=qtext or "",
                        type=qtype,
                        options=options,
                        google_form_id=google_form_id
                    ))
                return form
            else:
                pass
        except Exception:
            pass

    # Fallback HTML scraping
    soup = BeautifulSoup(html, "html.parser")
    title_tag = soup.find("h1")
    if title_tag:
        form.title = title_tag.get_text(strip=True)

    # common Google Forms question selectors (heuristic)
    q_selectors = [
        ".freebirdFormviewerComponentsQuestionBaseRoot",
        ".freebirdFormviewerViewItemsItemItem",
        "div[role='listitem']",
    ]
    q_divs = []
    for sel in q_selectors:
        found = soup.select(sel)
        if found:
            q_divs = found
            break

    if not q_divs:
        # broad fallback
        q_divs = soup.select("div")[:30]

    for i, q in enumerate(q_divs):
        # try to get the question title element
        text_el = q.select_one(".freebirdFormviewerComponentsQuestionBaseTitle")
        if not text_el:
            # sometimes nested
            text_el = q.find(lambda tag: tag.name in ["div", "span", "label"] and tag.get_text(strip=True))
        qtext = text_el.get_text(strip=True) if text_el else q.get_text(" ", strip=True)

        options = []
        # radio/checkbox labels
        for opt in q.select("div[role='radio'], div[role='checkbox'] label, .docssharedWizToggleLabeledLabelText"):
            t = opt.get_text(strip=True)
            if t:
                options.append(t)

        qtype = "radio" if options else "short_answer"
        form.questions.append(Question(id=f"q{i+1}", text=qtext or "", type=qtype, options=options))

    return form
