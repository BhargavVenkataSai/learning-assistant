"""
Survey generator service layer.
Provides an abstract interface and a deterministic topic-tailored implementation,
ready to be swapped with a Groq-powered implementation in future phases.
"""
from abc import ABC, abstractmethod
from typing import List, Dict, Any, Optional


class BaseSurveyGenerator(ABC):
    """
    Abstract interface for generating survey questions for a learning topic.
    """

    @abstractmethod
    def generate_questions(
        self,
        topic: str,
        objective: str = "",
        learner_profile: Optional[Any] = None
    ) -> List[Dict[str, Any]]:
        """
        Generate a list of survey question dictionaries.
        Each dictionary must contain:
        - question_key (str)
        - question_text (str)
        - question_type (str: SINGLE_CHOICE, MULTI_CHOICE, TEXT)
        - options (List[str])
        - order (int)
        """
        pass


class DeterministicSurveyGenerator(BaseSurveyGenerator):
    """
    Deterministic topic-aware survey generator.
    Creates structured diagnostic questions tailored to the input topic.
    """

    def generate_questions(
        self,
        topic: str,
        objective: str = "",
        learner_profile: Optional[Any] = None
    ) -> List[Dict[str, Any]]:
        topic_clean = topic.strip().title()

        # Dynamic subtopics based on keywords in the topic
        t_lower = topic.lower()
        if "python" in t_lower or "django" in t_lower or "fastapi" in t_lower:
            subtopic_options = [
                "Core Syntax & Data Structures",
                "Object-Oriented Programming & Design Patterns",
                "RESTful APIs & Request-Response Lifecycles",
                "Database ORM & PostgreSQL Integration",
                "Authentication, Security & Testing",
            ]
        elif "react" in t_lower or "frontend" in t_lower or "javascript" in t_lower:
            subtopic_options = [
                "Component Architecture & Hooks",
                "State Management & Context API",
                "Routing & Navigation",
                "API Consumption & Async Data Fetching",
                "Performance Optimization & Tailwind UI",
            ]
        elif "machine learning" in t_lower or "ai" in t_lower or "data science" in t_lower:
            subtopic_options = [
                "Foundational Math & Linear Algebra",
                "Supervised & Unsupervised Learning Algorithms",
                "Model Training, Evaluation & Metrics",
                "Deep Learning & Neural Architectures",
                "Real-World Deployment & ML Pipelines",
            ]
        else:
            subtopic_options = [
                f"Core Fundamentals of {topic_clean}",
                f"Architecture, Design & Core Mechanisms in {topic_clean}",
                f"Hands-on Practical Examples & Projects in {topic_clean}",
                f"Best Practices, Performance & Common Pitfalls in {topic_clean}",
                f"Real-World Industry Applications of {topic_clean}",
            ]

        questions = [
            {
                "question_key": "prior_knowledge",
                "question_text": f"What is your current familiarity with {topic_clean}?",
                "question_type": "SINGLE_CHOICE",
                "options": [
                    "Complete Beginner (No prior experience)",
                    "Basic Familiarity (Know high-level concepts and basic syntax)",
                    "Intermediate (Built small projects or used in coursework/work)",
                    "Advanced (Experienced developer seeking deep mastery)",
                ],
                "order": 0,
            },
            {
                "question_key": "learning_objective",
                "question_text": f"What is your primary goal for studying {topic_clean}?",
                "question_type": "SINGLE_CHOICE",
                "options": [
                    "Build full-stack, production-grade real-world applications",
                    "Prepare for technical interviews and coding assessments",
                    "Gain deep academic and conceptual mastery",
                    "Quick practical crash course for immediate project requirements",
                ],
                "order": 1,
            },
            {
                "question_key": "subtopics_focus",
                "question_text": f"Which specific areas of {topic_clean} do you want to focus on?",
                "question_type": "MULTI_CHOICE",
                "options": subtopic_options,
                "order": 2,
            },
            {
                "question_key": "preferred_difficulty",
                "question_text": "What learning pace and difficulty curve do you prefer?",
                "question_type": "SINGLE_CHOICE",
                "options": [
                    "Gentle & Step-by-Step (Clear basics and analogies first)",
                    "Balanced & Progressive (Steady increase in technical depth)",
                    "Intense & Fast-Paced (Deep-dive into advanced mechanics)",
                ],
                "order": 3,
            },
            {
                "question_key": "explanation_style",
                "question_text": "What explanation style helps you learn most effectively?",
                "question_type": "SINGLE_CHOICE",
                "options": [
                    "Code-First (Practical snippets and walkthroughs)",
                    "Conceptual (Underlying mechanics and principles)",
                    "Visual & Diagrams (Flowcharts and architectural diagrams)",
                    "Problem-Solving (Interactive exercises and challenges)",
                ],
                "order": 4,
            },
            {
                "question_key": "career_stage",
                "question_text": "What best describes your current career stage?",
                "question_type": "SINGLE_CHOICE",
                "options": [
                    "Early-Year College / University Student",
                    "Final-Year Student / Campus Placement Candidate",
                    "Recent Graduate & Active Job Seeker",
                    "Working Professional Software Engineer",
                    "Career Switcher Transitioning into Tech",
                ],
                "order": 5,
            },
            {
                "question_key": "specific_notes",
                "question_text": f"Are there any specific concepts, libraries, or questions regarding {topic_clean} you want addressed?",
                "question_type": "TEXT",
                "options": [],
                "order": 6,
            },
        ]

        return questions


# Default generator instance for Phase 2-4
default_survey_generator = DeterministicSurveyGenerator()
