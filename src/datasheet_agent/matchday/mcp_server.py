"""MCP server for the matchday extension, following the datasheet MCP
server's pattern (see datasheet_agent/mcp_server.py): read-only tools over
stdio, annotated read-only. The publish action is deliberately NOT exposed
here: publishing sits behind the human approval gate in the workflow, and
an MCP tool that bypassed the gate would break that design.
"""

from mcp.server.fastmcp import FastMCP
from mcp.types import ToolAnnotations

from datasheet_agent.matchday.fixtures import FixtureStore
from datasheet_agent.matchday.qa import ask
from datasheet_agent.matchday.store import MatchdayStore

READ_ONLY = ToolAnnotations(readOnlyHint=True)

server = FastMCP(
    "matchday-intelligence",
    instructions=(
        "Read-only tools over a synthetic league corpus. Use ask_matchday for a "
        "checked answer with citations; the lookup tools return exact structured "
        "values. Publishing is not available through this server."
    ),
)

_store = MatchdayStore()
_fixtures = FixtureStore()


@server.tool(annotations=READ_ONLY)
def ask_matchday(question: str) -> dict:
    """Answer a question from the matchday corpus with citations, or refuse."""
    resp, _ = ask(_store, question)
    return resp.model_dump()


@server.tool(annotations=READ_ONLY)
def matchday_score(home: str, away: str) -> dict:
    """Exact recorded score for a pairing, from the structured store."""
    return {"score": _fixtures.score_between(home, away)}


@server.tool(annotations=READ_ONLY)
def matchday_top_scorer() -> dict:
    """The league's top scorer and goal count, from the structured store."""
    player, goals = _fixtures.top_scorer()
    return {"player": player, "goals": goals}


if __name__ == "__main__":
    server.run()
