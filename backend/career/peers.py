"""
What people who already made this move actually did.

Everything here is mined from the organisation's own transition history, so
the platform can say "three in four people who became a branch manager had
passed the leadership assessment first" instead of asserting it. Where the
history is too thin to support a claim, the sample size is returned with it
and the UI says so rather than quoting a percentage of four people.
"""

from __future__ import annotations

from collections import Counter, defaultdict
from statistics import median
from typing import Any, Iterable, Optional

from .. import catalog

#: Below this many observed moves, a percentage is not worth quoting.
MIN_SAMPLE = 5


class PeerInsight:
    def __init__(self, transitions: Iterable[Any], employees: Iterable[Any]) -> None:
        self.by_target: dict[str, list[Any]] = defaultdict(list)
        for transition in transitions:
            self.by_target[transition.to_role].append(transition)

        self.employees = list(employees)
        self.by_role: dict[str, list[Any]] = defaultdict(list)
        self.by_grade: dict[int, list[Any]] = defaultdict(list)
        for employee in self.employees:
            role = catalog.ROLES.get(employee.role_id)
            if not role:
                continue
            self.by_role[employee.role_id].append(employee)
            self.by_grade[role["grade"]].append(employee)

    # ------------------------------------------------------------------

    def sample_size(self, target_role_id: str) -> int:
        return len(self.by_target.get(target_role_id, []))

    def activity_share(self, target_role_id: str, activity_id: str) -> Optional[float]:
        """Share of people who had completed `activity_id` before moving in."""
        moves = self.by_target.get(target_role_id, [])
        if len(moves) < MIN_SAMPLE:
            return None
        hits = sum(1 for m in moves if activity_id in m.activities_before)
        return hits / len(moves)

    def common_activities(self, target_role_id: str, limit: int = 6) -> list[dict[str, Any]]:
        moves = self.by_target.get(target_role_id, [])
        if len(moves) < MIN_SAMPLE:
            return []
        counter: Counter[str] = Counter()
        for move in moves:
            counter.update(set(move.activities_before))
        rows = []
        for activity_id, count in counter.most_common(limit * 2):
            meta = catalog.ACTIVITIES.get(activity_id)
            if not meta:
                continue
            rows.append({
                "activity_id": activity_id,
                "title": meta["title"],
                "type": meta["type"],
                "share": round(count / len(moves), 3),
                "sample": len(moves),
            })
            if len(rows) >= limit:
                break
        return rows

    def common_prior_roles(self, target_role_id: str, limit: int = 4) -> list[dict[str, Any]]:
        moves = self.by_target.get(target_role_id, [])
        if not moves:
            return []
        counter = Counter(m.from_role for m in moves)
        rows = []
        for role_id, count in counter.most_common(limit):
            spent = [m.months_in_prior_role for m in moves if m.from_role == role_id]
            rows.append({
                "role_id": role_id,
                "title": catalog.ROLES.get(role_id, {}).get("title", role_id),
                "count": count,
                "share": round(count / len(moves), 3),
                "median_months_before_move": int(median(spent)) if spent else None,
            })
        return rows

    def typical_months(self, target_role_id: str) -> Optional[int]:
        moves = self.by_target.get(target_role_id, [])
        if len(moves) < MIN_SAMPLE:
            return None
        return int(median([m.months_in_prior_role for m in moves]))

    def typical_performance(self, target_role_id: str) -> Optional[float]:
        moves = self.by_target.get(target_role_id, [])
        if len(moves) < MIN_SAMPLE:
            return None
        return round(median([m.performance_at_move for m in moves]), 2)

    def summary(self, target_role_id: str) -> dict[str, Any]:
        moves = self.by_target.get(target_role_id, [])
        return {
            "target_role_id": target_role_id,
            "sample": len(moves),
            "reliable": len(moves) >= MIN_SAMPLE,
            "typical_months_in_prior_role": self.typical_months(target_role_id),
            "typical_performance": self.typical_performance(target_role_id),
            "common_prior_roles": self.common_prior_roles(target_role_id),
            "common_activities": self.common_activities(target_role_id),
        }

    # ----------------------------------------------------------- cohorts

    def cohort(self, employee: Any) -> dict[str, Any]:
        """How this person compares with the people at their own grade."""
        role = catalog.ROLES.get(employee.role_id)
        if not role:
            return {"available": False}
        peers = [e for e in self.by_grade.get(role["grade"], []) if e.employee_id != employee.employee_id]
        if len(peers) < 3:
            return {"available": False}

        def percentile(value: float, values: list[float]) -> float:
            below = sum(1 for v in values if v < value)
            same = sum(1 for v in values if v == value)
            return round((below + 0.5 * same) / len(values), 3)

        xp_values = [e.xp_awarded for e in peers]
        act_values = [float(len(e.completions)) for e in peers]
        return {
            "available": True,
            "grade": role["grade"],
            "peer_count": len(peers),
            "xp_percentile": percentile(employee.xp_awarded, xp_values),
            "activity_percentile": percentile(float(len(employee.completions)), act_values),
            "median_peer_xp": int(median(xp_values)),
            "median_peer_activities": int(median(act_values)),
        }

    def leaderboard(self, employee: Any, limit: int = 10) -> list[dict[str, Any]]:
        """Anonymised ranking within the person's grade.

        Names other than the viewer's own are withheld: a development
        leaderboard that exposes who is doing least would be a bad idea in a
        real organisation.
        """
        role = catalog.ROLES.get(employee.role_id)
        if not role:
            return []
        peers = sorted(
            self.by_grade.get(role["grade"], []), key=lambda e: -e.xp_awarded
        )
        rows = []
        for index, person in enumerate(peers[:limit], start=1):
            is_you = person.employee_id == employee.employee_id
            rows.append({
                "rank": index,
                "label": "You" if is_you else f"Colleague {index}",
                "is_you": is_you,
                "xp": person.xp_awarded,
                "activities": len(person.completions),
                "role_title": catalog.ROLES[person.role_id]["title"] if is_you else None,
            })
        if not any(r["is_you"] for r in rows):
            position = next(
                (i for i, p in enumerate(peers, start=1)
                 if p.employee_id == employee.employee_id), None
            )
            if position:
                rows.append({
                    "rank": position, "label": "You", "is_you": True,
                    "xp": employee.xp_awarded, "activities": len(employee.completions),
                    "role_title": catalog.ROLES[employee.role_id]["title"],
                })
        return rows
