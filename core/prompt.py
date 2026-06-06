from typing import List, Dict, Any, Optional
from .persona import normalize_persona


def build_prompt(questions: List[Any], persona: Dict[str, Any], instructions: Optional[str] = None) -> str:
    """Build a single batch prompt payload as a JSON string.

    The payload includes a normalized persona and a derived style_vector to give
    the LLM precise, repeatable controls.
    """
    qs = []
    for q in questions:
        if hasattr(q, 'model_dump'):
            qs.append(q.model_dump())
        else:
            qs.append({
                "id": q.id,
                "text": q.text,
                "type": q.type,
                "options": q.options,
            })

    normalized = normalize_persona(persona or {})

    payload = {
        "persona": normalized,
        "instructions": instructions or "Please answer each question in the persona's voice.",
        "questions": qs,
    }

    # Return a stable JSON string for caching and debugging
    import json

    return json.dumps(payload, ensure_ascii=False, sort_keys=True)
