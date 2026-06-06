from typing import Dict, Any


DEFAULTS = {
    "tone": "neutral",
    "formality": 5,
    "positivity": 5,
    "criticalness": 5,
    "verbosity": "medium",
    "grammar_accuracy": 8,
    "certainty": 6,
}


def normalize_persona(raw: Dict[str, Any]) -> Dict[str, Any]:
    """Normalize persona dict to include structured numeric controls and a style vector."""
    p = dict(DEFAULTS)
    if not raw:
        return p

    # shallow copy allowed fields
    if "tone" in raw:
        p["tone"] = raw.get("tone")
    # numeric sliders: coerce and clamp
    for key in ("formality", "positivity", "criticalness", "grammar_accuracy", "certainty"):
        if key in raw:
            try:
                val = int(raw.get(key))
                if val < 0:
                    val = 0
                if val > 10:
                    val = 10
                p[key] = val
            except Exception:
                # ignore invalid values
                pass

    # verbosity: map common strings to tokens
    v = raw.get("verbosity") or raw.get("length")
    if v:
        v = str(v).lower()
        if v in ("short", "brief", "s"):
            p["verbosity"] = "short"
        elif v in ("long", "detailed", "l"):
            p["verbosity"] = "long"
        else:
            p["verbosity"] = "medium"

    # derive a style_vector for advanced prompting
    p["style_vector"] = {
        "casualness": max(0.0, (6 - p["formality"]) / 6.0),
        "critical_thinking": p["criticalness"] / 10.0,
        "verbosity": {"short": 0.2, "medium": 0.5, "long": 0.9}.get(p["verbosity"], 0.5),
        "emotional_tone": p["positivity"] / 10.0,
        "assertiveness": p["certainty"] / 10.0,
    }

    return p
