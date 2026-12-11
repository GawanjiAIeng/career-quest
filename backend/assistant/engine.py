"""
The career assistant.

Two modes, one behaviour: every answer is grounded in the same computed context
— this person's quest, gaps, readiness, peer evidence and progression. With an
API key present the context is handed to an LLM with a system prompt that
forbids inventing anything outside it. Without a key, the same context is
rendered by a deterministic explainer. The product does not silently degrade:
the response says which mode produced it.

The grounded fallback is not a consolation prize. For "why does this matter"
and "what should I do next", the honest answer is a few sentences built from
the person's own numbers, and that is exactly what it produces — offline, with
no key, no cost, and no chance of a hallucinated course name.
"""

from __future__ import annotations

import json
import os
import re
import urllib.error
import urllib.request
from typing import Any, Optional

from .. import catalog, config

# ---------------------------------------------------------------------------
# Intent detection
# ---------------------------------------------------------------------------

INTENTS: list[tuple[str, list[str]]] = [
    ("timeline", ["how long", "when will", "how many months", "timeline", "by when",
                  "how soon"]),
    ("readiness", ["ready", "chance", "odds", "likely", "probability", "percent", "how close"]),
    ("next_action", ["what should i", "next", "start with", "first", "priority",
                     "where do i begin", "focus on"]),
    ("why", ["why", "what's the point", "whats the point", "does it matter", "reason",
             "justify", "worth it"]),
    ("skills", ["skill", "gap", "level", "strength", "weak"]),
    ("peers", ["others", "other people", "peers", "colleagues", "typical", "most people",
               "who made", "how did"]),
    ("alternatives", ["other role", "alternative", "instead", "compare", "different path",
                      "options", "else could i"]),
    ("progress", ["xp", "level", "badge", "achievement", "points", "streak", "rank",
                  "leaderboard"]),
    ("role_info", ["what does", "responsib", "about the role", "day to day", "tell me about"]),
]


def detect_intent(question: str) -> str:
    """Pick the intent with the strongest match.

    Multi-word phrases count for more than single keywords, so "how long until
    I am ready" is a timeline question rather than a readiness one even though
    the word "ready" appears in it.
    """
    text = question.lower().strip()
    best = ("general", 0.0)
    for intent, keywords in INTENTS:
        score = 0.0
        for keyword in keywords:
            if keyword in text:
                score += 2.0 * len(keyword.split()) if " " in keyword else 1.0
        if score > best[1]:
            best = (intent, score)
    return best[0]


def mentioned_step(question: str, quest: dict[str, Any]) -> Optional[dict[str, Any]]:
    """Find a quest step the question is clearly about."""
    text = question.lower()
    best: Optional[tuple[int, dict[str, Any]]] = None
    for step in quest.get("steps", []):
        title = step["title"].lower()
        if title in text:
            return step
        words = [w for w in re.split(r"[^a-z]+", title) if len(w) > 4]
        hits = sum(1 for w in words if w in text)
        if hits and (best is None or hits > best[0]):
            best = (hits, step)
    return best[1] if best and best[0] >= 2 else None


# ---------------------------------------------------------------------------
# Context construction
# ---------------------------------------------------------------------------


def build_context(view: dict[str, Any], limit: int = config.ASSISTANT_CONTEXT_LIMIT) -> str:
    """A compact, factual brief about this person. The only source of truth an
    answer may use."""
    employee = view["employee"]
    quest = view["quest"]
    readiness = view["readiness"]
    peers = quest.get("peers", {})
    progression = view["progression"]

    lines: list[str] = []
    lines.append(f"EMPLOYEE: {employee['name']}, {employee['role_title']} "
                 f"(grade {employee['grade']}, {employee['family_label']}), "
                 f"{employee['location']}.")
    lines.append(f"Time in role: {employee['months_in_role']} months. "
                 f"With the bank: {employee['tenure_months']} months. "
                 f"Last performance rating: {employee['performance']} out of 5.")
    lines.append(f"TARGET ROLE: {quest['target']['title']} (grade "
                 f"{quest['target']['grade']}, {quest['target']['family_label']}). "
                 f"{quest['target']['summary']} Typical vacancies a year: "
                 f"{quest['target']['openings']}.")
    lines.append(f"ROLE FIT: {readiness['percent']}% of what the role asks for is "
                 f"already in place ({readiness['band_label']}).")
    lines.append(f"12-MONTH LIKELIHOOD: {readiness['likelihood_percent']}% — the "
                 f"{'trained model' if readiness['model_used'] else 'weighted score'} "
                 f"estimate that the move happens within a year, which also reflects "
                 f"that about {readiness['openings_per_year']} of these roles open "
                 f"annually. Role fit is what the person controls; likelihood includes "
                 f"timing and competition.")
    if readiness.get("drivers"):
        ups = [d["label"] for d in readiness["drivers"] if d["direction"] == "up"][:3]
        downs = [d["label"] for d in readiness["drivers"] if d["direction"] == "down"][:3]
        if ups:
            lines.append("Helping: " + "; ".join(ups) + ".")
        if downs:
            lines.append("Holding it back: " + "; ".join(downs) + ".")

    competition = readiness.get("competition", {})
    if competition.get("available"):
        lines.append(f"CANDIDATE POOL: {competition['candidates']} people hold roles that "
                     f"feed this one; this person ranks {competition['rank']} of them "
                     f"({round(competition['percentile'] * 100)}th percentile).")
    lines.append(f"QUEST PROGRESS: {quest['totals']['done']} of "
                 f"{quest['totals']['steps']} steps complete "
                 f"({round(quest['totals']['progress'] * 100)}%). "
                 f"{quest['totals']['weeks_remaining']} weeks of activity remaining.")

    for stage in quest["stages"]:
        lines.append(f"\nSTAGE {stage['title']} [{stage['status']}] "
                     f"{stage['done']}/{stage['total']} done — {stage['description']}")
        for step in stage["steps"]:
            bits = [f"  - {step['title']} [{step['status']}]"]
            if step["kind"] == "activity":
                bits.append(f"({step['type_label']}, {step['weeks']} weeks, "
                            f"{step['hours']}h, {step['xp']} XP, {step['provider']})")
                if step.get("peer_share") is not None:
                    bits.append(f"{round(step['peer_share'] * 100)}% of people who moved "
                                f"into this role had done it")
            else:
                bits.append(f"({step['detail']})")
            lines.append(" ".join(bits))
            lines.append(f"    why: {step['why']}")

    gaps = [r for r in quest["gaps"]["rows"] if r["gap"] > 0]
    if gaps:
        lines.append("\nSKILL GAPS (current -> required): " + "; ".join(
            f"{r['skill']} {r['current']}->{r['required']}" for r in gaps[:8]
        ))
    strengths = [r for r in quest["gaps"]["rows"] if r["gap"] == 0][:5]
    if strengths:
        lines.append("ALREADY AT THE BAR: " + ", ".join(r["skill"] for r in strengths) + ".")

    actions = view.get("next_actions", [])
    if actions:
        lines.append("\nWHAT THE MODEL SAYS WOULD MOVE THE NUMBER MOST:")
        for action in actions:
            lines.append(f"  - {action['title']}: {action['before']}% -> "
                         f"{action['after']}% (+{action['delta']} points), "
                         f"{action['weeks']} weeks")

    if peers.get("reliable"):
        lines.append(f"\nPEER EVIDENCE ({peers['sample']} people moved into this role): "
                     f"median {peers['typical_months_in_prior_role']} months in the prior "
                     f"role, median performance {peers['typical_performance']}.")
        if peers.get("common_prior_roles"):
            lines.append("Most came from: " + ", ".join(
                f"{r['title']} ({round(r['share'] * 100)}%)"
                for r in peers["common_prior_roles"][:3]
            ) + ".")

    lines.append(f"\nPROGRESSION: level {progression['level']} "
                 f"({progression['level_title']}), {progression['xp']['total']} XP, "
                 f"{progression['badges_earned']}/{progression['badges_total']} badges, "
                 f"{progression['streak_months']}-month streak.")
    if view.get("alternatives"):
        lines.append("OTHER ROLES THIS PERSON COULD AIM AT: " + "; ".join(
            f"{a['title']} ({a['readiness_percent']}% ready, {a['steps']} move(s) away)"
            for a in view["alternatives"][:4]
        ))

    text = "\n".join(lines)
    return text[:limit]


# ---------------------------------------------------------------------------
# Deterministic explainer
# ---------------------------------------------------------------------------


def _pct(value: float) -> str:
    return f"{round(value)}%"


class GroundedExplainer:
    """Answers from the context with templates. No network, no invention."""

    def answer(self, question: str, view: dict[str, Any]) -> dict[str, Any]:
        intent = detect_intent(question)
        quest = view["quest"]
        step = mentioned_step(question, quest)
        if step is not None and intent in ("why", "general", "timeline", "next_action"):
            return self._step_answer(step, view)
        handler = getattr(self, f"_{intent}", None)
        if handler is None:
            handler = self._general
        text = handler(view)
        return {"answer": text, "intent": intent, "refers_to": None}

    # ----------------------------------------------------------- handlers

    def _step_answer(self, step: dict[str, Any], view: dict[str, Any]) -> dict[str, Any]:
        quest = view["quest"]
        lines = [step["why"]]
        if step["kind"] == "activity":
            impact = next(
                (a for a in view.get("next_actions", []) if a["activity_id"] == step["id"]),
                None,
            )
            if impact:
                sentence = (
                    f"Concretely: finishing it moves your fit for "
                    f"{quest['target']['title']} from {impact['before']}% to "
                    f"{impact['after']}%"
                )
                if impact["likelihood_delta"] >= 0.3:
                    sentence += (
                        f", and your 12-month likelihood from "
                        f"{impact['likelihood_before']}% to "
                        f"{impact['likelihood_after']}%"
                    )
                lines.append(sentence + ".")
            if step["status"] == "locked" and step["blocked_by"]:
                lines.append(
                    "You cannot start it yet — "
                    + ", ".join(b["title"] for b in step["blocked_by"])
                    + " comes first."
                )
            elif step["status"] == "done":
                lines.append("You have already completed this one.")
        return {"answer": " ".join(lines), "intent": "why", "refers_to": step["id"]}

    def _readiness(self, view: dict[str, Any]) -> str:
        readiness = view["readiness"]
        quest = view["quest"]
        up = [d["label"] for d in readiness["drivers"] if d["direction"] == "up"][:2]
        down = [d["label"] for d in readiness["drivers"] if d["direction"] == "down"][:2]
        text = (
            f"You meet {readiness['percent']}% of what {quest['target']['title']} asks "
            f"for — {readiness['band_label'].lower()} Separately, the model puts the "
            f"chance of actually moving within 12 months at "
            f"{readiness['likelihood_percent']}%, which is lower mainly because only "
            f"about {readiness['openings_per_year']} of these roles open a year."
        )
        if up:
            text += f" What is helping: {', '.join(up).lower()}."
        if down:
            text += f" What is holding it back: {', '.join(down).lower()}."
        competition = readiness.get("competition", {})
        if competition.get("available"):
            text += (
                f" Among the {competition['candidates']} people in roles that feed this "
                f"one, your profile ranks {competition['rank']}."
            )
        actions = view.get("next_actions", [])
        if actions:
            best = actions[0]
            text += (
                f" The single biggest lever is {best['title']}: role fit "
                f"{best['before']}% to {best['after']}% for {best['weeks']} weeks of work."
            )
        return text

    def _next_action(self, view: dict[str, Any]) -> str:
        actions = view.get("next_actions", [])
        quest = view["quest"]
        if not actions:
            return (
                f"Every activity on your {quest['target']['title']} quest is either done "
                f"or waiting on something outside your control. The remaining items are "
                f"eligibility checks — time in role and performance — so the useful "
                f"conversation now is with your manager, not the learning catalogue."
            )
        first = actions[0]
        second = actions[1] if len(actions) > 1 else None
        weeks = first["weeks"]
        text = (
            f"Start with {first['title']} ({first['type_label'].lower()}, "
            f"{weeks} week{'s' if weeks != 1 else ''}"
            + (f", {first['hours']} hours" if first["hours"] else ", full time")
            + f"). It takes your fit for {quest['target']['title']} from "
            f"{first['before']}% to {first['after']}% — the largest single move "
            f"available to you."
        )
        if second:
            text += (
                f" After that, {second['title']} adds another "
                f"{second['delta']} points."
            )
        active = next((s for s in quest["stages"] if s["status"] == "active"), None)
        if active:
            text += (
                f" Both sit in the '{active['title']}' stage, where you are "
                f"{active['done']} of {active['total']} done."
            )
        return text

    def _timeline(self, view: dict[str, Any]) -> str:
        quest = view["quest"]
        totals = quest["totals"]
        peers = quest.get("peers", {})
        elig = quest["eligibility"]
        weeks = totals["weeks_remaining"]
        text = (
            f"The activities still open on your plan add up to about {weeks} weeks "
            f"({round(weeks / 4.3)} months) of elapsed time, and roughly "
            f"{totals['hours_remaining']} hours of your own effort."
        )
        shortfall = next(
            (c for c in elig["checks"]
             if c["key"] == "time_in_role" and not c["met"]), None
        )
        if shortfall:
            text += (
                f" Separately, you need {shortfall['shortfall_months']} more months in "
                f"your current role before you are eligible at all."
            )
        if peers.get("reliable"):
            text += (
                f" For context, the {peers['sample']} people who moved into "
                f"{quest['target']['title']} had spent a median of "
                f"{peers['typical_months_in_prior_role']} months in the role before it."
            )
        text += " Those run in parallel, so the longer of the two is your real horizon."
        return text

    def _why(self, view: dict[str, Any]) -> str:
        quest = view["quest"]
        active = next((s for s in quest["stages"] if s["status"] == "active"), None)
        if not active:
            return self._general(view)
        pending = [s for s in active["steps"] if s["status"] != "done"]
        text = (
            f"The stage you are on is '{active['title']}' — {active['description'].lower()}"
        )
        if pending:
            text += f" Right now that means: {pending[0]['title']}. {pending[0]['why']}"
        return text

    def _skills(self, view: dict[str, Any]) -> str:
        quest = view["quest"]
        gaps = [r for r in quest["gaps"]["rows"] if r["gap"] > 0]
        strong = [r for r in quest["gaps"]["rows"] if r["gap"] == 0]
        if not gaps:
            return (
                f"You already meet the published skill bar for "
                f"{quest['target']['title']} on every dimension. What is left is "
                f"evidence and eligibility, not skills."
            )
        worst = gaps[:3]
        text = (
            f"{len(gaps)} of {len(quest['gaps']['rows'])} skills for "
            f"{quest['target']['title']} are below the bar. The widest are "
            + ", ".join(
                f"{r['skill']} ({catalog.SKILL_LEVELS[r['current']]} → "
                f"{catalog.SKILL_LEVELS[r['required']]})" for r in worst
            )
            + "."
        )
        if strong:
            text += (
                f" You are already at the bar on {len(strong)}, including "
                + ", ".join(r["skill"] for r in strong[:3]) + "."
            )
        text += f" Overall coverage is {_pct(quest['gaps']['coverage'] * 100)}."
        return text

    def _peers(self, view: dict[str, Any]) -> str:
        quest = view["quest"]
        peers = quest.get("peers", {})
        if not peers.get("reliable"):
            return (
                f"Only {peers.get('sample', 0)} people have moved into "
                f"{quest['target']['title']} in the history available, which is too few "
                f"to quote percentages from honestly. The requirements on your plan come "
                f"from the role's published bar instead."
            )
        prior = peers.get("common_prior_roles", [])
        acts = peers.get("common_activities", [])
        text = (
            f"{peers['sample']} people have moved into {quest['target']['title']}. "
            f"They spent a median of {peers['typical_months_in_prior_role']} months in "
            f"their previous role and carried a median rating of "
            f"{peers['typical_performance']}."
        )
        if prior:
            text += " Most came from " + ", ".join(
                f"{r['title']} ({_pct(r['share'] * 100)})" for r in prior[:2]
            ) + "."
        if acts:
            text += " The things they had most often done first: " + ", ".join(
                f"{a['title']} ({_pct(a['share'] * 100)})" for a in acts[:3]
            ) + "."
        return text

    def _alternatives(self, view: dict[str, Any]) -> str:
        alternatives = view.get("alternatives", [])
        quest = view["quest"]
        if not alternatives:
            return f"{quest['target']['title']} is the only move recorded from your role."
        rows = alternatives[:3]
        text = "Other moves open from where you are: " + "; ".join(
            f"{a['title']} — {a['readiness_percent']}% ready, "
            f"{a['gap_count']} skill gap(s), {a['steps']} move(s) away"
            for a in rows
        ) + "."
        best = max(alternatives, key=lambda a: a["readiness_percent"])
        if best["readiness_percent"] > view["readiness"]["percent"] + 8:
            text += (
                f" Worth noting: you are closer to {best['title']} "
                f"({best['readiness_percent']}%) than to your current target "
                f"({view['readiness']['percent']}%)."
            )
        return text

    def _progress(self, view: dict[str, Any]) -> str:
        progression = view["progression"]
        cohort = progression.get("cohort", {})
        text = (
            f"You are level {progression['level']} — {progression['level_title']} — with "
            f"{progression['xp']['total']} XP, {progression['xp_into_level']} of "
            f"{progression['xp_for_next_level']} towards "
            f"{progression['next_level_title'] or 'the top level'}. "
            f"{progression['badges_earned']} of {progression['badges_total']} badges."
        )
        if cohort.get("available"):
            text += (
                f" Among people at your grade you are in the "
                f"{round(cohort['xp_percentile'] * 100)}th percentile for development "
                f"activity."
            )
        if progression["streak_months"] >= 2:
            text += f" You have a {progression['streak_months']}-month streak going."
        return text

    def _role_info(self, view: dict[str, Any]) -> str:
        target = view["quest"]["target"]
        peers = view["quest"].get("peers", {})
        text = (
            f"{target['title']} is a grade {target['grade']} role in "
            f"{target['family_label']}. {target['summary']} There are typically "
            f"{target['openings']} vacancies a year."
        )
        if peers.get("common_prior_roles"):
            text += " People usually arrive from " + ", ".join(
                r["title"] for r in peers["common_prior_roles"][:2]
            ) + "."
        return text

    def _general(self, view: dict[str, Any]) -> str:
        quest = view["quest"]
        readiness = view["readiness"]
        actions = view.get("next_actions", [])
        text = (
            f"You are {round(quest['totals']['progress'] * 100)}% through your quest to "
            f"{quest['target']['title']}, and you meet {readiness['percent']}% of what "
            f"the role asks for."
        )
        if actions:
            text += f" The next thing worth doing is {actions[0]['title']}."
        text += (
            " Ask me why a specific step matters, how long the whole thing takes, "
            "how you compare with people who have made this move, or what else you "
            "could aim at."
        )
        return text


# ---------------------------------------------------------------------------
# LLM providers
# ---------------------------------------------------------------------------


def active_provider() -> Optional[tuple[str, str, str]]:
    for name, env_var, model in config.LLM_PROVIDERS:
        key = os.environ.get(env_var)
        if key:
            return name, key, model
    return None


def _post(url: str, payload: dict[str, Any], headers: dict[str, str], timeout: int = 30) -> dict[str, Any]:
    request = urllib.request.Request(
        url, data=json.dumps(payload).encode("utf-8"),
        headers={"content-type": "application/json", **headers},
    )
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return json.loads(response.read().decode("utf-8"))


def ask_llm(question: str, context: str, history: list[dict[str, str]]) -> Optional[str]:
    """Return the provider's answer, or None if no key / the call fails."""
    provider = active_provider()
    if provider is None:
        return None
    name, key, model = provider
    user_block = (
        f"CONTEXT (the only facts you may use):\n{context}\n\n"
        f"QUESTION: {question}"
    )
    try:
        if name == "anthropic":
            messages = [
                {"role": m["role"], "content": m["content"]} for m in history[-6:]
            ] + [{"role": "user", "content": user_block}]
            data = _post(
                "https://api.anthropic.com/v1/messages",
                {
                    "model": model, "max_tokens": 700,
                    "system": config.ASSISTANT_SYSTEM_PROMPT,
                    "messages": messages,
                },
                {"x-api-key": key, "anthropic-version": "2023-06-01"},
            )
            parts = [b.get("text", "") for b in data.get("content", []) if b.get("type") == "text"]
            return "\n".join(p for p in parts if p).strip() or None
        if name == "openai":
            messages = [{"role": "system", "content": config.ASSISTANT_SYSTEM_PROMPT}]
            messages += [{"role": m["role"], "content": m["content"]} for m in history[-6:]]
            messages.append({"role": "user", "content": user_block})
            data = _post(
                "https://api.openai.com/v1/chat/completions",
                {"model": model, "messages": messages, "max_tokens": 700},
                {"authorization": f"Bearer {key}"},
            )
            return (data["choices"][0]["message"]["content"] or "").strip() or None
    except (urllib.error.URLError, urllib.error.HTTPError, KeyError, IndexError,
            TimeoutError, ValueError):
        return None
    return None


# ---------------------------------------------------------------------------
# Public entry point
# ---------------------------------------------------------------------------

SUGGESTIONS = [
    "Why does the leadership assessment matter?",
    "What should I do next?",
    "How long until I'm ready?",
    "How do I compare with people who made this move?",
    "What else could I aim at?",
]


def respond(
    question: str,
    view: dict[str, Any],
    history: Optional[list[dict[str, str]]] = None,
) -> dict[str, Any]:
    explainer = GroundedExplainer()
    grounded = explainer.answer(question, view)
    context = build_context(view)

    llm_answer = ask_llm(question, context, history or [])
    provider = active_provider()
    if llm_answer:
        return {
            "answer": llm_answer,
            "mode": "llm",
            "provider": provider[0] if provider else None,
            "model": provider[2] if provider else None,
            "intent": grounded["intent"],
            "refers_to": grounded["refers_to"],
            "suggestions": SUGGESTIONS,
            "grounded_in": "the employee's own quest, readiness and peer data",
        }
    return {
        "answer": grounded["answer"],
        "mode": "grounded",
        "provider": None,
        "model": None,
        "intent": grounded["intent"],
        "refers_to": grounded["refers_to"],
        "suggestions": SUGGESTIONS,
        "grounded_in": "the employee's own quest, readiness and peer data",
        "note": (
            None if provider is None else
            "the configured language model could not be reached, so this answer "
            "came from the built-in explainer"
        ),
    }
