"""Survey generation prompts."""


def build_survey_prompt(topic: str, objective: str, learner_level: str = "unknown") -> str:
    return f"""You are an expert educational AI. Generate a personalized diagnostic survey.

TOPIC: {topic}
OBJECTIVE: {objective}
LEARNER LEVEL (if known): {learner_level}

Generate EXACTLY 7 diagnostic questions that will help understand:
1. Prior knowledge level (beginner/intermediate/advanced)
2. Specific learning goal within the topic
3. Subtopics of most interest
4. Preferred learning format (visual, code-first, conceptual, analogy)
5. Preferred difficulty curve
6. Career stage (student/professional/career-switcher)
7. Open notes / specific requirements

Return a JSON object with this exact structure:
{{
  "questions": [
    {{
      "question_key": "prior_knowledge",
      "question_text": "...",
      "question_type": "SINGLE_CHOICE",
      "options": ["Complete Beginner", "Some Familiarity", "Intermediate", "Advanced"],
      "order": 0
    }},
    ...
  ]
}}

Rules:
- question_type must be SINGLE_CHOICE, MULTI_CHOICE, or TEXT
- options list must be non-empty for SINGLE_CHOICE and MULTI_CHOICE
- TEXT questions have empty options list
- question_key must be unique, lowercase snake_case
- Return ONLY the JSON object, no other text
"""
