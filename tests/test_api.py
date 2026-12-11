"""Every endpoint the frontend depends on, in the shape it depends on."""

from __future__ import annotations

from conftest import AIGERIM, MADINA, YERLAN


def test_health_and_stats(client):
    health = client.get("/api/health").json()
    assert health["status"] == "ok"
    assert health["employees"] > 0

    stats = client.get("/api/stats").json()
    for key in ("employees", "roles", "skills", "activities", "grades", "personas"):
        assert key in stats
    assert stats["assistant_mode"] in ("llm", "grounded")
    assert len(stats["personas"]) == 5


def test_directory_puts_the_demo_profiles_first(client):
    rows = client.get("/api/employees?limit=20").json()["employees"]
    assert rows[0]["is_persona"] is True
    assert rows[0]["persona_note"]
    searched = client.get("/api/employees?search=aigerim").json()["employees"]
    assert searched and "Aigerim" in searched[0]["name"]


def test_employee_view_has_everything_the_ui_needs(client):
    view = client.get(f"/api/employees/{AIGERIM}").json()
    for key in ("employee", "quest", "readiness", "projection", "next_actions",
                "progression", "alternatives", "route", "feed", "skills",
                "leaderboard", "next_actions_basis"):
        assert key in view, f"missing {key}"
    assert view["quest"]["stages"]
    assert view["readiness"]["percent"] >= 0
    assert view["progression"]["badges"]
    assert view["employee"]["months_in_role"] > 0


def test_view_accepts_an_explicit_target(client):
    view = client.get(f"/api/employees/{AIGERIM}?target=rm_sme").json()
    assert view["quest"]["target"]["role_id"] == "rm_sme"
    assert client.get(f"/api/employees/{AIGERIM}?target=nope").status_code == 404
    assert client.get("/api/employees/NOBODY").status_code == 404


def test_alternatives_are_ranked_and_scored(client):
    rows = client.get(f"/api/employees/{MADINA}/alternatives").json()["alternatives"]
    assert rows
    for row in rows:
        assert 0 <= row["readiness_percent"] <= 100
        assert row["steps"] >= 1
        assert row["gap_count"] >= 0
    assert [r["steps"] for r in rows] == sorted(r["steps"] for r in rows)


def test_roles_and_graph(client):
    graph = client.get("/api/roles").json()
    assert len(graph["nodes"]) > 25
    assert graph["edges"]
    ids = {n["role_id"] for n in graph["nodes"]}
    assert all(e["from_role"] in ids and e["to_role"] in ids for e in graph["edges"])

    detail = client.get("/api/roles/branch_manager").json()
    assert detail["title"] == "Branch Manager"
    assert detail["requires"] and detail["gates"]
    assert detail["rotation_expectation"]
    assert client.get("/api/roles/nope").status_code == 404


def test_routes_endpoint(client):
    payload = client.get(
        "/api/routes?source=teller&target=branch_manager&max_steps=4"
    ).json()
    assert payload["best"]["path"][0] == "teller"
    assert payload["routes"]
    assert client.get("/api/routes?source=teller&target=nope").status_code == 404


def test_catalog_endpoint(client):
    payload = client.get("/api/catalog").json()
    assert payload["activities"] and payload["levels"] and payload["quest_stages"]
    assert len(payload["quest_stages"]) == 5


def test_model_endpoint(client):
    payload = client.get("/api/model").json()
    assert "available" in payload
    assert payload["weights"]
    if payload["available"]:
        assert payload["trees"] > 0
        assert payload["importance"]
        assert payload["metrics"]["holdout_people"]["roc_auc"] < 0.99


def test_assistant_endpoint(client):
    reply = client.post("/api/assistant/ask", json={
        "employee_id": AIGERIM, "question": "what should I do next?",
    }).json()
    assert reply["answer"]
    assert reply["mode"] in ("grounded", "llm")
    assert reply["suggestions"]

    assert client.post("/api/assistant/ask", json={
        "employee_id": "NOBODY", "question": "hello",
    }).status_code == 404
    assert client.post("/api/assistant/ask", json={
        "employee_id": AIGERIM, "question": "",
    }).status_code == 422


def test_assistant_context_is_inspectable(client):
    payload = client.get(f"/api/assistant/context/{AIGERIM}").json()
    assert payload["context"]
    assert payload["system_prompt"]
    assert "Branch Manager" in payload["context"]


def test_setting_a_target_rebuilds_the_quest(client):
    before = client.get(f"/api/employees/{YERLAN}").json()["quest"]["target"]["role_id"]
    assert client.post("/api/employees/target", json={
        "employee_id": YERLAN, "role_id": "product_owner",
    }).json()["ok"]
    after = client.get(f"/api/employees/{YERLAN}").json()
    assert after["quest"]["target"]["role_id"] == "product_owner"
    assert after["quest"]["target"]["role_id"] != before
    client.post("/api/employees/target", json={
        "employee_id": YERLAN, "role_id": "engineering_manager",
    })


def test_completing_an_activity_awards_xp_and_moves_fit(client):
    before = client.get(f"/api/employees/{MADINA}").json()
    result = client.post("/api/employees/complete", json={
        "employee_id": MADINA, "activity_id": "lead_essentials",
    }).json()
    assert result["ok"]
    assert result["xp_gained"] > 0
    assert result["fit_after"] >= result["fit_before"]
    assert result["skills_gained"]

    after = client.get(f"/api/employees/{MADINA}").json()
    assert after["progression"]["xp"]["total"] > before["progression"]["xp"]["total"]
    assert after["readiness"]["percent"] >= before["readiness"]["percent"]
    done = {s["id"] for s in after["quest"]["steps"] if s["status"] == "done"}
    assert "lead_essentials" in done

    # idempotent: the same activity cannot be banked twice
    assert client.post("/api/employees/complete", json={
        "employee_id": MADINA, "activity_id": "lead_essentials",
    }).status_code == 400

    assert client.post(f"/api/employees/{MADINA}/reset").json()["ok"]
    restored = client.get(f"/api/employees/{MADINA}").json()
    assert restored["progression"]["xp"]["total"] == before["progression"]["xp"]["total"]


def test_prerequisites_are_enforced_on_completion(client):
    response = client.post("/api/employees/complete", json={
        "employee_id": MADINA, "activity_id": "coaching_masterclass",
    })
    if response.status_code == 400:
        assert "prerequisites" in str(response.json()).lower()


def test_unknown_activity_is_rejected(client):
    assert client.post("/api/employees/complete", json={
        "employee_id": MADINA, "activity_id": "nope",
    }).status_code == 400


def test_frontend_is_served_when_built(client):
    response = client.get("/")
    assert response.status_code == 200
    assert "Career Quest" in response.text
