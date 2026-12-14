"""
Phase 4: the attack/defense (mode A) report.

Built from numbers, not from free text:
  - a baseline batch (rule brain) and what-if batches, each with one fix applied (a weakness fixed, or an
    alert source that someone now reads), so fixes are ranked by how much they actually cut attacker success;
  - a greedy bundle of up to three fixes;
  - a verdict for each key question, with the numbers behind it;
  - attack paths grouped by how attackers got in and how it ended, with MITRE ATT&CK links;
  - the alert sources nobody reads and the defender roles nobody fills;
  - one example run as a timeline.
An optional LLM pass writes a short summary and answers the scenario's own question. Its text is only kept
if every number in it appears in the results (no invented figures).
"""

import json
import re
from collections import Counter
from datetime import datetime
from typing import Any, Callable, Dict, List, Optional, Tuple

from . import SAFETY_RULES
from .attack import TECHNIQUES
from .batch import OUTCOME_WORDS, run_batch
from .engine import CyberRun

WHAT_IF_WEAKNESSES = 20
BUNDLE_SIZE = 5


# ------------------------------------------------------------------ helpers
def pct(rate: Dict[str, Any]) -> str:
    return f'{rate["count"]} of {rate["of"]} runs ({round(100 * rate["rate"])}%)'


def verdict(rate: float) -> str:
    if rate >= 0.7:
        return "YES, very likely"
    if rate >= 0.4:
        return "LIKELY"
    if rate >= 0.1:
        return "POSSIBLE"
    if rate > 0:
        return "UNLIKELY"
    return "NOT SEEN in these runs"


def attack_link(tid: str) -> str:
    return f'[{tid}](https://attack.mitre.org/techniques/{tid.replace(".", "/")}/)'


def _by_name(world: Dict[str, Any], etype: str, name: str) -> Optional[str]:
    for u in world["by_type"].get(etype, []):
        if world["entities"][u]["name"] == name:
            return u
    return None


def _successes(summary: Dict[str, Any]) -> int:
    return sum(a["goal_reached"]["count"] for a in summary["attackers"].values())


def _seen(summary: Dict[str, Any]) -> int:
    return summary["alerts"]["seen"]


# ------------------------------------------------------------------ what-if
def what_if(world: Dict[str, Any], roster: Dict[str, Any], runs: int, seed: int, max_rounds: int,
            start_day: int = 0, start_hour: int = 8,
            progress: Optional[Callable[[str], None]] = None) -> Dict[str, Any]:
    """Baseline + one batch per candidate fix + a greedy bundle. Rule brain only (free, repeatable)."""
    kw = dict(runs=runs, seed=seed, max_rounds=max_rounds, start_day=start_day, start_hour=start_hour)
    base = run_batch(world, roster, **kw)
    candidates: List[Dict[str, Any]] = []
    E = world["entities"]
    used_rank = {w["weakness"]: i for i, w in enumerate(base["weaknesses_in_successful_attacks"])}
    sev_rank = {"critical": 0, "high": 1, "medium": 2, "low": 3}

    def order(u):
        name = E[u]["name"]
        return (0 if name in used_rank else 1, used_rank.get(name, 0),
                sev_rank.get(str(E[u]["attributes"].get("severity", "")).lower(), 2), name)

    for u in sorted(world["by_type"].get("Weakness", []), key=order)[:WHAT_IF_WEAKNESSES]:
        candidates.append({"kind": "patch", "uuid": u, "label": f'Fix "{E[u]["name"]}"'})
    watched = {d for d, who in world["watchers_of"].items() if who}
    for d in sorted(world["by_type"].get("Detection", []), key=lambda u: world["entities"][u]["name"]):
        if d not in watched:
            candidates.append({"kind": "watch", "uuid": d,
                               "label": f'Have someone read "{world["entities"][d]["name"]}" every working day'})

    def fixes_of(items):
        return {"patch": [c["uuid"] for c in items if c["kind"] == "patch"],
                "watch": [c["uuid"] for c in items if c["kind"] == "watch"]}

    results = []
    for i, c in enumerate(candidates):
        if progress:
            progress(f'what-if {i + 1}/{len(candidates)}: {c["label"]}')
        s = run_batch(world, roster, fixes=fixes_of([c]), **kw)
        results.append(_compare(c["label"], c["kind"], base, s))
    results.sort(key=lambda r: (-r["successes_cut"], -r["any_success_cut"], -r["alerts_seen_gain"], r["fix"]))

    bundle, chosen, current = [], [], base
    pool = list(candidates)
    for _ in range(BUNDLE_SIZE):
        best = None
        for c in pool:
            s = run_batch(world, roster, fixes=fixes_of(chosen + [c]), **kw)
            score = (_successes(current) - _successes(s), _seen(s) - _seen(current))
            if best is None or score > best[0]:
                best = (score, c, s)
        if not best or best[0][0] <= 0:
            break
        chosen.append(best[1])
        pool.remove(best[1])
        current = best[2]
        bundle.append(_compare(" + ".join(c["label"] for c in chosen), "bundle", base, current))
    return {"baseline": base, "fixes": results, "bundle": bundle}


def _compare(label: str, kind: str, base: Dict[str, Any], s: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "fix": label, "kind": kind,
        "attacker_successes": [_successes(base), _successes(s)],
        "successes_cut": _successes(base) - _successes(s),
        "any_success": [base["any_attacker_succeeded"]["count"], s["any_attacker_succeeded"]["count"]],
        "any_success_cut": base["any_attacker_succeeded"]["count"] - s["any_attacker_succeeded"]["count"],
        "alerts_seen": [_seen(base), _seen(s)],
        "alerts_seen_gain": _seen(s) - _seen(base),
        "by_attacker": {a["name"]: [base["attackers"][k]["goal_reached"]["count"], a["goal_reached"]["count"]]
                        for k, a in s["attackers"].items()},
        "runs": s["runs"],
    }


# ------------------------------------------------------------------ verdicts
def key_questions(s: Dict[str, Any], roster: Dict[str, Any]) -> List[Dict[str, str]]:
    jewels = s["crown_jewels"]
    top = next(iter(jewels.items()), None)
    any_jewel = max((j["reached"]["rate"] for j in jewels.values()), default=0)
    attackers = list(s["attackers"].values())
    succ = [a for a in attackers if a["goal_reached"]["count"]]
    unseen = [a for a in succ if a["seen_by_defenders"]["rate"] < 0.5]
    al = s["alerts"]
    seen_share = al["seen"] / al["raised"] if al["raised"] else 0
    rows = [{
        "question": "Will an attacker reach its goal?",
        "verdict": verdict(s["any_attacker_succeeded"]["rate"]),
        "evidence": f'At least one attacker succeeded in {pct(s["any_attacker_succeeded"])}. ' + "; ".join(
            f'{a["name"]}: {pct(a["goal_reached"])}' for a in attackers) + ".",
    }]
    if top:
        name, j = top
        rows.append({
            "question": f"Can attackers reach the most sensitive data ({name})?",
            "verdict": verdict(j["reached"]["rate"]),
            "evidence": (f'{name} was stolen, encrypted, destroyed or altered in {pct(j["reached"])}. '
                         f'Some crown-jewel data was hit in up to {round(100 * any_jewel)}% of runs.'),
        })
    rows.append({
        "question": "Would the business notice in time?",
        "verdict": "NO" if seen_share < 0.2 else ("PARTLY" if seen_share < 0.6 else "MOSTLY"),
        "evidence": (f'{al["seen"]} of {al["raised"]} alerts were seen ({round(100 * seen_share)}%); {al["missed"]} '
                     f'went to sources nobody reads. '
                     + (f'Attackers who mostly succeeded unseen: {", ".join(a["name"] for a in unseen)}.' if unseen else "")),
    })
    ransom = [a for a in attackers if a["archetype"] == "ransomware_crew"]
    if ransom:
        enc = ransom[0]["goal_reached"]
        rows.append({
            "question": "Could the business recover from ransomware?",
            "verdict": "AT RISK" if s["backups_destroyed"]["count"] else ("YES, if backups restore" if enc["count"] else "NOT TESTED (no encryption)"),
            "evidence": (f'Systems were encrypted in {pct(enc)}; backups were destroyed in {pct(s["backups_destroyed"])}.'),
        })
    f = s["fraud"]
    rows.append({
        "question": "Is money at risk from payment fraud?",
        "verdict": verdict(f["runs_with_fraud"]["rate"]),
        "evidence": f'{f["payments"]} fraudulent payments in {pct(f["runs_with_fraud"])}; {f["recalled"]} were recalled through the bank.',
    })
    return rows


# ------------------------------------------------------------------ LLM summary (optional, number-checked)
NUM = re.compile(r"(?<![A-Za-z])\d+(?:\.\d+)?")


def _numbers(obj: Any) -> set:
    return set(NUM.findall(json.dumps(obj, ensure_ascii=False)))


def llm_summary(llm, scenario: str, facts: Dict[str, Any]) -> Optional[Dict[str, str]]:
    system = ("You write the summary of a cybersecurity TABLETOP SIMULATION report for a small business owner. "
              "Use ONLY the numbers in the facts; do not invent figures, names or systems. Attackers are listed most "
              "successful first; describe the biggest risks in that order. Plain language, no jargon "
              "without explanation, no attack instructions. Answer JSON: "
              '{"verdict": "YES|LIKELY|POSSIBLE|UNLIKELY|NO|UNCLEAR", "answer": "2-4 sentences answering the '
              'scenario question", "summary": "3-5 sentences: what happened, the biggest risk, what to fix first"}')
    data = llm.chat_json(messages=[{"role": "system", "content": system},
                                   {"role": "user", "content": json.dumps({"scenario_question": scenario, "facts": facts},
                                                                          ensure_ascii=False)}],
                         temperature=0.2, max_tokens=700)
    allowed = _numbers(facts) | _numbers(scenario) | {str(n) for n in range(0, 11)} | {"100"}
    out = {}
    for key in ("answer", "summary"):
        text = str(data.get(key, "")).strip()
        bad = [n for n in NUM.findall(text) if n not in allowed]
        if text and not bad:
            out[key] = text
    v = str(data.get("verdict", "")).upper().strip()
    if v in ("YES", "LIKELY", "POSSIBLE", "UNLIKELY", "NO", "UNCLEAR") and "answer" in out:
        out["verdict"] = v
    return out or None


# ------------------------------------------------------------------ example run
def example_run(world, roster, summary, seed: int, runs: int, max_rounds: int, start_day=0, start_hour=8,
                fixes=None) -> Dict[str, Any]:
    """The run with the most damage, replayed from its seed (rule brain)."""
    best, best_score = None, -1
    for i in range(runs):
        res = CyberRun(world, roster, seed=seed + i, max_rounds=max_rounds, start_day=start_day,
                       start_hour=start_hour, fixes=fixes).run()
        imp = res["impact"]
        score = len(imp["stolen"]) * 2 + len(imp["encrypted"]) * 3 + len(imp["fraud"]) * 2 + len(imp["destroyed"]) \
            + sum(1 for r in res["red"] if r["goal_reached"])
        if score > best_score:
            best, best_score = res, score
    return best


# ------------------------------------------------------------------ markdown
def build_report(project_name: str, scenario: str, world: Dict[str, Any], roster: Dict[str, Any],
                 wi: Dict[str, Any], example: Dict[str, Any], llm_text: Optional[Dict[str, str]] = None,
                 batch_note: str = "") -> str:
    s = wi["baseline"]
    E = world["entities"]
    L: List[str] = []
    add = L.append
    add(f"# Attack/defense simulation: {project_name}")
    add("")
    add("> **Simulation only.** These results are model estimates from a tabletop simulation of the documents you "
        "provided, not proof of security. No real system was scanned or attacked.")
    add("")
    add(f"**Scenario question:** {scenario or '(none given)'}")
    add("")
    if llm_text and llm_text.get("answer"):
        add(f'**Answer: {llm_text.get("verdict", "")}.** {llm_text["answer"]}')
        add("")
    if llm_text and llm_text.get("summary"):
        add("## Summary")
        add("")
        add(llm_text["summary"])
        add("")

    add("## Verdicts")
    add("")
    add("| Question | Verdict | Evidence |")
    add("|---|---|---|")
    for q in key_questions(s, roster):
        add(f'| {q["question"]} | **{q["verdict"]}** | {q["evidence"]} |')
    add("")

    add("## What to fix first")
    add("")
    add(f'Each fix below was tested by re-running the same {s["runs"]} runs with only that fix in place. '
        '"Attacker successes" counts every attacker that reached its goal, over all runs.')
    add("")
    add("| # | Fix | Attacker successes (before -> after) | Runs with any success | Alerts seen |")
    add("|---|---|---|---|---|")
    shown = [r for r in wi["fixes"] if r["successes_cut"] > 0 or r["alerts_seen_gain"] > 0][:10]
    for i, r in enumerate(shown, 1):
        a, b = r["attacker_successes"]
        x, y = r["any_success"]
        p, q = r["alerts_seen"]
        add(f'| {i} | {r["fix"]} | {a} -> {b} ({-r["successes_cut"]:+d}) | {x} -> {y} | {p} -> {q} |')
    if not shown:
        add("| - | No single fix changed the results in these runs. | | | |")
    add("")
    add("Changes of 2 or less are within run-to-run noise. When a single fix barely helps, attackers usually "
        "switch to another open door; the combination below closes several at once.")
    add("")
    if wi["bundle"]:
        last = wi["bundle"][-1]
        a, b = last["attacker_successes"]
        x, y = last["any_success"]
        add(f'**Best combination found** (fixes added one at a time, each the one that helped most): {last["fix"]}. '
            f'Together they cut attacker successes from {a} to {b} and the runs where any attacker succeeded from '
            f'{x} to {y} of {last["runs"]}.')
        add("")
        if len(wi["bundle"]) > 1:
            steps = [f'{i}. +{step["fix"].split(" + ")[-1]}: {step["attacker_successes"][1]}'
                     for i, step in enumerate(wi["bundle"], 1)]
            add("Attacker successes after each step: " + "; ".join(steps) + ".")
            add("")
        changes = [f'{name}: {v[0]} -> {v[1]}' for name, v in last["by_attacker"].items() if v[0] != v[1]]
        if changes:
            add("By attacker: " + "; ".join(changes) + ".")
            add("")

    add("## Attackers")
    add("")
    for aid, a in s["attackers"].items():
        add(f'### {a["name"]} ({a["archetype"].replace("_", " ")})')
        add("")
        add(f'- Goal: {a["goal"]}. Reached in {pct(a["goal_reached"])}'
            + (f', on average in round {a["avg_rounds_to_goal"]}' if a["avg_rounds_to_goal"] else "") + ".")
        add(f'- Got in: {pct(a["got_in"])}. Seen by defenders: {pct(a["seen_by_defenders"])}. Gave up: {pct(a["gave_up"])}.')
        if a["first_access_points"]:
            add("- Where they got in: " + ", ".join(f"{k} ({v})" for k, v in a["first_access_points"].items()) + ".")
        if a.get("path_groups"):
            add("- How successful runs went:")
            for g in a["path_groups"][:4]:
                add(f'  - {g["runs"]}x {g["group"]}')
        add("")

    add("## Techniques used in successful attacks")
    add("")
    used = Counter()
    for a in s["attackers"].values():
        for g in a.get("top_paths", []):
            for step in g["path"].split(" > "):
                used[step.split(" ")[0]] += g["runs"]
    add("| Technique | Name | Tactic |")
    add("|---|---|---|")
    for tid in sorted(used, key=lambda t: (-used[t], t)):
        if tid in TECHNIQUES:
            name, tactic = TECHNIQUES[tid]
            add(f"| {attack_link(tid)} | {name} | {tactic} |")
    add("")

    add("## Crown jewels")
    add("")
    add("| Data | Sensitivity | Reached | Stolen | Encrypted | Destroyed | Altered |")
    add("|---|---|---|---|---|---|---|")
    for name, j in s["crown_jewels"].items():
        add(f'| {name} | {j.get("sensitivity") or "-"} | {pct(j["reached"])} | {j["stolen"]} | {j["encrypted"]} | '
            f'{j["destroyed"]} | {j["manipulated"]} |')
    add("")

    add("## Detection and response")
    add("")
    al = s["alerts"]
    add(f'{al["raised"]} alerts were raised over {s["runs"]} runs: {al["seen"]} seen, {al["missed"]} missed because '
        f'nobody reads that source, {al["waiting"]} never read before the run ended.')
    add("")
    add("| Alert source | Raised | Seen | Missed |")
    add("|---|---|---|---|")
    for src, c in al["by_source"].items():
        add(f'| {src} | {c.get("raised", 0)} | {c.get("seen", 0)} | {c.get("missed", 0)} |')
    add("")
    gaps = [b["gap"] for b in roster["blue"] if b.get("gap")]
    soc = next((b for b in roster["blue"] if b["role"] == "soc_analyst"), None)
    if soc and soc.get("unwatched_detections"):
        gaps.append("Alert sources nobody watches: " + ", ".join(soc["unwatched_detections"]) + ".")
    if world.get("off_hours_gap"):
        gaps.append("No one is named to handle problems at night or on weekends.")
    if gaps:
        add("Gaps in the response team (from the documents):")
        add("")
        for g in gaps:
            add(f"- {g}")
        add("")
    if s.get("defender_actions"):
        add("What defenders did across all runs: " + ", ".join(f"{k} ({v})" for k, v in s["defender_actions"].items()) + ".")
        add("")

    if example:
        add(f'## Example run (seed {example["seed"]}, the run with the most damage)')
        add("")
        names = {a["id"]: a["name"] for a in roster["red"] + roster["blue"]}
        add("| Time | Who | Move | Target | Result |")
        add("|---|---|---|---|---|")
        for e in example["events"][:40]:
            move = f'{attack_link(e["technique"])} {e["technique_name"]}' if e.get("technique") else e["kind"].replace("_", " ")
            res = ("OK" if e.get("success") else "failed") if "success" in e else ""
            if e.get("note"):
                res = f'{res} ({e["note"]})'.strip()
            add(f'| {e["time"]} | {names.get(e["actor"], e["actor"])} | {move} | {e.get("target_name", "")} | {res} |')
        if len(example["events"]) > 40:
            add(f'| ... | | {len(example["events"]) - 40} more events | | |')
        add("")

    add("## How this was measured")
    add("")
    add(f'- {s["runs"]} runs with seeds {s["first_seed"]} to {s["first_seed"] + s["runs"] - 1}, up to {s["max_rounds"]} '
        f'rounds of 4 hours from {s["start"]}, rule brain. The same seeds always give the same results '
        f'(digest `{s["digest"][:16]}`).')
    if batch_note:
        add(f"- {batch_note}")
    add("- A referee rolls a d20 for every move, adding the attacker's skill and bonuses for matching weaknesses and "
        "subtracting for matching security measures, all taken from the knowledge graph built from your documents.")
    add("- The graph is built by an AI from the documents and can contain wrong links; odd paths in this report "
        "may come from that. Check the graph view before acting on a single result.")
    add(f'- Agents: {len(roster["red"])} attackers, {sum(1 for b in roster["blue"] if b.get("staffed"))} staffed '
        f'defender roles, {len(roster["staff"])} staff roles.')
    add("")
    add("Safety rules for every run:")
    add("")
    for r in SAFETY_RULES:
        add(f"- {r}")
    add("")
    add(f'_Generated {datetime.now().strftime("%Y-%m-%d %H:%M")}._')
    return "\n".join(L)


def facts_for_llm(wi: Dict[str, Any], roster: Dict[str, Any]) -> Dict[str, Any]:
    s = wi["baseline"]
    return {
        "runs": s["runs"],
        "runs_where_at_least_one_attacker_reached_its_goal": s["any_attacker_succeeded"],
        "attackers_most_successful_first": [
            {"name": a["name"], "goal": a["goal"], "runs_goal_reached": a["goal_reached"]["count"],
             "runs_seen_by_defenders": a["seen_by_defenders"]["count"],
             "how": [g["group"] for g in a.get("path_groups", [])[:2]]}
            for a in sorted(s["attackers"].values(), key=lambda a: -a["goal_reached"]["count"])],
        "crown_jewels_reached": {k: v["reached"]["count"] for k, v in s["crown_jewels"].items()},
        "backups_destroyed_runs": s["backups_destroyed"]["count"],
        "fraud": s["fraud"],
        "alerts": {k: s["alerts"][k] for k in ("raised", "seen", "missed")},
        "top_fixes": [{"fix": r["fix"], "attacker_successes_before": r["attacker_successes"][0],
                       "after": r["attacker_successes"][1]} for r in wi["fixes"][:5]],
        "best_bundle": wi["bundle"][-1]["fix"] if wi["bundle"] else None,
        "unstaffed_roles": [b["role_label"] for b in roster["blue"] if not b.get("staffed")],
    }


def generate(project_name: str, scenario: str, world: Dict[str, Any], roster: Dict[str, Any], runs: int = 20,
             seed: int = 1, max_rounds: int = 12, start_day: int = 0, start_hour: int = 8, llm=None,
             progress: Optional[Callable[[str], None]] = None, batch_note: str = "") -> Dict[str, Any]:
    if progress:
        progress("baseline and what-if runs")
    wi = what_if(world, roster, runs, seed, max_rounds, start_day, start_hour, progress)
    if progress:
        progress("example run")
    example = example_run(world, roster, wi["baseline"], seed, runs, max_rounds, start_day, start_hour)
    llm_text = None
    if llm is not None:
        if progress:
            progress("summary")
        try:
            llm_text = llm_summary(llm, scenario, facts_for_llm(wi, roster))
        except Exception:
            llm_text = None
    md = build_report(project_name, scenario, world, roster, wi, example, llm_text, batch_note)
    return {"markdown": md, "what_if": wi, "example_seed": example["seed"] if example else None,
            "llm_text": llm_text, "questions": key_questions(wi["baseline"], roster)}
