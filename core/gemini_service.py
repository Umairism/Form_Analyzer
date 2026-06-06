import os
import json
import time
import hashlib
from typing import List, Dict, Any, Optional
import requests

from .models import Form
from .generator import generate_answers as fallback_generate


class GeminiService:
    def __init__(self, api_key: Optional[str] = None, endpoint: Optional[str] = None, model: str = "gemini", timeout: int = 30, max_retries: int = 3):
        self.api_key = api_key or os.environ.get("GEMINI_API_KEY")
        self.endpoint = endpoint or os.environ.get("GEMINI_API_URL")
        self.model = model
        self.timeout = timeout
        self.max_retries = max_retries

    def _build_payload(self, questions: List[Dict[str, Any]], persona: Dict[str, Any], prompt_template: str) -> Dict[str, Any]:
        return {
            "persona": persona or {},
            "questions": questions,
            "prompt_template": prompt_template,
            "model": self.model,
        }

    def _call_api(self, payload: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        if not self.api_key or not self.endpoint:
            return None

        headers = {
            "Content-Type": "application/json",
        }
        
        is_standard_gemini = "generativelanguage.googleapis.com" in self.endpoint
        
        if is_standard_gemini:
            headers["x-goog-api-key"] = self.api_key
            
            persona_str = json.dumps(payload.get("persona", {}), indent=2)
            questions_list = []
            for q in payload.get("questions", []):
                q_copy = dict(q)
                questions_list.append(q_copy)
            questions_str = json.dumps(questions_list, indent=2)
            
            system_instruction = (
                "You are an AI assistant helping a user fill out a form. "
                "You must adopt the persona provided below and answer each question in their voice, style, and tone.\n\n"
                "Constraints:\n"
                "- If a question is multiple choice (radio/dropdown) or checkbox, your answer value MUST be one of the provided options.\n"
                "- For rating scales (likert/scale), select an appropriate integer rating or the text option matching the score.\n"
                "- For checkboxes, return a list of options.\n"
                "- Return your output ONLY as a JSON object matching this schema: {\"answers\": {question_id: answer_value}}\n\n"
                f"PERSONA:\n{persona_str}\n\n"
                f"QUESTIONS:\n{questions_str}"
            )
            
            api_payload = {
                "contents": [{
                    "parts": [{
                        "text": system_instruction
                    }]
                }],
                "generationConfig": {
                    "responseMimeType": "application/json"
                }
            }
        else:
            headers["Authorization"] = f"Bearer {self.api_key}"
            api_payload = payload

        backoff = 1.0
        for attempt in range(1, self.max_retries + 1):
            try:
                r = requests.post(self.endpoint, headers=headers, json=api_payload, timeout=self.timeout)
            except requests.RequestException as e:
                if attempt == self.max_retries:
                    raise
                time.sleep(backoff)
                backoff *= 2
                continue

            if r.status_code == 200:
                try:
                    return r.json()
                except Exception:
                    # try to parse as text
                    try:
                        return json.loads(r.text)
                    except Exception:
                        return {"raw_text": r.text}

            # rate limit
            if r.status_code in (429, 503):
                if attempt == self.max_retries:
                    r.raise_for_status()
                # sleep then retry
                time.sleep(backoff)
                backoff *= 2
                continue

            # other recoverable server errors
            if 500 <= r.status_code < 600:
                if attempt == self.max_retries:
                    r.raise_for_status()
                time.sleep(backoff)
                backoff *= 2
                continue

            # client error or unexpected response
            try:
                return r.json()
            except Exception:
                return {"raw_text": r.text}

        return None

    def _parse_response(self, resp: Dict[str, Any], question_ids: List[str]) -> Dict[str, Any]:
        """Parse Gemini response into a {question_id: answer} mapping.
        
        Handles multiple response formats:
        1. Structured: {"answers": {q_id: answer, ...}}
        2. Gemini format: {"candidates": [{"content": {"parts": [{"text": "..."}]}}]}
        3. Raw text that may contain JSON
        """
        if not resp:
            return {}
        
        # Format 1: Direct structured response
        if isinstance(resp, dict) and "answers" in resp and isinstance(resp["answers"], dict):
            return resp["answers"]
        
        # Format 2: Gemini API standard format with candidates
        if "candidates" in resp and isinstance(resp["candidates"], list):
            candidates = resp["candidates"]
            if candidates and isinstance(candidates[0], dict):
                content = candidates[0].get("content", {})
                if "parts" in content and isinstance(content["parts"], list):
                    parts = content["parts"]
                    if parts and isinstance(parts[0], dict) and "text" in parts[0]:
                        text = parts[0]["text"]
                        try:
                            parsed = json.loads(text)
                            if isinstance(parsed, dict) and "answers" in parsed:
                                return parsed["answers"]
                            # if parsed is just a dict of answers
                            if isinstance(parsed, dict):
                                return parsed
                        except json.JSONDecodeError:
                            pass
        
        # Format 3: Raw text response - try to extract JSON
        if isinstance(resp, dict) and "raw_text" in resp:
            text = resp["raw_text"]
            try:
                parsed = json.loads(text)
                if isinstance(parsed, dict):
                    if "answers" in parsed:
                        return parsed["answers"]
                    return parsed
            except Exception:
                pass
        
        # last-resort: no structured answers. return empty mapping
        return {qid: None for qid in question_ids}

    def generate_answers(self, form: Form, persona: Dict[str, Any], prompt_template: str) -> Dict[str, Any]:
        """Batch-generate answers for a `Form` instance.

        Behavior:
        - If `GEMINI_API_KEY` and `GEMINI_API_URL` are configured, sends a single batch request.
        - Falls back to offline heuristic generator when no API key is present.
        - Returns a mapping {question_id: answer}
        """
        questions_payload = []
        for q in form.questions:
            questions_payload.append({
                "id": q.id,
                "text": q.text,
                "type": q.type,
                "options": q.options,
            })

        payload = self._build_payload(questions_payload, persona or {}, prompt_template)

        resp = self._call_api(payload)
        if resp is None:
            # fallback local generation
            return fallback_generate(form, persona)

        answers = self._parse_response(resp, [q.id for q in form.questions])
        # normalize answers to ensure keys exist
        final = {}
        for q in form.questions:
            final[q.id] = answers.get(q.id)
        return final

    def _validate_answers(self, answers: Dict[str, Any], form: Form) -> Dict[str, str]:
        """Validate parsed answers and return validation issues.
        
        Returns: {question_id: error_message} or empty dict if valid.
        """
        issues = {}
        for q in form.questions:
            ans = answers.get(q.id)
            
            # Check for empty answers
            if ans is None or (isinstance(ans, str) and ans.strip() == ""):
                issues[q.id] = "empty_answer"
            
            # For multiple-choice, validate against options
            elif q.options:
                if isinstance(ans, list):
                    invalid = [a for a in ans if a not in q.options]
                    if invalid:
                        issues[q.id] = f"invalid_options: {invalid}"
                elif isinstance(ans, str):
                    if ans not in q.options:
                        issues[q.id] = f"not_in_options: {q.options}"
        
        return issues

    @staticmethod
    def compute_cache_key(form: Form, persona: Dict[str, Any], prompt_template: str) -> str:
        hasher = hashlib.sha256()
        # use form URL + title + serialized questions as the form hash
        form_blob = json.dumps({"url": form.url, "title": form.title, "questions": [q.model_dump() for q in form.questions]}, sort_keys=True)
        persona_blob = json.dumps(persona or {}, sort_keys=True)
        prompt_blob = prompt_template or ""
        hasher.update(form_blob.encode("utf-8"))
        hasher.update(persona_blob.encode("utf-8"))
        hasher.update(prompt_blob.encode("utf-8"))
        return hasher.hexdigest()
