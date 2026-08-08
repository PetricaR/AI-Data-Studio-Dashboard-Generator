"""ADK CLI discovery entrypoint.

`adk web adk_agents` / `adk run adk_agents/data_analyst` scan for a
subdirectory containing an agent.py with a module-level `root_agent` — this
file is that entrypoint. The actual agent definition lives in
app/agents/dashboard_agent.py so it's reachable from both the ADK CLI and
regular Python imports.

The `adk` CLI imports this as `data_analyst.agent` with adk_agents/ (not the
project root) on sys.path, so `app` isn't importable without adding the
project root explicitly first.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from app.agents.dashboard_agent import build_data_analyst_agent  # noqa: E402

root_agent = build_data_analyst_agent()
