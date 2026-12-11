"""
Features for the readiness model.

One function builds the vector, and it is used in exactly two places: when the
simulator records a labelled snapshot, and when the live application scores
someone today. That is deliberate — a feature computed one way in training and
another way at inference is the most common way a model like this quietly
breaks.

Everything here is observable from an HR system on the day: the person's
skills, what they have completed, how long they have been in the role, their
reviews, and the shape of the role they are aiming at. The latent score the
simulator uses to decide promotions is *not* a feature — passing it in would
leak the answer.
"""

from __future__ import annotations

import math
from datetime import date
from typing import Any, Optional

from .. import catalog

FEATURE_NAMES: list[str] = [
    # fit to the target role
    "skill_coverage", "skill_gap_total", "skill_gap_count", "largest_single_gap",
    "critical_skill_coverage",
    # formal gates
    "gates_total", "gates_passed", "gates_ratio", "has_leadership_assessment",
    "has_leadership_course",
    # time and performance
    "months_in_role", "months_in_role_ratio", "tenure_months", "performance",
    "performance_trend", "performance_avg", "engagement",
    # the size of the step
    "grade_delta", "target_grade", "same_family", "target_openings",
    # development record
    "activities_total", "activities_last_12m", "assessments_passed",
    "certifications", "rotations", "mentorships", "projects",
    "xp_log", "months_since_last_activity", "mean_assessment_score",
    # breadth
    "cross_functional", "families_worked", "skill_categories_at_practitioner",
    "mobility",
]

FEATURE_LABELS: dict[str, str] = {
    "skill_coverage": "Share of the role's skill bar you already meet",
    "skill_gap_total": "Total skill levels still missing",
    "skill_gap_count": "Number of skills below the bar",
    "largest_single_gap": "Biggest single skill gap",
    "critical_skill_coverage": "Coverage of the role's highest-bar skills",
    "gates_total": "Formal gates the role requires",
    "gates_passed": "Formal gates you have passed",
    "gates_ratio": "Share of required gates passed",
    "has_leadership_assessment": "Leadership Assessment Centre passed",
    "has_leadership_course": "Leadership Essentials completed",
    "months_in_role": "Months in your current role",
    "months_in_role_ratio": "Time in role against the minimum expected",
    "tenure_months": "Months with the bank",
    "performance": "Latest performance rating",
    "performance_trend": "Direction of your performance ratings",
    "performance_avg": "Average performance rating",
    "engagement": "Engagement survey score",
    "grade_delta": "Grades between you and the target role",
    "target_grade": "Grade of the target role",
    "same_family": "Target is in your own function",
    "target_openings": "Typical vacancies a year in the target role",
    "activities_total": "Development activities completed",
    "activities_last_12m": "Activities completed in the last year",
    "assessments_passed": "Assessments passed",
    "certifications": "Certifications earned",
    "rotations": "Secondments completed",
    "mentorships": "Mentorships completed",
    "projects": "Stretch projects delivered",
    "xp_log": "Total development XP",
    "months_since_last_activity": "Months since your last activity",
    "mean_assessment_score": "Average assessment score",
    "cross_functional": "Experience outside your own function",
    "families_worked": "Functions you have worked in",
    "skill_categories_at_practitioner": "Skill areas at practitioner level or above",
    "mobility": "Open to moving location or function",
}


#: Which of these a person can actually act on matters more than the raw
#: importance. The UI groups drivers this way so nobody is told their odds are
#: low because of a number they cannot change.
#:   "you"     - a development plan can move it inside a year
#:   "manager" - owned jointly with their manager, not the learning catalogue
#:   "role"    - the shape of the target role and the market for it
FEATURE_BUCKETS: dict[str, str] = {
    "skill_coverage": "you", "skill_gap_total": "you", "skill_gap_count": "you",
    "largest_single_gap": "you", "critical_skill_coverage": "you",
    "gates_total": "role", "gates_passed": "you", "gates_ratio": "you",
    "has_leadership_assessment": "you", "has_leadership_course": "you",
    "months_in_role": "role", "months_in_role_ratio": "role",
    "tenure_months": "role", "performance": "manager",
    "performance_trend": "manager", "performance_avg": "manager",
    "engagement": "manager",
    "grade_delta": "role", "target_grade": "role", "same_family": "role",
    "target_openings": "role",
    "activities_total": "you", "activities_last_12m": "you",
    "assessments_passed": "you", "certifications": "you", "rotations": "you",
    "mentorships": "you", "projects": "you", "xp_log": "you",
    "months_since_last_activity": "you", "mean_assessment_score": "you",
    "cross_functional": "you", "families_worked": "role",
    "skill_categories_at_practitioner": "you", "mobility": "you",
}

BUCKET_LABELS = {
    "you": "In your hands",
    "manager": "With your manager",
    "role": "About the role itself",
}


def _months_between(start: date, end: date) -> int:
    return max(0, (end.year - start.year) * 12 + (end.month - start.month))


def gap_profile(skills: dict[str, int], target_role_id: str) -> dict[str, Any]:
    """Skill-by-skill comparison against a role's bar."""
    required = catalog.ROLES[target_role_id]["requires"]
    rows = []
    covered = 0
    total = 0
    for skill, level in sorted(required.items(), key=lambda kv: -kv[1]):
        have = int(skills.get(skill, 0))
        covered += min(have, level)
        total += level
        rows.append({
            "skill_id": skill,
            "skill": catalog.skill_name(skill),
            "category": catalog.skill_category(skill),
            "required": level,
            "current": have,
            "gap": max(0, level - have),
        })
    return {
        "rows": rows,
        "coverage": covered / total if total else 1.0,
        "gap_total": sum(r["gap"] for r in rows),
        "gap_count": sum(1 for r in rows if r["gap"] > 0),
        "largest_gap": max((r["gap"] for r in rows), default=0),
    }


def snapshot_features(
    employee: Any,
    target_role_id: str,
    as_of: date,
    _latent: Optional[dict[str, float]] = None,
) -> dict[str, float]:
    """Build the feature dictionary. `_latent` is accepted and ignored on
    purpose: the simulator's own promotion score must never reach the model."""
    target = catalog.ROLES[target_role_id]
    current = catalog.ROLES[employee.role_id]
    gaps = gap_profile(employee.skills, target_role_id)

    # coverage of the skills the role demands most (level 4+)
    hard = [r for r in gaps["rows"] if r["required"] >= 4]
    critical_coverage = (
        sum(min(r["current"], r["required"]) for r in hard) / sum(r["required"] for r in hard)
        if hard else 1.0
    )

    gates = catalog.ROLE_GATES.get(target_role_id, [])
    completed = [c for c in employee.completions if c.completed_on <= as_of]
    completed_ids = {c.activity_id for c in completed}
    gates_passed = sum(1 for g in gates if g in completed_ids)

    def count_type(kind: str) -> int:
        return sum(
            1 for c in completed
            if catalog.ACTIVITIES.get(c.activity_id, {}).get("type") == kind
        )

    recent = sum(1 for c in completed if _months_between(c.completed_on, as_of) <= 12)
    last_activity = (
        min(_months_between(c.completed_on, as_of) for c in completed) if completed else 60
    )
    scores = [c.score for c in completed if c.score is not None]
    history = employee.performance_history or [employee.performance]

    categories = {
        catalog.skill_category(s) for s, level in employee.skills.items() if level >= 3
    }
    families = {
        catalog.ROLES[spell.role_id]["family"]
        for spell in employee.history
        if spell.role_id in catalog.ROLES and spell.started_on <= as_of
    } or {current["family"]}

    months_in_role = _months_between(employee.role_started_on, as_of)
    minimum = catalog.MIN_MONTHS_IN_ROLE.get(target["grade"], 12)
    xp = sum(catalog.ACTIVITIES[c.activity_id]["xp"] for c in completed
             if c.activity_id in catalog.ACTIVITIES)

    return {
        "skill_coverage": round(gaps["coverage"], 4),
        "skill_gap_total": float(gaps["gap_total"]),
        "skill_gap_count": float(gaps["gap_count"]),
        "largest_single_gap": float(gaps["largest_gap"]),
        "critical_skill_coverage": round(critical_coverage, 4),

        "gates_total": float(len(gates)),
        "gates_passed": float(gates_passed),
        "gates_ratio": round(gates_passed / len(gates), 4) if gates else 1.0,
        "has_leadership_assessment": 1.0 if "leadership_assessment" in completed_ids else 0.0,
        "has_leadership_course": 1.0 if "lead_essentials" in completed_ids else 0.0,

        "months_in_role": float(months_in_role),
        "months_in_role_ratio": round(months_in_role / minimum, 4) if minimum else 1.0,
        "tenure_months": float(_months_between(employee.joined_on, as_of)),
        "performance": float(employee.performance),
        "performance_trend": round(float(history[-1] - history[0]), 3),
        "performance_avg": round(sum(history) / len(history), 3),
        "engagement": float(employee.engagement),

        "grade_delta": float(target["grade"] - current["grade"]),
        "target_grade": float(target["grade"]),
        "same_family": 1.0 if target["family"] == current["family"] else 0.0,
        "target_openings": float(target["openings"]),

        "activities_total": float(len(completed)),
        "activities_last_12m": float(recent),
        "assessments_passed": float(count_type("assessment")),
        "certifications": float(count_type("certification")),
        "rotations": float(count_type("rotation")),
        "mentorships": float(count_type("mentorship")),
        "projects": float(count_type("project")),
        "xp_log": round(math.log1p(xp), 4),
        "months_since_last_activity": float(min(last_activity, 60)),
        "mean_assessment_score": round(sum(scores) / len(scores), 2) if scores else 0.0,

        "cross_functional": 1.0 if (count_type("rotation") or len(families) > 1) else 0.0,
        "families_worked": float(len(families)),
        "skill_categories_at_practitioner": float(len(categories)),
        "mobility": 1.0 if employee.mobility else 0.0,
    }


def vector(features: dict[str, float]) -> list[float]:
    """Canonical ordering — the model only ever sees this."""
    return [float(features.get(name, 0.0)) for name in FEATURE_NAMES]
