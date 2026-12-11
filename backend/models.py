"""Domain objects shared across the career engine."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from typing import Any, Optional

from . import catalog


@dataclass(slots=True)
class Completion:
    """An activity an employee finished, and when."""

    activity_id: str
    completed_on: date
    score: Optional[float] = None       # assessments only, 0-100

    def to_dict(self) -> dict[str, Any]:
        return {
            "activity_id": self.activity_id,
            "title": catalog.ACTIVITIES.get(self.activity_id, {}).get("title", self.activity_id),
            "type": catalog.ACTIVITIES.get(self.activity_id, {}).get("type", "course"),
            "completed_on": self.completed_on.isoformat(),
            "score": self.score,
        }


@dataclass(slots=True)
class RoleSpell:
    """A period an employee spent in one role."""

    role_id: str
    started_on: date
    ended_on: Optional[date] = None

    def to_dict(self) -> dict[str, Any]:
        role = catalog.ROLES.get(self.role_id, {})
        return {
            "role_id": self.role_id,
            "title": role.get("title", self.role_id),
            "family": role.get("family"),
            "grade": role.get("grade"),
            "started_on": self.started_on.isoformat(),
            "ended_on": self.ended_on.isoformat() if self.ended_on else None,
        }


@dataclass(slots=True)
class Employee:
    employee_id: str
    name: str
    role_id: str
    department: str
    location: str
    joined_on: date
    role_started_on: date
    performance: float                      # last review, 1-5
    performance_history: list[float] = field(default_factory=list)
    skills: dict[str, int] = field(default_factory=dict)
    completions: list[Completion] = field(default_factory=list)
    history: list[RoleSpell] = field(default_factory=list)
    target_role_id: Optional[str] = None
    manager_id: Optional[str] = None
    mobility: bool = True                   # willing to move location/function
    engagement: float = 3.5                 # 1-5, from the engagement survey
    xp_awarded: int = 0                     # XP from activities completed to date

    # ---------------------------------------------------------------- helpers

    def months_in_role(self, today: date) -> int:
        return _months_between(self.role_started_on, today)

    def tenure_months(self, today: date) -> int:
        return _months_between(self.joined_on, today)

    def completed_ids(self) -> set[str]:
        return {c.activity_id for c in self.completions}

    def has_completed(self, activity_id: str) -> bool:
        return any(c.activity_id == activity_id for c in self.completions)

    def completions_of_type(self, kind: str) -> list[Completion]:
        return [
            c for c in self.completions
            if catalog.ACTIVITIES.get(c.activity_id, {}).get("type") == kind
        ]

    def families_worked(self) -> set[str]:
        families = {catalog.ROLES[s.role_id]["family"] for s in self.history
                    if s.role_id in catalog.ROLES}
        families.add(catalog.ROLES[self.role_id]["family"])
        return families

    def to_dict(self, today: Optional[date] = None) -> dict[str, Any]:
        role = catalog.ROLES.get(self.role_id, {})
        payload: dict[str, Any] = {
            "employee_id": self.employee_id,
            "name": self.name,
            "role_id": self.role_id,
            "role_title": role.get("title", self.role_id),
            "family": role.get("family"),
            "family_label": catalog.FAMILIES.get(role.get("family", ""), ""),
            "grade": role.get("grade"),
            "department": self.department,
            "location": self.location,
            "joined_on": self.joined_on.isoformat(),
            "role_started_on": self.role_started_on.isoformat(),
            "performance": round(self.performance, 2),
            "performance_history": [round(p, 2) for p in self.performance_history],
            "engagement": round(self.engagement, 2),
            "mobility": self.mobility,
            "target_role_id": self.target_role_id,
            "skills": dict(self.skills),
            "completions": [c.to_dict() for c in self.completions],
            "history": [s.to_dict() for s in self.history],
            "manager_id": self.manager_id,
        }
        if today:
            payload["months_in_role"] = self.months_in_role(today)
            payload["tenure_months"] = self.tenure_months(today)
        return payload


@dataclass(slots=True)
class Transition:
    """An observed move between roles, used to learn the career graph."""

    employee_id: str
    from_role: str
    to_role: str
    moved_on: date
    months_in_prior_role: int
    activities_before: list[str] = field(default_factory=list)
    performance_at_move: float = 3.0


@dataclass(slots=True)
class Snapshot:
    """A labelled training example: an employee at a point in time.

    `promoted_within_12m` is what the readiness model learns to predict.
    """

    employee_id: str
    as_of: date
    role_id: str
    target_role_id: str
    features: dict[str, float]
    promoted_within_12m: int
    moved_to: Optional[str] = None


def _months_between(start: date, end: date) -> int:
    return max(0, (end.year - start.year) * 12 + (end.month - start.month))
