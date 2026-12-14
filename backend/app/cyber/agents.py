"""
Phase 2: the cyber simulation's agents, built from the world model (cyber/world.py).

Teams
- red:     attackers, one per threat actor named in the documents (or two defaults);
           archetypes: opportunist, ransomware crew, malicious insider, targeted group.
- blue:    defender roles (SOC analyst, sysadmin, developer, incident lead, approver),
           each filled by a person/role from the documents, or marked unstaffed.
- staff:   every person/role, with habits used by the phishing mode (C).
- referee: one neutral agent; it decides results with seeded dice (Phase 3).

The numbers come from fixed archetypes adjusted by what the graph says, so the roster is
repeatable. An optional LLM pass only adds a short persona and picks goals, first targets
and techniques from the allowed lists; anything outside those lists is discarded.
"""

import json
import logging
import re
from concurrent.futures import ThreadPoolExecutor
from typing import Any, Callable, Dict, List, Optional

from .attack import DEFENSE_ACTIONS, TECHNIQUES, technique
from .world import merge_key, names, neighbourhood_facts

logger = logging.getLogger("mirofish.cyber.agents")

SKILL_KEYS = ("recon", "initial_access", "credential_access", "lateral_movement", "evasion", "impact")

RED_ARCHETYPES: Dict[str, Dict[str, Any]] = {
    "opportunist": {
        "label": "Opportunist",
        "description": "Automated, low-effort attacks on whatever is exposed; moves on quickly.",
        "skills": {"recon": 3, "initial_access": 2, "credential_access": 3, "lateral_movement": 1, "evasion": 1, "impact": 2},
        "patience": 2, "noise_tolerance": 5,
        "goals": ["Get any foothold that pays", "Steal money or data that can be sold"],
        "techniques": ["T1595", "T1110.003", "T1078.001", "T1133", "T1190", "T1566.002", "T1657"],
        "keywords": ["opportunist", "bot", "script", "scanner", "criminal", "web shop attacker", "automated"],
    },
    "fraudster": {
        "label": "Payment fraudster",
        "description": "Business email compromise and fake invoices; targets the people who pay.",
        "skills": {"recon": 3, "initial_access": 3, "credential_access": 2, "lateral_movement": 1, "evasion": 2, "impact": 3},
        "patience": 3, "noise_tolerance": 2,
        "goals": ["Get a payment sent to an account they control"],
        "techniques": ["T1589", "T1598", "T1566.002", "T1078", "T1114", "T1534", "T1657"],
        "keywords": ["invoice", "scam", "fraud", "bec", "business email", "payment"],
    },
    "ransomware_crew": {
        "label": "Ransomware crew",
        "description": "Organised crew: break in, spread, steal data, wipe backups, encrypt, demand payment.",
        "skills": {"recon": 3, "initial_access": 4, "credential_access": 4, "lateral_movement": 4, "evasion": 3, "impact": 5},
        "patience": 4, "noise_tolerance": 3,
        "goals": ["Encrypt the systems the business needs", "Destroy or encrypt backups", "Steal data for extortion"],
        "techniques": ["T1133", "T1078", "T1110.003", "T1003", "T1046", "T1021.001", "T1490", "T1567", "T1486"],
        "keywords": ["ransomware", "extortion", "encrypt", "crew"],
    },
    "insider": {
        "label": "Malicious insider",
        "description": "Current or former staff with knowledge of passwords and systems; avoids noise.",
        "skills": {"recon": 4, "initial_access": 3, "credential_access": 2, "lateral_movement": 2, "evasion": 2, "impact": 3},
        "patience": 3, "noise_tolerance": 1,
        "goals": ["Take or damage data", "Hurt the business without being caught"],
        "techniques": ["T1078", "T1133", "T1213", "T1005", "T1039", "T1565", "T1485"],
        "keywords": ["insider", "former employee", "ex-employee", "disgruntled", "employee", "staff member"],
    },
    "targeted_group": {
        "label": "Targeted group",
        "description": "Skilled, patient and quiet; studies the target and uses trusted paths.",
        "skills": {"recon": 5, "initial_access": 4, "credential_access": 4, "lateral_movement": 4, "evasion": 5, "impact": 3},
        "patience": 5, "noise_tolerance": 1,
        "goals": ["Get long-term access", "Steal specific data"],
        "techniques": ["T1598", "T1566.001", "T1199", "T1190", "T1078", "T1003", "T1114", "T1041"],
        "keywords": ["competitor", "espionage", "apt", "state", "targeted", "nation"],
    },
}

DEFAULT_RED = ["opportunist", "ransomware_crew"]

DEFENSE_SKILLS = ("detect", "triage", "contain", "recover", "communicate")

BLUE_ROLES: Dict[str, Dict[str, Any]] = {
    "soc_analyst": {
        "label": "Security analyst",
        "duty": "Watches alerts and logs and raises the alarm.",
        "skills": {"detect": 4, "triage": 4, "contain": 2, "recover": 1, "communicate": 3},
        "actions": ["review_alerts", "investigate", "escalate", "disable_account"],
        "keywords": ["security analyst", "soc", "security team", "monitoring", "security officer"],
    },
    "sysadmin": {
        "label": "System administrator",
        "duty": "Runs the devices, network and accounts; can isolate, patch and restore.",
        "skills": {"detect": 2, "triage": 3, "contain": 4, "recover": 4, "communicate": 2},
        "actions": ["review_alerts", "investigate", "isolate_host", "disable_account", "block_access",
                    "reset_credentials", "patch_or_update", "enable_mfa", "restore_from_backup"],
        "keywords": ["it", "it contractor", "sysadmin", "system admin", "administrator", "technician",
                     "systems", "msp", "network admin", "helpdesk"],
    },
    "developer": {
        "label": "Web developer",
        "duty": "Maintains the web applications; can patch or take them offline.",
        "skills": {"detect": 2, "triage": 3, "contain": 3, "recover": 3, "communicate": 2},
        "actions": ["investigate", "patch_or_update", "block_access", "reset_credentials", "restore_from_backup"],
        "keywords": ["developer", "programmer", "web agency", "webmaster", "web designer"],
    },
    "incident_lead": {
        "label": "Incident lead",
        "duty": "Coordinates the response and decides what to do first.",
        "skills": {"detect": 1, "triage": 3, "contain": 2, "recover": 2, "communicate": 4},
        "actions": ["investigate", "escalate", "warn_staff", "contact_bank", "approve_change"],
        "keywords": ["incident", "security lead", "ciso", "crisis"],
    },
    "approver": {
        "label": "Owner / approver",
        "duty": "Approves disruptive fixes and spending; talks to the bank and customers.",
        "skills": {"detect": 1, "triage": 1, "contain": 1, "recover": 1, "communicate": 4},
        "actions": ["approve_change", "contact_bank", "warn_staff", "escalate"],
        "keywords": ["owner", "director", "ceo", "general manager", "managing", "gerente", "dueño", "propietario"],
    },
}

# Fallbacks when no person matches a role: (role, role whose holder takes it over).
BLUE_FALLBACKS = {"incident_lead": "approver", "developer": "sysadmin"}

TRAINING_LEVELS = {"none": 0, "basic": 1, "regular": 2, "advanced": 3}

CLICK_RISK_BY_TRAINING = {0: 0.35, 1: 0.25, 2: 0.15, 3: 0.08}
REPORT_RATE_BY_TRAINING = {0: 0.10, 1: 0.25, 2: 0.45, 3: 0.65}

# First moves must be opening steps: recon, getting in, or guessing passwords.
OPENING_TACTICS = ("reconnaissance", "initial-access", "credential-access")
# Phishing targets a person, or the email service it arrives through.
PHISHING_TECHNIQUES = ("T1566", "T1566.001", "T1566.002")
# Reconnaissance may look at people or at systems.
RECON_TECHNIQUES = ("T1598", "T1589", "T1595")

ENRICH_SYSTEM_PROMPT = """You help build agents for a cybersecurity TABLETOP SIMULATION of a fictional organisation.
Rules you must follow:
- This is a simulation only. Never write exploit code, commands, payloads, malware or step-by-step attack instructions.
- Describe attacks only by MITRE ATT&CK technique ID from the allowed list you are given.
- Pick targets only from the names you are given; never invent systems, people or companies.
- People are roles, not real individuals. Do not add personal details.
Answer with JSON only."""


def _clamp(value: float, low: float, high: float) -> float:
    return max(low, min(high, value))


def _level(text: Any, table: Dict[str, int], default: int) -> int:
    t = str(text or "").strip().lower()
    for word, value in table.items():
        if word in t:
            return value
    return default


def _entity_text(ent: Dict[str, Any]) -> str:
    vals = [ent["name"], ent.get("summary", "")] + ent.get("aliases", [])
    vals += [str(v) for v in ent.get("attributes", {}).values() if v]
    return " " + " ".join(vals).lower() + " "


def _hits(text: str, keywords: List[str]) -> int:
    return sum(1 for kw in keywords if re.search(r"(?<!\w)" + re.escape(kw.strip()) + r"(?!\w)", text))


def _best_match(text: str, table: Dict[str, Dict[str, Any]], default: Optional[str]) -> Optional[str]:
    best, best_hits = default, 0
    for key, spec in table.items():
        hits = _hits(text, spec["keywords"])
        if hits > best_hits:
            best, best_hits = key, hits
    return best


# ---------------------------------------------------------------- red team

def _red_agent(idx: int, archetype: str, world: Dict[str, Any], actor: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    spec = RED_ARCHETYPES[archetype]
    skills = dict(spec["skills"])
    motivation = ""
    if actor:
        attrs = actor.get("attributes", {})
        motivation = str(attrs.get("motivation") or "")
        shift = {"low": -1, "medium": 0, "high": 1, "very high": 2}.get(str(attrs.get("skill", "")).lower(), 0)
        if shift:
            skills = {k: int(_clamp(v + shift, 1, 5)) for k, v in skills.items()}

    ents = world["entities"]
    targets = world["targets_of"].get(actor["uuid"], []) if actor else []
    if not targets:
        targets = world["crown_jewels"][:4]

    start = {"position": "outside", "known_accounts": []}
    if archetype == "insider":
        start["position"] = "outside_with_knowledge"
        shared = [u for u in world["by_type"].get("Account", [])
                  if str(ents[u]["attributes"].get("shared", "")).lower() in ("yes", "true")]
        # Weaknesses that say an ex-employee knows a password point at those accounts too.
        for w in world["by_type"].get("Weakness", []):
            if re.search(r"former|ex-|disgruntled", _entity_text(ents[w])):
                for link in world["links"]:
                    if link["target"] == w and link["type"] == "HAS_WEAKNESS" and ents[link["source"]]["type"] == "Account":
                        shared.append(link["source"])
        start["known_accounts"] = names(world, sorted(set(shared), key=lambda u: ents[u]["name"]))

    return {
        "id": f"red-{idx}",
        "team": "red",
        "archetype": archetype,
        "archetype_label": spec["label"],
        "name": actor["name"] if actor else f'{spec["label"]} (default)',
        "source_entity": actor["uuid"] if actor else None,
        "from_documents": bool(actor),
        "description": spec["description"],
        "motivation": motivation,
        "skills": skills,
        "patience": spec["patience"],
        "noise_tolerance": spec["noise_tolerance"],
        "goals": list(spec["goals"]),
        "techniques": [technique(t) for t in spec["techniques"]],
        "targets": names(world, targets),
        "start": start,
        "entry_options": names(world, world["entry_points"]),
        "persona": "",
    }


def build_red_team(world: Dict[str, Any]) -> List[Dict[str, Any]]:
    ents = world["entities"]
    actors = [ents[u] for u in world["by_type"].get("ThreatActor", [])]
    team = []
    for actor in sorted(actors, key=lambda a: a["name"]):
        text = _entity_text(actor)
        archetype = _best_match(text, RED_ARCHETYPES, "opportunist")
        team.append(_red_agent(len(team) + 1, archetype, world, actor))
    if not team:
        for archetype in DEFAULT_RED:
            team.append(_red_agent(len(team) + 1, archetype, world, None))
    return team


# ---------------------------------------------------------------- people

def _people(world: Dict[str, Any]) -> List[Dict[str, Any]]:
    ents = world["entities"]
    return sorted((ents[u] for u in world["by_type"].get("Person", [])), key=lambda e: e["name"])


def _training(person: Dict[str, Any]) -> Optional[int]:
    raw = person.get("attributes", {}).get("security_training")
    if raw in (None, ""):
        return None
    return _level(raw, TRAINING_LEVELS, 1)


def _availability(person: Dict[str, Any], world: Dict[str, Any]) -> Dict[str, Any]:
    text = _entity_text(person)
    ents = world["entities"]
    own_weak = " ".join(_entity_text(ents[w]) for w in world["weaknesses_of"].get(person["uuid"], []))
    external = bool(re.search(r"contractor|vendor|consultant|external|outsourc|msp|agency", text))
    delay = 1
    hours = "business_hours"
    if external:
        delay = 2
        hours = "visits_and_calls"
    if re.search(r"no contract|no sla|response time|monthly", own_weak + text):
        delay += 1
    return {"hours": hours, "external": external, "response_delay_rounds": delay,
            "off_hours_cover": not world.get("off_hours_gap", False)}


# ---------------------------------------------------------------- blue team

def build_blue_team(world: Dict[str, Any]) -> List[Dict[str, Any]]:
    people = _people(world)
    ents = world["entities"]
    holders: Dict[str, Optional[Dict[str, Any]]] = {}
    how: Dict[str, str] = {}
    for role, spec in BLUE_ROLES.items():
        best, best_hits = None, 0
        for person in people:
            text = _entity_text(person)
            hits = _hits(text, spec["keywords"])
            if hits > best_hits:
                best, best_hits = person, hits
        holders[role] = best
        how[role] = "matched" if best else "none"
    for role, fallback in BLUE_FALLBACKS.items():
        if not holders[role] and holders.get(fallback):
            holders[role] = holders[fallback]
            how[role] = f"fallback:{fallback}"

    team = []
    for role, spec in BLUE_ROLES.items():
        person = holders[role]
        agent = {
            "id": f"blue-{len(team) + 1}",
            "team": "blue",
            "role": role,
            "role_label": spec["label"],
            "duty": spec["duty"],
            "staffed": bool(person),
            "assignment": how[role],
            "name": person["name"] if person else f'Nobody ({spec["label"]})',
            "source_entity": person["uuid"] if person else None,
            "actions": [{"id": a, "description": DEFENSE_ACTIONS[a][0]} for a in spec["actions"]],
            "persona": "",
        }
        if not person:
            agent.update({
                "skills": {k: 0 for k in DEFENSE_SKILLS},
                "availability": {"hours": "none", "external": False, "response_delay_rounds": None,
                                 "off_hours_cover": False},
                "watches": [], "can_act_on": [],
                "gap": f'No one in the documents does the {spec["label"].lower()} job: {spec["duty"].lower()}',
            })
        else:
            train = _training(person)
            shift = {0: -1, 1: 0, 2: 1, 3: 1}.get(train, 0)
            skills = {k: int(_clamp(v + shift, 1, 5)) for k, v in spec["skills"].items()}
            if how[role].startswith("fallback"):
                skills = {k: max(1, v - 1) for k, v in skills.items()}
            watches = [d for d, who in world["watchers_of"].items() if person["uuid"] in who]
            agent.update({
                "skills": skills,
                "security_training": person["attributes"].get("security_training"),
                "availability": _availability(person, world),
                "watches": names(world, watches),
                "can_act_on": names(world, world["access_of"].get(person["uuid"], [])),
                "gap": "" if how[role] == "matched" else
                       f'No dedicated {spec["label"].lower()}; {person["name"]} covers it on top of other work',
            })
        team.append(agent)

    # Detection sources nobody watches: worth flagging for the report.
    watched = {d for d, who in world["watchers_of"].items() if who}
    unwatched = [d for d in world["by_type"].get("Detection", []) if d not in watched]
    soc = next(a for a in team if a["role"] == "soc_analyst")
    if not soc["staffed"]:
        soc["unwatched_detections"] = names(world, unwatched)
    return team


# ---------------------------------------------------------------- staff (mode C)

def build_staff(world: Dict[str, Any]) -> List[Dict[str, Any]]:
    ents = world["entities"]
    staff = []
    for person in _people(world):
        text = _entity_text(person)
        train = _training(person)
        level = 1 if train is None else train
        access = world["access_of"].get(person["uuid"], [])
        access_text = " ".join(_entity_text(ents[u]) for u in access)
        handles_money = bool(re.search(r"accountant|accounting|payroll|finance|bookkeep|treasur|owner|contador", text))
        frontline = bool(re.search(r"cashier|clerk|reception|sales|warehouse|cajer", text))
        workload = "high" if frontline else ("medium" if handles_money else "normal")
        click = CLICK_RISK_BY_TRAINING[level] + (0.05 if workload == "high" else 0.0)
        staff.append({
            "id": f"staff-{len(staff) + 1}",
            "team": "staff",
            "name": person["name"],
            "source_entity": person["uuid"],
            "security_training": person["attributes"].get("security_training") or "unknown",
            "habits": {
                "click_risk": round(_clamp(click, 0.02, 0.6), 2),
                "report_rate": REPORT_RATE_BY_TRAINING[level],
                "workload": workload,
                "reads_email": "email" in access_text or handles_money,
                "handles_payments": handles_money,
                "admin_access": any(str(ents[u]["attributes"].get("privilege", "")).lower() in ("admin", "owner")
                                    for u in access),
            },
            "uses": names(world, access),
            "persona": "",
        })
    return staff


# ---------------------------------------------------------------- referee

def build_referee(seed: int) -> Dict[str, Any]:
    return {
        "id": "referee",
        "team": "referee",
        "name": "Referee",
        "seed": seed,
        "description": ("Neutral judge. For each attacker step it checks the target's weaknesses, controls and "
                        "detections in the model, compares them with the attacker's skill, and rolls seeded dice. "
                        "Same seed, same results."),
        "dice": "d20",
    }


# ---------------------------------------------------------------- LLM enrichment

def _opening_options(agent: Dict[str, Any], world: Dict[str, Any]) -> Dict[str, List[str]]:
    """What a first move may use: opening techniques, systems reachable from outside
    (plus accounts an insider already knows), and people for phishing."""
    preferred = [t["id"] for t in agent["techniques"] if t["tactic"] in OPENING_TACTICS]
    others = sorted(t for t, (_, tactic) in TECHNIQUES.items() if tactic in OPENING_TACTICS and t not in preferred)
    systems = list(agent["entry_options"]) + [a for a in agent["start"].get("known_accounts", [])
                                              if a not in agent["entry_options"]]
    people = names(world, world["by_type"].get("Person", []))
    return {"techniques": preferred + others, "systems": systems, "people": people}


def _red_prompt(agent: Dict[str, Any], world: Dict[str, Any]) -> str:
    facts = []
    if agent.get("source_entity"):
        facts = neighbourhood_facts(world, agent["source_entity"])
    opts = _opening_options(agent, world)
    return json.dumps({
        "task": ("Write a short persona (2-3 sentences, no real names) for this attacker in the simulation, "
                 "keep or refine its goals, and choose up to 3 FIRST moves: the opening steps this attacker would "
                 "try from outside the organisation. Phishing (" + ", ".join(PHISHING_TECHNIQUES) +
                 ") targets a person from allowed_people or an email service; reconnaissance (" +
                 ", ".join(RECON_TECHNIQUES) + ") may target a person or a system; every other technique "
                 "targets a system from allowed_systems."),
        "agent": {k: agent[k] for k in ("name", "archetype_label", "description", "motivation", "skills", "goals", "start")},
        "facts_from_documents": facts,
        "allowed_technique_ids": opts["techniques"],
        "allowed_systems": opts["systems"],
        "allowed_people": opts["people"],
        "answer_format": {"persona": "string", "goals": ["string"],
                          "first_moves": [{"technique_id": "T....", "target": "a name from the allowed lists",
                                           "why": "short"}]},
    }, ensure_ascii=False)


def _person_prompt(agent: Dict[str, Any], world: Dict[str, Any]) -> str:
    facts = neighbourhood_facts(world, agent["source_entity"]) if agent.get("source_entity") else []
    keep = {k: agent.get(k) for k in ("name", "role_label", "duty", "skills", "availability", "habits", "security_training")}
    return json.dumps({
        "task": ("Write a short persona (2-3 sentences) for this role in the simulation: how they work day to day "
                 "and how they would react to a security problem. Base it only on the facts; do not quote the "
                 "numbers. Roles only, no names."),
        "agent": {k: v for k, v in keep.items() if v is not None},
        "facts_from_documents": facts,
        "answer_format": {"persona": "string"},
    }, ensure_ascii=False)


def _apply_red(agent: Dict[str, Any], data: Dict[str, Any], world: Dict[str, Any]) -> None:
    opts = _opening_options(agent, world)
    systems = {merge_key(t): t for t in opts["systems"]}
    people = {merge_key(t): t for t in opts["people"]}
    moves, seen = [], set()
    for move in data.get("first_moves") or []:
        if not isinstance(move, dict):
            continue
        tid = str(move.get("technique_id", "")).strip().upper()
        key = merge_key(str(move.get("target", "")))
        target = systems.get(key)
        if tid in PHISHING_TECHNIQUES:
            target = people.get(key) or (target if target and "mail" in key else None)
        elif tid in RECON_TECHNIQUES:
            target = target or people.get(key)
        if tid in opts["techniques"] and target and (tid, target) not in seen:
            seen.add((tid, target))
            moves.append({**technique(tid), "target": target, "why": str(move.get("why", ""))[:200]})
    agent["first_moves"] = moves[:3]
    goals = [str(g)[:160] for g in (data.get("goals") or []) if isinstance(g, str) and g.strip()]
    if goals:
        agent["goals"] = goals[:4]


def _clean_persona(text: Any) -> str:
    text = str(text or "").strip()
    # Drop anything that looks like code or commands; personas are prose only.
    if re.search(r"```|\$ |\bsudo\b|powershell|cmd\.exe|<script|import |SELECT .* FROM", text, re.I):
        return ""
    return text[:600]


def enrich_with_llm(roster: Dict[str, Any], world: Dict[str, Any], llm_client,
                    progress: Optional[Callable[[int, int, str], None]] = None,
                    workers: int = 4) -> int:
    """Add personas (and red first moves) in place. Returns how many agents were enriched."""
    jobs = [a for a in roster["red"]] + [a for a in roster["blue"] if a["staffed"]] + roster["staff"]
    done = {"n": 0, "ok": 0}

    def work(agent):
        prompt = _red_prompt(agent, world) if agent["team"] == "red" else _person_prompt(agent, world)
        try:
            data = llm_client.chat_json(
                messages=[{"role": "system", "content": ENRICH_SYSTEM_PROMPT},
                          {"role": "user", "content": prompt}],
                temperature=0.4, max_tokens=700)
            agent["persona"] = _clean_persona(data.get("persona"))
            if agent["team"] == "red":
                _apply_red(agent, data, world)
            done["ok"] += 1
        except Exception as exc:  # keep the rule-based agent
            logger.warning(f"Persona for {agent['id']} failed: {exc}")
        done["n"] += 1
        if progress:
            progress(done["n"], len(jobs), agent["name"])

    with ThreadPoolExecutor(max_workers=max(1, workers)) as pool:
        list(pool.map(work, jobs))
    return done["ok"]


# ---------------------------------------------------------------- roster

def build_roster(world: Dict[str, Any], seed: int = 1, llm_client=None,
                 progress: Optional[Callable[[int, int, str], None]] = None) -> Dict[str, Any]:
    roster = {
        "red": build_red_team(world),
        "blue": build_blue_team(world),
        "staff": build_staff(world),
        "referee": build_referee(seed),
    }
    roster["enriched"] = enrich_with_llm(roster, world, llm_client, progress) if llm_client else 0
    return roster


def roster_agents(roster: Dict[str, Any]) -> List[Dict[str, Any]]:
    """All agents as one flat list (red, blue, staff, referee)."""
    return roster["red"] + roster["blue"] + roster["staff"] + [roster["referee"]]


def roster_summary(roster: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "red": [f'{a["name"]} [{a["archetype_label"]}]' for a in roster["red"]],
        "blue": [f'{a["role_label"]}: {a["name"]}' + ("" if a["staffed"] else " (gap)") for a in roster["blue"]],
        "staff": [a["name"] for a in roster["staff"]],
        "gaps": [a["gap"] for a in roster["blue"] if a.get("gap")],
        "enriched": roster.get("enriched", 0),
    }

