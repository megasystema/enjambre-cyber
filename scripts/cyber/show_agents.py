"""
Build the cyber world model and agent roster from a saved graph, with no server, Neo4j or LLM.

  backend/.venv/Scripts/python scripts/cyber/show_agents.py examples/ferreteria-norte/sample-graph.json
  (on macOS/Linux: backend/.venv/bin/python ...)

Accepts a file saved from GET /api/graph/data/<graph_id> or the sample graph. Add --json to print
the whole roster.
"""

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "backend"))

from app.cyber.agents import build_roster, roster_summary  # noqa: E402
from app.cyber.world import build_world, names  # noqa: E402


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("graph")
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()

    data = json.loads(Path(a.graph).read_text(encoding="utf-8"))
    world = build_world(data.get("data", data))
    roster = build_roster(world, seed=a.seed)
    if a.json:
        print(json.dumps(roster, ensure_ascii=False, indent=2))
        return
    print("world:", world["stats"])
    print("entry points:", ", ".join(names(world, world["entry_points"])))
    print("crown jewels:", ", ".join(names(world, world["crown_jewels"])))
    print("no night/weekend cover:", world["off_hours_gap"])
    print(json.dumps(roster_summary(roster), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
