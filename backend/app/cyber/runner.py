"""
Runs cyber batches in a background thread and keeps their files in the simulation folder:
  cyber_run_state.json   status and progress
  cyber_runs/seed_<n>.json   one file per run (timeline, alerts, impact)
  cyber_results.json     batch summary (rates, paths, alerts, weaknesses) + plain-text digest
"""

import json
import os
import threading
import time
from datetime import datetime
from typing import Any, Dict, Optional

from .batch import run_batch, summary_text
from .engine import LLMBrain, RuleBrain

_lock = threading.Lock()
_running: Dict[str, threading.Thread] = {}

# Rough size of one LLM decision (prompt + answer), used for the cost estimate.
TOKENS_PER_DECISION = 900
# gpt-4o-mini list prices (USD per million tokens, input/output); only used for the estimate shown.
EST_PRICE_IN, EST_PRICE_OUT = 0.15, 0.60


def _write(path: str, data: Any) -> None:
    """Write JSON atomically. On Windows the replace fails while another request is reading the
    file, so it is retried for up to a second before writing in place."""
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    for _ in range(40):
        try:
            os.replace(tmp, path)
            return
        except PermissionError:
            time.sleep(0.025)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    try:
        os.remove(tmp)
    except OSError:
        pass


def load_json(path: str) -> Optional[Any]:
    if not os.path.exists(path):
        return None
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def estimate_llm_cost(roster: Dict[str, Any], runs: int, max_rounds: int) -> Dict[str, Any]:
    deciders = len(roster["red"]) + sum(1 for b in roster["blue"] if b.get("staffed"))
    decisions = runs * max_rounds * deciders
    tokens = decisions * TOKENS_PER_DECISION
    usd = tokens * 0.9 / 1e6 * EST_PRICE_IN + tokens * 0.1 / 1e6 * EST_PRICE_OUT
    return {"max_decisions": decisions, "max_tokens": tokens, "max_usd_at_gpt_4o_mini_prices": round(usd, 3)}


def is_running(simulation_id: str) -> bool:
    t = _running.get(simulation_id)
    return bool(t and t.is_alive())


def start(sim_dir: str, simulation_id: str, runs: int, seed: int, max_rounds: int, brain: str = "rules",
          start_day: int = 0, start_hour: int = 8, on_finish=None) -> Dict[str, Any]:
    world = load_json(os.path.join(sim_dir, "cyber_world.json"))
    roster = load_json(os.path.join(sim_dir, "cyber_agents.json"))
    if not world or not roster:
        raise ValueError("Prepare the simulation first (cyber_world.json / cyber_agents.json missing)")
    with _lock:
        if is_running(simulation_id):
            raise RuntimeError("A batch is already running for this simulation")
        state_path = os.path.join(sim_dir, "cyber_run_state.json")
        runs_dir = os.path.join(sim_dir, "cyber_runs")
        os.makedirs(runs_dir, exist_ok=True)
        for f in os.listdir(runs_dir):
            os.remove(os.path.join(runs_dir, f))
        state = {"simulation_id": simulation_id, "runner_status": "running", "runs": runs, "runs_done": 0,
                 "first_seed": seed, "max_rounds": max_rounds, "brain": brain, "start_day": start_day,
                 "start_hour": start_hour, "started_at": datetime.now().isoformat(), "finished_at": None,
                 "error": None, "llm_calls": 0}
        _write(state_path, state)

        def work():
            llm_brain = None
            try:
                red_brain = blue_brain = RuleBrain()
                if brain == "llm":
                    from ..utils.llm_client import LLMClient
                    llm_brain = LLMBrain(LLMClient())
                    red_brain = blue_brain = llm_brain

                def progress(done, total, res):
                    state["runs_done"] = done
                    state["llm_calls"] = llm_brain.calls if llm_brain else 0
                    try:
                        _write(state_path, state)
                    except OSError:
                        pass   # progress only; the final state is written below

                def save_run(res):
                    _write(os.path.join(runs_dir, f'seed_{res["seed"]}.json'), res)

                summary = run_batch(world, roster, runs=runs, seed=seed, max_rounds=max_rounds,
                                    start_day=start_day, start_hour=start_hour, red_brain=red_brain,
                                    blue_brain=blue_brain, progress=progress, on_run=save_run)
                summary["text"] = summary_text(summary)
                summary["finished_at"] = datetime.now().isoformat()
                _write(os.path.join(sim_dir, "cyber_results.json"), summary)
                state.update(runner_status="completed", finished_at=summary["finished_at"],
                             digest=summary["digest"])
            except Exception as exc:  # recorded for the status endpoint
                state.update(runner_status="failed", error=str(exc), finished_at=datetime.now().isoformat())
            finally:
                state["llm_calls"] = llm_brain.calls if llm_brain else 0
                try:
                    _write(state_path, state)
                finally:
                    if on_finish:
                        on_finish(state)

        t = threading.Thread(target=work, daemon=True, name=f"cyber-{simulation_id}")
        _running[simulation_id] = t
        t.start()
    return state
