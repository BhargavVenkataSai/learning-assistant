"""Lesson generation prompts."""
import json
from typing import Dict, Any, List

def build_lesson_prompt(
    topic: str,
    objective: str,
    survey_answers: Dict[str, Any],
    learner_level: str,
    module_title: str,
    module_description: str,
    rag_context: List[Dict[str, Any]]
) -> str:
    answers_text = json.dumps(survey_answers, indent=2) if survey_answers else "{}"
    
    # Format RAG context with source IDs so the LLM can cite them
    context_text = ""
    if rag_context:
        for i, chunk in enumerate(rag_context, 1):
            source_id = chunk.get("source_id", "unknown")
            content = chunk.get("content", "")
            context_text += f"--- Source {i} (ID: {source_id}) ---\n{content}\n\n"
    else:
        context_text = "No specific research context available."

    return f"""You are an expert educator creating a personalized lesson for a learner.

COURSE TOPIC: "{topic}"
LEARNER OBJECTIVE: "{objective}"
LEARNER LEVEL: {learner_level}

MODULE TITLE: "{module_title}"
MODULE DESCRIPTION: "{module_description}"

Survey answers (preferences and background):
{answers_text}

RESEARCH CONTEXT (Use this to provide accurate, factual information):
{context_text}

Create a highly engaging, detailed lesson in Markdown format.

Return a JSON object with this EXACT structure:
{{
  "title": "A descriptive title for the lesson",
  "content_markdown": "The main lesson content formatted in Markdown. DO NOT include the title as an h1 here. Use h2, h3, bold, lists, etc. Ensure it is comprehensive and educational. Minimum 200 words. When referencing facts from the research context, include inline citations like [1] or [2] that correspond to the citations list.",
  "mermaid_diagram": "A valid mermaid.js graph definition (e.g., 'graph TD; A-->B;') that illustrates a key concept from the lesson. Leave empty string if not applicable.",
  "practical_example": "A concrete, practical example demonstrating the concept. If coding is relevant, include code snippets.",
  "practical_exercise": "A short exercise or prompt for the learner to apply what they've learned.",
  "citations": [
    {{
      "inline_ref_id": "1",
      "source_id": "The exact source ID from the RESEARCH CONTEXT",
      "claim_text": "A brief summary of the claim being cited"
    }}
  ]
}}

Rules:
- The content must match the learner's level and preferences.
- If you use information from the Research Context, you MUST add a citation to the `citations` list with the correct `source_id`.
- The `inline_ref_id` in the `citations` list must match the inline citation (e.g., [1]) used in `content_markdown`.
- Return ONLY the JSON object, no other text.
"""

def build_quiz_prompt(
    module_title: str,
    lesson_contents: List[str],
    learner_level: str
) -> str:
    lessons_text = "\n\n--- Lesson ---\n".join(lesson_contents)
    
    return f"""You are an expert educator creating a knowledge check quiz.

MODULE TITLE: "{module_title}"
LEARNER LEVEL: {learner_level}

LESSON CONTENT:
{lessons_text}

Generate a 3-5 question multiple-choice quiz based on the lesson content.
The difficulty should match the learner level.

Return a JSON object with this EXACT structure:
{{
  "questions": [
    {{
      "question_text": "The text of the question",
      "options": [
        {{"option_text": "Option A", "order": 0}},
        {{"option_text": "Option B", "order": 1}},
        {{"option_text": "Option C", "order": 2}},
        {{"option_text": "Option D", "order": 3}}
      ],
      "correct_option_index": 1,
      "explanation": "Why Option B is the correct answer",
      "order": 1
    }},
    ...
  ]
}}

Rules:
- Generate 3 to 5 questions.
- Each question must have exactly 4 options.
- The correct_option_index must be the integer index (0-3) of the correct option.
- Return ONLY the JSON object, no other text.
"""
