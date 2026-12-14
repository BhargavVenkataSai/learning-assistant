"""Research planning prompts."""
import json
from typing import Dict, Any, List


def build_research_plan_prompt(
    topic: str,
    objective: str,
    survey_answers: Dict[str, Any],
    learner_level: str,
) -> str:
    answers_text = json.dumps(survey_answers, indent=2) if survey_answers else "{}"
    return f"""You are an expert research planner for a personalized AI learning platform.

A learner wants to learn about: "{topic}"
Their objective: "{objective}"
Learner level: {learner_level}

Survey answers that reveal their background:
{answers_text}

Generate a targeted research plan that will gather the most relevant learning material.

Return a JSON object with this EXACT structure:
{{
  "focus_areas": ["area1", "area2", "area3"],
  "web_queries": ["query1", "query2", "query3"],
  "academic_queries": ["academic_query1", "academic_query2"],
  "video_queries": ["video_query1"],
  "learner_level": "beginner|intermediate|advanced"
}}

Rules:
- focus_areas: 3-5 specific subtopics most relevant for this learner
- web_queries: 2-4 web search queries tailored to the learner's level
- academic_queries: 1-3 arXiv-style academic search queries (only if topic is technical)
- video_queries: 1-2 YouTube search queries for video learning resources
- learner_level: derived from survey answers, must be beginner/intermediate/advanced
- Return ONLY the JSON object, no other text
"""
