"""
The career graph: roles as nodes, the moves people make as edges.

Edge weights combine the job architecture's expectation (which moves are
intended) with what the organisation's own history shows (which moves people
actually make, and how long they took). Routes between two roles are then
ranked by how well-travelled they are, not merely by how short they look —
"shortest path" is the wrong objective when the two-step route is the one
almost everybody takes.
"""

from __future__ import annotations

import heapq
import math
from dataclasses import dataclass, field
from typing import Any, Iterable, Optional

from .. import catalog


@dataclass
class Edge:
    from_role: str
    to_role: str
    design_weight: float          # from the job architecture
    median_months: int            # typical time in the prior role before moving
    observed: int = 0             # moves seen in the organisation's history
    observed_months: list[int] = field(default_factory=list)

    @property
    def weight(self) -> float:
        """Blend of designed intent and observed reality (0-1-ish)."""
        evidence = math.log1p(self.observed) / 3.0
        return max(0.02, self.design_weight * 0.6 + min(0.6, evidence) * 0.7)

    @property
    def typical_months(self) -> int:
        if self.observed_months:
            ordered = sorted(self.observed_months)
            return int(ordered[len(ordered) // 2])
        return self.median_months

    def to_dict(self) -> dict[str, Any]:
        return {
            "from_role": self.from_role,
            "to_role": self.to_role,
            "from_title": catalog.ROLES[self.from_role]["title"],
            "to_title": catalog.ROLES[self.to_role]["title"],
            "weight": round(self.weight, 4),
            "observed_moves": self.observed,
            "typical_months": self.typical_months,
        }


class CareerGraph:
    def __init__(self, transitions: Optional[Iterable[Any]] = None) -> None:
        self.edges: dict[tuple[str, str], Edge] = {}
        for src, dst, weight, months in catalog.TRANSITIONS:
            self.edges[(src, dst)] = Edge(src, dst, weight, months)

        for transition in transitions or []:
            key = (transition.from_role, transition.to_role)
            edge = self.edges.get(key)
            if edge is None:
                edge = Edge(transition.from_role, transition.to_role, 0.05, 24)
                self.edges[key] = edge
            edge.observed += 1
            edge.observed_months.append(transition.months_in_prior_role)

        self.out: dict[str, list[Edge]] = {}
        self.inn: dict[str, list[Edge]] = {}
        for edge in self.edges.values():
            self.out.setdefault(edge.from_role, []).append(edge)
            self.inn.setdefault(edge.to_role, []).append(edge)
        for bucket in (self.out, self.inn):
            for role_id in bucket:
                bucket[role_id].sort(key=lambda e: -e.weight)

    # ------------------------------------------------------------------

    def next_roles(self, role_id: str, limit: int = 8) -> list[dict[str, Any]]:
        return [e.to_dict() for e in self.out.get(role_id, [])[:limit]]

    def previous_roles(self, role_id: str, limit: int = 8) -> list[dict[str, Any]]:
        return [e.to_dict() for e in self.inn.get(role_id, [])[:limit]]

    def best_route(self, source: str, target: str, max_steps: int = 4) -> Optional[dict[str, Any]]:
        """The most-travelled route, found with Dijkstra over -log(weight)."""
        if source == target:
            return {"path": [source], "steps": 0, "months": 0, "likelihood": 1.0, "edges": []}
        best: dict[str, float] = {source: 0.0}
        previous: dict[str, str] = {}
        queue: list[tuple[float, int, str]] = [(0.0, 0, source)]
        while queue:
            cost, steps, node = heapq.heappop(queue)
            if node == target:
                break
            if steps >= max_steps or cost > best.get(node, math.inf) + 1e-9:
                continue
            for edge in self.out.get(node, []):
                nxt_cost = cost - math.log(edge.weight)
                if nxt_cost < best.get(edge.to_role, math.inf):
                    best[edge.to_role] = nxt_cost
                    previous[edge.to_role] = node
                    heapq.heappush(queue, (nxt_cost, steps + 1, edge.to_role))
        if target not in previous and target != source:
            return None
        path = [target]
        while path[-1] != source:
            parent = previous.get(path[-1])
            if parent is None:
                return None
            path.append(parent)
        path.reverse()
        return self._describe(path)

    def routes(self, source: str, target: str, max_steps: int = 4,
               limit: int = 4) -> list[dict[str, Any]]:
        """Every route up to `max_steps`, ranked by how well-travelled it is."""
        found: list[list[str]] = []

        def walk(node: str, path: list[str]) -> None:
            if len(found) >= 60 or len(path) > max_steps + 1:
                return
            for edge in self.out.get(node, []):
                if edge.to_role in path:
                    continue
                if edge.to_role == target:
                    found.append(path + [edge.to_role])
                    continue
                walk(edge.to_role, path + [edge.to_role])

        walk(source, [source])
        described = [self._describe(p) for p in found]
        described.sort(key=lambda r: (-r["likelihood"], r["months"]))
        return described[:limit]

    def _describe(self, path: list[str]) -> dict[str, Any]:
        edges = []
        likelihood = 1.0
        months = 0
        for a, b in zip(path, path[1:]):
            edge = self.edges[(a, b)]
            edges.append(edge.to_dict())
            likelihood *= edge.weight
            months += edge.typical_months
        return {
            "path": path,
            "roles": [
                {
                    "role_id": r,
                    "title": catalog.ROLES[r]["title"],
                    "grade": catalog.ROLES[r]["grade"],
                    "family": catalog.ROLES[r]["family"],
                }
                for r in path
            ],
            "steps": len(path) - 1,
            "months": months,
            "likelihood": round(likelihood, 6),
            "edges": edges,
        }

    def reachable(self, source: str, max_steps: int = 3) -> dict[str, int]:
        """role_id -> number of moves away, within `max_steps`."""
        distances = {source: 0}
        frontier = [source]
        for step in range(1, max_steps + 1):
            nxt: list[str] = []
            for node in frontier:
                for edge in self.out.get(node, []):
                    if edge.to_role not in distances:
                        distances[edge.to_role] = step
                        nxt.append(edge.to_role)
            frontier = nxt
        return distances

    def to_dict(self) -> dict[str, Any]:
        return {
            "nodes": [
                {
                    "role_id": role_id,
                    "title": role["title"],
                    "family": role["family"],
                    "family_label": catalog.FAMILIES[role["family"]],
                    "grade": role["grade"],
                    "summary": role["summary"],
                    "openings": role["openings"],
                }
                for role_id, role in catalog.ROLES.items()
            ],
            "edges": [e.to_dict() for e in self.edges.values()],
        }
