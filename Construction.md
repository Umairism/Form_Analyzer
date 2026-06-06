# CONSTRUCTION.md

## Project Name

FormPilot AI

## Objective

Build a Python desktop application that assists users in completing online forms by:

1. Extracting form questions.
2. Classifying question types.
3. Generating draft responses using Gemini.
4. Allowing user review and editing.
5. Optionally filling answers into the form through browser automation.

The user remains responsible for reviewing and submitting responses.

---

## Phase 1: Core Foundation

### Tasks

* Create project structure.
* Configure virtual environment.
* Configure Gemini API access.
* Create settings manager.
* Create logging system.

### Deliverables

* Application starts successfully.
* API connectivity tested.
* Settings saved locally.

---

## Phase 2: Form Extraction

### Tasks

* Accept form URL.
* Download page source.
* Extract title.
* Extract questions.
* Extract options.

### Deliverables

* JSON representation of form.

Example:

{
"title": "Teacher Evaluation",
"questions": []
}

---

## Phase 3: Question Classification

### Tasks

* Detect question types.
* Normalize data structure.
* Create validation rules.

### Deliverables

Unified Question model.

---

## Phase 4: AI Generation

### Tasks

* Build prompt engine.
* Build persona system.
* Generate responses.
* Validate outputs.

### Deliverables

Complete answer set for all detected questions.

---

## Phase 5: Review Interface

### Tasks

* Display generated answers.
* Allow editing.
* Save revisions.

### Deliverables

User can approve final answers.

---

## Phase 6: Browser Automation

### Tasks

* Integrate Playwright.
* Map answers to form fields.
* Fill answers automatically.
* Pause before submission.

### Deliverables

Form completed and ready for user review.

---

## Phase 7: Storage

### Tasks

* Store forms.
* Store personas.
* Store approved responses.

### Deliverables

SQLite persistence layer.

---

## Success Criteria

The MVP is complete when:

* User pastes a form URL.
* Questions are extracted.
* Draft answers are generated.
* User reviews responses.
* Browser fills answers correctly.
* User can manually submit the form.

---

## Non-Goals

The MVP will NOT:

* Bypass authentication.
* Circumvent platform protections.
* Submit responses without user review.
* Attempt to evade platform policies.

---

## Target Timeline

Week 1:
Foundation + Extraction

Week 2:
Classification + AI

Week 3:
Review UI

Week 4:
Browser Automation + Testing

Estimated MVP Completion:
4 Weeks
