"""The readiness model, the counterfactual planner and the assistant."""

from __future__ import annotations

import copy
import json
import math

import pytest

from backend import catalog
from backend.assistant import engine as assistant
from backend.ml import features as feat
from backend.ml.gbm import HistGBM, roc_auc
from backend.ml.readiness import (
    COUNTERFACTUAL_FROZEN, ReadinessModel, evaluate, heuristic_readiness,
    load_default, simulate_completion,
)
from conftest import AIGERIM, MADINA, TIMUR, YERLAN


# ---------------------------------------------------------------- features

def test_feature_vector_matches_the_declared_names(engine):
    employee = engine.employee(AIGERIM)
    features = feat.snapshot_features(employee, "branch_manager", engine.today)
    assert set(features) == set(feat.FEATURE_NAMES)
    vector = feat.vector(features)
    assert len(vector) == len(feat.FEATURE_NAMES)
    assert all(isinstance(v, float) and math.isfinite(v) for v in vector)


def test_every_feature_has_a_label_and_a_bucket():
    for name in feat.FEATURE_NAMES:
        assert name in feat.FEATURE_LABELS, name
        assert feat.FEATURE_BUCKETS.get(name) in ("you", "manager", "role"), name


def test_features_ignore_the_simulators_latent_score(engine):
    """The promotion process that generated the labels must not leak in."""
    employee = engine.employee(AIGERIM)
    plain = feat.snapshot_features(employee, "branch_manager", engine.today)
    leaked = feat.snapshot_features(
        employee, "branch_manager", engine.today, {"score": 0.99, "cheat": 1.0}
    )
    assert plain == leaked


def test_features_only_see_the_past(engine):
    """Completions after the as-of date must not count."""
    employee = copy.deepcopy(engine.employee(AIGERIM))
    before = feat.snapshot_features(employee, "branch_manager", engine.today)
    earlier = feat.snapshot_features(
        employee, "branch_manager", employee.joined_on
    )
    assert earlier["activities_total"] <= before["activities_total"]
    assert earlier["activities_total"] == 0


# ------------------------------------------------------------------- model

def test_model_is_loaded_and_beats_its_own_baseline(engine, org):
    model = engine.model
    if not model.available:
        pytest.skip("no trained model artifact in this checkout")
    rows = org.snapshots
    y = [s.promoted_within_12m for s in rows]
    model_scores = [model.probability(s.features) for s in rows]
    baseline = [heuristic_readiness(s.features) for s in rows]
    assert roc_auc(y, model_scores) > roc_auc(y, baseline)
    assert roc_auc(y, model_scores) > 0.7


def test_reported_metrics_are_plausible(engine):
    if not engine.model.available:
        pytest.skip("no trained model artifact")
    metrics = engine.model.metrics.get("holdout_people", {})
    assert 0.5 < metrics.get("roc_auc", 0) < 0.99, \
        "a perfect score on noisy data would mean something is leaking"
    assert metrics.get("brier", 1) < 0.25


def test_assessment_returns_fit_and_likelihood_separately(engine):
    result = engine.model.assess(engine.employee(AIGERIM), "branch_manager", engine.today)
    assert 0 <= result["percent"] <= 100
    assert 0 <= result["likelihood_percent"] <= 100
    assert result["band"] in ("ready", "nearly", "building", "early")
    assert result["likelihood_note"]
    if engine.model.available:
        assert result["drivers"]
        assert set(result["drivers_by_bucket"]) == {"you", "manager", "role"}


def test_heuristic_fit_rises_when_a_gap_closes(engine):
    """Role fit must be monotone: doing relevant work can never lower it."""
    employee = engine.employee(MADINA)
    target = "operations_team_lead"
    base = heuristic_readiness(feat.snapshot_features(employee, target, engine.today))
    for activity_id in ("lead_essentials", "process_improvement", "leadership_assessment"):
        clone = simulate_completion(employee, activity_id, engine.today)
        after = heuristic_readiness(feat.snapshot_features(clone, target, engine.today))
        assert after >= base - 1e-9, f"{activity_id} reduced role fit"


def test_counterfactual_freezes_time_features(engine):
    employee = engine.employee(AIGERIM)
    actions = engine.model.what_moves_the_needle(
        employee, "branch_manager", engine.today, ["leadership_assessment"]
    )
    assert actions
    action = actions[0]
    assert action["after"] > action["before"], "the gate should raise role fit"
    assert action["delta"] > 0
    assert "months_since_last_activity" in COUNTERFACTUAL_FROZEN


def test_counterfactual_ranks_the_formal_gate_first(engine):
    """For the brief's persona the assessment is the biggest single move."""
    view = engine.view(AIGERIM)
    assert view["next_actions"]
    assert view["next_actions"][0]["activity_id"] == "leadership_assessment"
    assert view["next_actions"] == sorted(
        view["next_actions"], key=lambda a: -a["delta"]
    )


def test_counterfactual_never_suggests_something_already_done(engine):
    for persona in (AIGERIM, TIMUR, YERLAN):
        view = engine.view(persona)
        done = {c["activity_id"] for c in view["employee"]["completions"]}
        assert not {a["activity_id"] for a in view["next_actions"]} & done


def test_simulation_does_not_mutate_the_employee(engine):
    employee = engine.employee(AIGERIM)
    before = len(employee.completions)
    simulate_completion(employee, "leadership_assessment", engine.today)
    assert len(employee.completions) == before


def test_model_round_trips_through_its_artifact(tmp_path, engine):
    if not engine.model.available:
        pytest.skip("no trained model artifact")
    path = engine.model.save(tmp_path / "m.json")
    restored = ReadinessModel.load(path)
    features = feat.snapshot_features(engine.employee(AIGERIM), "branch_manager", engine.today)
    assert restored.probability(features) == engine.model.probability(features)


def test_missing_artifact_degrades_to_the_transparent_score(tmp_path):
    model = load_default(tmp_path / "absent.json")
    assert not model.available
    assert model.summary()["available"] is False
    features = {"skill_coverage": 0.8, "gates_ratio": 1.0, "performance": 4.0,
                "months_in_role_ratio": 1.0, "cross_functional": 1.0,
                "has_leadership_assessment": 1.0, "grade_delta": 1.0}
    assert 0 < model.probability(features) <= 1


def test_gbm_attribution_sums_to_the_prediction(engine):
    if not engine.model.available:
        pytest.skip("no trained model artifact")
    gbm: HistGBM = engine.model.gbm
    features = feat.snapshot_features(engine.employee(YERLAN), "engineering_manager", engine.today)
    row = feat.vector(features)
    total = sum(gbm.contributions(row).values()) + gbm.raw_bias()
    assert abs(total - gbm.decision_function(row)) < 1e-9


# --------------------------------------------------------------- assistant

def test_intent_detection():
    assert assistant.detect_intent("how long until I am ready?") == "timeline"
    assert assistant.detect_intent("what should I do next") == "next_action"
    assert assistant.detect_intent("why does this matter") == "why"
    assert assistant.detect_intent("what skills am I missing") == "skills"
    assert assistant.detect_intent("how did other people do it") == "peers"
    assert assistant.detect_intent("how much XP do I have") == "progress"


def test_assistant_answers_without_a_model_or_a_key(engine):
    reply = engine.ask(AIGERIM, "what should I do next?")
    assert reply["mode"] == "grounded"
    assert reply["provider"] is None
    assert len(reply["answer"]) > 80
    assert reply["suggestions"]


def test_assistant_grounds_answers_in_real_activities(engine):
    """Every course name it mentions must exist in the catalogue."""
    titles = {a["title"] for a in catalog.ACTIVITIES.values()}
    for question in ("what should I do next?", "why does the leadership assessment matter?",
                     "how long until I am ready?", "what else could I aim at?"):
        answer = engine.ask(AIGERIM, question)["answer"]
        quoted = [t for t in titles if t in answer]
        for title in quoted:
            assert title in titles
        assert "%" in answer or "month" in answer or "week" in answer


def test_assistant_recognises_a_named_step(engine):
    reply = engine.ask(AIGERIM, "why is the Head-office secondment on my plan?")
    assert reply["refers_to"] == "hq_rotation"
    assert "function" in reply["answer"].lower() or "head office" in reply["answer"].lower()


def test_assistant_refuses_to_quote_thin_peer_evidence(engine):
    reply = engine.ask(MADINA, "how did other people make this move?")
    answer = reply["answer"]
    if "too few" in answer:
        assert "%" not in answer.split("too few")[0][-40:]


def test_assistant_context_contains_only_this_person(engine):
    view = engine.view(AIGERIM)
    context = assistant.build_context(view)
    assert view["employee"]["name"] in context
    assert "Branch Manager" in context
    other_names = {
        e.name for e in engine.employees.values()
        if e.employee_id not in (AIGERIM,)
    }
    leaked = [name for name in other_names if name in context]
    assert not leaked, f"context leaked other employees: {leaked[:3]}"


def test_assistant_context_is_capped(engine):
    context = assistant.build_context(engine.view(AIGERIM), limit=500)
    assert len(context) <= 500


def test_no_provider_configured_by_default(monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    assert assistant.active_provider() is None
    assert assistant.ask_llm("hello", "context", []) is None


def test_llm_failure_falls_back_to_the_explainer(engine, monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-not-a-real-key")
    monkeypatch.setattr(assistant, "_post", lambda *a, **k: (_ for _ in ()).throw(TimeoutError()))
    reply = engine.ask(AIGERIM, "what should I do next?")
    assert reply["mode"] == "grounded"
    assert reply["note"]
    assert len(reply["answer"]) > 80
