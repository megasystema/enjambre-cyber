"""
Batch runs: the same scenario N times with seeds seed, seed+1, ... and a summary of rates
("Accounting data reached in 7 of 20 runs"). With the rule brain the whole batch is repeatable:
the same inputs give the same digest.
"""

import hashlib
import json
from collections import Counter, defaultdict
from typing import Any, Callable, Dict, List, Optional

from .engine import CyberRun, RuleBrain


def run_batch(world: Dict[str, Any], roster: Dict[str, Any], runs: int = 20, seed: int = 1, max_rounds: int = 12,
              start_day: int = 0, start_hour: int = 8, red_brain=None, blue_brain=None,
              progress: Optional[Callable[[int, int, Dict[str, Any]], None]] = None,
              on_run: Optional[Callable[[Dict[str, Any]], None]] = None,
              fixes: Optional[Dict[str, List[str]]] = None) -> Dict[str, Any]:
    results = []
    digest = hashlib.sha256()
    for i in range(runs):
        run = CyberRun(world, roster, seed=seed + i, max_rounds=max_rounds, start_day=start_day,
                       start_hour=start_hour, red_brain=red_brain or RuleBrain(), blue_brain=blue_brain or RuleBrain(),
                       fixes=fixes)
        res = run.run()
        digest.update(json.dumps(res, sort_keys=True, ensure_ascii=False).encode("utf-8"))
        if on_run:
            on_run(res)
        results.append(res)
        if progress:
            progress(i + 1, runs, res)
    summary = summarise(world, roster, results)
    summary.update({"runs": runs, "first_seed": seed, "max_rounds": max_rounds,
                    "start": results[0]["start"] if results else None,
                    "brains": results[0]["brains"] if results else None,
                    "digest": digest.hexdigest()})
    return summary


OUTCOME_WORDS = {"stolen": "data stolen", "encrypted": "systems encrypted", "destroyed": "data destroyed",
                 "manipulated": "data altered", "fraud": "fraudulent payment"}


def path_group(row: Dict[str, Any]) -> str:
    """'got in via T1110.003 on Office email -> fraudulent payment (T1657 Owner)': how an attacker got in and how
    its successful run ended, so many slightly different paths group together."""
    fa = row.get("first_access") or {}
    start = f'{fa.get("technique", "?")} on {fa.get("target", "?")}' if fa else "?"
    last = row["path"][-1] if row.get("path") else "?"
    return f'got in via {start} -> {OUTCOME_WORDS.get(row.get("outcome"), row.get("outcome"))} ({last})'


def _rate(n: int, total: int) -> Dict[str, Any]:
    return {"count": n, "of": total, "rate": round(n / total, 3) if total else 0.0}


def summarise(world: Dict[str, Any], roster: Dict[str, Any], results: List[Dict[str, Any]]) -> Dict[str, Any]:
    total = len(results)
    E = world["entities"]
    attackers = {}
    for a in roster["red"]:
        rows = [next(x for x in res["red"] if x["id"] == a["id"]) for res in results]
        won = [x for x in rows if x["goal_reached"]]
        paths = Counter(" > ".join(x["path"]) for x in won if x["path"])
        groups = Counter(path_group(x) for x in won)
        firsts = Counter(x["first_access"]["target"] for x in rows if x["first_access"])
        attackers[a["id"]] = {
            "name": a["name"], "archetype": a["archetype"], "goal": rows[0]["goal"] if rows else None,
            "goal_reached": _rate(len(won), total),
            "avg_rounds_to_goal": round(sum(x["goal_round"] for x in won) / len(won), 1) if won else None,
            "got_in": _rate(sum(1 for x in rows if x["first_access"]), total),
            "seen_by_defenders": _rate(sum(1 for x in rows if x["detected"]), total),
            "gave_up": _rate(sum(1 for x in rows if x["status"] == "gave_up"), total),
            "first_access_points": dict(firsts.most_common()),
            "top_paths": [{"path": p, "runs": n} for p, n in paths.most_common(3)],
            "path_groups": [{"group": g, "runs": n} for g, n in sorted(groups.items(), key=lambda x: (-x[1], x[0]))],
        }

    jewels = {}
    for d in world["crown_jewels"]:
        name = E[d]["name"]
        counts = {k: sum(1 for res in results if name in res["impact"][k])
                  for k in ("stolen", "encrypted", "destroyed", "manipulated")}
        hit = sum(1 for res in results if any(name in res["impact"][k]
                                             for k in ("stolen", "encrypted", "destroyed", "manipulated")))
        jewels[name] = {"reached": _rate(hit, total), **counts,
                        "sensitivity": E[d]["attributes"].get("sensitivity")}

    fraud_runs = sum(1 for res in results if res["impact"]["fraud"])
    recalled = sum(1 for res in results for f in res["impact"]["fraud"] if f["recalled"])
    frauds = sum(len(res["impact"]["fraud"]) for res in results)

    by_source: Dict[str, Counter] = defaultdict(Counter)
    for res in results:
        for src, c in res["alerts"]["by_source"].items():
            by_source[src].update(c)
    alerts = {k: sum(res["alerts"][k] for res in results) for k in ("raised", "seen", "missed", "waiting")}

    weak = Counter()
    for res in results:
        used = set()
        for x in res["red"]:
            if x["goal_reached"]:
                used |= set(x["weaknesses_used"])
        weak.update(sorted(used))
    blue_moves = Counter()
    for res in results:
        for e in res["events"]:
            if e["team"] == "blue" and e.get("success"):
                blue_moves[e["kind"]] += 1

    return {
        "any_attacker_succeeded": _rate(sum(1 for res in results if any(x["goal_reached"] for x in res["red"])), total),
        "attackers": attackers,
        "crown_jewels": jewels,
        "backups_destroyed": _rate(sum(1 for res in results if res["impact"]["backups_destroyed"]), total),
        "fraud": {"runs_with_fraud": _rate(fraud_runs, total), "payments": frauds, "recalled": recalled},
        "alerts": {**alerts, "by_source": {k: dict(v) for k, v in sorted(by_source.items())}},
        "weaknesses_in_successful_attacks": [{"weakness": w, "runs": n}
                                             for w, n in sorted(weak.items(), key=lambda x: (-x[1], x[0]))],
        "defender_actions": dict(blue_moves.most_common()),
        "avg_rounds": round(sum(res["rounds_played"] for res in results) / total, 1) if total else 0,
    }


def summary_text(s: Dict[str, Any]) -> str:
    """Plain-text digest of a batch summary."""
    pct = lambda r: f'{r["count"]}/{r["of"]} ({round(100 * r["rate"])}%)'
    lines = [f'{s["runs"]} runs, seeds {s["first_seed"]}..{s["first_seed"] + s["runs"] - 1}, '
             f'up to {s["max_rounds"]} rounds from {s["start"]} ({s["brains"]["red"]} brain)',
             f'At least one attacker reached its goal: {pct(s["any_attacker_succeeded"])}', "", "Attackers:"]
    for a in s["attackers"].values():
        lines.append(f'  {a["name"]} ({a["goal"]}): goal {pct(a["goal_reached"])}, got in {pct(a["got_in"])}, '
                     f'seen by defenders {pct(a["seen_by_defenders"])}'
                     + (f', avg round {a["avg_rounds_to_goal"]}' if a["avg_rounds_to_goal"] else ""))
        for p in a["top_paths"][:1]:
            lines.append(f'      most common path ({p["runs"]} runs): {p["path"]}')
    lines += ["", "Crown jewels:"]
    for name, j in s["crown_jewels"].items():
        lines.append(f'  {name}: reached {pct(j["reached"])} (stolen {j["stolen"]}, encrypted {j["encrypted"]}, '
                     f'destroyed {j["destroyed"]}, altered {j["manipulated"]})')
    lines.append(f'  Backups destroyed: {pct(s["backups_destroyed"])}')
    f = s["fraud"]
    lines.append(f'  Fraudulent payments: {f["payments"]} in {pct(f["runs_with_fraud"])} runs, recalled {f["recalled"]}')
    al = s["alerts"]
    lines += ["", f'Alerts: {al["raised"]} raised, {al["seen"]} seen, {al["missed"]} missed (nobody watches), '
                  f'{al["waiting"]} never read']
    for src, c in al["by_source"].items():
        lines.append(f'  {src}: raised {c.get("raised", 0)}, seen {c.get("seen", 0)}, missed {c.get("missed", 0)}')
    lines += ["", "Weaknesses used in successful attacks (runs):"]
    for w in s["weaknesses_in_successful_attacks"][:10]:
        lines.append(f'  {w["runs"]:3}  {w["weakness"]}')
    lines += ["", f'digest {s["digest"][:16]}']
    return "\n".join(lines)
