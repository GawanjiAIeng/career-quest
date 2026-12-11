"""
Progression, achievements and the leaderboard.

The design rule here: gamification may recognise effort and progress, never
rank people on outcomes they do not control. XP comes from development the
person chose to do; badges recognise milestones; the leaderboard is scoped to
their own grade and anonymised for everyone except the viewer. Nothing in here
surfaces another named person's performance.
"""

from __future__ import annotations

from datetime import date
from typing import Any, Optional

from . import catalog, config


def _months_between(start: date, end: date) -> int:
    return max(0, (end.year - start.year) * 12 + (end.month - start.month))


def monthly_streak(employee: Any, today: date) -> int:
    """Consecutive months, counting back, with at least one completion."""
    months = {
        (c.completed_on.year, c.completed_on.month) for c in employee.completions
    }
    streak = 0
    year, month = today.year, today.month
    for _ in range(24):
        if (year, month) in months:
            streak += 1
        elif streak:
            break
        elif _ > 1:
            break
        month -= 1
        if month == 0:
            month = 12
            year -= 1
    return streak


def earned_badges(
    employee: Any, quest: Optional[dict[str, Any]], cohort: dict[str, Any], today: date
) -> list[dict[str, Any]]:
    """Evaluate every badge, returning both earned and locked ones with progress."""
    completed = employee.completed_ids()
    by_type = {
        kind: [c for c in employee.completions
               if catalog.ACTIVITIES.get(c.activity_id, {}).get("type") == kind]
        for kind in catalog.ACTIVITY_TYPES
    }
    categories = {
        catalog.skill_category(skill)
        for skill, level in employee.skills.items() if level >= 3
    }
    progress = quest["totals"]["progress"] if quest else 0.0
    streak = monthly_streak(employee, today)
    top_ten = bool(cohort.get("available")) and cohort.get("xp_percentile", 0) >= 0.9

    criteria: dict[str, tuple[bool, str]] = {
        "first_steps": (
            bool(employee.completions),
            f"{len(employee.completions)} completed",
        ),
        "certified": (
            bool(by_type["certification"]),
            f"{len(by_type['certification'])} certification(s)",
        ),
        "gatekeeper": (
            bool(by_type["assessment"]),
            f"{len(by_type['assessment'])} assessment(s) passed",
        ),
        "people_ready": (
            "leadership_assessment" in completed,
            "Leadership Assessment Centre",
        ),
        "explorer": (
            bool(by_type["rotation"]) or len(employee.families_worked()) > 1,
            f"{len(employee.families_worked())} function(s) worked in",
        ),
        "mentee": (bool(by_type["mentorship"]), "mentorship programme"),
        "specialist": (
            any(level >= 4 for level in employee.skills.values()),
            f"{sum(1 for v in employee.skills.values() if v >= 4)} skill(s) at Advanced",
        ),
        "all_rounder": (
            len(categories) >= 3,
            f"{len(categories)} skill area(s) at Practitioner+",
        ),
        "halfway": (progress >= 0.5, f"{round(progress * 100)}% of the quest"),
        "quest_complete": (progress >= 1.0, f"{round(progress * 100)}% of the quest"),
        "consistent": (streak >= 3, f"{streak} month streak"),
        "top_ten": (
            top_ten,
            f"{round(cohort.get('xp_percentile', 0) * 100)}th percentile in your grade"
            if cohort.get("available") else "cohort too small",
        ),
        "linguist": (employee.skills.get("english", 0) >= 3, "English at Practitioner+"),
        "builder": (bool(by_type["project"]), f"{len(by_type['project'])} project(s)"),
    }

    badges = []
    for badge_id, (title, description, tier, icon) in config.BADGES.items():
        earned, detail = criteria.get(badge_id, (False, ""))
        badges.append({
            "id": badge_id,
            "title": title,
            "description": description,
            "tier": tier,
            "icon": icon,
            "earned": earned,
            "detail": detail,
            "xp": config.BADGE_TIER_XP[tier],
        })
    badges.sort(key=lambda b: (not b["earned"], ["gold", "silver", "bronze"].index(b["tier"])))
    return badges


def profile(
    employee: Any,
    quest: Optional[dict[str, Any]],
    cohort: dict[str, Any],
    today: date,
) -> dict[str, Any]:
    """The whole progression picture for one person."""
    badges = earned_badges(employee, quest, cohort, today)
    badge_xp = sum(b["xp"] for b in badges if b["earned"])
    stage_xp = 0
    if quest:
        stage_xp = sum(
            config.XP_BONUS["stage_complete"] for s in quest["stages"]
            if s["status"] == "complete"
        )
        if quest["totals"]["progress"] >= 1.0:
            stage_xp += config.XP_BONUS["quest_complete"]

    streak = monthly_streak(employee, today)
    streak_xp = streak * config.XP_BONUS["monthly_streak"] if streak >= 2 else 0
    total_xp = employee.xp_awarded + badge_xp + stage_xp + streak_xp
    level, title, into, needed = config.level_for_xp(total_xp)

    return {
        "xp": {
            "total": total_xp,
            "from_activities": employee.xp_awarded,
            "from_badges": badge_xp,
            "from_stages": stage_xp,
            "from_streak": streak_xp,
        },
        "level": level,
        "level_title": title,
        "level_progress": round(into / needed, 3) if needed else 1.0,
        "xp_into_level": into,
        "xp_for_next_level": needed,
        "next_level_title": (
            config.LEVELS[level][2] if level < len(config.LEVELS) else None
        ),
        "streak_months": streak,
        "badges": badges,
        "badges_earned": sum(1 for b in badges if b["earned"]),
        "badges_total": len(badges),
        "cohort": cohort,
        "levels": [
            {"level": lvl, "xp": xp, "title": name} for lvl, xp, name in config.LEVELS
        ],
    }


def activity_feed(employee: Any, today: date, limit: int = 12) -> list[dict[str, Any]]:
    """A readable history: what they did, when, and what it earned."""
    rows = []
    for completion in sorted(employee.completions, key=lambda c: c.completed_on, reverse=True):
        meta = catalog.ACTIVITIES.get(completion.activity_id)
        if not meta:
            continue
        rows.append({
            "activity_id": completion.activity_id,
            "title": meta["title"],
            "type": meta["type"],
            "type_label": catalog.ACTIVITY_TYPES[meta["type"]],
            "completed_on": completion.completed_on.isoformat(),
            "months_ago": _months_between(completion.completed_on, today),
            "xp": meta["xp"],
            "score": completion.score,
            "skills": [catalog.skill_name(s) for s in meta["develops"]],
        })
    for spell in sorted(employee.history, key=lambda s: s.started_on, reverse=True):
        role = catalog.ROLES.get(spell.role_id)
        if not role:
            continue
        rows.append({
            "activity_id": None,
            "title": f"Moved into {role['title']}",
            "type": "move",
            "type_label": "Role change",
            "completed_on": spell.started_on.isoformat(),
            "months_ago": _months_between(spell.started_on, today),
            "xp": 0,
            "score": None,
            "skills": [],
        })
    rows.sort(key=lambda r: r["completed_on"], reverse=True)
    return rows[:limit]
