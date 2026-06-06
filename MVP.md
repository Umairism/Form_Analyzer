V1.0
Form Analysis

Input:

https://forms.google.com/...

Output:

{
  "title": "Teacher Evaluation",
  "questions": [
    {
      "id": "q1",
      "type": "radio",
      "question": "Teacher punctuality"
    }
  ]
}
AI Persona System

User can create personas.

Example:

{
  "name": "Average CS Student",
  "tone": "casual",
  "positivity": 7,
  "grammar": "normal",
  "length": "medium"
}

Examples:

Critical Student
Excellent Student
Freshman
Senior Student
Question Classification

AI detects:

Multiple Choice
Checkbox
Linear Scale
Paragraph
Short Answer
Dropdown

Internal model:

class Question:
    id: str
    text: str
    type: str
    options: list
Gemini Answer Generation

Prompt template:

You are:

- BS Computer Science student
- Semester 4
- Moderate writing skills

Question:
{question}

Options:
{options}

Choose naturally.
Humanization Layer

Before answer generation:

Randomize:

positivity_score
verbosity
criticalness
enthusiasm

Example:

Run #1

The teacher explained concepts clearly.

Run #2

Most concepts were explained well though some topics felt rushed.
Review Dashboard

Display:

Question
Generated Answer
Confidence

User edits if needed.

Browser Auto-Fill

Use:

Playwright

Preferred over Selenium.

Why?

Faster
Better selectors
Modern browser support

Flow:

Launch Browser
↓
Open Form
↓
Map Questions
↓
Fill Answers
↓
Pause
↓
User Reviews
↓
Submit
Recommended Tech Stack
Backend
Python 3.13

Libraries:

google-generativeai
playwright
beautifulsoup4
requests
pydantic
UI

Simplest:

CustomTkinter

Professional:

PySide6

For MVP:

CustomTkinter
Data Storage
SQLite

Tables:

personas
forms
responses
settings
Project Structure
FormPilot/
│
├── app.py
│
├── core/
│   ├── extractor.py
│   ├── classifier.py
│   ├── generator.py
│   ├── autofill.py
│   └── validator.py
│
├── personas/
│   ├── average.json
│   ├── critical.json
│   └── excellent.json
│
├── ui/
│   ├── dashboard.py
│   ├── settings.py
│   └── review.py
│
├── storage/
│   ├── database.py
│   └── models.py
│
├── prompts/
│   ├── answer_prompt.txt
│   └── classify_prompt.txt
│
├── config/
│   └── settings.json
│
└── logs/
Future Versions
V1.5

Response memory

Same teacher
Same course
Same department

Use previous responses as context.

V2

Profile learning

Observe user edits
↓
Learn style
↓
Generate closer responses
V3

Local AI

Replace Gemini with:

Ollama
LM Studio

Benefits:

No API costs
Private
Faster
V4

Multi-form processing

Paste 20 form URLs
↓
Analyze
↓
Generate drafts
↓
Queue for review