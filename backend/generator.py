"""
Synthetic organisation and five years of its history.

Real HR data cannot ship with a prototype, so this module simulates one month
by month: people join, learn, are reviewed, and move between roles along the
transitions in `catalog.py`. Promotions are sampled from a latent readiness
process with real noise, which gives the readiness model something genuine to
learn — and makes it impossible for that model to be perfect, which is the
honest situation.

Five hand-built personas sit on top of the simulation so the demo opens on
recognisable situations, including the one in the brief: a senior personal
banker who wants to run a branch.
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass, field
from datetime import date, timedelta
from typing import Any, Optional

from . import catalog
from .models import Completion, Employee, RoleSpell, Snapshot, Transition

FIRST_NAMES = [
    "Aigerim", "Timur", "Madina", "Yerlan", "Dana", "Askar", "Zarina", "Nurlan",
    "Saule", "Daniyar", "Gulnara", "Arman", "Aliya", "Bekzat", "Kamila", "Olzhas",
    "Dinara", "Sanzhar", "Anel", "Miras", "Laura", "Damir", "Zhanna", "Kairat",
    "Assel", "Alisher", "Tomiris", "Rauan", "Gauhar", "Yerbol", "Ainur", "Ruslan",
    "Aisulu", "Nurbek", "Karina", "Adil", "Meruert", "Serik", "Aizhan", "Baurzhan",
]
LAST_NAMES = [
    "Abenov", "Sultanova", "Ismailov", "Baiken", "Zhaksybek", "Orazov", "Nurpeis",
    "Serikbay", "Toktar", "Akhmetova", "Kassym", "Bekova", "Yesimov", "Aitkul",
    "Mukhtar", "Seitkali", "Rakhimova", "Zhunus", "Tulegen", "Amanzhol",
    "Karimov", "Nurlanova", "Daulet", "Sagyndyk", "Baytursyn",
]
LOCATIONS = [
    ("Almaty", 0.34), ("Astana", 0.26), ("Shymkent", 0.11), ("Karaganda", 0.08),
    ("Aktobe", 0.07), ("Atyrau", 0.06), ("Pavlodar", 0.04), ("Oskemen", 0.04),
]
DEPARTMENTS = {
    "retail": ["Branch Network North", "Branch Network South", "Branch Network Centre"],
    "corporate": ["Corporate Banking", "SME Banking"],
    "risk": ["Credit Risk", "Operational Risk"],
    "operations": ["Payments Operations", "Client Operations"],
    "digital": ["Digital Channels", "Data & Analytics", "Core Platforms"],
    "finance": ["Financial Planning", "Reporting & Control"],
    "people": ["People & Culture"],
    "service": ["Contact Centre"],
}

#: The shape of the organisation: share of people at each job grade. A bank is
#: a pyramid, and the simulation has to start as one — five years is not long
#: enough to grow a head of risk from a teller.
GRADE_PYRAMID = {1: 0.26, 2: 0.24, 3: 0.23, 4: 0.16, 5: 0.08, 6: 0.03}

#: Where people are hired in, and how often.
ENTRY_ROLES = {
    "teller": 0.20, "cc_agent": 0.20, "operations_specialist": 0.12,
    "personal_banker": 0.10, "credit_analyst": 0.07, "risk_analyst": 0.05,
    "software_engineer": 0.07, "qa_engineer": 0.04, "data_analyst": 0.06,
    "financial_analyst": 0.04, "hr_specialist": 0.03, "senior_teller": 0.02,
}


def add_months(d: date, months: int) -> date:
    month = d.month - 1 + months
    year = d.year + month // 12
    month = month % 12 + 1
    day = min(d.day, [31, 29 if year % 4 == 0 else 28, 31, 30, 31, 30,
                      31, 31, 30, 31, 30, 31][month - 1])
    return date(year, month, day)


def months_between(start: date, end: date) -> int:
    return max(0, (end.year - start.year) * 12 + (end.month - start.month))


def sigmoid(x: float) -> float:
    if x >= 0:
        return 1.0 / (1.0 + math.exp(-x))
    z = math.exp(x)
    return z / (1.0 + z)


@dataclass
class GeneratedOrg:
    employees: list[Employee]
    transitions: list[Transition]
    snapshots: list[Snapshot]
    today: date
    meta: dict[str, Any] = field(default_factory=dict)


class OrgGenerator:
    def __init__(
        self,
        seed: int = 20261121,
        headcount: int = 420,
        years: int = 5,
        today: Optional[date] = None,
    ) -> None:
        self.rng = random.Random(seed)
        self.seed = seed
        self.headcount = headcount
        self.today = today or date.today()
        self.start = add_months(self.today, -12 * years)
        self.employees: dict[str, Employee] = {}
        self._drive: dict[str, float] = {}
        self.transitions: list[Transition] = []
        self.snapshots: list[Snapshot] = []
        self._seq = 0

        # transitions indexed by source and by destination
        self.out_edges: dict[str, list[tuple[str, float, int]]] = {}
        self.in_edges: dict[str, list[tuple[str, float, int]]] = {}
        for src, dst, weight, months in catalog.TRANSITIONS:
            self.out_edges.setdefault(src, []).append((dst, weight, months))
            self.in_edges.setdefault(dst, []).append((src, weight, months))
        self.roles_by_grade: dict[int, list[str]] = {}
        for role_id, role in catalog.ROLES.items():
            self.roles_by_grade.setdefault(role["grade"], []).append(role_id)

    # ------------------------------------------------------------------ util

    def _next_id(self) -> str:
        self._seq += 1
        return f"EMP-{self._seq:04d}"

    def _name(self) -> str:
        return f"{self.rng.choice(FIRST_NAMES)} {self.rng.choice(LAST_NAMES)}"

    def _location(self) -> str:
        roll = self.rng.random()
        total = 0.0
        for name, share in LOCATIONS:
            total += share
            if roll <= total:
                return name
        return LOCATIONS[0][0]

    def _department(self, role_id: str) -> str:
        family = catalog.ROLES[role_id]["family"]
        return self.rng.choice(DEPARTMENTS[family])

    def _starting_skills(self, role_id: str, strength: float) -> dict[str, int]:
        """Skills consistent with holding the role, varied by individual strength."""
        skills: dict[str, int] = {}
        for skill, required in catalog.ROLES[role_id]["requires"].items():
            noise = self.rng.gauss(strength, 0.7)
            skills[skill] = int(max(0, min(5, round(required + noise - 0.3))))
        # a few adjacent skills people pick up anyway
        for skill in self.rng.sample(list(catalog.SKILLS), k=self.rng.randint(3, 7)):
            if skill not in skills:
                skills[skill] = self.rng.choices([0, 1, 2, 3], weights=[35, 35, 22, 8])[0]
        return skills

    # -------------------------------------------------------------- creation

    def _role_for_grade(self, grade: int) -> str:
        pool = self.roles_by_grade.get(grade) or self.roles_by_grade[min(self.roles_by_grade)]
        weights = [catalog.ROLES[r]["openings"] for r in pool]
        return self.rng.choices(pool, weights=weights)[0]

    def _hire(
        self, when: date, role_id: Optional[str] = None, standing: bool = False
    ) -> Employee:
        if role_id is None:
            if standing:
                grade = self.rng.choices(
                    list(GRADE_PYRAMID), weights=list(GRADE_PYRAMID.values())
                )[0]
                role_id = self._role_for_grade(grade)
            else:
                role_id = self.rng.choices(
                    list(ENTRY_ROLES), weights=list(ENTRY_ROLES.values())
                )[0]
        strength = self.rng.gauss(0.0, 1.0)
        employee = Employee(
            employee_id=self._next_id(),
            name=self._name(),
            role_id=role_id,
            department=self._department(role_id),
            location=self._location(),
            joined_on=when,
            role_started_on=when,
            performance=round(min(5.0, max(1.8, self.rng.gauss(3.4, 0.55))), 2),
            skills=self._starting_skills(role_id, strength),
            engagement=round(min(5.0, max(1.5, self.rng.gauss(3.6, 0.7))), 2),
            mobility=self.rng.random() < 0.62,
        )
        employee.history.append(RoleSpell(role_id=role_id, started_on=when))
        employee.performance_history.append(employee.performance)
        self.employees[employee.employee_id] = employee
        # Carry a latent "drive" that shapes how much development they do.
        self._drive[employee.employee_id] = min(
            1.0, max(0.05, self.rng.gauss(0.45, 0.22) + strength * 0.08)
        )
        return employee

    # ------------------------------------------------------------ simulation

    def build(self) -> GeneratedOrg:

        # 1. a standing population, shaped like a real organisation
        for _ in range(self.headcount):
            tenure_months = int(abs(self.rng.gauss(0, 46))) + 2
            joined = add_months(self.today, -min(tenure_months, 12 * 12))
            employee = self._hire(joined, standing=True)
            self._backfill_history(employee)
            self._backfill_learning(employee)

        # 2. walk the last `years` forward, month by month
        months = months_between(self.start, self.today)
        for step in range(months + 1):
            now = add_months(self.start, step)
            if self.rng.random() < 0.55:                      # occasional new joiners
                self._hire(now)
            for employee in list(self.employees.values()):
                if employee.joined_on > now:
                    continue
                self._simulate_month(employee, now)
            if step % 6 == 0 and step >= 6:
                self._take_snapshots(now)

        # 3. tidy up the present-day state
        for employee in self.employees.values():
            employee.completions.sort(key=lambda c: c.completed_on)
            employee.xp_awarded = sum(
                catalog.ACTIVITIES[c.activity_id]["xp"] for c in employee.completions
                if c.activity_id in catalog.ACTIVITIES
            )
            if employee.target_role_id is None:
                employee.target_role_id = self._pick_aspiration(employee)
        self._assign_managers()
        self._label_snapshots()
        personas = self._install_personas()

        return GeneratedOrg(
            employees=list(self.employees.values()),
            transitions=self.transitions,
            snapshots=self.snapshots,
            today=self.today,
            meta={
                "seed": self.seed,
                "headcount": len(self.employees),
                "transitions": len(self.transitions),
                "snapshots": len(self.snapshots),
                "promotion_rate": round(
                    sum(s.promoted_within_12m for s in self.snapshots)
                    / max(1, len(self.snapshots)), 4
                ),
                "personas": personas,
                "window_start": self.start.isoformat(),
                "today": self.today.isoformat(),
            },
        )

    def _backfill_history(self, employee: Employee) -> None:
        """Walk the career ladder backwards so senior people have a past."""
        tenure = months_between(employee.joined_on, self.start)
        if tenure < 18:
            return
        spells: list[RoleSpell] = []
        role = employee.role_id
        cursor = add_months(self.today, -months_between(employee.joined_on, self.today))
        steps = min(3, max(0, catalog.ROLES[role]["grade"] - 1))
        chain: list[str] = []
        for _ in range(steps):
            prior = self.in_edges.get(role)
            if not prior:
                break
            role = self.rng.choices([p[0] for p in prior], weights=[p[1] for p in prior])[0]
            chain.append(role)
        chain.reverse()
        if not chain:
            return
        # share the tenure before the current role across the earlier spells
        before_current = max(12, int(tenure * self.rng.uniform(0.45, 0.8)))
        per_step = max(10, before_current // len(chain))
        for prior_role in chain:
            ends = add_months(cursor, per_step)
            spells.append(RoleSpell(prior_role, started_on=cursor, ended_on=ends))
            cursor = ends
        employee.role_started_on = cursor
        employee.history = spells + [RoleSpell(employee.role_id, started_on=cursor)]
        for prior_role in chain:
            for skill, level in catalog.ROLES[prior_role]["requires"].items():
                if employee.skills.get(skill, 0) < level - 1:
                    employee.skills[skill] = max(0, level - 1)

    def _backfill_learning(self, employee: Employee) -> None:
        """Give people a development record consistent with their seniority."""
        tenure = months_between(employee.joined_on, self.today)
        grade = catalog.ROLES[employee.role_id]["grade"]
        drive = self._drive.get(employee.employee_id, 0.4)
        budget = int(min(11, (tenure / 13.0) * (0.5 + drive) + grade * 0.9))
        if budget <= 0:
            return

        wanted: list[str] = list(catalog.ROLE_GATES.get(employee.role_id, []))
        for skill in catalog.ROLES[employee.role_id]["requires"]:
            wanted.extend(catalog.activities_developing(skill))
        pool = list(dict.fromkeys(wanted)) or list(catalog.ACTIVITIES)
        self.rng.shuffle(pool)

        done: set[str] = set()
        for activity_id in pool:
            if len(done) >= budget:
                break
            meta = catalog.ACTIVITIES[activity_id]
            if any(p not in done for p in meta.get("prerequisites", [])):
                continue
            if activity_id in done:
                continue
            # a gate is near-certain for someone already holding the role
            required = activity_id in catalog.ROLE_GATES.get(employee.role_id, [])
            if not required and self.rng.random() > 0.55 + drive * 0.3:
                continue
            ago = self.rng.randint(2, max(3, min(tenure, 70)))
            completed = add_months(self.today, -ago)
            if completed < employee.joined_on:
                continue
            score = None
            if meta["type"] == "assessment":
                score = round(min(96, max(61, self.rng.gauss(74, 8))), 1)
            employee.completions.append(
                Completion(activity_id, completed_on=completed, score=score)
            )
            done.add(activity_id)
            for skill, gain in meta["develops"].items():
                employee.skills[skill] = int(min(5, employee.skills.get(skill, 0) + gain))

    def _simulate_month(self, employee: Employee, now: date) -> None:
        drive = self._drive.get(employee.employee_id, 0.4)

        # annual performance review, on the anniversary
        if now.month == employee.joined_on.month and months_between(employee.joined_on, now) >= 12:
            drift = self.rng.gauss(0.0, 0.33) + (drive - 0.45) * 0.3
            employee.performance = round(min(5.0, max(1.6, employee.performance + drift)), 2)
            employee.performance_history.append(employee.performance)
            employee.performance_history = employee.performance_history[-6:]

        # on-the-job skill growth in the skills the role actually uses
        if self.rng.random() < 0.09 + drive * 0.05:
            required = catalog.ROLES[employee.role_id]["requires"]
            if required:
                skill = self.rng.choice(list(required))
                cap = min(5, required[skill] + 1)
                if employee.skills.get(skill, 0) < cap:
                    employee.skills[skill] = employee.skills.get(skill, 0) + 1

        # development activity
        if self.rng.random() < 0.05 + drive * 0.09:
            self._complete_activity(employee, now)

        # promotion opportunity
        if months_between(employee.role_started_on, now) >= 9:
            self._maybe_promote(employee, now)

    def _candidate_activities(self, employee: Employee, target_role: Optional[str]) -> list[str]:
        done = employee.completed_ids()
        wanted: set[str] = set()
        if target_role:
            for skill, level in catalog.ROLES[target_role]["requires"].items():
                if employee.skills.get(skill, 0) < level:
                    wanted.update(catalog.activities_developing(skill))
            wanted.update(catalog.ROLE_GATES.get(target_role, []))
        pool = []
        for aid, meta in catalog.ACTIVITIES.items():
            if aid in done:
                continue
            prereqs = meta.get("prerequisites", [])
            if any(p not in done for p in prereqs):
                continue
            pool.append(aid)
        relevant = [a for a in pool if a in wanted]
        return relevant if relevant and self.rng.random() < 0.75 else pool

    def _complete_activity(self, employee: Employee, now: date) -> None:
        target = employee.target_role_id or self._pick_aspiration(employee)
        pool = self._candidate_activities(employee, target)
        if not pool:
            return
        activity_id = self.rng.choice(pool)
        meta = catalog.ACTIVITIES[activity_id]
        finished = now + timedelta(weeks=meta["weeks"])
        if finished > self.today:
            return
        score = None
        if meta["type"] == "assessment":
            base = 55 + 8 * sum(
                employee.skills.get(s, 0) for s in meta["develops"]
            ) / max(1, len(meta["develops"]))
            score = round(min(98, max(35, self.rng.gauss(base, 9))), 1)
            if score < 60:                                    # failed the gate
                return
        employee.completions.append(
            Completion(activity_id=activity_id, completed_on=finished, score=score)
        )
        for skill, gain in meta["develops"].items():
            employee.skills[skill] = int(min(5, employee.skills.get(skill, 0) + gain))

    # ------------------------------------------------------- promotion model

    def latent_readiness(
        self, employee: Employee, target_role: str, now: date
    ) -> dict[str, float]:
        """The process that actually drives promotions in this simulation.

        The readiness model later has to rediscover this from features alone,
        with the noise below standing in for everything a bank cannot measure.
        """
        role = catalog.ROLES[target_role]
        required = role["requires"]
        covered = sum(
            min(employee.skills.get(skill, 0), level) for skill, level in required.items()
        )
        total = sum(required.values()) or 1
        skill_coverage = covered / total

        gates = catalog.ROLE_GATES.get(target_role, [])
        gates_passed = (
            sum(1 for g in gates if employee.has_completed(g)) / len(gates) if gates else 1.0
        )

        own_family = catalog.ROLES[employee.role_id]["family"]
        rotations = [c for c in employee.completions_of_type("rotation")]
        cross = 1.0 if rotations or len(employee.families_worked()) > 1 else 0.0
        if target_role in catalog.ROLE_ROTATION_REQUIRED and not cross:
            cross = 0.0
        elif target_role not in catalog.ROLE_ROTATION_REQUIRED:
            cross = max(cross, 0.6)

        months = months_between(employee.role_started_on, now)
        needed = catalog.MIN_MONTHS_IN_ROLE.get(role["grade"], 12)
        tenure_fit = min(1.0, months / (needed * 1.5))

        perf = (employee.performance - 2.5) / 2.0
        leadership = 1.0 if employee.has_completed("leadership_assessment") else (
            0.5 if employee.has_completed("lead_essentials") else 0.0
        )
        mentor = 0.5 if employee.has_completed("manager_mentorship") else 0.0

        score = (
            0.34 * skill_coverage
            + 0.22 * gates_passed
            + 0.12 * cross
            + 0.12 * tenure_fit
            + 0.14 * max(0.0, min(1.0, perf))
            + 0.06 * max(leadership, mentor)
        )
        return {
            "score": score,
            "skill_coverage": skill_coverage,
            "gates_passed": gates_passed,
            "cross_functional": cross,
            "tenure_fit": tenure_fit,
            "performance_norm": max(0.0, min(1.0, perf)),
            "leadership_evidence": max(leadership, mentor),
        }

    def _maybe_promote(self, employee: Employee, now: date) -> None:
        edges = self.out_edges.get(employee.role_id)
        if not edges:
            return
        for to_role, weight, median_months in edges:
            months = months_between(employee.role_started_on, now)
            if months < catalog.MIN_MONTHS_IN_ROLE.get(catalog.ROLES[to_role]["grade"], 12):
                continue
            readiness = self.latent_readiness(employee, to_role, now)
            # openings make senior roles genuinely scarce
            openings = catalog.ROLES[to_role]["openings"]
            availability = min(1.0, openings / 25.0 + 0.08)
            timing = min(1.6, months / max(median_months, 1))
            noise = self.rng.gauss(0.0, 0.11)                 # everything unmeasured
            probability = (
                sigmoid(7.5 * (readiness["score"] + noise - 0.63))
                * weight * availability * timing * 0.22
            )
            if self.rng.random() < probability:
                self._promote(employee, to_role, now, readiness)
                return

    def _promote(
        self, employee: Employee, to_role: str, now: date, readiness: dict[str, float]
    ) -> None:
        self.transitions.append(Transition(
            employee_id=employee.employee_id,
            from_role=employee.role_id,
            to_role=to_role,
            moved_on=now,
            months_in_prior_role=months_between(employee.role_started_on, now),
            activities_before=sorted(employee.completed_ids()),
            performance_at_move=employee.performance,
        ))
        if employee.history:
            employee.history[-1].ended_on = now
        employee.role_id = to_role
        employee.role_started_on = now
        employee.department = self._department(to_role)
        employee.history.append(RoleSpell(role_id=to_role, started_on=now))
        employee.target_role_id = None
        # stepping up lifts the skills the new role exercises
        for skill, level in catalog.ROLES[to_role]["requires"].items():
            if employee.skills.get(skill, 0) < level - 1:
                employee.skills[skill] = level - 1

    def _pick_aspiration(self, employee: Employee) -> Optional[str]:
        edges = self.out_edges.get(employee.role_id)
        if not edges:
            return None
        roles = [e[0] for e in edges]
        weights = [e[1] for e in edges]
        return self.rng.choices(roles, weights=weights)[0]

    # --------------------------------------------------------- training data

    def _take_snapshots(self, now: date) -> None:
        from .ml.features import snapshot_features          # local import: avoids a cycle

        for employee in self.employees.values():
            if employee.joined_on > add_months(now, -6):
                continue
            target = self._pick_aspiration(employee)
            if target is None:
                continue
            readiness = self.latent_readiness(employee, target, now)
            self.snapshots.append(Snapshot(
                employee_id=employee.employee_id,
                as_of=now,
                role_id=employee.role_id,
                target_role_id=target,
                features=snapshot_features(employee, target, now, readiness),
                promoted_within_12m=0,
            ))

    def _label_snapshots(self) -> None:
        """A snapshot is positive when that person moved up within 12 months."""
        moves: dict[str, list[Transition]] = {}
        for transition in self.transitions:
            moves.setdefault(transition.employee_id, []).append(transition)
        for snapshot in self.snapshots:
            horizon = add_months(snapshot.as_of, 12)
            for transition in moves.get(snapshot.employee_id, []):
                if snapshot.as_of < transition.moved_on <= horizon:
                    snapshot.promoted_within_12m = 1
                    snapshot.moved_to = transition.to_role
                    break

    def _assign_managers(self) -> None:
        by_family_grade: dict[tuple[str, int], list[str]] = {}
        for employee in self.employees.values():
            role = catalog.ROLES[employee.role_id]
            by_family_grade.setdefault((role["family"], role["grade"]), []).append(
                employee.employee_id
            )
        for employee in self.employees.values():
            role = catalog.ROLES[employee.role_id]
            for grade in range(role["grade"] + 1, 8):
                pool = by_family_grade.get((role["family"], grade))
                if pool:
                    employee.manager_id = self.rng.choice(pool)
                    break

    # -------------------------------------------------------------- personas

    def _install_personas(self) -> list[dict[str, str]]:
        """Hand-built situations so the demo opens on something recognisable."""
        specs = [
            {
                "name": "Aigerim Sultanova", "role": "senior_personal_banker",
                "target": "branch_manager", "performance": 4.1, "months_in_role": 26,
                "tenure": 74, "location": "Almaty",
                "done": ["product_certification", "aml_certification", "advanced_sales",
                         "lead_essentials", "presentation_skills"],
                "note": "The brief's example: a strong retail performer who wants a branch.",
            },
            {
                "name": "Timur Abenov", "role": "data_analyst", "target": "data_scientist",
                "performance": 3.9, "months_in_role": 19, "tenure": 41, "location": "Astana",
                "done": ["sql_bootcamp", "data_viz_course", "python_for_analysts"],
                "note": "Technical path with a hard gate: the ML certification.",
            },
            {
                "name": "Madina Yesimov", "role": "operations_specialist",
                "target": "operations_team_lead", "performance": 3.6, "months_in_role": 14,
                "tenure": 22, "location": "Shymkent",
                "done": ["payments_deep_dive"],
                "note": "Early in a journey, with most of the distance still ahead.",
            },
            {
                "name": "Yerlan Toktar", "role": "senior_software_engineer",
                "target": "engineering_manager", "performance": 4.3, "months_in_role": 31,
                "tenure": 68, "location": "Almaty",
                "done": ["system_design_course", "cloud_certification", "agile_fundamentals",
                         "lead_essentials", "coaching_masterclass", "manager_mentorship"],
                "note": "Individual contributor moving to management: nearly ready.",
            },
            {
                "name": "Dana Bekova", "role": "credit_analyst", "target": "rm_sme",
                "performance": 3.8, "months_in_role": 23, "tenure": 35, "location": "Astana",
                "done": ["credit_fundamentals", "aml_certification", "financial_modelling_course"],
                "note": "A sideways commercial move rather than a step up.",
            },
        ]
        personas: list[dict[str, str]] = []
        for index, spec in enumerate(specs):
            employee = Employee(
                employee_id=f"EMP-P{index + 1:02d}",
                name=spec["name"],
                role_id=spec["role"],
                department=self._department(spec["role"]),
                location=spec["location"],
                joined_on=add_months(self.today, -spec["tenure"]),
                role_started_on=add_months(self.today, -spec["months_in_role"]),
                performance=spec["performance"],
                performance_history=[
                    round(max(2.5, spec["performance"] - 0.4 + self.rng.gauss(0, 0.15)), 2),
                    round(max(2.5, spec["performance"] - 0.2 + self.rng.gauss(0, 0.12)), 2),
                    spec["performance"],
                ],
                skills=self._starting_skills(spec["role"], 0.35),
                target_role_id=spec["target"],
                engagement=round(self.rng.uniform(3.6, 4.6), 2),
                mobility=True,
            )
            employee.history.append(
                RoleSpell(role_id=spec["role"], started_on=employee.role_started_on)
            )
            # a plausible prior role, so the journey has a past
            prior = [src for src, dst, _, _ in catalog.TRANSITIONS if dst == spec["role"]]
            if prior:
                first = self.rng.choice(prior)
                employee.history.insert(0, RoleSpell(
                    role_id=first, started_on=employee.joined_on,
                    ended_on=employee.role_started_on,
                ))
            months_ago = spec["months_in_role"] + 6
            for offset, activity_id in enumerate(spec["done"]):
                meta = catalog.ACTIVITIES[activity_id]
                completed = add_months(self.today, -max(1, months_ago - offset * 4))
                score = round(self.rng.uniform(68, 88), 1) if meta["type"] == "assessment" else None
                employee.completions.append(
                    Completion(activity_id, completed_on=completed, score=score)
                )
                for skill, gain in meta["develops"].items():
                    employee.skills[skill] = int(min(5, employee.skills.get(skill, 0) + gain))
            employee.completions.sort(key=lambda c: c.completed_on)
            employee.xp_awarded = sum(
                catalog.ACTIVITIES[c.activity_id]["xp"] for c in employee.completions
            )
            self.employees[employee.employee_id] = employee
            personas.append({
                "employee_id": employee.employee_id,
                "name": employee.name,
                "note": spec["note"],
            })
        self._assign_managers()
        return personas


def generate(
    seed: int = 20261121, headcount: int = 420, years: int = 5
) -> GeneratedOrg:
    return OrgGenerator(seed=seed, headcount=headcount, years=years).build()
