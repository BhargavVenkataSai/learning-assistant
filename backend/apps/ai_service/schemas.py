"""
Pydantic v2 schemas for AI-generated structured outputs.

These are SEPARATE from Django models.
Flow: Groq → JSON → Pydantic validation → Django model persistence.
Never persist raw, unvalidated AI output.
"""
from typing import List, Optional, Dict, Any
from pydantic import BaseModel, Field, field_validator, model_validator


# ---------------------------------------------------------------------------
# Phase 6 Schemas
# ---------------------------------------------------------------------------

class SurveyQuestionSchema(BaseModel):
    """Schema for a single AI-generated survey question."""
    question_key: str
    question_text: str
    question_type: str  # SINGLE_CHOICE | MULTI_CHOICE | TEXT
    options: List[str] = Field(default_factory=list)
    order: int = 0

    @field_validator("question_type")
    @classmethod
    def validate_type(cls, v: str) -> str:
        allowed = {"SINGLE_CHOICE", "MULTI_CHOICE", "TEXT"}
        v = v.upper().replace("-", "_").replace(" ", "_")
        if v not in allowed:
            v = "SINGLE_CHOICE"
        return v

    @field_validator("options", mode="before")
    @classmethod
    def validate_options(cls, v):
        if not isinstance(v, list):
            return []
        return [str(item) for item in v if item]


class SurveySchema(BaseModel):
    """Schema for an AI-generated survey."""
    questions: List[SurveyQuestionSchema]

    @field_validator("questions")
    @classmethod
    def validate_min_questions(cls, v):
        if len(v) < 3:
            raise ValueError("Survey must have at least 3 questions.")
        return v[:10]  # cap at 10


class ResearchPlanSchema(BaseModel):
    """Schema for the AI-generated research plan."""
    focus_areas: List[str] = Field(default_factory=list)
    web_queries: List[str] = Field(default_factory=list)
    academic_queries: List[str] = Field(default_factory=list)
    video_queries: List[str] = Field(default_factory=list)
    learner_level: str = "beginner"

    @field_validator("focus_areas", "web_queries", "academic_queries", "video_queries", mode="before")
    @classmethod
    def ensure_list_of_strings(cls, v):
        if not isinstance(v, list):
            return []
        return [str(item) for item in v if item][:10]

    @field_validator("learner_level")
    @classmethod
    def normalize_level(cls, v: str) -> str:
        v = v.lower().strip()
        if v not in ("beginner", "intermediate", "advanced"):
            return "beginner"
        return v


class LearningModuleSchema(BaseModel):
    """Schema for a single AI-generated learning module."""
    title: str
    description: str
    order: int
    estimated_minutes: int = 30
    key_concepts: List[str] = Field(default_factory=list)

    @field_validator("estimated_minutes", mode="before")
    @classmethod
    def clamp_minutes(cls, v):
        try:
            return max(10, min(int(v), 180))
        except (TypeError, ValueError):
            return 30

    @field_validator("key_concepts", mode="before")
    @classmethod
    def ensure_list(cls, v):
        if not isinstance(v, list):
            return []
        return [str(c) for c in v][:10]


class LearningPlanSchema(BaseModel):
    """Schema for the full AI-generated learning plan (curriculum)."""
    title: str
    overview: str
    estimated_total_hours: float = 1.0
    modules: List[LearningModuleSchema]
    learning_progression: str = ""  # e.g. "Foundations → Application → Mastery"

    @field_validator("modules")
    @classmethod
    def validate_modules(cls, v):
        if len(v) < 1:
            raise ValueError("Curriculum must have at least 1 module.")
        return v[:12]  # cap at 12 modules

    @field_validator("estimated_total_hours", mode="before")
    @classmethod
    def clamp_hours(cls, v):
        try:
            return max(0.5, min(float(v), 100.0))
        except (TypeError, ValueError):
            return 2.0


# ---------------------------------------------------------------------------
# Phase 8 Schemas
# ---------------------------------------------------------------------------

class CitationRefSchema(BaseModel):
    """Inline citation reference produced by the lesson engine."""
    inline_ref_id: str  # e.g. "1", "2"
    source_id: str      # UUID of the ResearchSource — must exist in DB
    claim_text: str = ""


class LessonSchema(BaseModel):
    """Schema for a single AI-generated lesson."""
    title: str
    content_markdown: str
    mermaid_diagram: str = ""  # Optional Mermaid diagram definition
    practical_example: str = ""
    practical_exercise: str = ""
    citations: List[CitationRefSchema] = Field(default_factory=list)

    @field_validator("content_markdown")
    @classmethod
    def validate_content(cls, v: str) -> str:
        if len(v.strip()) < 50:
            raise ValueError("Lesson content is too short.")
        return v

    @field_validator("mermaid_diagram", mode="before")
    @classmethod
    def clean_mermaid(cls, v):
        if not v:
            return ""
        # Strip any surrounding backtick fences if LLM includes them
        v = str(v).strip()
        if v.startswith("```mermaid"):
            v = v[10:]
        if v.startswith("```"):
            v = v[3:]
        if v.endswith("```"):
            v = v[:-3]
        return v.strip()


class QuizOptionSchema(BaseModel):
    option_text: str
    order: int


class QuizQuestionSchema(BaseModel):
    question_text: str
    options: List[QuizOptionSchema]
    correct_option_index: int
    explanation: str
    order: int

    @model_validator(mode="after")
    def validate_options(self):
        orders = {option.order for option in self.options}
        if len(orders) < 2 or len(orders) != len(self.options):
            raise ValueError("Quiz options must have at least two distinct order indexes.")
        if self.correct_option_index not in orders:
            raise ValueError("The correct answer must match a quiz option's order index.")
        return self


class QuizSchema(BaseModel):
    questions: List[QuizQuestionSchema]

    @field_validator("questions")
    @classmethod
    def validate_questions(cls, v):
        if len(v) < 2:
            raise ValueError("Quiz must have at least 2 questions.")
        return v[:8]  # cap at 8
