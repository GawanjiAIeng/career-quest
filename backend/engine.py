"""
The career engine: one object that owns the organisation and answers every
question the application asks about it.

The API layer below only validates parameters and shapes responses; all the
work — gap analysis, quest assembly, readiness, counterfactual planning, peer
evidence, progression — is composed here, once per request, from the pieces in
`career/`, `ml/` and `gamification.py`.
"""

from __future__ import annotations

import copy
import time
from datetime import date
from typing import Any, Iterable, Optional

from . import catalog, config, gamification
from .assistant import engine as assistant_engine
from .career.graph import CareerGraph
from .career.peers import PeerInsight
from .career.quests import QuestBuilder, eligibility
from .ml import features as feat
from .ml.readiness import ReadinessModel, heuristic_readiness, load_default
from .models import Completion, Employee


class CareerEngine:
    def __init__(
        self,
        org: Any,
        model: Optional[ReadinessModel] = None,
        use_model: bool = True,
    ) -> None:
        self.org = org
        self.today: date = org.today
        self.employees: dict[str, Employee] = {e.employee_id: e for e in org.employees}
        self._pristine: dict[str, Employee] = copy.deepcopy(self.employees)
        self.graph = CareerGraph(org.transitions)
        self.peers = PeerInsight(org.transitions, org.employees)
        self.quests = QuestBuilder(self.peers, self.graph)
        self.model = model if model is not None else (
            load_default() if use_model else ReadinessModel()
        )
        self.built_at = time.time()

    # ------------------------------------------------------------- lookups

    def employee(self, employee_id: str) -> Optional[Employee]:
        return self.employees.get(employee_id)

    def directory(
        self, search: Optional[str] = None, limit: int = 40, personas_first: bool = True
    ) -> list[dict[str, Any]]:
        needle = (search or "").strip().lower()
        rows = []
        for employee in self.employees.values():
            if needle and needle not in employee.name.lower() \
                    and needle not in employee.employee_id.lower() \
                    and needle not in catalog.ROLES[employee.role_id]["title"].lower():
                continue
            role = catalog.ROLES[employee.role_id]
            rows.append({
                "employee_id": employee.employee_id,
                "name": employee.name,
                "role_title": role["title"],
                "grade": role["grade"],
                "family_label": catalog.FAMILIES[role["family"]],
                "location": employee.location,
                "target_role_id": employee.target_role_id,
                "target_title": (
                    catalog.ROLES[employee.target_role_id]["title"]
                    if employee.target_role_id else None
                ),
                "xp": employee.xp_awarded,
                "is_persona": employee.employee_id.startswith("EMP-P"),
                "persona_note": next(
                    (p["note"] for p in self.org.meta.get("personas", [])
                     if p["employee_id"] == employee.employee_id), None
                ),
            })
        rows.sort(key=lambda r: (not r["is_persona"] if personas_first else 0, r["name"]))
        return rows[:limit]

    # ------------------------------------------------------------ the view

    def default_target(self, employee: Employee) -> Optional[str]:
        if employee.target_role_id:
            return employee.target_role_id
        options = self.graph.next_roles(employee.role_id, limit=1)
        return options[0]["to_role"] if options else None

    def view(
        self, employee_id: str, target_role_id: Optional[str] = None
    ) -> Optional[dict[str, Any]]:
        employee = self.employees.get(employee_id)
        if employee is None:
            return None
        target = target_role_id or self.default_target(employee)
        if target is None or target not in catalog.ROLES:
            return None

        quest = self.quests.build(employee, target, self.today)
        readiness = self.model.assess(employee, target, self.today)
        readiness["competition"] = self.competition(employee, target)
        candidates = [
            s["id"] for s in quest["steps"]
            if s["kind"] == "activity" and s["status"] in ("available", "locked")
        ]
        next_actions = self.model.what_moves_the_needle(
            employee, target, self.today, candidates
        )
        cohort = self.peers.cohort(employee)
        progression = gamification.profile(employee, quest, cohort, self.today)
        alternatives = self.alternatives(employee, exclude=target)
        route = self.graph.best_route(employee.role_id, target)

        manager = self.employees.get(employee.manager_id or "")
        return {
            "employee": employee.to_dict(self.today),
            "manager": (
                {
                    "name": manager.name,
                    "role_title": catalog.ROLES[manager.role_id]["title"],
                } if manager else None
            ),
            "quest": quest,
            "readiness": readiness,
            "projection": self.model.time_projection(employee, target, self.today),
            "next_actions": next_actions,
            "next_actions_basis": {
                "metric": "role_fit",
                "note": (
                    "Impact is measured on role fit, which rises monotonically as you "
                    "meet more of what the role asks for. The 12-month likelihood is "
                    "reported alongside but not used to rank actions: the model "
                    "correctly learns that people who finished a course last month are "
                    "usually mid-journey rather than about to move, which is true of "
                    "the data and useless as advice."
                ),
            },
            "progression": progression,
            "alternatives": alternatives,
            "route": route,
            "feed": gamification.activity_feed(employee, self.today),
            "leaderboard": self.peers.leaderboard(employee),
            "skills": self.skill_overview(employee, target),
            "today": self.today.isoformat(),
            "model_available": self.model.available,
        }

    def competition(self, employee: Employee, target_role_id: str) -> dict[str, Any]:
        """Where this person stands among the people who could plausibly move
        into the role.

        A bare 6% likelihood is honest but useless to someone who is in fact
        the strongest candidate for a role that rarely opens. Ranking the pool
        separates "how ready am I" from "how often does this job come up".
        """
        feeders = {e["from_role"] for e in self.graph.previous_roles(target_role_id)}
        feeders.add(employee.role_id)
        pool = [
            person for person in self.employees.values()
            if person.role_id in feeders
        ]
        if len(pool) < 4:
            return {"available": False, "candidates": len(pool)}
        scored = []
        for person in pool:
            features = feat.snapshot_features(person, target_role_id, self.today)
            scored.append((person.employee_id, self.model.probability(features)))
        scored.sort(key=lambda row: -row[1])
        position = next(
            (i for i, (pid, _) in enumerate(scored, start=1)
             if pid == employee.employee_id), len(scored)
        )
        return {
            "available": True,
            "candidates": len(scored),
            "rank": position,
            "percentile": round(1 - (position - 1) / len(scored), 3),
            "feeder_roles": [
                catalog.ROLES[r]["title"] for r in sorted(feeders) if r in catalog.ROLES
            ][:5],
        }

    def skill_overview(self, employee: Employee, target_role_id: str) -> dict[str, Any]:
        """Every skill the person has, grouped by category, flagged against the
        target role's bar."""
        required = catalog.ROLES[target_role_id]["requires"]
        groups: dict[str, list[dict[str, Any]]] = {}
        for skill_id, level in employee.skills.items():
            if level <= 0 and skill_id not in required:
                continue
            category = catalog.skill_category(skill_id)
            groups.setdefault(category, []).append({
                "skill_id": skill_id,
                "skill": catalog.skill_name(skill_id),
                "level": level,
                "level_label": catalog.SKILL_LEVELS[level],
                "required": required.get(skill_id),
                "gap": max(0, required.get(skill_id, 0) - level),
            })
        for skill_id, level in required.items():
            if skill_id not in employee.skills:
                category = catalog.skill_category(skill_id)
                groups.setdefault(category, []).append({
                    "skill_id": skill_id,
                    "skill": catalog.skill_name(skill_id),
                    "level": 0,
                    "level_label": catalog.SKILL_LEVELS[0],
                    "required": level,
                    "gap": level,
                })
        for rows in groups.values():
            rows.sort(key=lambda r: (-(r["required"] or 0), -r["level"]))
        return {
            "categories": [
                {
                    "key": key,
                    "label": catalog.SKILL_CATEGORIES[key],
                    "skills": rows,
                }
                for key, rows in sorted(
                    groups.items(), key=lambda kv: -sum(r["gap"] for r in kv[1])
                )
            ],
            "levels": catalog.SKILL_LEVELS,
        }

    def alternatives(
        self, employee: Employee, exclude: Optional[str] = None, limit: int = 6
    ) -> list[dict[str, Any]]:
        """Other roles worth considering, scored the same way as the target."""
        reachable = self.graph.reachable(employee.role_id, max_steps=2)
        rows = []
        for role_id, steps in reachable.items():
            if role_id == employee.role_id or role_id == exclude:
                continue
            role = catalog.ROLES[role_id]
            features = feat.snapshot_features(employee, role_id, self.today)
            probability = self.model.probability(features)
            gaps = feat.gap_profile(employee.skills, role_id)
            rows.append({
                "role_id": role_id,
                "title": role["title"],
                "grade": role["grade"],
                "family": role["family"],
                "family_label": catalog.FAMILIES[role["family"]],
                "summary": role["summary"],
                "openings": role["openings"],
                "steps": steps,
                "readiness": round(probability, 4),
                "readiness_percent": round(probability * 100, 1),
                "band": config.readiness_band(probability)[0],
                "coverage": round(gaps["coverage"], 3),
                "gap_count": gaps["gap_count"],
                "gap_total": gaps["gap_total"],
                "same_family": role["family"] == catalog.ROLES[employee.role_id]["family"],
                "peer_sample": self.peers.sample_size(role_id),
            })
        rows.sort(key=lambda r: (r["steps"], -r["readiness"]))
        return rows[:limit]

    # ------------------------------------------------------------- actions

    def set_target(self, employee_id: str, role_id: str) -> bool:
        employee = self.employees.get(employee_id)
        if employee is None or role_id not in catalog.ROLES:
            return False
        employee.target_role_id = role_id
        return True

    def complete_activity(self, employee_id: str, activity_id: str) -> dict[str, Any]:
        """Mark an activity complete (the demo's 'I did this' button).

        In a deployment this would arrive from the LMS rather than a click, but
        the effect is the same: skills move, XP lands, readiness is recomputed.
        """
        employee = self.employees.get(employee_id)
        if employee is None:
            return {"ok": False, "error": "unknown employee"}
        meta = catalog.ACTIVITIES.get(activity_id)
        if meta is None:
            return {"ok": False, "error": "unknown activity"}
        if employee.has_completed(activity_id):
            return {"ok": False, "error": "already completed"}
        missing = [
            p for p in meta.get("prerequisites", []) if not employee.has_completed(p)
        ]
        if missing:
            return {
                "ok": False,
                "error": "prerequisites not met",
                "missing": [catalog.ACTIVITIES[p]["title"] for p in missing],
            }

        target = self.default_target(employee)
        before = heuristic_readiness(
            feat.snapshot_features(employee, target, self.today)
        ) if target else 0.0
        before_level = config.level_for_xp(employee.xp_awarded)[0]

        employee.completions.append(Completion(
            activity_id=activity_id, completed_on=self.today,
            score=78.0 if meta["type"] == "assessment" else None,
        ))
        for skill, gain in meta["develops"].items():
            employee.skills[skill] = int(min(5, employee.skills.get(skill, 0) + gain))
        employee.xp_awarded += meta["xp"]
        employee.completions.sort(key=lambda c: c.completed_on)

        after = heuristic_readiness(
            feat.snapshot_features(employee, target, self.today)
        ) if target else 0.0
        after_level = config.level_for_xp(employee.xp_awarded)[0]
        return {
            "ok": True,
            "activity": {"id": activity_id, "title": meta["title"], "xp": meta["xp"]},
            "xp_gained": meta["xp"],
            "fit_before": round(before * 100, 1),
            "fit_after": round(after * 100, 1),
            "fit_delta": round((after - before) * 100, 1),
            "levelled_up": after_level > before_level,
            "level": after_level,
            "skills_gained": [
                {"skill": catalog.skill_name(s), "gain": g} for s, g in meta["develops"].items()
            ],
        }

    def reset_employee(self, employee_id: str) -> bool:
        original = self._pristine.get(employee_id)
        if original is None:
            return False
        self.employees[employee_id] = copy.deepcopy(original)
        return True

    # --------------------------------------------------------------- roles

    def role_detail(self, role_id: str) -> Optional[dict[str, Any]]:
        role = catalog.ROLES.get(role_id)
        if role is None:
            return None
        holders = [e for e in self.employees.values() if e.role_id == role_id]
        return {
            "role_id": role_id,
            "title": role["title"],
            "family": role["family"],
            "family_label": catalog.FAMILIES[role["family"]],
            "grade": role["grade"],
            "summary": role["summary"],
            "openings": role["openings"],
            "requires": [
                {
                    "skill_id": skill,
                    "skill": catalog.skill_name(skill),
                    "category": catalog.skill_category(skill),
                    "level": level,
                    "level_label": catalog.SKILL_LEVELS[level],
                }
                for skill, level in sorted(role["requires"].items(), key=lambda kv: -kv[1])
            ],
            "gates": [
                {
                    "activity_id": gate,
                    "title": catalog.ACTIVITIES[gate]["title"],
                    "type_label": catalog.ACTIVITY_TYPES[catalog.ACTIVITIES[gate]["type"]],
                }
                for gate in catalog.ROLE_GATES.get(role_id, [])
            ],
            "rotation_expectation": catalog.ROLE_ROTATION_REQUIRED.get(role_id),
            "min_months_in_role": catalog.MIN_MONTHS_IN_ROLE.get(role["grade"]),
            "min_performance": catalog.MIN_PERFORMANCE.get(role["grade"]),
            "people_in_role": len(holders),
            "feeds_from": self.graph.previous_roles(role_id),
            "leads_to": self.graph.next_roles(role_id),
            "peers": self.peers.summary(role_id),
        }

    # ----------------------------------------------------------- assistant

    def ask(
        self,
        employee_id: str,
        question: str,
        target_role_id: Optional[str] = None,
        history: Optional[list[dict[str, str]]] = None,
    ) -> Optional[dict[str, Any]]:
        view = self.view(employee_id, target_role_id)
        if view is None:
            return None
        return assistant_engine.respond(question, view, history or [])

    # --------------------------------------------------------------- stats

    def stats(self) -> dict[str, Any]:
        grades: dict[int, int] = {}
        families: dict[str, int] = {}
        for employee in self.employees.values():
            role = catalog.ROLES[employee.role_id]
            grades[role["grade"]] = grades.get(role["grade"], 0) + 1
            families[role["family"]] = families.get(role["family"], 0) + 1
        completions = sum(len(e.completions) for e in self.employees.values())
        return {
            "employees": len(self.employees),
            "roles": len(catalog.ROLES),
            "skills": len(catalog.SKILLS),
            "activities": len(catalog.ACTIVITIES),
            "transitions_observed": len(self.org.transitions),
            "training_snapshots": len(self.org.snapshots),
            "completions": completions,
            "grades": dict(sorted(grades.items())),
            "families": {catalog.FAMILIES[k]: v for k, v in sorted(families.items())},
            "today": self.today.isoformat(),
            "model": self.model.summary(),
            "assistant_mode": (
                "llm" if assistant_engine.active_provider() else "grounded"
            ),
            "assistant_provider": (
                assistant_engine.active_provider()[0]
                if assistant_engine.active_provider() else None
            ),
            "personas": self.org.meta.get("personas", []),
        }
