"""
Quest generation: turning "I want to be a branch manager" into an ordered,
explained plan.

The plan is not a list of courses with a target role written on top. It is
assembled from four different sources, in the order an investigator of your
own career would want them:

  1. the skill bar the role publishes, against the skills you have;
  2. the formal gates the role cannot be filled without;
  3. the experience the organisation expects but rarely writes down;
  4. the eligibility rules — tenure, performance — that decide whether an
     application is even valid.

Each step carries the reason it exists, so nothing in the plan is a black box.
Activity selection is a small greedy set-cover: the plan prefers the activity
that closes the most of what is missing for the least time, rather than listing
every course that touches a gap.
"""

from __future__ import annotations

from datetime import date
from typing import Any, Optional

from .. import catalog, config
from ..ml.features import gap_profile

LEVEL_NAME = catalog.SKILL_LEVELS


def _months_between(start: date, end: date) -> int:
    return max(0, (end.year - start.year) * 12 + (end.month - start.month))


# ---------------------------------------------------------------------------
# Eligibility
# ---------------------------------------------------------------------------


def eligibility(employee: Any, target_role_id: str, today: date) -> dict[str, Any]:
    role = catalog.ROLES[target_role_id]
    grade = role["grade"]
    months_in_role = _months_between(employee.role_started_on, today)
    min_months = catalog.MIN_MONTHS_IN_ROLE.get(grade, 12)
    min_performance = catalog.MIN_PERFORMANCE.get(grade, 3.0)
    gates = catalog.ROLE_GATES.get(target_role_id, [])
    completed = employee.completed_ids()

    checks = [
        {
            "key": "time_in_role",
            "label": f"At least {min_months} months in your current role",
            "met": months_in_role >= min_months,
            "detail": f"{months_in_role} months so far",
            "shortfall_months": max(0, min_months - months_in_role),
        },
        {
            "key": "performance",
            "label": f"Last performance rating of {min_performance} or above",
            "met": employee.performance >= min_performance,
            "detail": f"your last rating was {employee.performance}",
        },
        {
            "key": "gates",
            "label": "All required assessments and certifications passed",
            "met": all(g in completed for g in gates),
            "detail": (
                ", ".join(
                    catalog.ACTIVITIES[g]["title"] for g in gates if g not in completed
                ) or "all passed"
            ),
        },
    ]
    if target_role_id in catalog.ROLE_ROTATION_REQUIRED:
        has_breadth = bool(employee.completions_of_type("rotation")) or len(
            employee.families_worked()
        ) > 1
        checks.append({
            "key": "breadth",
            "label": "Experience outside your current function",
            "met": has_breadth,
            "detail": (
                "secondment or prior role in another function"
                if has_breadth else "no cross-functional experience recorded"
            ),
        })

    met = sum(1 for c in checks if c["met"])
    return {
        "checks": checks,
        "met": met,
        "total": len(checks),
        "eligible": met == len(checks),
        "min_months_in_role": min_months,
        "min_performance": min_performance,
    }


# ---------------------------------------------------------------------------
# Activity selection
# ---------------------------------------------------------------------------


def _effort(activity: dict[str, Any]) -> float:
    """A rough cost in weeks of elapsed time plus protected study hours."""
    return activity["weeks"] * 0.55 + activity["hours"] / config.DEFAULT_WEEKLY_STUDY_HOURS


def select_activities_for_gaps(
    employee: Any, gaps: dict[str, int], limit: int = config.MAX_QUEST_ACTIVITIES
) -> list[dict[str, Any]]:
    """Greedy set-cover over the remaining skill gaps."""
    remaining = dict(gaps)
    completed = employee.completed_ids()
    chosen: list[dict[str, Any]] = []

    while remaining and len(chosen) < limit:
        best: Optional[tuple[float, str, dict[str, int]]] = None
        for activity_id, meta in catalog.ACTIVITIES.items():
            if activity_id in completed or any(c["activity_id"] == activity_id for c in chosen):
                continue
            closes = {
                skill: min(gain, remaining[skill])
                for skill, gain in meta["develops"].items() if skill in remaining
            }
            value = sum(closes.values())
            if value <= 0:
                continue
            # unmet prerequisites are not disqualifying, they are part of the cost
            prereqs = [
                p for p in meta.get("prerequisites", [])
                if p not in completed and not any(c["activity_id"] == p for c in chosen)
            ]
            cost = _effort(meta) + sum(_effort(catalog.ACTIVITIES[p]) for p in prereqs)
            score = value / (cost + 4.0)
            if best is None or score > best[0]:
                best = (score, activity_id, closes)
        if best is None:
            break

        _, activity_id, closes = best
        meta = catalog.ACTIVITIES[activity_id]
        for prereq in meta.get("prerequisites", []):
            if prereq not in completed and not any(c["activity_id"] == prereq for c in chosen):
                chosen.append({"activity_id": prereq, "closes": {}, "as_prerequisite_for": activity_id})
        chosen.append({"activity_id": activity_id, "closes": closes})
        for skill, amount in closes.items():
            remaining[skill] -= amount
            if remaining[skill] <= 0:
                remaining.pop(skill)

    return chosen


# ---------------------------------------------------------------------------
# Quest assembly
# ---------------------------------------------------------------------------


class QuestBuilder:
    def __init__(self, peers: Any, graph: Any) -> None:
        self.peers = peers
        self.graph = graph

    def build(
        self, employee: Any, target_role_id: str, today: date
    ) -> dict[str, Any]:
        role = catalog.ROLES[target_role_id]
        gaps = gap_profile(employee.skills, target_role_id)
        gap_map = {r["skill_id"]: r["gap"] for r in gaps["rows"] if r["gap"] > 0}
        completed = employee.completed_ids()
        elig = eligibility(employee, target_role_id, today)
        steps: list[dict[str, Any]] = []

        # ---------------- stage 1: foundations ----------------
        selected = select_activities_for_gaps(employee, gap_map)
        gate_ids = set(catalog.ROLE_GATES.get(target_role_id, []))
        for item in selected:
            activity_id = item["activity_id"]
            if activity_id in gate_ids:
                continue                      # it belongs to the gates stage
            meta = catalog.ACTIVITIES[activity_id]
            if meta["type"] in ("rotation", "mentorship"):
                continue                      # handled by the breadth/lead stages
            steps.append(self._activity_step(
                employee, target_role_id, activity_id, "foundations",
                closes=item.get("closes", {}),
                prerequisite_for=item.get("as_prerequisite_for"),
                gaps=gaps,
            ))

        # ---------------- stage 2: formal gates ----------------
        for gate_id in catalog.ROLE_GATES.get(target_role_id, []):
            steps.append(self._activity_step(
                employee, target_role_id, gate_id, "prove",
                closes={}, gate=True, gaps=gaps,
            ))

        # ---------------- stage 3: breadth ----------------
        if target_role_id in catalog.ROLE_ROTATION_REQUIRED:
            rotation_done = bool(employee.completions_of_type("rotation")) or len(
                employee.families_worked()
            ) > 1
            rotation_id = self._pick_rotation(employee, target_role_id)
            steps.append(self._activity_step(
                employee, target_role_id, rotation_id, "broaden",
                closes={}, forced_status="done" if rotation_done else None,
                reason_override=catalog.ROLE_ROTATION_REQUIRED[target_role_id],
                gaps=gaps,
            ))

        # ---------------- stage 4: leadership evidence ----------------
        if self._is_people_role(target_role_id):
            for activity_id in ("lead_essentials", "manager_mentorship"):
                if activity_id in gate_ids:
                    continue
                if activity_id == "manager_mentorship" and "lead_essentials" not in completed \
                        and not any(s["id"] == "lead_essentials" for s in steps):
                    pass
                steps.append(self._activity_step(
                    employee, target_role_id, activity_id, "lead", closes={}, gaps=gaps,
                ))

        # ---------------- stage 5: eligibility ----------------
        for check in elig["checks"]:
            if check["key"] == "gates":
                continue                      # already represented as real steps
            steps.append({
                "id": f"eligibility:{check['key']}",
                "kind": "milestone",
                "stage": "eligible",
                "title": check["label"],
                "status": "done" if check["met"] else "pending",
                "detail": check["detail"],
                "why": self._eligibility_reason(check, target_role_id, employee),
                "xp": config.XP_BONUS["stage_complete"] // 2,
                "weeks": check.get("shortfall_months", 0) * 4,
                "hours": 0,
                "skills": [],
            })

        # de-duplicate while keeping the first occurrence
        seen: set[str] = set()
        unique: list[dict[str, Any]] = []
        for step in steps:
            if step["id"] in seen:
                continue
            seen.add(step["id"])
            unique.append(step)
        steps = unique

        stages = self._group(steps)
        done = sum(1 for s in steps if s["status"] == "done")
        remaining_steps = [s for s in steps if s["status"] != "done"]
        return {
            "target": {
                "role_id": target_role_id,
                "title": role["title"],
                "family": role["family"],
                "family_label": catalog.FAMILIES[role["family"]],
                "grade": role["grade"],
                "summary": role["summary"],
                "openings": role["openings"],
            },
            "stages": stages,
            "steps": steps,
            "eligibility": elig,
            "gaps": gaps,
            "totals": {
                "steps": len(steps),
                "done": done,
                "remaining": len(remaining_steps),
                "progress": round(done / len(steps), 3) if steps else 1.0,
                "weeks_remaining": sum(s["weeks"] for s in remaining_steps),
                "hours_remaining": sum(s["hours"] for s in remaining_steps),
                "xp_available": sum(s["xp"] for s in remaining_steps),
            },
            "peers": self.peers.summary(target_role_id),
        }

    # ------------------------------------------------------------------

    def _is_people_role(self, role_id: str) -> bool:
        requires = catalog.ROLES[role_id]["requires"]
        return requires.get("people_management", 0) >= 3

    def _pick_rotation(self, employee: Any, target_role_id: str) -> str:
        family = catalog.ROLES[employee.role_id]["family"]
        preferred = {
            "retail": "hq_rotation", "service": "branch_rotation",
            "operations": "branch_rotation", "digital": "branch_rotation",
            "risk": "branch_rotation", "corporate": "risk_rotation",
            "finance": "branch_rotation", "people": "branch_rotation",
        }
        choice = preferred.get(family, "hq_rotation")
        if catalog.ROLES[target_role_id]["family"] == "risk":
            choice = "risk_rotation"
        return choice

    def _activity_step(
        self,
        employee: Any,
        target_role_id: str,
        activity_id: str,
        stage: str,
        *,
        closes: dict[str, int],
        gate: bool = False,
        gaps: Optional[dict[str, Any]] = None,
        prerequisite_for: Optional[str] = None,
        forced_status: Optional[str] = None,
        reason_override: Optional[str] = None,
    ) -> dict[str, Any]:
        meta = catalog.ACTIVITIES[activity_id]
        completed = employee.completed_ids()
        status = forced_status or ("done" if activity_id in completed else "available")
        blocked_by = [
            p for p in meta.get("prerequisites", []) if p not in completed
        ]
        if status != "done" and blocked_by:
            status = "locked"

        share = self.peers.activity_share(target_role_id, activity_id)
        return {
            "id": activity_id,
            "kind": "activity",
            "stage": stage,
            "title": meta["title"],
            "type": meta["type"],
            "type_label": catalog.ACTIVITY_TYPES[meta["type"]],
            "provider": meta["provider"],
            "summary": meta["summary"],
            "weeks": meta["weeks"],
            "hours": meta["hours"],
            "xp": meta["xp"],
            "status": status,
            "is_gate": gate,
            "blocked_by": [
                {"id": p, "title": catalog.ACTIVITIES[p]["title"]} for p in blocked_by
            ],
            "prerequisite_for": prerequisite_for,
            "skills": [
                {
                    "skill_id": skill,
                    "skill": catalog.skill_name(skill),
                    "gain": gain,
                    "closes_gap": closes.get(skill, 0),
                }
                for skill, gain in meta["develops"].items()
            ],
            "peer_share": round(share, 3) if share is not None else None,
            "peer_sample": self.peers.sample_size(target_role_id),
            "why": reason_override or self._reason(
                employee, target_role_id, activity_id, closes, gate, gaps, share
            ),
        }

    def _reason(
        self,
        employee: Any,
        target_role_id: str,
        activity_id: str,
        closes: dict[str, int],
        gate: bool,
        gaps: Optional[dict[str, Any]],
        share: Optional[float],
    ) -> str:
        meta = catalog.ACTIVITIES[activity_id]
        role_title = catalog.ROLES[target_role_id]["title"]
        parts: list[str] = []

        if gate:
            parts.append(
                f"{role_title} cannot be filled by someone who has not completed "
                f"{meta['title']} — it is a formal gate, not a preference."
            )
        if closes and gaps:
            levels = {r["skill_id"]: r for r in gaps["rows"]}
            fragments = []
            for skill, amount in sorted(closes.items(), key=lambda kv: -kv[1]):
                row = levels.get(skill)
                if not row:
                    continue
                fragments.append(
                    f"{row['skill']} from {LEVEL_NAME[row['current']]} "
                    f"({row['current']}) towards {LEVEL_NAME[row['required']]} "
                    f"({row['required']})"
                )
            if fragments:
                parts.append(
                    f"It moves {'; '.join(fragments[:2])}"
                    + (f", plus {len(fragments) - 2} more" if len(fragments) > 2 else "")
                    + "."
                )
        if not parts:
            developed = ", ".join(
                catalog.skill_name(s) for s in list(meta["develops"])[:3]
            )
            parts.append(f"It develops {developed}, which {role_title} relies on.")

        if share is not None and share >= 0.4:
            parts.append(
                f"{round(share * 100)}% of the people who moved into {role_title} "
                f"had completed it first."
            )
        weeks = meta["weeks"]
        parts.append(
            f"{weeks} week{'s' if weeks != 1 else ''}"
            + (f", about {meta['hours']} hours of your time" if meta["hours"] else
               ", full-time secondment")
            + f", run by {meta['provider']}."
        )
        return " ".join(parts)

    def _eligibility_reason(
        self, check: dict[str, Any], target_role_id: str, employee: Any
    ) -> str:
        role = catalog.ROLES[target_role_id]
        if check["key"] == "time_in_role":
            if check["met"]:
                return (
                    f"You have been in your role long enough to be considered for a "
                    f"grade {role['grade']} position."
                )
            months = check["shortfall_months"]
            return (
                f"Grade {role['grade']} roles expect a minimum time in your current "
                f"position, partly so there is a full performance cycle to judge. "
                f"You have {months} month{'s' if months != 1 else ''} to go — worth "
                f"using on the rest of this plan."
            )
        if check["key"] == "performance":
            if check["met"]:
                return "Your last rating clears the bar for this grade."
            return (
                f"Grade {role['grade']} roles require a rating of "
                f"{catalog.MIN_PERFORMANCE.get(role['grade'], 3.0)} or above. This is "
                f"the one item on the plan your manager owns with you, not the L&D team."
            )
        if check["key"] == "breadth":
            return catalog.ROLE_ROTATION_REQUIRED.get(
                target_role_id, "Experience outside your own function is expected."
            )
        return check["label"]

    def _group(self, steps: list[dict[str, Any]]) -> list[dict[str, Any]]:
        stages = []
        first_incomplete_found = False
        for key, title, description in config.QUEST_STAGES:
            group = [s for s in steps if s["stage"] == key]
            if not group:
                continue
            done = sum(1 for s in group if s["status"] == "done")
            complete = done == len(group)
            if complete:
                status = "complete"
            elif not first_incomplete_found:
                status = "active"
                first_incomplete_found = True
            else:
                status = "upcoming"
            stages.append({
                "key": key,
                "title": title,
                "description": description,
                "status": status,
                "steps": group,
                "done": done,
                "total": len(group),
                "progress": round(done / len(group), 3),
                "xp": sum(s["xp"] for s in group if s["status"] != "done"),
                "weeks": sum(s["weeks"] for s in group if s["status"] != "done"),
            })
        return stages
