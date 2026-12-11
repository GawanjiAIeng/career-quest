"""Career graph, gap analysis, quest assembly, peers and gamification."""

from __future__ import annotations

from datetime import date, timedelta

import pytest

from backend import catalog, config, gamification
from backend.career.graph import CareerGraph
from backend.career.quests import QuestBuilder, eligibility, select_activities_for_gaps
from backend.ml.features import gap_profile
from conftest import AIGERIM, MADINA, YERLAN


# ------------------------------------------------------------------- graph

def test_graph_finds_the_well_travelled_route(engine):
    route = engine.graph.best_route("senior_personal_banker", "branch_manager")
    assert route is not None
    assert route["path"][0] == "senior_personal_banker"
    assert route["path"][-1] == "branch_manager"
    assert "deputy_branch_manager" in route["path"], \
        "the usual route goes through the deputy role"
    assert route["months"] > 0


def test_graph_returns_several_ranked_routes(engine):
    routes = engine.graph.routes("teller", "branch_manager", max_steps=4)
    assert routes
    assert all(r["path"][0] == "teller" and r["path"][-1] == "branch_manager" for r in routes)
    likelihoods = [r["likelihood"] for r in routes]
    assert likelihoods == sorted(likelihoods, reverse=True)


def test_graph_has_no_route_between_unconnected_roles(engine):
    assert engine.graph.best_route("branch_manager", "teller", max_steps=3) is None


def test_observed_moves_strengthen_an_edge():
    designed = CareerGraph([])

    class FakeTransition:
        def __init__(self) -> None:
            self.from_role, self.to_role = "teller", "senior_teller"
            self.months_in_prior_role = 18

    observed = CareerGraph([FakeTransition() for _ in range(20)])
    assert observed.edges[("teller", "senior_teller")].weight > \
        designed.edges[("teller", "senior_teller")].weight


def test_reachable_respects_the_step_limit(engine):
    near = engine.graph.reachable("teller", max_steps=1)
    far = engine.graph.reachable("teller", max_steps=3)
    assert set(near) <= set(far)
    assert all(v <= 3 for v in far.values())


# --------------------------------------------------------------- gap logic

def test_gap_profile_counts_only_shortfalls():
    skills = {"people_management": 2, "coaching": 5}
    profile = gap_profile(skills, "branch_manager")
    rows = {r["skill_id"]: r for r in profile["rows"]}
    assert rows["people_management"]["gap"] == 2       # needs 4, has 2
    assert rows["coaching"]["gap"] == 0                # exceeds the bar
    assert 0 <= profile["coverage"] <= 1
    assert profile["gap_count"] == sum(1 for r in profile["rows"] if r["gap"] > 0)


def test_greedy_selection_closes_gaps_without_padding(engine):
    employee = engine.employee(AIGERIM)
    gaps = {r["skill_id"]: r["gap"]
            for r in gap_profile(employee.skills, "branch_manager")["rows"] if r["gap"] > 0}
    chosen = select_activities_for_gaps(employee, gaps)
    assert chosen
    assert len(chosen) <= config.MAX_QUEST_ACTIVITIES
    ids = [c["activity_id"] for c in chosen]
    assert len(ids) == len(set(ids)), "an activity was recommended twice"
    assert not any(employee.has_completed(i) for i in ids)
    # every selected activity either closes a gap or unlocks one that does
    for item in chosen:
        assert item.get("closes") or item.get("as_prerequisite_for")


# ------------------------------------------------------------------ quests

def test_the_brief_scenario_produces_the_expected_journey(engine):
    """Leadership training, the assessment, cross-functional experience,
    eligibility — the four steps named in the brief, in that order."""
    view = engine.view(AIGERIM)
    quest = view["quest"]
    assert quest["target"]["title"] == "Branch Manager"

    keys = [stage["key"] for stage in quest["stages"]]
    assert keys == sorted(keys, key=lambda k: config.STAGE_INDEX[k])
    assert {"foundations", "prove", "broaden", "eligible"} <= set(keys)

    step_ids = {s["id"] for s in quest["steps"]}
    assert "leadership_assessment" in step_ids          # pass the assessment
    assert any(catalog.ACTIVITIES.get(s, {}).get("type") == "rotation" for s in step_ids)
    assert any(s.startswith("eligibility:") for s in step_ids)

    assessment = next(s for s in quest["steps"] if s["id"] == "leadership_assessment")
    assert assessment["stage"] == "prove"
    assert assessment["is_gate"]
    assert "formal gate" in assessment["why"]


def test_every_step_explains_itself(engine):
    for persona in (AIGERIM, MADINA, YERLAN):
        for step in engine.view(persona)["quest"]["steps"]:
            assert step["why"], f"{step['id']} has no explanation"
            assert len(step["why"]) > 40
            assert step["status"] in ("done", "available", "locked", "pending")


def test_completed_activities_appear_as_done(engine):
    view = engine.view(AIGERIM)
    done = {s["id"] for s in view["quest"]["steps"] if s["status"] == "done"}
    assert "lead_essentials" in done                     # she has done it
    assert "leadership_assessment" not in done


def test_locked_steps_name_their_prerequisite(engine):
    found = False
    for persona in (AIGERIM, MADINA, YERLAN):
        for step in engine.view(persona)["quest"]["steps"]:
            if step["status"] == "locked":
                found = True
                assert step["blocked_by"], f"{step['id']} is locked without a reason"
                for blocker in step["blocked_by"]:
                    assert blocker["id"] in catalog.ACTIVITIES
    assert found, "no locked steps anywhere — prerequisite handling is untested"


def test_quest_totals_are_consistent(engine):
    quest = engine.view(YERLAN)["quest"]
    totals = quest["totals"]
    assert totals["steps"] == len(quest["steps"])
    assert totals["done"] == sum(1 for s in quest["steps"] if s["status"] == "done")
    assert totals["remaining"] == totals["steps"] - totals["done"]
    assert 0 <= totals["progress"] <= 1
    assert totals["weeks_remaining"] == sum(
        s["weeks"] for s in quest["steps"] if s["status"] != "done"
    )


def test_eligibility_reflects_tenure_and_performance(engine):
    employee = engine.employee(AIGERIM)
    checks = {c["key"]: c for c in eligibility(employee, "branch_manager", engine.today)["checks"]}
    assert checks["time_in_role"]["met"] is True        # 26 months, needs 18
    assert checks["performance"]["met"] is True         # 4.1, needs 3.5
    assert checks["breadth"]["met"] is False            # no rotation yet
    assert "gates" in checks


def test_eligibility_blocks_someone_too_new(engine):
    employee = engine.employee(MADINA)
    result = eligibility(employee, "head_of_operations", engine.today)
    assert not result["eligible"]
    shortfall = next(c for c in result["checks"] if c["key"] == "time_in_role")
    assert shortfall["shortfall_months"] > 0


def test_quest_rebuilds_for_a_different_target(engine):
    builder = QuestBuilder(engine.peers, engine.graph)
    employee = engine.employee(AIGERIM)
    one = builder.build(employee, "branch_manager", engine.today)
    two = builder.build(employee, "rm_sme", engine.today)
    assert one["target"]["title"] != two["target"]["title"]
    assert {s["id"] for s in one["steps"]} != {s["id"] for s in two["steps"]}


# ------------------------------------------------------------------- peers

def test_peer_claims_are_withheld_when_the_sample_is_thin(engine):
    for role_id in catalog.ROLES:
        summary = engine.peers.summary(role_id)
        if summary["sample"] < 5:
            assert not summary["reliable"]
            assert summary["common_activities"] == []
            assert summary["typical_months_in_prior_role"] is None
            assert engine.peers.activity_share(role_id, "lead_essentials") is None


def test_peer_shares_are_proportions(engine):
    for role_id in catalog.ROLES:
        for row in engine.peers.common_activities(role_id):
            assert 0 < row["share"] <= 1


def test_leaderboard_is_anonymised_except_for_the_viewer(engine):
    employee = engine.employee(AIGERIM)
    rows = engine.peers.leaderboard(employee)
    assert rows
    for row in rows:
        if row["is_you"]:
            assert row["label"] == "You"
        else:
            assert row["label"].startswith("Colleague")
            assert row["role_title"] is None
    assert sum(1 for r in rows if r["is_you"]) == 1


# ------------------------------------------------------------ gamification

def test_levels_are_monotonic_and_bounded():
    previous = -1
    for xp in (0, 399, 400, 2_000, 9_500, 50_000):
        level, title, into, needed = config.level_for_xp(xp)
        assert level >= previous
        previous = level
        assert title
        assert into >= 0
    assert config.level_for_xp(0)[0] == 1
    assert config.level_for_xp(10 ** 6)[0] == len(config.LEVELS)


def test_progression_xp_adds_up(engine):
    view = engine.view(AIGERIM)
    xp = view["progression"]["xp"]
    assert xp["total"] == (
        xp["from_activities"] + xp["from_badges"] + xp["from_stages"] + xp["from_streak"]
    )
    assert xp["from_activities"] == engine.employee(AIGERIM).xp_awarded


def test_badges_reflect_the_record(engine):
    view = engine.view(AIGERIM)
    badges = {b["id"]: b for b in view["progression"]["badges"]}
    assert badges["first_steps"]["earned"] is True
    assert badges["certified"]["earned"] is True        # she holds certifications
    assert badges["people_ready"]["earned"] is False    # assessment not passed
    assert badges["explorer"]["earned"] is False        # no rotation
    assert len(badges) == len(config.BADGES)
    for badge in badges.values():
        assert badge["tier"] in ("bronze", "silver", "gold")


def test_streak_counts_consecutive_months(engine):
    employee = engine.employee(AIGERIM)
    today = engine.today
    assert gamification.monthly_streak(employee, today) >= 0


def test_activity_feed_is_newest_first(engine):
    feed = engine.view(AIGERIM)["feed"]
    dates = [row["completed_on"] for row in feed]
    assert dates == sorted(dates, reverse=True)
    assert any(row["type"] == "move" for row in feed), "role history should appear"
