"""
Phase 11: Learner Profile Adaptation from Feedback.

Deterministic, rule-based analyzer that derives LearnerProfile preference
changes from accumulated evidence (LearningFeedback + QuizAttempt history).

Design constraints:
- No LLM/Groq calls — fully deterministic and testable.
- Conservative: prefers accumulated evidence across sessions over a single
  weak signal.
- Only uses preference values already defined on LearnerProfile.
- Every actual profile change produces exactly one LearnerPreferenceHistory
  record (append-only audit trail).
"""
import logging

from apps.learning.models import LearningFeedback, QuizAttempt
from apps.profiles.models import LearnerProfile, LearnerPreferenceHistory

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Evidence thresholds
# ---------------------------------------------------------------------------

# Minimum number of feedback records with a non-neutral difficulty rating
# before difficulty is adapted from feedback alone.
MIN_DIFFICULTY_FEEDBACK_SIGNALS = 2

# Minimum number of quiz attempts before quiz performance alone can adapt
# difficulty.
MIN_QUIZ_ATTEMPTS_FOR_ADAPTATION = 3

# Average score ratio required to consider increasing difficulty.
QUIZ_HIGH_PERFORMANCE_RATIO = 0.85

# Average score ratio below which difficulty is considered too hard.
QUIZ_LOW_PERFORMANCE_RATIO = 0.4


def _step_difficulty(current: str, direction: str) -> str | None:
    """
    Move preferred_difficulty one step up ("increase") or down ("decrease").
    Returns None when the profile is already at the boundary.
    """
    ladder = [
        LearnerProfile.PreferredDifficulty.BEGINNER,
        LearnerProfile.PreferredDifficulty.INTERMEDIATE,
        LearnerProfile.PreferredDifficulty.ADVANCED,
    ]
    try:
        idx = ladder.index(current)
    except ValueError:
        return None
    if direction == "increase":
        return ladder[idx + 1] if idx + 1 < len(ladder) else None
    if direction == "decrease":
        return ladder[idx - 1] if idx - 1 >= 0 else None
    return None


def _analyze_feedback_difficulty(feedbacks) -> str | None:
    """
    Derive a difficulty direction from accumulated feedback difficulty ratings.

    Returns "increase", "decrease", or None. Neutral (JUST_RIGHT) ratings are
    ignored — they neither support nor oppose a change.
    """
    hard = sum(1 for f in feedbacks if f.difficulty_rating == LearningFeedback.DifficultyChoices.TOO_HARD)
    easy = sum(1 for f in feedbacks if f.difficulty_rating == LearningFeedback.DifficultyChoices.TOO_EASY)
    signals = hard + easy
    if signals < MIN_DIFFICULTY_FEEDBACK_SIGNALS:
        return None
    if hard == signals:
        return "decrease"
    if easy == signals:
        return "increase"
    return None  # conflicting evidence


def _analyze_quiz_performance(attempts) -> str | None:
    """
    Derive a difficulty direction from quiz attempt history.

    Returns "increase", "decrease", or None. Only acts when there are enough
    attempts and performance is consistently on one side of the thresholds.
    """
    if attempts.count() < MIN_QUIZ_ATTEMPTS_FOR_ADAPTATION:
        return None
    total = sum(a.total_questions for a in attempts)
    if total == 0:
        return None
    ratio = sum(a.score for a in attempts) / total
    if ratio >= QUIZ_HIGH_PERFORMANCE_RATIO:
        return "increase"
    if ratio < QUIZ_LOW_PERFORMANCE_RATIO:
        return "decrease"
    return None


def _analyze_explanation_style(feedbacks, profile: LearnerProfile) -> str | None:
    """
    Map wants_more_examples / wants_more_practical onto an existing
    ExplanationStyle value. Only suggests a change when the current style
    does not already favor examples/code.
    """
    wants_examples = any(f.wants_more_examples or f.wants_more_practical for f in feedbacks)
    if not wants_examples:
        return None
    if profile.explanation_style == LearnerProfile.ExplanationStyle.CODE_FIRST:
        return None  # already examples/code-first
    return LearnerProfile.ExplanationStyle.CODE_FIRST


def _record_change(user, profile, key, old_value, new_value, source, session, reason):
    """Persist a profile change and its append-only history record."""
    setattr(profile, key, new_value)
    profile.save(update_fields=[key, "updated_at"])
    LearnerPreferenceHistory.objects.create(
        user=user,
        preference_key=key,
        old_value=old_value or "",
        new_value=new_value,
        source=source,
        session=session,
        reason=reason,
    )
    logger.info(
        "Adapted %s for user %s: %s -> %s (%s)",
        key, user.username, old_value, new_value, source,
    )


def analyze_and_adapt(user, session=None) -> list:
    """
    Analyze accumulated evidence for `user` and adapt their LearnerProfile.

    Pipeline: LearningFeedback + QuizAttempt history -> analyzer ->
    updated LearnerProfile -> LearnerPreferenceHistory records.

    Returns the list of created LearnerPreferenceHistory records (empty when
    evidence did not support any change).
    """
    profile, _ = LearnerProfile.objects.get_or_create(user=user)

    feedbacks = LearningFeedback.objects.filter(user=user).order_by("created_at")
    attempts = QuizAttempt.objects.filter(user=user).order_by("attempted_at")

    created_records = []

    # --- Difficulty adaptation (feedback evidence) -------------------------
    direction = _analyze_feedback_difficulty(feedbacks)
    if direction:
        new_value = _step_difficulty(profile.preferred_difficulty, direction)
        if new_value and new_value != profile.preferred_difficulty:
            hard = feedbacks.filter(
                difficulty_rating=LearningFeedback.DifficultyChoices.TOO_HARD
            ).count()
            easy = feedbacks.filter(
                difficulty_rating=LearningFeedback.DifficultyChoices.TOO_EASY
            ).count()
            if direction == "decrease":
                reason = (
                    f"{hard} session(s) rated content TOO_HARD; "
                    f"lowering preferred difficulty."
                )
            else:
                reason = (
                    f"{easy} session(s) rated content TOO_EASY; "
                    f"raising preferred difficulty."
                )
            old_value = profile.preferred_difficulty
            _record_change(
                user, profile, "preferred_difficulty", old_value, new_value,
                LearnerPreferenceHistory.Source.FEEDBACK, session, reason,
            )
            created_records.append(
                LearnerPreferenceHistory.objects.filter(
                    user=user, preference_key="preferred_difficulty",
                    source=LearnerPreferenceHistory.Source.FEEDBACK,
                ).latest("created_at")
            )

    # --- Difficulty adaptation (quiz performance evidence) -----------------
    direction = _analyze_quiz_performance(attempts)
    if direction:
        new_value = _step_difficulty(profile.preferred_difficulty, direction)
        if new_value and new_value != profile.preferred_difficulty:
            total = sum(a.total_questions for a in attempts)
            ratio = sum(a.score for a in attempts) / total if total else 0.0
            if direction == "decrease":
                reason = (
                    f"Average quiz score {ratio:.0%} across "
                    f"{attempts.count()} attempts is below "
                    f"{QUIZ_LOW_PERFORMANCE_RATIO:.0%}; lowering difficulty."
                )
            else:
                reason = (
                    f"Average quiz score {ratio:.0%} across "
                    f"{attempts.count()} attempts is at or above "
                    f"{QUIZ_HIGH_PERFORMANCE_RATIO:.0%}; raising difficulty."
                )
            old_value = profile.preferred_difficulty
            _record_change(
                user, profile, "preferred_difficulty", old_value, new_value,
                LearnerPreferenceHistory.Source.QUIZ_PERFORMANCE, session, reason,
            )
            created_records.append(
                LearnerPreferenceHistory.objects.filter(
                    user=user, preference_key="preferred_difficulty",
                    source=LearnerPreferenceHistory.Source.QUIZ_PERFORMANCE,
                ).latest("created_at")
            )

    # --- Explanation style adaptation (feedback evidence) ------------------
    new_style = _analyze_explanation_style(feedbacks, profile)
    if new_style and new_style != profile.explanation_style:
        old_value = profile.explanation_style
        _record_change(
            user, profile, "explanation_style", old_value, new_style,
            LearnerPreferenceHistory.Source.FEEDBACK, session,
            "Learner requested more examples/practical content in session "
            "feedback; switching to code-first explanation style.",
        )
        created_records.append(
            LearnerPreferenceHistory.objects.filter(
                user=user, preference_key="explanation_style",
                source=LearnerPreferenceHistory.Source.FEEDBACK,
            ).latest("created_at")
        )

    return created_records
