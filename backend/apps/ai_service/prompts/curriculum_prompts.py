"""Curriculum generation prompts."""
import json
from typing import Dict, Any, List

def build_curriculum_prompt(
    topic: str,
    objective: str,
    survey_answers: Dict[str, Any],
    learner_level: str,
    research_summaries: List[str]
) -> str:
    answers_text = json.dumps(survey_answers, indent=2) if survey_answers else "{}"
    sources_text = "\n".join(f"- {s}" for s in research_summaries) if research_summaries else "No sources available."
    
    return f"""You are an expert curriculum designer for a personalized AI learning platform.

A learner wants to learn about: "{topic}"
Their objective: "{objective}"
Learner level: {learner_level}

Survey answers that reveal their background and preferences:
{answers_text}

Research summaries gathered on the topic:
{sources_text}

Design a comprehensive, structured curriculum (Learning Plan) for this learner.
The curriculum should consist of a series of modules that progressively build knowledge.

Return a JSON object with this EXACT structure:
{{
  "title": "A descriptive title for the learning plan",
  "overview": "A short overview of what will be covered",
  "estimated_total_hours": 2.5,
  "modules": [
    {{
      "title": "Module 1: Title",
      "description": "What this module covers",
      "order": 1,
      "estimated_minutes": 30,
      "key_concepts": ["concept 1", "concept 2"]
    }},
    ...
  ],
  "learning_progression": "A brief sentence describing the learning path."
}}

Rules:
- The curriculum must have between 1 and 12 modules.
- Ensure the difficulty matches the learner level ({learner_level}).
- Incorporate the research summaries to ensure the curriculum covers the most relevant topics.
- Modules must be logically ordered.
- Return ONLY the JSON object, no other text.
"""
