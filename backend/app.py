"""
FastAPI service for Career Quest.

Thin by design: `CareerEngine` owns the organisation and every computation, the
routes only validate input and shape output. Interactive docs at /docs.

The built React app is served from frontend/dist when it exists, so the whole
product runs from a single Python process with no Node required.
"""

from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated, Any, Optional

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import catalog, config
from .assistant import engine as assistant_engine
from .engine import CareerEngine
from .generator import generate

BASE_DIR = Path(__file__).resolve().parent.parent
FRONTEND_DIST = BASE_DIR / "frontend" / "dist"


class AppState:
    def __init__(self) -> None:
        self.engine: Optional[CareerEngine] = None

    def load(self, seed: int = 20261121, headcount: int = 420, years: int = 5) -> CareerEngine:
        org = generate(seed=seed, headcount=headcount, years=years)
        self.engine = CareerEngine(org)
        return self.engine

    def require(self) -> CareerEngine:
        if self.engine is None:
            return self.load()
        return self.engine


state = AppState()


@asynccontextmanager
async def lifespan(_: FastAPI):
    state.require()
    yield


app = FastAPI(
    title="Career Quest",
    version="1.0.0",
    lifespan=lifespan,
    description=(
        "An employee career development platform: role graph, skill-gap "
        "analysis, generated quests, a readiness model with counterfactual "
        "planning, peer evidence, gamified progression and a grounded assistant."
    ),
)


# ---------------------------------------------------------------- requests


class AskRequest(BaseModel):
    employee_id: str
    question: str = Field(min_length=1, max_length=600)
    target_role_id: Optional[str] = None
    history: list[dict[str, str]] = Field(default_factory=list)


class TargetRequest(BaseModel):
    employee_id: str
    role_id: str


class CompleteRequest(BaseModel):
    employee_id: str
    activity_id: str


# -------------------------------------------------------------------- meta


@app.get("/api/health", tags=["meta"])
def health() -> dict[str, Any]:
    engine = state.engine
    return {
        "status": "ok",
        "loaded": engine is not None,
        "employees": len(engine.employees) if engine else 0,
        "model": engine.model.available if engine else False,
        "assistant": "llm" if assistant_engine.active_provider() else "grounded",
    }


@app.get("/api/stats", tags=["meta"])
def stats() -> dict[str, Any]:
    return state.require().stats()


@app.get("/api/model", tags=["meta"])
def model_info() -> dict[str, Any]:
    engine = state.require()
    summary = engine.model.summary()
    summary["weights"] = [
        {"key": k, "weight": v} for k, v in sorted(
            config.READINESS_WEIGHTS.items(), key=lambda kv: -kv[1]
        )
    ]
    return summary


@app.get("/api/catalog", tags=["meta"])
def catalogue() -> dict[str, Any]:
    """The job architecture the whole product reads from."""
    return {
        "families": [
            {"key": key, "label": label} for key, label in catalog.FAMILIES.items()
        ],
        "skill_categories": [
            {"key": key, "label": label} for key, label in catalog.SKILL_CATEGORIES.items()
        ],
        "skill_levels": catalog.SKILL_LEVELS,
        "activity_types": [
            {"key": key, "label": label} for key, label in catalog.ACTIVITY_TYPES.items()
        ],
        "activities": [
            {
                "activity_id": aid,
                "title": meta["title"],
                "type": meta["type"],
                "type_label": catalog.ACTIVITY_TYPES[meta["type"]],
                "weeks": meta["weeks"],
                "hours": meta["hours"],
                "xp": meta["xp"],
                "provider": meta["provider"],
                "summary": meta["summary"],
                "develops": [
                    {"skill_id": s, "skill": catalog.skill_name(s), "gain": g}
                    for s, g in meta["develops"].items()
                ],
                "prerequisites": meta.get("prerequisites", []),
            }
            for aid, meta in catalog.ACTIVITIES.items()
        ],
        "levels": [
            {"level": lvl, "xp": xp, "title": title} for lvl, xp, title in config.LEVELS
        ],
        "quest_stages": [
            {"key": k, "title": t, "description": d} for k, t, d in config.QUEST_STAGES
        ],
    }


# --------------------------------------------------------------- employees


@app.get("/api/employees", tags=["employees"])
def employees(
    search: Optional[str] = None,
    limit: Annotated[int, Query(ge=1, le=200)] = 40,
) -> dict[str, Any]:
    rows = state.require().directory(search=search, limit=limit)
    return {"count": len(rows), "employees": rows}


@app.get("/api/employees/{employee_id}", tags=["employees"])
def employee_view(employee_id: str, target: Optional[str] = None) -> dict[str, Any]:
    engine = state.require()
    if target and target not in catalog.ROLES:
        raise HTTPException(404, f"unknown role {target}")
    view = engine.view(employee_id, target)
    if view is None:
        raise HTTPException(404, f"unknown employee {employee_id}")
    return view


@app.get("/api/employees/{employee_id}/alternatives", tags=["employees"])
def employee_alternatives(
    employee_id: str, limit: Annotated[int, Query(ge=1, le=20)] = 8
) -> dict[str, Any]:
    engine = state.require()
    employee = engine.employee(employee_id)
    if employee is None:
        raise HTTPException(404, f"unknown employee {employee_id}")
    return {"alternatives": engine.alternatives(employee, limit=limit)}


@app.post("/api/employees/target", tags=["employees"])
def set_target(request: TargetRequest) -> dict[str, Any]:
    engine = state.require()
    if not engine.set_target(request.employee_id, request.role_id):
        raise HTTPException(404, "unknown employee or role")
    return {"ok": True, "target_role_id": request.role_id}


@app.post("/api/employees/complete", tags=["employees"])
def complete_activity(request: CompleteRequest) -> dict[str, Any]:
    """Mark a development activity complete.

    In a deployment this event would arrive from the learning system; here it
    is a button, so the effect on XP, level, skills and readiness is visible
    immediately.
    """
    result = state.require().complete_activity(request.employee_id, request.activity_id)
    if not result.get("ok"):
        raise HTTPException(400, result)
    return result


@app.post("/api/employees/{employee_id}/reset", tags=["employees"])
def reset_employee(employee_id: str) -> dict[str, Any]:
    if not state.require().reset_employee(employee_id):
        raise HTTPException(404, f"unknown employee {employee_id}")
    return {"ok": True}


# ------------------------------------------------------------------- roles


@app.get("/api/roles", tags=["roles"])
def roles() -> dict[str, Any]:
    engine = state.require()
    return engine.graph.to_dict()


@app.get("/api/roles/{role_id}", tags=["roles"])
def role_detail(role_id: str) -> dict[str, Any]:
    detail = state.require().role_detail(role_id)
    if detail is None:
        raise HTTPException(404, f"unknown role {role_id}")
    return detail


@app.get("/api/routes", tags=["roles"])
def routes(
    source: str,
    target: str,
    max_steps: Annotated[int, Query(ge=1, le=5)] = 4,
) -> dict[str, Any]:
    engine = state.require()
    for role_id in (source, target):
        if role_id not in catalog.ROLES:
            raise HTTPException(404, f"unknown role {role_id}")
    return {
        "source": source,
        "target": target,
        "best": engine.graph.best_route(source, target, max_steps=max_steps),
        "routes": engine.graph.routes(source, target, max_steps=max_steps),
    }


# --------------------------------------------------------------- assistant


@app.post("/api/assistant/ask", tags=["assistant"])
def ask(request: AskRequest) -> dict[str, Any]:
    answer = state.require().ask(
        request.employee_id, request.question,
        request.target_role_id, request.history,
    )
    if answer is None:
        raise HTTPException(404, "unknown employee or role")
    return answer


@app.get("/api/assistant/context/{employee_id}", tags=["assistant"])
def assistant_context(employee_id: str, target: Optional[str] = None) -> JSONResponse:
    """Exactly what the assistant is allowed to use. Exposed so the grounding
    can be inspected rather than taken on trust."""
    engine = state.require()
    view = engine.view(employee_id, target)
    if view is None:
        raise HTTPException(404, f"unknown employee {employee_id}")
    return JSONResponse({
        "employee_id": employee_id,
        "mode": "llm" if assistant_engine.active_provider() else "grounded",
        "system_prompt": config.ASSISTANT_SYSTEM_PROMPT,
        "context": assistant_engine.build_context(view),
    })


# ------------------------------------------------------------------ static

if FRONTEND_DIST.exists():
    app.mount("/assets", StaticFiles(directory=FRONTEND_DIST / "assets"), name="assets")

    @app.get("/{full_path:path}", include_in_schema=False)
    def spa(full_path: str) -> FileResponse:
        candidate = FRONTEND_DIST / full_path
        if full_path and candidate.is_file():
            return FileResponse(candidate)
        return FileResponse(FRONTEND_DIST / "index.html")
