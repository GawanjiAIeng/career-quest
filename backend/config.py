"""
Tunable configuration: progression, achievements, readiness weights, assistant.

Everything a product owner would want to change without touching logic lives
here — XP curves, badge criteria, how much each signal counts towards
readiness, and the copy that frames a quest stage.
"""

from __future__ import annotations

from typing import Any

# ---------------------------------------------------------------------------
# Progression
# ---------------------------------------------------------------------------

#: (level, xp threshold, title). Levels are deliberately slow at the top: the
#: point is to recognise sustained development, not to hand out confetti.
LEVELS: list[tuple[int, int, str]] = [
    (1, 0, "Newcomer"),
    (2, 400, "Explorer"),
    (3, 1_000, "Builder"),
    (4, 1_900, "Navigator"),
    (5, 3_100, "Trailblazer"),
    (6, 4_700, "Pathfinder"),
    (7, 6_800, "Luminary"),
    (8, 9_500, "Legend"),
]

#: XP awarded for things other than completing a catalogue activity.
XP_BONUS = {
    "stage_complete": 150,
    "quest_complete": 1_000,
    "badge_bronze": 50,
    "badge_silver": 120,
    "badge_gold": 250,
    "monthly_streak": 60,
}


def level_for_xp(xp: int) -> tuple[int, str, int, int]:
    """Return (level, title, xp_into_level, xp_needed_for_next)."""
    current = LEVELS[0]
    for entry in LEVELS:
        if xp >= entry[1]:
            current = entry
        else:
            break
    index = current[0] - 1
    nxt = LEVELS[index + 1] if index + 1 < len(LEVELS) else None
    into = xp - current[1]
    needed = (nxt[1] - current[1]) if nxt else 0
    return current[0], current[2], into, needed


# ---------------------------------------------------------------------------
# Achievements
# ---------------------------------------------------------------------------

#: id -> (title, description, tier, icon key). Criteria live in gamification.py
#: so they can read the whole employee context.
BADGES: dict[str, tuple[str, str, str, str]] = {
    "first_steps": ("First Steps", "Completed your first development activity.", "bronze", "spark"),
    "certified": ("Certified", "Earned a formal certification.", "silver", "seal"),
    "gatekeeper": ("Gate Passed", "Passed a formal assessment.", "gold", "key"),
    "people_ready": ("People Ready", "Passed the Leadership Assessment Centre.", "gold", "crown"),
    "explorer": ("Explorer", "Completed a secondment to another function.", "silver", "compass"),
    "mentee": ("Well Mentored", "Completed a six-month mentorship.", "silver", "link"),
    "specialist": ("Specialist", "Reached Advanced level in a skill.", "silver", "star"),
    "all_rounder": ("All-Rounder", "Practitioner level across three skill areas.", "gold", "orbit"),
    "halfway": ("Halfway There", "Reached 50% of your career quest.", "bronze", "flag"),
    "quest_complete": ("Quest Complete", "Finished every stage of a career quest.", "gold", "trophy"),
    "consistent": ("Consistent", "Development activity in three consecutive months.", "bronze", "pulse"),
    "top_ten": ("Top Ten", "Among the ten most active people in your grade.", "silver", "podium"),
    "linguist": ("Linguist", "Reached working English for international work.", "bronze", "globe"),
    "builder": ("Builder", "Delivered a stretch project or transformation workstream.", "silver", "blocks"),
}

BADGE_TIER_XP = {
    "bronze": XP_BONUS["badge_bronze"],
    "silver": XP_BONUS["badge_silver"],
    "gold": XP_BONUS["badge_gold"],
}

# ---------------------------------------------------------------------------
# Quest shape
# ---------------------------------------------------------------------------

#: The stages every quest is organised into, in order. The engine fills them
#: with the specific activities a given person needs.
QUEST_STAGES: list[tuple[str, str, str]] = [
    ("foundations", "Build the foundations",
     "Close the skill gaps that every candidate for this role is expected to have."),
    ("prove", "Pass the formal gates",
     "The assessments and certifications the role cannot be filled without."),
    ("broaden", "Broaden your experience",
     "Time outside your own function — the part people most often skip, and the "
     "most common reason a strong candidate is passed over."),
    ("lead", "Show you can lead",
     "Evidence that you have led people or work, not just done it well yourself."),
    ("eligible", "Become eligible and apply",
     "Tenure, performance and the final checks that make you a valid candidate."),
]

STAGE_INDEX = {key: i for i, (key, _, _) in enumerate(QUEST_STAGES)}

# ---------------------------------------------------------------------------
# Readiness scoring (the heuristic prior; the ML model is trained separately)
# ---------------------------------------------------------------------------

READINESS_WEIGHTS = {
    "skill_coverage": 0.34,
    "gates_passed": 0.22,
    "experience_breadth": 0.12,
    "tenure_fit": 0.12,
    "performance": 0.14,
    "leadership_evidence": 0.06,
}

assert abs(sum(READINESS_WEIGHTS.values()) - 1.0) < 1e-9

READINESS_BANDS: list[tuple[float, str, str]] = [
    (0.75, "ready", "Ready now — you meet the bar on every dimension we can measure."),
    (0.50, "nearly", "Nearly there — a small number of gaps stand between you and the role."),
    (0.25, "building", "Building — the direction is right and the work is clear."),
    (0.0, "early", "Early — this is a longer journey, and worth starting deliberately."),
]


def readiness_band(score: float) -> tuple[str, str]:
    for threshold, key, label in READINESS_BANDS:
        if score >= threshold:
            return key, label
    return "early", READINESS_BANDS[-1][2]


# ---------------------------------------------------------------------------
# Planning
# ---------------------------------------------------------------------------

#: How many hours a week a typical employee can protect for development.
DEFAULT_WEEKLY_STUDY_HOURS = 3.0

#: Cap on how many activities a quest recommends, so the plan stays usable.
MAX_QUEST_ACTIVITIES = 12

#: How many "next best actions" the planner surfaces.
TOP_ACTIONS = 5

# ---------------------------------------------------------------------------
# Assistant
# ---------------------------------------------------------------------------

#: When one of these environment variables holds a key, the assistant answers
#: through that provider, grounded in the same computed context. Without a key
#: it answers from the deterministic explainer, which needs no network.
LLM_PROVIDERS = [
    ("anthropic", "ANTHROPIC_API_KEY", "claude-sonnet-4-5"),
    ("openai", "OPENAI_API_KEY", "gpt-4o-mini"),
]

ASSISTANT_SYSTEM_PROMPT = (
    "You are the career coach inside Career Quest, an internal development platform "
    "at a bank. You are talking to an employee about their own career.\n\n"
    "Rules:\n"
    "- Ground every claim in the CONTEXT block. Never invent a course, role, "
    "percentage, date or requirement that is not there.\n"
    "- If the context does not answer the question, say so and suggest what the "
    "person could ask their manager or the L&D team instead.\n"
    "- Be concrete and brief: 2-4 short paragraphs, no bullet-point dumps.\n"
    "- Be honest about distance. If someone is early in a journey, say so kindly "
    "rather than implying a promotion is close.\n"
    "- Never speculate about pay, headcount decisions, or another named person's "
    "performance.\n"
    "- Write in the second person, plainly, without corporate filler."
)

#: Hard cap on characters of context sent to a provider.
ASSISTANT_CONTEXT_LIMIT = 9_000
