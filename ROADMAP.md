# FormPilot: Complete Roadmap & Architecture

**Status: Phase 1 Complete ✅ | Phase 2 Designed | Phase 3 Ready**

---

## Phase 1: MVP Pipeline (COMPLETE ✅)

**Goal:** Extract forms, generate AI answers, provide review interface

### What Works
- ✅ **Backend Pipeline:** Extract → Classify → Generate → Validate → Score → Cache
- ✅ **Classifier:** Fixed Likert detection (12/12 tests passing)
- ✅ **Gemini Integration:** Batch API, retry logic, fallback heuristics
- ✅ **GUI Dashboard:** CustomTkinter with dynamic widgets + confidence badges
- ✅ **Output Schema:** FormSubmission (locked, Playwright-ready)
- ✅ **Export:** GUI → JSON with full provenance

### Example Workflow
```bash
python gui_main.py "https://docs.google.com/forms/d/e/..."
# → Extracts 44 questions
# → Generates answers (Gemini or fallback)
# → Shows review dashboard with:
#    - Question text + confidence
#    - Dynamic input widgets (radio for Likert, text for short, etc.)
#    - Persona selector (regenerate with different persona)
#    - Save button (exports JSON)
```

### Output Format (Locked)
```json
{
  "form": {
    "url": "...",
    "title": "Survey Name",
    "total_questions": 44
  },
  "context": {
    "persona_name": "Average CS Student",
    "generation_method": "gemini_api",
    "generated_at": "2026-06-07T..."
  },
  "answers": [
    {
      "question_id": "q1",
      "question_text": "How satisfied are you?",
      "question_type": "likert",
      "answer_value": "Agree",
      "confidence_score": 0.85,
      "confidence_level": "high",
      "form_element_id": "q1",
      "fallback_selector": ".goog-custom-input:has-text('How satisfied...')"
    }
  ],
  "review_status": "pending_review"
}
```

### Files
- **Backend:** `core/classifier.py`, `core/gemini_service.py`, `core/confidence.py`, `core/persona.py`, etc.
- **UI:** `ui/dashboard.py`, `ui/adapter.py`
- **Output:** `core/output_schema.py`, `core/output_adapter.py`
- **Entry:** `gui_main.py`, `app.py`

---

## Phase 2: Playwright Selector Mapping (DESIGNED)

**Goal:** Build stable selector mapping from form HTML

### Architecture
```
FormSubmission JSON
        ↓
extract form HTML (from page)
        ↓
build_selectors_for_form_html(html, question_ids)
        ↓
[Primary, Secondary, Tertiary] selectors per question
        ↓
PlaywrightSelectorStrategy (retry logic)
        ↓
[selector_mapping.py] Ready for autofill
```

### Key Components

**1. Selector Building** (`playwright/selector_mapping.py`)
```python
# Parse HTML and compute 3-tier selectors per question
primary_selector = f"[data-item-id='{item_id}']"        # Most specific
secondary_selector = f"div[role='listitem']:has-text('{text}')"  # CSS-based
tertiary_selector = f"//div[@role='listitem'][{idx}]"   # XPath fallback
```

**2. Retry Strategy** (`PlaywrightSelectorStrategy`)
- Attempts selectors in priority order
- Tracks success rate per question
- Learns which selectors work best

**3. Selector Stability**
- Primary: Uses form element IDs (most stable)
- Secondary: Uses CSS selectors (requires text matching)
- Tertiary: Uses positional XPath (works when IDs/text fail)

### Example Selector Mapping
```
q1: "How satisfied are you?"
  [1] [data-item-id='item_1']
  [2] div[role='listitem']:has-text('How satisfied...')
  [3] //div[@role='listitem'][1]

q2: "Please rate this..."
  [1] [data-item-id='item_2']
  [2] div[role='listitem']:has-text('Please rate...')
  [3] //div[@role='listitem'][2]
```

### Status
- ✅ Design complete
- ✅ `selector_mapping.py` implemented
- ⏳ Testing needed on real forms
- ⏳ Integration with autofill engine

---

## Phase 3: Browser Autofill with Pause (READY)

**Goal:** Fill form in browser, pause before submit

### Architecture
```
FormSubmission JSON
        ↓
PlaywrightAutofill.open_form(url)
        ↓
for each question:
  get_next_selector() → try in browser
  if fails: retry with fallback selector
  record attempt (success/fail)
        ↓
generate_pause_message()
        ↓
🟢 SHOW TO USER:
  "All questions filled! Review & submit manually"
        ↓
user clicks SUBMIT (NOT automated!)
        ↓
export_fill_report() → JSON for debugging
```

### Key Features

**1. Robustness**
- Multiple selector strategies with fallbacks
- Timeout handling
- Detailed error logging

**2. Pause Before Submit (CRITICAL)**
```
⏸️  PAUSE BEFORE SUBMITTING

Form: Customer Satisfaction Survey
Success Rate: 95%

Questions filled:
  • q1: Agree ✓
  • q2: John Doe ✓
  • q3: Good experience ✓
  ... and 41 more

👉 NEXT STEP: Review form in browser, then click SUBMIT manually
```

**3. Fill Report**
```json
{
  "timestamp": "2026-06-07T...",
  "form_url": "...",
  "total_attempts": 44,
  "successful": 42,
  "failed": 2,
  "attempts": [
    {
      "question_id": "q1",
      "type": "likert",
      "value": "Agree",
      "selected_selector": "[data-item-id='item_1']",
      "success": true
    },
    {
      "question_id": "q15",
      "type": "radio",
      "value": "Option B",
      "selected_selector": null,
      "success": false,
      "error": "Selector timeout after 5 retries"
    }
  ]
}
```

### Implementation (`playwright/autofill_engine.py`)

```python
# Usage:
autofill = PlaywrightAutofill(headless=False)  # Show browser
await autofill.open_form(submission.form.url)
result = await autofill.fill_form(submission)

# Shows pause message
print(result["pause_message"])

# User reviews and clicks SUBMIT manually
# Then close browser
await autofill.close()

# Export report for debugging
autofill.export_fill_report("report.json")
```

### Status
- ✅ Implementation complete
- ✅ Pause mechanism designed
- ⏳ Integration testing needed
- ⏳ Real form testing needed

---

## Phase 4: CLI Integration

**Goal:** End-to-end CLI workflow

```bash
# 1. Extract and generate
python app.py "https://docs.google.com/forms/d/e/..." \
  --persona "Average CS Student" \
  --output answers.json

# 2. Review answers
# (user edits answers.json if needed)

# 3. Autofill and submit
python autofill.py answers.json \
  --headless false \  # Show browser
  --auto-pause true   # Pause before submit (default)

# 4. Check what happened
cat autofill_report.json
```

### Files Needed
- `autofill.py` - CLI entry point for browser automation
- Integration tests with real forms

---

## Phase 5: Polish & Refinements

- [ ] Batch processing multiple forms
- [ ] Multi-platform support (Typeform, Jotform, etc.)
- [ ] User preference persistence
- [ ] Edge case handling
- [ ] Performance optimization

---

## Complete Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                      USER (FormPilot GUI)                        │
└──────────────────────────┬──────────────────────────────────────┘
                           │
                    paste form URL
                           │
                    ┌──────▼──────┐
                    │ Extractor   │ (Phase 1)
                    │ + Normalizer│
                    │ + Classifier│
                    └──────┬──────┘
                           │
         ┌─────────────────┼─────────────────┐
         │                 │                 │
         │        (Gemini API or            │
         │         Fallback)                 │
         │                 │                 │
         ▼                 ▼                 │
    ┌─────────┐      ┌──────────┐          │
    │Generator│  +   │Confidence│          │
    │         │      │Scorer    │          │
    └────┬────┘      └──────┬───┘          │
         │                  │              │
         └──────────┬───────┘              │
                    │                      │
              Cache Store                  │
                    │                      │
         ┌──────────▼──────────┐           │
         │ ReviewDashboard GUI │◄──────────┘
         │ (w/ confidence)     │ (UI Adapter)
         └──────────┬──────────┘
              User edits answers
                    │
                    ▼
             Save → FormSubmission
                   (JSON)
                    │
         ┌──────────▼──────────┐
         │ Playwright Layer    │ (Phase 2-3)
         │ (Selector Mapping)  │
         └──────────┬──────────┘
                    │
         ┌──────────▼──────────┐
         │ AutofillEngine      │ (Phase 3)
         │ (with Pause)        │
         └──────────┬──────────┘
                    │
                    ▼
            Browser (User submits)
```

---

## Key Decisions Made

1. **Output Schema Locked:** FormSubmission is the contract between backend and Playwright
2. **Pause Before Submit:** Never auto-submit - always show user what will happen
3. **Selector Robustness:** 3-tier strategy (ID → CSS → XPath) prevents brittle selectors
4. **Clean Separation:** Backend has zero knowledge of Playwright, vice versa
5. **Confidence Integration:** All answers have confidence scores for risk assessment

---

## Next Steps (Immediate)

### Phase 2 Testing
1. Extract real form HTML
2. Build selector mapping
3. Verify selectors work on multiple form loads

### Phase 3 Testing
1. Mock browser fills with selected answers
2. Verify pause message shows correct data
3. Test fill report generation

### Phase 4 CLI
1. Create `autofill.py` entry point
2. Wire FormSubmission → PlaywrightAutofill pipeline
3. End-to-end test

---

## Risk Assessment & Mitigations

| Risk | Probability | Impact | Mitigation |
|------|------------|--------|-----------|
| Google Forms changes selectors | High | High | Fallback selectors (CSS, XPath) |
| API rate limits | Medium | Medium | Exponential backoff + caching |
| User accidentally submits wrong form | Low | Critical | Mandatory pause + visual review |
| Timeout waiting for slow forms | Medium | Medium | Configurable timeouts + retry logic |
| Misclassified question types | Low | Medium | Confidence scores + manual review |

---

## Performance Targets

- Form extraction: < 5s
- Answer generation: < 10s (including API call)
- Dashboard render: < 1s
- Autofill: ~1s per question (depends on form complexity)
- Total end-to-end: ~20-30s per form

---

## Testing Strategy

### Unit Tests (Already Done)
- ✅ Classifier: 12/12 passing
- ✅ E2E Mock: Passing
- ⏳ Autofill: Integration tests needed

### Integration Tests (TODO)
- [ ] Real form extraction
- [ ] Selector stability across form loads
- [ ] Autofill with real browser
- [ ] Pause message accuracy

### E2E Tests (TODO)
- [ ] Full pipeline with test form
- [ ] User edits → export → autofill
- [ ] Error handling and recovery

---

## Deployment Checklist

- [ ] All tests passing
- [ ] Error handling for network issues
- [ ] Logging configured for production
- [ ] Documentation complete
- [ ] Playwright browser installed (`playwright install chromium`)
- [ ] .env configured with API keys
- [ ] Database initialized
