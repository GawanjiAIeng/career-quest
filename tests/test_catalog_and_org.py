"""The job architecture has to be internally consistent, and the simulated
organisation has to look like an organisation."""

from __future__ import annotations

from collections import Counter

from backend import catalog
from backend.generator import generate


# ----------------------------------------------------------------- catalog

def test_every_role_requires_known_skills():
    for role_id, role in catalog.ROLES.items():
        assert role["requires"], f"{role_id} has no skill requirements"
        for skill, level in role["requires"].items():
            assert skill in catalog.SKILLS, f"{role_id} wants unknown skill {skill}"
            assert 1 <= level <= 5


def test_every_activity_develops_known_skills_and_has_costs():
    for activity_id, activity in catalog.ACTIVITIES.items():
        assert activity["develops"], f"{activity_id} develops nothing"
        for skill, gain in activity["develops"].items():
            assert skill in catalog.SKILLS, f"{activity_id} develops unknown {skill}"
            assert 1 <= gain <= 3
        assert activity["weeks"] >= 1
        assert activity["xp"] > 0
        assert activity["type"] in catalog.ACTIVITY_TYPES
        assert activity["summary"]


def test_prerequisites_exist_and_are_acyclic():
    for activity_id, activity in catalog.ACTIVITIES.items():
        for prereq in activity.get("prerequisites", []):
            assert prereq in catalog.ACTIVITIES, f"{activity_id} needs unknown {prereq}"
            assert prereq != activity_id

    # no cycles: resolve by repeated relaxation
    resolved: set[str] = set()
    pending = set(catalog.ACTIVITIES)
    while pending:
        ready = {
            a for a in pending
            if all(p in resolved for p in catalog.ACTIVITIES[a].get("prerequisites", []))
        }
        assert ready, f"prerequisite cycle among {sorted(pending)}"
        resolved |= ready
        pending -= ready


def test_gates_and_transitions_reference_real_things():
    for role_id, gates in catalog.ROLE_GATES.items():
        assert role_id in catalog.ROLES
        for gate in gates:
            assert gate in catalog.ACTIVITIES
    for role_id in catalog.ROLE_ROTATION_REQUIRED:
        assert role_id in catalog.ROLES
    for src, dst, weight, months in catalog.TRANSITIONS:
        assert src in catalog.ROLES and dst in catalog.ROLES
        assert 0 < weight <= 1
        assert 6 <= months <= 60


def test_every_required_skill_can_be_developed_by_something():
    """A plan cannot close a gap in a skill no activity teaches."""
    teachable = {s for a in catalog.ACTIVITIES.values() for s in a["develops"]}
    required = {s for r in catalog.ROLES.values() for s in r["requires"]}
    missing = required - teachable
    assert not missing, f"no activity develops: {sorted(missing)}"


def test_management_roles_are_gated_on_the_leadership_assessment():
    for role_id, role in catalog.ROLES.items():
        if role["requires"].get("people_management", 0) >= 4:
            assert "leadership_assessment" in catalog.ROLE_GATES.get(role_id, []), role_id


# ------------------------------------------------------------ organisation

def test_organisation_is_shaped_like_a_pyramid(org):
    grades = Counter(catalog.ROLES[e.role_id]["grade"] for e in org.employees)
    assert grades[1] + grades[2] > grades[5] + grades[6]
    assert grades[5] > 0 and grades[6] > 0, "no senior roles were populated"
    assert len(org.employees) >= 200


def test_people_have_histories_and_development_records(org):
    with_history = sum(1 for e in org.employees if len(e.history) > 1)
    with_learning = sum(1 for e in org.employees if e.completions)
    assert with_history > len(org.employees) * 0.3
    assert with_learning > len(org.employees) * 0.7
    for employee in org.employees:
        for completion in employee.completions:
            assert completion.completed_on >= employee.joined_on
            assert completion.completed_on <= org.today


def test_transitions_follow_the_designed_ladder(org):
    allowed = {(s, d) for s, d, _, _ in catalog.TRANSITIONS}
    assert org.transitions
    for transition in org.transitions:
        assert (transition.from_role, transition.to_role) in allowed


def test_snapshots_are_labelled_and_balanced(org):
    assert len(org.snapshots) > 500
    rate = sum(s.promoted_within_12m for s in org.snapshots) / len(org.snapshots)
    assert 0.05 < rate < 0.45, f"implausible promotion rate {rate}"
    for snapshot in org.snapshots[:50]:
        assert snapshot.features
        assert snapshot.target_role_id in catalog.ROLES


def test_generation_is_deterministic():
    a = generate(seed=5, headcount=80, years=3)
    b = generate(seed=5, headcount=80, years=3)
    assert [e.employee_id for e in a.employees] == [e.employee_id for e in b.employees]
    assert [e.role_id for e in a.employees] == [e.role_id for e in b.employees]
    assert len(a.transitions) == len(b.transitions)


def test_personas_are_installed_with_the_intended_situations(org):
    by_id = {e.employee_id: e for e in org.employees}
    aigerim = by_id["EMP-P01"]
    assert aigerim.role_id == "senior_personal_banker"
    assert aigerim.target_role_id == "branch_manager"
    assert aigerim.has_completed("lead_essentials")
    assert not aigerim.has_completed("leadership_assessment"), \
        "the demo depends on the assessment still being ahead of her"
    assert not aigerim.completions_of_type("rotation")
    assert len(org.meta["personas"]) == 5
