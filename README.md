# FormPilot AI 🚀

FormPilot AI is an agentic browser automation tool designed to take the pain out of repetitive form surveys. It extracts public Google Forms, processes their questions, utilizes Google Gemini AI to generate personalized, persona-aligned answers, and then dynamically controls a browser to fill the form for your final review before submitting.

---

## ✨ Features

- **Google Form Extraction:** Parses Google Forms JSON payloads (`FB_PUBLIC_LOAD_DATA_`) to extract the exact question schemas (texts, types, and options) while skipping page breaks and section titles.
- **Persona-Aligned Generation:** Employs the Google Gemini API (with standard-to-proxy compatibility and JSON schema validation) to answer form questions in the tone, formality, and voice of a specified persona.
- **Deterministic 3-Tier Selector Mapping:**
  * **Tier 1 (Internal ID & Label Match):** Maps questions directly using Google Form's internal element IDs (`data-params` container attributes) and matches text labels.
  * **Tier 2 (Proximity Search):** Locates inputs relative to sibling elements if direct matching fails.
  * **Tier 3 (Heuristic Index Fallback):** Sequentially groups standard input fields and custom components for fallback position matching.
- **Custom Google Forms Support:** Automates custom Google Forms controls like `div[role="radio"]` and `div[role="checkbox"]` using Playwright selectors.
- **Multi-Page Pagination Support:** Walks through forms page-by-page, dynamically mapping next-page elements and using standard-to-JS click transitions when animations or viewport scroll limits occur.
- **Safety Pause-Before-Submit:** Automatically pauses execution on the final page of the form, displaying a success summary in the CLI and keeping the browser open so you can review the answers visually before clicking Submit.

---

## 🛠️ Tech Stack
- **Language:** Python 3.11+
- **Automation:** Playwright (Python async API)
- **AI Service:** Google Gemini API (Generative Language API endpoint)
- **HTML Parsing:** BeautifulSoup4
- **Database / Cache:** SQLite3

---

## 🚀 Quick Start

### 1. Set Up Virtual Environment

Clone the repository, initialize a Python virtual environment, and install dependencies:

```powershell
# Create and activate virtual environment
python -m venv .venv
.\.venv\Scripts\Activate.ps1

# Install requirements
pip install -r requirements.txt

# Install Playwright browser binaries
python -m playwright install chromium
```

### 2. Configure Gemini API Credentials

1. Get your API Key from [Google AI Studio](https://aistudio.google.com/).
2. Copy `.env.example` to `.env`:
   ```powershell
   Copy-Item .env.example .env
   ```
3. Edit `.env` and fill in your credentials:
   ```env
   GEMINI_API_KEY="your_api_key_here"
   GEMINI_API_URL="https://generativelanguage.googleapis.com/v1beta/models/gemini-flash-latest:generateContent"
   ```

*(Note: If no API key is configured, FormPilot will automatically fall back to its offline heuristic generator, using static mock answers).*

### 3. Run the CLI Autofiller

Run the tool against your target public Google Form URL with the `--autofill` flag:

```powershell
python app.py "YOUR_PUBLIC_GOOGLE_FORM_URL" --autofill
```

* **Persona Selection:** You can choose a custom persona profile by passing the `--persona` flag:
  ```powershell
  python app.py "YOUR_FORM_URL" --persona "personas/average.json" --autofill
  ```
* **Headless Mode:** To run the browser in the background (hidden), use the `--headless` flag:
  ```powershell
  python app.py "YOUR_FORM_URL" --autofill --headless
  ```

---

## 🧪 Testing and Verification

To verify the selector mapping layer without consuming Gemini API tokens or interacting with external Google Form connections, you can run the local mock integration test:

```powershell
$env:PYTHONIOENCODING="utf-8"
python tests/test_selector_mapping_mock.py
```

This will:
1. Open a local [mock_form.html](tests/mock_form.html) page featuring standard and custom controls.
2. Map the questions to selectors using the 3-tier mapping engine.
3. Automatically fill out all options.
4. Verify the DOM values using test assertions.
5. Save a detailed report to `tests/autofill_report.json`.

---

## 📂 Project Structure

```
├── automation/
│   ├── autofill_engine.py      # Playwright browser driver, pagination & fill logic
│   └── selector_mapping.py     # 3-Tier deterministic DOM selector mapping
├── core/
│   ├── classifier.py           # Text classification (heuristics/scores for types)
│   ├── extractor.py            # Public Google Forms parsing (raw JS payloads & HTML)
│   ├── gemini_service.py       # API connection, translation & response parser
│   ├── generator.py            # Local offline fallback answer generator
│   ├── models.py               # Pydantic core data models
│   ├── normalizer.py           # Question normalizer
│   ├── output_adapter.py       # Pre-submission output model adapter
│   └── output_schema.py        # Submission JSON output schema
├── storage/
│   ├── cache.py                # SHA256 prompt-based caching
│   └── database.py             # SQLite persistence tables
├── tests/
│   ├── mock_form.html          # Local HTML test sandbox
│   └── test_selector_mapping_mock.py # Automated integration tests
├── app.py                      # Main entry CLI tool
├── requirements.txt            # Package dependencies
└── .gitignore                  # GitHub ignore patterns
```

---

## 🔒 Safety and Guidelines
* **No Auto-Submit:** FormPilot is designed **never** to submit forms automatically. It will always pause at the end of the form pages, allowing you to manually verify the draft and click submit yourself.
* **Scope Limits:** This tool is intended for **public, login-free Google Forms** (e.g. surveys, feedback sheets, course evaluations). It is not designed to bypass authentication screens or CAPTCHAs.
