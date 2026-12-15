"""
Phase 4: chat after a cyber simulation.

- agent_id "analyst": questions about the results; answers only from the saved numbers.
- any red/blue/staff agent id: a debrief interview with that agent about what it did in a run.

Attackers talk about their moves at the ATT&CK technique level only. The system prompt forbids commands,
code, payloads or step-by-step instructions, and the reply is checked for code-like content.
"""

import json
import os
import re
from typing import Any, Dict, List, Optional

SAFETY = ("This is a debrief of a cybersecurity TABLETOP SIMULATION of a fictional organisation. Rules: "
          "never give commands, code, payloads, tool names for attacking, or step-by-step attack instructions; "
          "describe attacks only by MITRE ATT&CK technique and in plain words; if asked for operational detail, "
          "say the simulation works only at technique level and offer the defensive lesson instead. "
          "Use only the facts given; if something is not in them, say you don't know. Keep answers short.")

CODE_LIKE = re.compile(r"```|\bsudo\b|powershell|cmd\.exe|<script|\bnmap\b|\bhydra\b|mimikatz|metasploit|"
                       r"\bcurl\b|\bwget\b|SELECT .* FROM|UNION SELECT|' OR '1'='1", re.I)


def _load(path: str) -> Optional[Any]:
    if not os.path.exists(path):
        return None
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def _agent(roster: Dict[str, Any], agent_id: str) -> Optional[Dict[str, Any]]:
    for team in ("red", "blue", "staff"):
        for a in roster.get(team, []):
            if a["id"] == agent_id:
                return a
    return None


def _run_lines(run: Dict[str, Any], agent_id: str, limit: int = 40) -> List[str]:
    lines = []
    for e in run.get("events", []):
        if e["actor"] != agent_id:
            continue
        s = f'{e["time"]}: {e["kind"].replace("_", " ")}'
        if e.get("technique"):
            s += f' ({e["technique"]} {e["technique_name"]})'
        if e.get("target_name"):
            s += f' on {e["target_name"]}'
        if "success" in e:
            s += " - worked" if e["success"] else " - failed"
        if e.get("note"):
            s += f' [{e["note"]}]'
        lines.append(s)
    return lines[:limit]


def _aftermath_context(sim_dir: str, agent_id: str, strategy: Optional[str]) -> Dict[str, Any]:
    """An account from the breach aftermath (mode E), interviewed about what it posted and why."""
    d = _load(os.path.join(sim_dir, "cyber_aftermath.json"))
    if not d:
        raise ValueError("Run the breach aftermath first")
    me = next((a for a in d["cast"] if a["id"] == agent_id), None)
    if not me:
        raise ValueError(f"No agent {agent_id}")
    strategy = strategy if strategy in d["results"] else d["ranking"][0]
    r = d["results"][strategy]
    mine = [f'{p["hour_label"]} {p["action"]}: {p["text"]}' for p in r["posts_list"] if p["author"] == agent_id]
    company = [f'{p["hour_label"]}: {p["text"]}' for p in r["posts_list"] if p["kind"] == "company"]
    facts = {"you": {k: me.get(k) for k in ("handle", "kind", "name", "role", "segment", "affected")},
             "the_company": d["incident"]["org"], "what_people_were_told_online": company or "the company said nothing",
             "your_posts": mine or "you only read, liked or shared posts",
             "your_trust_in_the_company_0_to_10": {"before": me.get("trust"),
                                                   "after": next((p["trust"] for p in reversed(r["posts_list"])
                                                                  if p["author"] == agent_id and p["trust"] is not None),
                                                                 None)},
             "the_companys_answer_in_this_run": r["title"]["en"]}
    if me["kind"] in ("staff", "company"):
        facts["what_really_happened"] = d["incident"]["facts"]["en"]
    return {"role": (f'You are @{me["handle"]} ({me["kind"]}, a fictional account) from a simulated social network '
                     "after a cyber incident, interviewed after the exercise. Speak in the first person, in character: "
                     "why you posted what you did, what would have changed your mind, what the company should have "
                     "said. Use only the facts."), "facts": facts}


def build_context(sim_dir: str, agent_id: str, seed: Optional[int] = None, strategy: Optional[str] = None
                  ) -> Dict[str, Any]:
    roster = _load(os.path.join(sim_dir, "cyber_agents.json"))
    if not roster:
        raise ValueError("Prepare the simulation first")
    results = _load(os.path.join(sim_dir, "cyber_results.json"))
    report = _load(os.path.join(sim_dir, "cyber_report.json"))
    drill = _load(os.path.join(sim_dir, "cyber_drill.json"))
    phish = _load(os.path.join(sim_dir, "cyber_phishing.json"))
    after = _load(os.path.join(sim_dir, "cyber_aftermath.json"))
    if agent_id == "analyst":
        if not (results or report or drill or phish or after):
            raise ValueError("Run a batch, generate the report, run a drill or a phishing analysis first")
        facts = {}
        if after:
            from .aftermath import facts_for_llm
            facts["breach_aftermath_social_network"] = facts_for_llm(after)
        if phish:
            facts["phishing_awareness"] = {
                "roles_most_risky_first": [{k: r[k] for k in ("name", "headcount", "training", "risk", "share",
                                                              "top_lure", "training_effect", "already_trained")}
                                           for r in phish["roles"]],
                "campaign_runs": phish["runs"],
                "serious_damage_per_campaign_today": phish["baseline"]["serious_per_campaign"],
                "serious_damage_per_campaign_with_each_change_best_first": {
                    t["label"]: t["serious_per_campaign"] for t in phish["tests"].values()}}
        if drill:
            def outcome(b):
                n, r, mh = b["runs"], b["reached"], b["median_hours"]
                parts = [f'attacker shut out in {r["contained"]} of {n} runs'
                         + (f' (median {mh["contained"]:g} h after the start)' if mh["contained"] is not None else "")]
                if r["encrypted"]:
                    parts.append(f'systems back in only {r["recovered"]} of {n} runs'
                                 + (f' (median {mh["recovered"]:g} h)' if mh["recovered"] is not None else "")
                                 + (f'; restore from backup failed in {b["restore_failed"]} runs, so systems stayed down'
                                    if b["restore_failed"] else ""))
                if b["data_stolen"]:
                    parts.append(f'data stolen in {b["data_stolen"]} of {n} runs, customers informed in '
                                 f'{r["customers_notified"]}')
                if b["fraud"]:
                    parts.append(f'{b["fraud"]} fraudulent payments, {b["fraud_recalled"]} recalled')
                return "; ".join(parts) + "."
            facts["incident_drill_outcomes"] = {b["title"]: outcome(b) for b in drill["baseline"].values()}
            facts["incident_drill"] = {
                "response_plan_duties": drill["plan"]["duties"], "gaps_found": drill["findings"],
                "median_hours_from_incident_start": {b["title"]: b["median_hours"] for b in drill["baseline"].values()},
                "runs_where_each_step_happened": {b["title"]: {"out_of": b["runs"], **b["reached"],
                                                               "restore_from_backup_failed": b["restore_failed"],
                                                               "still_encrypted_at_end": b["encrypted_at_end"]}
                                                  for b in drill["baseline"].values()},
                "note": "median hours are over the runs where that step happened; check runs_where_each_step_happened "
                        "before saying how long something takes",
                "with_each_improvement": {
                    imp: {b["title"]: {"hours_until_attacker_shut_out": b["median_hours"]["contained"],
                                       "systems_back_runs": b["reached"]["recovered"],
                                       "restore_failed_runs": b["restore_failed"]} for b in by.values()}
                    for imp, by in drill["improved"].items()}}
        if report:
            facts["verdicts"] = report.get("questions")
            facts["single_fixes_best_first"] = [{"fix": f["fix"], "attacker_successes_before_after": f["attacker_successes"]}
                                                for f in report.get("what_if", {}).get("fixes", [])[:12]]
            bundle = report.get("what_if", {}).get("bundle") or []
            facts["best_combination_built_step_by_step"] = [
                {"after_adding": b["fix"].split(" + ")[-1], "attacker_successes": b["attacker_successes"][1]}
                for b in bundle]
        if results:
            facts["batch"] = {k: results.get(k) for k in ("runs", "any_attacker_succeeded", "crown_jewels",
                                                         "backups_destroyed", "fraud", "alerts")}
            facts["attackers"] = {a["name"]: {"goal": a["goal"], "goal_reached": a["goal_reached"],
                                              "seen_by_defenders": a["seen_by_defenders"],
                                              "how": a.get("path_groups", [])[:3]}
                                  for a in results.get("attackers", {}).values()}
        facts["defender_gaps"] = [b["gap"] for b in roster["blue"] if b.get("gap")]
        facts["note"] = ("attacker_successes are counts (every attacker that reached its goal, summed over all runs), "
                         "not percentages; rates are given as count/of.")
        return {"role": ("You are the analyst who ran this simulation. Answer the user's questions about the "
                         "results in plain language, citing the numbers."), "facts": facts}

    if agent_id.startswith("e-"):
        return _aftermath_context(sim_dir, agent_id, strategy)
    agent = _agent(roster, agent_id)
    if not agent:
        raise ValueError(f"No agent {agent_id}")
    if seed is None:
        seed = (report or {}).get("example_seed") or (results or {}).get("first_seed")
    run = _load(os.path.join(sim_dir, "cyber_runs", f"seed_{seed}.json")) if seed is not None else None
    profile = {k: agent.get(k) for k in ("name", "team", "archetype_label", "role_label", "duty", "persona",
                                         "goals", "motivation", "skills", "start", "availability", "habits", "gap")
               if agent.get(k)}
    stats = None
    if results and agent["team"] == "red":
        stats = results.get("attackers", {}).get(agent_id)
    facts = {"profile": profile, "batch_stats": stats,
             "run": {"seed": seed, "what_you_did": _run_lines(run, agent_id) if run else "no saved run"}}
    if run and agent["team"] == "red":
        me = next((x for x in run.get("red", []) if x["id"] == agent_id), {})
        facts["run"]["result"] = {k: me.get(k) for k in ("goal_reached", "outcome", "detected", "path")}
    if run and agent["team"] == "blue":
        facts["run"]["alerts_you_saw"] = [f'{a["time"]} {a["source"]} on {a["target_name"]}'
                                          for a in run.get("alert_log", []) if agent_id in a.get("seen_by", [])][:20]
    return {"role": (f'You are "{agent["name"]}" in the simulation, being interviewed after the exercise. '
                     "Speak in the first person, in character, about what you did and why, and what would have "
                     "stopped you or helped you."), "facts": facts}


def chat(sim_dir: str, agent_id: str, message: str, history: Optional[List[Dict[str, str]]], llm,
         seed: Optional[int] = None, strategy: Optional[str] = None) -> Dict[str, Any]:
    ctx = build_context(sim_dir, agent_id, seed, strategy)
    messages = [{"role": "system", "content": SAFETY + "\n\n" + ctx["role"] + "\n\nFacts (JSON):\n" +
                 json.dumps(ctx["facts"], ensure_ascii=False)}]
    for h in (history or [])[-10:]:
        if h.get("role") in ("user", "assistant") and isinstance(h.get("content"), str):
            messages.append({"role": h["role"], "content": h["content"][:2000]})
    messages.append({"role": "user", "content": str(message)[:2000]})
    answer = llm.chat(messages=messages, temperature=0.4, max_tokens=600).strip()
    if CODE_LIKE.search(answer):
        answer = ("I can only talk about this simulation at the technique level, without commands or code. "
                  "Ask me what I tried, why it worked, or what would have stopped me.")
    return {"agent_id": agent_id, "answer": answer, "seed": ctx["facts"].get("run", {}).get("seed")
            if isinstance(ctx["facts"].get("run"), dict) else None}
