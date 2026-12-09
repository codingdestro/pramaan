"""Graph wiring and a single entry point for tests and the CLI."""

from collections.abc import Sequence
from datetime import datetime
from typing import Any, cast

from langgraph.graph import END, START, StateGraph

from pramaan.domain.ids import new_run_id
from pramaan.domain.models import RawItem
from pramaan.graph import nodes
from pramaan.graph.state import ResearchState


def build_graph() -> Any:
    graph = StateGraph(ResearchState)
    graph.add_node("intake", nodes.intake)
    graph.add_node("admission", nodes.admission)
    graph.add_node("research", nodes.research)
    graph.add_node("forecast", nodes.forecast)
    graph.add_node("explain", nodes.explain)

    graph.add_edge(START, "intake")
    graph.add_edge("intake", "admission")
    graph.add_conditional_edges(
        "admission",
        nodes.route_after_admission,
        {"research": "research", "explain": "explain"},
    )
    graph.add_edge("research", "forecast")
    graph.add_edge("forecast", "explain")
    graph.add_edge("explain", END)
    return graph.compile()


def run_research(
    *,
    symbol: str,
    as_of: datetime,
    items: Sequence[RawItem] = (),
) -> ResearchState:
    state: dict[str, Any] = {
        "run_id": new_run_id(),
        "symbol": symbol,
        "as_of": as_of,
        "items": tuple(items),
        "admissions": (),
        "claims": (),
        "forecast": None,
        "verdict": "",
        "cost_usd": 0.0,
        "trace": (),
    }
    return cast(ResearchState, build_graph().invoke(state))


__all__ = ["build_graph", "run_research"]
