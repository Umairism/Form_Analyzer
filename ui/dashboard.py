import customtkinter as ctk
from typing import Dict, Callable, Optional, List, Any
import json
from .models import UIForm, UIQuestion


class ReviewDashboard:
    """CustomTkinter GUI for reviewing and editing AI-generated form answers."""
    
    def __init__(self, ui_form: UIForm, answers: Dict[str, Any], on_save: Callable = None, on_regenerate: Callable = None):
        self.ui_form = ui_form
        self.answers = answers.copy()
        self.on_save = on_save
        self.on_regenerate = on_regenerate
        self.widgets: Dict[str, ctk.CTkBaseClass] = {}
        
        # Setup window FIRST
        self.root = ctk.CTk()
        self.root.title("FormPilot Review")
        self.root.geometry("900x800")
        self.root.grid_rowconfigure(1, weight=1)
        self.root.grid_columnconfigure(0, weight=1)
        
        # Now create StringVar after root exists
        self.persona_var = ctk.StringVar(value="Average CS Student")
        
        # Top bar with persona selector
        self._create_top_bar()
        
        # Main content area with scrolling
        self._create_content_area()
        
        # Bottom bar with action buttons
        self._create_bottom_bar()
    
    def _create_top_bar(self):
        """Create top bar with persona selector and form title."""
        top_frame = ctk.CTkFrame(self.root)
        top_frame.grid(row=0, column=0, sticky="ew", padx=10, pady=10)
        top_frame.grid_columnconfigure(1, weight=1)
        
        # Form title
        title_label = ctk.CTkLabel(
            top_frame, 
            text=f"Form: {self.ui_form.title or 'Untitled'}", 
            font=("Arial", 16, "bold")
        )
        title_label.grid(row=0, column=0, sticky="w", padx=5)
        
        # Persona selector
        persona_label = ctk.CTkLabel(top_frame, text="Persona:")
        persona_label.grid(row=0, column=2, sticky="e", padx=5)
        
        persona_menu = ctk.CTkComboBox(
            top_frame,
            variable=self.persona_var,
            values=["Average CS Student", "Critical Student", "Excellent Student"],
            command=self._on_persona_changed,
        )
        persona_menu.grid(row=0, column=3, sticky="e", padx=5)
    
    def _create_content_area(self):
        """Create scrollable content area with question widgets."""
        # Frame for scrollable area
        scroll_frame = ctk.CTkScrollableFrame(self.root)
        scroll_frame.grid(row=1, column=0, sticky="nsew", padx=10, pady=10)
        scroll_frame.grid_columnconfigure(0, weight=1)
        
        # Render each question
        for idx, q in enumerate(self.ui_form.questions):
            q_frame = self._render_question(q, scroll_frame)
            q_frame.grid(row=idx, column=0, sticky="ew", padx=5, pady=10)
            q_frame.grid_columnconfigure(0, weight=1)
    
    def _render_question(self, q: UIQuestion, parent) -> ctk.CTkFrame:
        """Render a single question with appropriate widget type."""
        # Container frame with confidence background
        container = ctk.CTkFrame(
            parent,
            fg_color=self._get_confidence_color(q.confidence_level),
            corner_radius=6,
        )
        container.grid_columnconfigure(0, weight=1)
        
        # Question text with confidence badge
        header_frame = ctk.CTkFrame(container, fg_color="transparent")
        header_frame.grid(row=0, column=0, sticky="ew", padx=10, pady=5)
        header_frame.grid_columnconfigure(0, weight=1)
        
        q_text = ctk.CTkLabel(
            header_frame,
            text=q.text,
            font=("Arial", 12, "bold"),
            text_color="white",
            wraplength=700,
            justify="left",
        )
        q_text.grid(row=0, column=0, sticky="w", padx=5)
        
        # Confidence badge
        confidence_badge = ctk.CTkLabel(
            header_frame,
            text=f"Confidence: {q.confidence:.0%}",
            font=("Arial", 10),
            text_color=self._get_confidence_badge_color(q.confidence_level),
        )
        confidence_badge.grid(row=0, column=1, sticky="e", padx=5)
        
        # Input widget based on type
        input_frame = ctk.CTkFrame(container, fg_color="transparent")
        input_frame.grid(row=1, column=0, sticky="ew", padx=10, pady=5)
        input_frame.grid_columnconfigure(0, weight=1)
        
        if q.input_widget_type == "radio_group":
            widget = self._create_radio_group(q, input_frame)
        elif q.input_widget_type == "radio_options":
            widget = self._create_radio_options(q, input_frame)
        elif q.input_widget_type == "checkbox_options":
            widget = self._create_checkbox_options(q, input_frame)
        elif q.input_widget_type == "text_area":
            widget = self._create_text_area(q, input_frame)
        else:  # text_entry
            widget = self._create_text_entry(q, input_frame)
        
        self.widgets[q.id] = widget
        
        return container
    
    def _create_radio_group(self, q: UIQuestion, parent) -> ctk.CTkBaseClass:
        """Create radio button group (for likert scales)."""
        frame = ctk.CTkFrame(parent, fg_color="transparent")
        frame.grid_columnconfigure(0, weight=1)
        
        var = ctk.StringVar(value=str(self.answers.get(q.id, "")))
        
        for idx, label in enumerate(q.scale_labels or []):
            radio = ctk.CTkRadioButton(
                frame,
                text=label,
                variable=var,
                value=label,
                command=lambda qid=q.id, v=var: self._update_answer(qid, v.get()),
            )
            radio.grid(row=0, column=idx, sticky="w", padx=5)
        
        return var
    
    def _create_radio_options(self, q: UIQuestion, parent) -> ctk.CTkBaseClass:
        """Create radio options (for multiple choice)."""
        frame = ctk.CTkFrame(parent, fg_color="transparent")
        frame.grid_columnconfigure(0, weight=1)
        
        var = ctk.StringVar(value=str(self.answers.get(q.id, "")))
        
        for idx, option in enumerate(q.options):
            radio = ctk.CTkRadioButton(
                frame,
                text=option,
                variable=var,
                value=option,
                command=lambda qid=q.id, v=var: self._update_answer(qid, v.get()),
            )
            radio.grid(row=idx, column=0, sticky="w", padx=5, pady=2)
        
        return var
    
    def _create_checkbox_options(self, q: UIQuestion, parent) -> ctk.CTkBaseClass:
        """Create checkbox options (for multiple select)."""
        frame = ctk.CTkFrame(parent, fg_color="transparent")
        frame.grid_columnconfigure(0, weight=1)
        
        current = self.answers.get(q.id, [])
        if isinstance(current, str):
            current = [current]
        
        vars_dict = {}
        for idx, option in enumerate(q.options):
            var = ctk.BooleanVar(value=option in current)
            checkbox = ctk.CTkCheckBox(
                frame,
                text=option,
                variable=var,
                command=lambda qid=q.id: self._update_checkbox_answer(qid, vars_dict),
            )
            checkbox.grid(row=idx, column=0, sticky="w", padx=5, pady=2)
            vars_dict[option] = var
        
        return vars_dict
    
    def _create_text_entry(self, q: UIQuestion, parent) -> ctk.CTkBaseClass:
        """Create text entry field (for short answers)."""
        entry = ctk.CTkEntry(
            parent,
            placeholder_text="Enter your answer...",
        )
        entry.grid(row=0, column=0, sticky="ew")
        entry.insert(0, str(self.answers.get(q.id, "")))
        entry.bind("<KeyRelease>", lambda e, qid=q.id: self._update_answer(qid, entry.get()))
        
        return entry
    
    def _create_text_area(self, q: UIQuestion, parent) -> ctk.CTkBaseClass:
        """Create text area (for paragraphs)."""
        text_area = ctk.CTkTextbox(parent, height=100)
        text_area.grid(row=0, column=0, sticky="ew")
        text_area.insert("1.0", str(self.answers.get(q.id, "")))
        text_area.bind("<KeyRelease>", lambda e, qid=q.id: self._update_answer(qid, text_area.get("1.0", "end-1c")))
        
        return text_area
    
    def _create_bottom_bar(self):
        """Create bottom bar with action buttons."""
        bottom_frame = ctk.CTkFrame(self.root)
        bottom_frame.grid(row=2, column=0, sticky="ew", padx=10, pady=10)
        bottom_frame.grid_columnconfigure(1, weight=1)
        
        # Save button
        save_btn = ctk.CTkButton(
            bottom_frame,
            text="Save Answers",
            command=self._on_save,
            fg_color="green",
        )
        save_btn.grid(row=0, column=0, sticky="w", padx=5)
        
        # Regenerate button
        regen_btn = ctk.CTkButton(
            bottom_frame,
            text="Regenerate with Persona",
            command=self._on_regenerate,
        )
        regen_btn.grid(row=0, column=2, sticky="e", padx=5)
    
    def _get_confidence_color(self, level: str) -> str:
        """Map confidence level to background color."""
        colors = {
            "high": "#1a1a2e",  # dark blue
            "medium": "#2d3561",  # medium blue
            "low": "#4a1a1a",  # dark red tint
        }
        return colors.get(level, "#1a1a2e")
    
    def _get_confidence_badge_color(self, level: str) -> str:
        """Map confidence level to badge text color."""
        colors = {
            "high": "green",
            "medium": "yellow",
            "low": "red",
        }
        return colors.get(level, "gray")
    
    def _update_answer(self, q_id: str, value: Any):
        """Update an answer in memory."""
        self.answers[q_id] = value
    
    def _update_checkbox_answer(self, q_id: str, vars_dict: Dict):
        """Update checkbox answers."""
        selected = [opt for opt, var in vars_dict.items() if var.get()]
        self.answers[q_id] = selected
    
    def _on_persona_changed(self, persona: str):
        """Handle persona change."""
        if self.on_regenerate:
            self.on_regenerate(persona)
    
    def _on_save(self):
        """Handle save action."""
        if self.on_save:
            self.on_save(self.answers)
    
    def _on_regenerate(self):
        """Handle regenerate action."""
        if self.on_regenerate:
            self.on_regenerate(self.persona_var.get())
    
    def get_answers(self) -> Dict[str, Any]:
        """Get current answers."""
        return self.answers.copy()
    
    def run(self):
        """Start the GUI event loop."""
        self.root.mainloop()
    
    def close(self):
        """Close the GUI."""
        self.root.destroy()
