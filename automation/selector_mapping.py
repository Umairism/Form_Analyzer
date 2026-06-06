"""
3-Tier Selector Mapping for Form Questions

Deterministic DOM → Question mapping:

Tier 1: Label-based matching (best)
  - Find DOM element with exact/fuzzy label text match
  - Use 'for' attribute, internal input elements, or data-item-id (Google Forms)
  - Matches aria-label, name, or placeholder attributes

Tier 2: Proximity matching (reliable fallback)
  - Traverse up from label element to find the nearest enclosing input/textarea/select/group

Tier 3: Heuristic fallback (last resort)
  - Index-based scanning (nth question of type maps to nth input of same type)
"""

from typing import Optional, Dict, List, Tuple, Any
from dataclasses import dataclass
from bs4 import BeautifulSoup
import re
from difflib import SequenceMatcher


@dataclass
class QuestionSelector:
    """Selector strategies for a single question (3-tier priority)."""
    question_id: str
    question_text: str
    question_type: str
    
    # Tier 1: Label-based (most specific)
    label_selector: Optional[str] = None        # E.g., "#input-id" or "[data-item-id='...']"
    
    # Tier 2: Proximity-based (reliable fallback)
    proximity_selector: Optional[str] = None    # E.g., "div.form-group input"
    
    # Tier 3: Heuristic fallback (last resort)
    heuristic_selector: Optional[str] = None    # E.g., "input[type='text'] >> nth=2"
    
    # Metadata for debugging
    matching_confidence: float = 0.0            # 0.0-1.0 confidence in selector match
    match_strategy: str = "unknown"             # Which tier matched
    
    def get_selectors_in_order(self) -> List[Tuple[str, str]]:
        """Return selectors to try in order with strategy name."""
        selectors = []
        if self.label_selector:
            selectors.append((self.label_selector, "label_match"))
        if self.proximity_selector:
            selectors.append((self.proximity_selector, "proximity"))
        if self.heuristic_selector:
            selectors.append((self.heuristic_selector, "heuristic"))
        return selectors
    
    def __repr__(self) -> str:
        return (
            f"QuestionSelector({self.question_id}: {self.question_text[:30]}... "
            f"[{self.match_strategy} {self.matching_confidence:.0%}])"
        )


def clean_text(text: str) -> str:
    """Helper to normalize text for string matching."""
    if not text:
        return ""
    # Lowercase, replace non-word chars with spaces, strip whitespace
    return re.sub(r'[\s:?*.\-_]+', ' ', text).strip().lower()


def find_label_node(soup: BeautifulSoup, text: str) -> Optional[Any]:
    """Find the best text node or label element matching the question text."""
    cleaned_q = clean_text(text)
    if not cleaned_q:
        return None
        
    best_node = None
    best_score = 0.0
    
    # Search label, legend, header tags, span, div, p
    for tag in soup.find_all(["label", "legend", "h1", "h2", "h3", "h4", "h5", "h6", "span", "div", "p"]):
        # Skip elements that are too large (e.g. whole body or large divs)
        tag_text = tag.get_text()
        if len(tag_text) > len(text) * 4:
            continue
            
        cleaned_tag = clean_text(tag_text)
        if not cleaned_tag:
            continue
            
        # Check if one is a substring of another
        is_match = False
        if cleaned_q in cleaned_tag:
            is_match = True
        elif cleaned_tag in cleaned_q:
            # Only allow if the tag is not a tiny subset of a long question (like "other" in "others")
            if len(cleaned_tag) >= 0.7 * len(cleaned_q):
                is_match = True
            elif SequenceMatcher(None, cleaned_q, cleaned_tag).ratio() >= 0.6:
                is_match = True
                
        if is_match:
            score = SequenceMatcher(None, cleaned_q, cleaned_tag).ratio()
            # Boost score for semantic labels/legends
            if tag.name in ["label", "legend"]:
                score += 0.2
            
            if score > best_score:
                best_score = score
                best_node = tag
                
    if best_score > 0.35:
        return best_node
    return None


def get_all_input_groups(soup: BeautifulSoup) -> List[Dict[str, Any]]:
    """Get all input groups in the DOM sequentially for fallback indexing."""
    groups = []
    seen_names = set()
    
    # We find standard interactive elements and custom Google Form divs with roles
    for inp in soup.find_all(["input", "textarea", "select", "div"]):
        if inp.name == "div":
            role = inp.get("role")
            if role not in ["radio", "checkbox"]:
                continue
            # Google Form custom radio/checkbox group container grouping
            parent_container = inp.find_parent(["div", "section"], class_=re.compile(r"(Qr7Oae|geS5n|form-group|question)"))
            if parent_container:
                container_id = id(parent_container)
                if container_id not in seen_names:
                    seen_names.add(container_id)
                    p_class = parent_container.get("class")
                    if p_class:
                        class_str = ".".join(p_class)
                        sel = f".{class_str}"
                    else:
                        sel = "div[role='listitem']"
                    groups.append({"type": role, "selector": sel, "name": str(container_id)})
            continue

        # Skip hidden inputs to avoid matching sentinel fields
        if inp.name == "input" and inp.get("type", "text").lower() == "hidden":
            continue
        name = inp.get("name")
        itype = inp.name
        
        if itype == "textarea":
            groups.append({"type": "paragraph", "selector": "textarea", "name": name})
        elif itype == "select":
            groups.append({"type": "dropdown", "selector": "select", "name": name})
        elif itype == "input":
            t = inp.get("type", "text").lower()
            if t in ["text", "email", "number", "tel", "url"]:
                groups.append({"type": "short_answer", "selector": f"input[type='{t}']" if t != "text" else "input[type='text']", "name": name})
            elif t == "radio":
                if name:
                    if name not in seen_names:
                        seen_names.add(name)
                        groups.append({"type": "radio", "selector": f"input[name='{name}']", "name": name})
                else:
                    groups.append({"type": "radio", "selector": "input[type='radio']", "name": None})
            elif t == "checkbox":
                if name:
                    if name not in seen_names:
                        seen_names.add(name)
                        groups.append({"type": "checkbox", "selector": f"input[name='{name}']", "name": name})
                else:
                    groups.append({"type": "checkbox", "selector": "input[type='checkbox']", "name": None})
    return groups


def infer_question_type_from_html(element) -> str:
    """Infer question type from HTML structure."""
    if element.find("input", {"type": "radio"}):
        return "radio"
    if element.find("input", {"type": "checkbox"}):
        return "checkbox"
    if element.find("select"):
        return "dropdown"
    if element.find("textarea"):
        return "paragraph"
    if element.find("input", {"type": "text"}):
        return "short_answer"
    return "unknown"


def build_selectors_for_form_html(html_content: str, questions_or_ids: List[Any]) -> Dict[str, QuestionSelector]:
    """
    Parse form HTML and build 3-tier selector mapping for each question.
    
    Supports:
    - Google Forms (role="listitem", data-item-id)
    - Generic HTML forms (labels, names, proximity, index-based fallbacks)
    """
    soup = BeautifulSoup(html_content, "html.parser")
    selectors: Dict[str, QuestionSelector] = {}
    
    # 1. Normalize questions
    normalized_questions = []
    
    # Legacy support: if questions_or_ids is a list of strings (question IDs)
    if all(isinstance(q, str) for q in questions_or_ids):
        question_elements = soup.find_all("div", {"role": "listitem"})
        for idx, q_id in enumerate(questions_or_ids):
            q_elem = question_elements[idx] if idx < len(question_elements) else None
            q_text = ""
            q_type = "unknown"
            if q_elem:
                text_elem = q_elem.find("div", {"data-item-id": True}) or q_elem.find("span", {"class": "whsOnd"})
                q_text = text_elem.get_text(strip=True) if text_elem else ""
                q_type = infer_question_type_from_html(q_elem)
            
            normalized_questions.append({
                "id": q_id,
                "text": q_text,
                "type": q_type,
                "options": []
            })
    else:
        # Input is a list of Pydantic models or dicts
        for q in questions_or_ids:
            if hasattr(q, "model_dump"):
                q_dict = q.model_dump()
            elif hasattr(q, "__dict__"):
                q_dict = q.__dict__
            else:
                q_dict = dict(q)
            
            q_id = q_dict.get("id") or q_dict.get("question_id")
            q_text = q_dict.get("text") or q_dict.get("question_text") or ""
            q_type = q_dict.get("type") or q_dict.get("question_type") or q_dict.get("display_type") or "unknown"
            
            # Normalize scale/likert
            if q_type == "scale":
                q_type = "likert"
            elif q_type == "long_answer":
                q_type = "paragraph"
            elif q_type == "multiple_choice":
                q_type = "radio"
                
            normalized_questions.append({
                "id": q_id,
                "text": q_text,
                "type": q_type,
                "options": q_dict.get("options") or [],
                "google_form_id": q_dict.get("google_form_id")
            })

    # Get all input groups in DOM for Heuristic Fallbacks (Tier 3)
    dom_input_groups = get_all_input_groups(soup)
    
    # Counters to track indices of types mapped for Tier 3
    type_counts = {}
    
    for idx, q in enumerate(normalized_questions):
        q_id = q["id"]
        q_text = q["text"]
        q_type = q["type"]
        google_form_id = q.get("google_form_id")
        
        # Initialize selector object
        sel_obj = QuestionSelector(
            question_id=q_id,
            question_text=q_text,
            question_type=q_type
        )
        
        # Check if google_form_id container is present on the current page
        gform_element = None
        if google_form_id:
            gform_element = soup.find(lambda tag: tag.name == "div" and tag.has_attr("data-params") and google_form_id in tag.get("data-params", ""))
            if gform_element:
                sel_obj.label_selector = f"div[data-params*='{google_form_id}']"
                sel_obj.matching_confidence = 0.99
                sel_obj.match_strategy = "gform_params_id"
        
        # Find matching text node
        label_node = None
        if not gform_element:
            label_node = find_label_node(soup, q_text)
        
        if gform_element or label_node:
            # ----------------------------------------------------
            # TIER 1: Label-Based Match
            # ----------------------------------------------------
            if gform_element:
                # Already handled by google_form_id above
                pass
            
            # Case A: Google Forms data-item-id container
            # Look up parent chain for Google Form listitem or item container
            elif label_node.find_parent("div", {"data-item-id": True}):
                gform_container = label_node.find_parent("div", {"data-item-id": True})
                item_id = gform_container["data-item-id"]
                sel_obj.label_selector = f"div[data-item-id='{item_id}']"
                sel_obj.matching_confidence = 0.95
                sel_obj.match_strategy = "gform_item_id"
            
            # Case A2: Google Forms standard listitem/container role
            elif label_node.find_parent("div", {"role": "listitem"}):
                gform_listitem = label_node.find_parent("div", {"role": "listitem"})
                safe_text = q_text.replace("'", "\\'").replace('"', '\\"')
                sel_obj.label_selector = f"div[role='listitem']:has-text('{safe_text[:30]}')"
                sel_obj.matching_confidence = 0.92
                sel_obj.match_strategy = "gform_listitem"
            
            # Case B: Standard <label for="...">
            elif label_node.name == "label" and label_node.has_attr("for"):
                sel_obj.label_selector = f"#{label_node['for']}"
                sel_obj.matching_confidence = 0.90
                sel_obj.match_strategy = "label_for"
                
            # Case C: Label containing direct input child
            else:
                inner_inputs = label_node.find_all(["input", "textarea", "select"])
                inner_input = next((i for i in inner_inputs if i.name != "input" or i.get("type", "text").lower() != "hidden"), None)
                if inner_input:
                    if inner_input.has_attr("id"):
                        sel_obj.label_selector = f"#{inner_input['id']}"
                    elif inner_input.has_attr("name"):
                        sel_obj.label_selector = f"{inner_input.name}[name='{inner_input['name']}']"
                    else:
                        sel_obj.label_selector = f"{label_node.name}:has-text('{q_text[:20]}') {inner_input.name}"
                    sel_obj.matching_confidence = 0.85
                    sel_obj.match_strategy = "label_child"
            
            # ----------------------------------------------------
            # TIER 2: Proximity Match
            # ----------------------------------------------------
            # Traverse parents to find input fields in the same container
            curr = label_node if label_node else gform_element
            proximity_found = False
            for parent_level in range(4):
                if not curr:
                    break
                
                # Look for inputs in current parent node, skipping hidden elements
                inputs = curr.find_all(["input", "textarea", "select"])
                # Also look for custom Google Form roles
                custom_roles = curr.find_all("div", {"role": ["radio", "checkbox"]})
                inputs.extend(custom_roles)
                
                inputs = [i for i in inputs if i != label_node and i != gform_element and (i.name != "input" or i.get("type", "text").lower() != "hidden")]
                
                if inputs:
                    target_input = inputs[0]
                    # Generate proximity selector
                    if target_input.has_attr("name"):
                        if target_input.name == "input" and target_input.get("type") in ["radio", "checkbox"]:
                            sel_obj.proximity_selector = f"input[name='{target_input['name']}']"
                        else:
                            sel_obj.proximity_selector = f"{target_input.name}[name='{target_input['name']}']"
                    elif target_input.has_attr("id"):
                        sel_obj.proximity_selector = f"#{target_input['id']}"
                    else:
                        # Path traversal
                        if curr.has_attr("id"):
                            sel_obj.proximity_selector = f"#{curr['id']} {target_input.name if target_input.name != 'div' else 'div[role=\"' + target_input.get('role') + '\"]'}"
                        elif curr.has_attr("class") and curr["class"]:
                            class_str = ".".join(curr["class"])
                            sel_obj.proximity_selector = f".{class_str} {target_input.name if target_input.name != 'div' else 'div[role=\"' + target_input.get('role') + '\"]'}"
                            
                    if sel_obj.proximity_selector:
                        proximity_found = True
                        if not sel_obj.label_selector:
                            sel_obj.matching_confidence = 0.80
                            sel_obj.match_strategy = "proximity"
                        break
                curr = curr.parent

        # ----------------------------------------------------
        # TIER 3: Heuristic Fallback (Index-based)
        # ----------------------------------------------------
        # Match N-th question of type with N-th input group of type
        target_type = q_type
        # Map likert to radio group mapping
        if target_type == "likert":
            target_type = "radio"
            
        type_index = type_counts.get(target_type, 0)
        type_counts[target_type] = type_index + 1
        
        # Filter DOM groups by target_type
        matching_groups = [g for g in dom_input_groups if g["type"] == target_type or (target_type == "radio" and g["type"] == "radio")]
        
        if type_index < len(matching_groups):
            g = matching_groups[type_index]
            sel_obj.heuristic_selector = g["selector"]
            # If we don't have label or proximity strategies, use this
            if not sel_obj.label_selector and not sel_obj.proximity_selector:
                sel_obj.matching_confidence = 0.50
                sel_obj.match_strategy = "heuristic_index"
        else:
            # Absolute fallback: sequential elements on page
            if q_type == "paragraph":
                sel_obj.heuristic_selector = f"textarea >> nth={type_index}"
            elif q_type == "dropdown":
                sel_obj.heuristic_selector = f"select >> nth={type_index}"
            elif q_type in ["radio", "likert"]:
                sel_obj.heuristic_selector = f"input[type='radio'] >> nth={type_index}"
            elif q_type == "checkbox":
                sel_obj.heuristic_selector = f"input[type='checkbox'] >> nth={type_index}"
            else:
                sel_obj.heuristic_selector = f"input[type='text'] >> nth={type_index}"
                
            if not sel_obj.label_selector and not sel_obj.proximity_selector:
                sel_obj.matching_confidence = 0.40
                sel_obj.match_strategy = "nth_fallback"
                
        selectors[q_id] = sel_obj

    return selectors


class PlaywrightSelectorStrategy:
    """Manages selector selection and retry logic for form filling."""
    
    def __init__(self, selectors: Dict[str, QuestionSelector]):
        self.selectors = selectors
        self.selector_attempt_count: Dict[str, int] = {}
        self.selector_success_rate: Dict[str, float] = {}
    
    def get_next_selector(self, question_id: str) -> Optional[str]:
        """Get the next selector to try for a question."""
        if question_id not in self.selectors:
            return None
        
        selector_obj = self.selectors[question_id]
        attempts = self.selector_attempt_count.get(question_id, 0)
        selectors = selector_obj.get_selectors_in_order()
        
        if attempts >= len(selectors):
            return None
        
        return selectors[attempts][0]
    
    def record_attempt(self, question_id: str, success: bool):
        """Record if a selector attempt succeeded."""
        self.selector_attempt_count[question_id] = self.selector_attempt_count.get(question_id, 0) + 1
        current = self.selector_success_rate.get(question_id, 0.0)
        self.selector_success_rate[question_id] = (current + (1.0 if success else 0.0)) / 2
    
    def should_retry(self, question_id: str) -> bool:
        """Determine if we should retry with next selector."""
        attempts = self.selector_attempt_count.get(question_id, 0)
        selector_obj = self.selectors.get(question_id)
        if not selector_obj:
            return False
        
        selectors = selector_obj.get_selectors_in_order()
        return attempts < len(selectors)
