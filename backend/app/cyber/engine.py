"""
Phase 3: the turn-based round engine for cyber mode A (attack/defense simulation).

One run:
  each round (4 hours of simulated time)
    1. every active red agent picks one legal move (an ATT&CK technique against something in the model);
    2. the referee rolls a seeded d20 + skill + modifiers from the target's weaknesses and controls;
    3. detection sources roll to raise alerts; an alert is only seen if a staffed, available defender
       watches that source (otherwise it is recorded as missed);
    4. every available blue agent acts on the alerts it has seen (investigate, contain, reset, patch, restore...).
  The run ends when every attacker reached its goal or gave up, or at max_rounds.

Everything happens on the model built from the documents. Moves are named by technique only; the engine
never produces commands, code or payloads. Same world + roster + seed = same run (rule brain).
"""

import hashlib
import json
import random
import re
from typing import Any, Callable, Dict, List, Optional, Set, Tuple

from .attack import TECHNIQUES

DC = 14                      # referee's target number for d20 + skill + modifiers
ROUND_HOURS = 4
WEAKNESS_BONUS = 4           # per matching weakness, at most two count
NO_WEAKNESS_PENALTY = -4     # breaking in / stealing passwords with no known weakness to use is hard
MFA_PENALTY = 8              # password attacks and stolen passwords against multi-factor sign-in
WEAKNESS_DRIVEN = {"T1190", "T1110", "T1078.001", "T1133", "T1003", "T1490", "T1657"}
CONTROL_PENALTY = 4          # per matching control (halved if the control itself has a weakness)

# Keywords in a weakness (name, details, or the target's attributes) that help a technique family.
HELPS: Dict[str, List[str]] = {
    "T1190": ["injection", "plugin", "outdated", "unpatched", "vulnerab", "cve", "end of life", "unsupported",
              "no longer", "exploit"],
    "T1133": ["rdp", "remote desktop", "open to internet", "port forward", "teamviewer", "vpn", "remote access"],
    "T1110": ["no mfa", "mfa: no", "weak password", "factory", "default", "not changed", "brute", "no lockout"],
    "T1078.001": ["factory", "default"],
    "T1078": ["no mfa", "mfa: no", "shared", "not changed", "former", "not removed", "not disabled"],
    "T1566": ["no training", "training: none", "no mfa", "phish", "not trained"],
    "T1003": ["shared admin", "same password", "unsupported", "windows 7", "outdated", "no longer"],
    "T1021": ["shared admin", "same password", "not separated", "flat network", "no mfa", "factory"],
    "T1046": ["not separated", "flat network"],
    "T1657": ["often skipped", "skipped", "invoice", "no mfa on office email", "no mfa on email"],
    "T1490": ["no copy", "offline", "not tested", "same device", "stay on the nas", "only copy"],
    "T1486": ["no copy", "not tested", "unsupported", "outdated", "windows 7"],
    "T1567": ["no egress", "not reviewed"],
}

# Keywords in a control's name/attributes -> technique families it slows down.
BLOCKS: List[Tuple[List[str], List[str]]] = [
    (["antivirus", "edr", "endpoint"], ["T1566.001", "T1204", "T1003", "T1486", "T1059", "T1219"]),
    (["firewall"], ["T1133", "T1595", "T1046", "T1021"]),
    (["security plugin", "failed login", "lockout", "waf", "rate limit"], ["T1110", "T1190"]),
    (["mfa", "multi-factor", "two-factor", "2fa"], ["T1078", "T1110", "T1133", "T1566.002"]),
    (["call-back", "callback", "call back", "dual approval", "bank"], ["T1657"]),
    (["segment", "vlan", "separat"], ["T1021", "T1046"]),
    (["offline backup", "immutable", "air-gap", "cloud backup"], ["T1490"]),
]

# Keywords in a detection source -> technique families it can see.
SEES: List[Tuple[List[str], List[str]]] = [
    (["antivirus", "edr", "endpoint"], ["T1566.001", "T1204", "T1003", "T1486", "T1059", "T1219", "T1490"]),
    (["router", "firewall", "network", "ids"], ["T1595", "T1046", "T1133", "T1021", "T1110", "T1567", "T1041"]),
    (["login", "sign-in", "auth"], ["T1110", "T1078", "T1078.001"]),
    (["bank", "fraud", "payment"], ["T1657"]),
    (["mail", "email"], ["T1566", "T1114"]),
    (["backup"], ["T1490", "T1486"]),
]
NETWORK_WIDE = ["router", "firewall", "network", "ids", "bank", "fraud", "payment", "mail"]

NOISE = {"T1595": 4, "T1589": 0, "T1598": 1, "T1190": 2, "T1133": 2, "T1078": 1, "T1078.001": 2,
         "T1110.003": 4, "T1110.001": 4, "T1566.001": 2, "T1566.002": 2, "T1003": 3, "T1046": 3, "T1135": 2,
         "T1021.001": 2, "T1021.002": 2, "T1005": 1, "T1039": 2, "T1213": 1, "T1114": 1, "T1567": 3,
         "T1490": 3, "T1486": 5, "T1485": 4, "T1565": 1, "T1657": 5}

TACTIC_SKILL = {"reconnaissance": "recon", "initial-access": "initial_access", "execution": "initial_access",
                "persistence": "evasion", "privilege-escalation": "credential_access",
                "defense-evasion": "evasion", "credential-access": "credential_access", "discovery": "recon",
                "lateral-movement": "lateral_movement", "collection": "impact", "command-and-control": "evasion",
                "exfiltration": "evasion", "impact": "impact"}

# Move kinds each archetype will consider.
KINDS = {
    "opportunist": {"recon", "exploit", "default_login", "spray", "phish", "use_creds", "collect", "exfil",
                    "fraud", "email_collect"},
    "fraudster": {"recon", "phish", "spray", "use_creds", "email_collect", "fraud"},
    "ransomware_crew": {"recon", "exploit", "default_login", "spray", "phish", "use_creds", "discover",
                        "lateral", "dump", "collect", "exfil", "inhibit", "encrypt"},
    "insider": {"exploit", "spray", "use_creds", "discover", "lateral", "dump", "collect", "exfil",
                "destroy", "manipulate"},
    "targeted_group": {"recon", "exploit", "default_login", "spray", "phish", "use_creds", "discover",
                       "lateral", "dump", "collect", "exfil", "email_collect"},
}
VALUE = {"recon": 2, "exploit": 5, "default_login": 5, "spray": 4, "phish": 4, "use_creds": 5, "discover": 3,
         "lateral": 4, "dump": 4, "collect": 5, "exfil": 8, "inhibit": 6, "encrypt": 9, "destroy": 7,
         "manipulate": 6, "email_collect": 5, "fraud": 9}
GOALS = {
    "opportunist": "steal data or money",
    "fraudster": "get a payment sent to them",
    "ransomware_crew": "encrypt business systems",
    "insider": "steal or damage business data",
    "targeted_group": "steal the most sensitive data",
}

DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
REMOTE_WORDS = ["rdp", "remote desktop", "teamviewer", "vpn", "remote access", "ssh"]
LOGIN_WORDS = ["login", "admin", "email", "mail", "shop", "portal", "panel", "account", "rdp", "remote"]


def _family(tid: str) -> str:
    return tid if tid in HELPS else tid.split(".")[0]


def _has(text: str, words: List[str]) -> bool:
    return any(w in text for w in words)


class RuleBrain:
    """Picks moves by weighted chance (value x estimated success), using the run's seeded RNG."""

    name = "rules"

    def choose(self, actor: Dict[str, Any], options: List[Dict[str, Any]], rng: random.Random,
               context: Dict[str, Any]) -> Tuple[int, str]:
        weights = [max(o["score"], 0.001) for o in options]
        total = sum(weights)
        pick = rng.random() * total
        for i, w in enumerate(weights):
            pick -= w
            if pick <= 0:
                return i, ""
        return len(options) - 1, ""


class LLMBrain:
    """Lets the LLM pick among the legal moves the engine lists (it can't invent moves).
    Falls back to the rule brain if the answer is unusable."""

    name = "llm"
    SYSTEM = ("You play one agent in a cybersecurity TABLETOP SIMULATION of a fictional organisation. "
              "Choose one move from the numbered list only. Never write commands, code or attack instructions. "
              'Answer JSON: {"choice": <number>, "reason": "<one short sentence>"}')

    def __init__(self, llm_client, max_options: int = 10):
        self.llm = llm_client
        self.max_options = max_options
        self.fallback = RuleBrain()
        self.calls = 0

    def choose(self, actor, options, rng, context):
        top = sorted(range(len(options)), key=lambda i: -options[i]["score"])[: self.max_options]
        listing = [{"n": n, "move": options[i]["label"], "estimated_success": round(options[i]["p"], 2)}
                   for n, i in enumerate(top)]
        prompt = {"you": {k: actor.get(k) for k in ("name", "team", "archetype_label", "role_label", "persona",
                                                     "goals") if actor.get(k)},
                  "situation": context, "moves": listing}
        try:
            self.calls += 1
            data = self.llm.chat_json(messages=[{"role": "system", "content": self.SYSTEM},
                                                {"role": "user", "content": json.dumps(prompt, ensure_ascii=False)}],
                                      temperature=0.2, max_tokens=150)
            n = int(data.get("choice"))
            if 0 <= n < len(top):
                return top[n], str(data.get("reason", ""))[:200]
        except Exception:
            pass
        i, _ = self.fallback.choose(actor, options, rng, context)
        return i, "(fallback to rules)"


class CyberRun:
    def __init__(self, world: Dict[str, Any], roster: Dict[str, Any], seed: int, max_rounds: int = 12,
                 start_day: int = 0, start_hour: int = 8, red_brain=None, blue_brain=None,
                 log: Optional[Callable[[str], None]] = None, fixes: Optional[Dict[str, List[str]]] = None):
        """fixes (what-if runs): {"patch": [weakness uuids fixed before the run starts],
        "watch": [detection uuids someone now watches]}."""
        self.world = world
        self.fixes = {"patch": list((fixes or {}).get("patch", [])), "watch": list((fixes or {}).get("watch", []))}
        self.patched: Set[str] = set(self.fixes["patch"])
        self.roster = roster
        self.seed = seed
        self.rng = random.Random(seed)
        self.max_rounds = max_rounds
        self.start_day, self.start_hour = start_day, start_hour
        self.red_brain = red_brain or RuleBrain()
        self.blue_brain = blue_brain or RuleBrain()
        self.log = log
        self.E = world["entities"]
        self._index()
        self.events: List[Dict[str, Any]] = []
        self.alerts: List[Dict[str, Any]] = []
        self.round = 0
        # shared state
        self.contained: Set[str] = set()
        self.encrypted: Set[str] = set()
        self.restored: Set[str] = set()
        self.stolen: Dict[str, str] = {}           # datastore -> red id
        self.destroyed: Set[str] = set()
        self.manipulated: Set[str] = set()
        self.backups_destroyed = False
        self.fraud: List[Dict[str, Any]] = []
        self.staff_warned = False
        self.used_weakness: Dict[str, List[str]] = {}   # red id -> weakness uuids used in successes
        self.red = [self._red_state(a) for a in roster["red"]]
        self.blue = [self._blue_state(a) for a in roster["blue"] if a.get("staffed")]
        self.staff = {a["source_entity"]: a for a in roster["staff"] if a.get("source_entity")}
        self.blue_actions_done: Set[Tuple[str, str, str]] = set()

    # ------------------------------------------------------------ model indexes
    def _index(self):
        E, W = self.E, self.world
        self.adj: Dict[str, Set[str]] = {u: set() for u in E}
        self.hosts: Dict[str, Set[str]] = {u: set() for u in E}
        self.zone_members: Dict[str, Set[str]] = {}
        self.zones_of: Dict[str, Set[str]] = {u: set() for u in E}
        self.account_access: Dict[str, Set[str]] = {}
        self.accounts_for: Dict[str, Set[str]] = {u: set() for u in E}
        system_types = ("Asset", "Service", "DataStore", "Account", "TrustBoundary")
        for l in W["links"]:
            s, t, rel = l["source"], l["target"], l["type"]
            st, tt = E[s]["type"], E[t]["type"]
            if st not in system_types or tt not in system_types:
                continue
            if rel == "RUNS_ON":
                self.hosts[s].add(t)
            elif rel == "STORES":
                self.hosts[t].add(s)
            elif rel == "LOCATED_IN" and tt == "TrustBoundary":
                self.zone_members.setdefault(t, set()).add(s)
                self.zones_of[s].add(t)
                continue
            elif rel == "HAS_ACCESS_TO" and st == "Account":
                self.account_access.setdefault(s, set()).add(t)
                self.accounts_for[t].add(s)
            if rel in ("RUNS_ON", "STORES", "CONNECTS_TO", "HAS_ACCESS_TO") and "TrustBoundary" not in (st, tt):
                self.adj[s].add(t)
                self.adj[t].add(s)
        # zones joined by a CONNECTS_TO with a "not separated" style weakness act as one zone
        self.zone_bridge: Dict[str, Set[str]] = {z: {z} for z in self.zone_members}
        for l in W["links"]:
            s, t = l["source"], l["target"]
            if l["type"] == "CONNECTS_TO" and E[s]["type"] == E[t]["type"] == "TrustBoundary":
                if s in self.zone_bridge and t in self.zone_bridge and self._weak_hit([s, t], ["not separated", "flat"]):
                    self.zone_bridge[s].add(t)
                    self.zone_bridge[t].add(s)
        self.internet = W.get("internet")
        self.entry = set(W["entry_points"])
        self.persons = sorted(W["by_type"].get("Person", []), key=lambda u: E[u]["name"])
        self.person_access = {p: set(W["access_of"].get(p, [])) for p in self.persons}
        self.email_services = [u for u in W["by_type"].get("Service", []) if "mail" in E[u]["name"].lower()]
        self.email_accounts = sorted({a for s in self.email_services for a in self.accounts_for[s]})
        self.backup_stores = [u for u in W["by_type"].get("DataStore", [])
                              if "backup" in (E[u]["name"] + json.dumps(E[u]["attributes"])).lower()]
        self.global_controls = [c for c in W["by_type"].get("Control", [])
                                if not any(c in v for v in W["controls_of"].values())]
        self.jewels = list(W["crown_jewels"])
        # systems that lead to data: they store it, share a server with it, or an account there opens it
        stores = W["by_type"].get("DataStore", [])
        self.leads_to_data = set()
        for u in E:
            if any(u in self.hosts[d] or (self.hosts[u] & self.hosts[d]) or d in self.account_access.get(u, set())
                   for d in stores):
                self.leads_to_data.add(u)

    def _text(self, u: str) -> str:
        e = self.E[u]
        attrs = " ".join(f"{k}: {v}" for k, v in e["attributes"].items() if v)
        return f'{e["name"]} {e.get("summary", "")} {attrs}'.lower()

    def _weak_hit(self, uuids: List[str], words: List[str]) -> bool:
        return any(_has(self._text(w), words) for u in uuids for w in self.world["weaknesses_of"].get(u, [])
                   if w not in self.patched)

    # ------------------------------------------------------------ agents
    def _red_state(self, a):
        known = set(self.entry)
        zones = set()
        creds = set()
        for name in a.get("start", {}).get("known_accounts", []):
            for u, e in self.E.items():
                if e["type"] == "Account" and e["name"] == name:
                    creds.add(u)
        # A fixed password weakness means the password was changed: known passwords stop working.
        pw_words = ["password", "not changed", "shared", "former", "known by"]
        if any(_has(self._text(w), ["former", "ex-employee", "known by"]) for w in self.patched):
            creds = set()
        creds = {c for c in creds if not any(w in self.patched and _has(self._text(w), pw_words)
                                             for w in self.world["weaknesses_of"].get(c, []))}
        if a["archetype"] == "insider":
            for z in self.zone_members:
                if self._weak_hit([z], ["guest", "not separated"]) or "guest" in self.E[z]["name"].lower():
                    zones |= self.zone_bridge.get(z, {z})
            for c in creds:
                known |= self.account_access.get(c, set())
            for z in zones:
                known |= self.zone_members.get(z, set())
        return {"agent": a, "id": a["id"], "arch": a["archetype"], "skills": a["skills"],
                "controls": set(), "creds": creds, "known": known, "zones": zones, "recon": False,
                "dumped": set(), "discovered": set(), "collected": set(), "email": False,
                "failed": {}, "fails_in_row": 0, "status": "active", "goal_round": None,
                "first_access": None, "detected": False}

    def _blue_state(self, a):
        return {"agent": a, "id": a["id"], "role": a["role"], "inbox": [], "investigated": set(),
                "confirmed": set()}

    def _progress(self, r) -> int:
        return len(r["controls"]) + len(r["creds"]) + len(r["known"]) + int(r["recon"]) + len(r["collected"])

    # ------------------------------------------------------------ time
    def clock(self, rnd: int) -> Tuple[int, int]:
        hours = self.start_hour + (rnd - 1) * ROUND_HOURS
        return (self.start_day + hours // 24) % 7, hours % 24

    def clock_label(self, rnd: int) -> str:
        d, h = self.clock(rnd)
        return f"{DAYS[d]} {h:02d}:00"

    def available(self, blue_agent: Dict[str, Any], rnd: int) -> bool:
        av = blue_agent.get("availability", {})
        if av.get("hours") == "none":
            return False
        if av.get("off_hours_cover"):
            return True
        d, h = self.clock(rnd)
        return d < 5 and 8 <= h < 18

    # ------------------------------------------------------------ referee
    def assess(self, r, tid: str, target: str, extra: List[Tuple[str, int]] = ()) -> Tuple[int, List, List[str]]:
        tactic = TECHNIQUES[tid][1]
        skill = r["skills"].get(TACTIC_SKILL.get(tactic, "initial_access"), 2)
        mods: List[Tuple[str, int]] = [(f"skill {skill}", skill)] + list(extra)
        fam = _family(tid)
        related = [target] + sorted(self.hosts.get(target, set())) + sorted(self.accounts_for.get(target, set()))
        used = []
        hits = 0
        for u in related:
            for w in sorted(self.world["weaknesses_of"].get(u, [])):
                if w in self.patched or w in used or hits >= 2:
                    continue
                if _has(self._text(w), HELPS.get(fam, [])):
                    mods.append((f'weakness: {self.E[w]["name"]}', WEAKNESS_BONUS))
                    used.append(w)
                    hits += 1
        if hits == 0 and _has(self._text(target), HELPS.get(fam, [])) and fam not in ("T1133",):
            mods.append(("target attributes", 2))
            hits = 1
        has_creds = any(m[0] == "valid credentials" for m in extra)
        if hits == 0 and fam in WEAKNESS_DRIVEN and not has_creds:
            mods.append(("no known weakness to use", NO_WEAKNESS_PENALTY))
        if (fam in ("T1110", "T1078", "T1133") or tid == "T1078.001") and self._mfa_on(related):
            mods.append(("multi-factor sign-in is on", -MFA_PENALTY))
        controls = []
        for u in related:
            controls += self.world["controls_of"].get(u, [])
        controls += self.global_controls
        seen_c = set()
        for c in controls:
            if c in seen_c:
                continue
            seen_c.add(c)
            ctext = self._text(c)
            for words, fams in BLOCKS:
                if _has(ctext, words) and (fam in fams or tid in fams):
                    if "except" in ctext and _has(self._text(target), [w for w in REMOTE_WORDS if w in ctext]):
                        break
                    pen = CONTROL_PENALTY
                    if self.world["weaknesses_of"].get(c) and not all(w in self.patched for w in self.world["weaknesses_of"][c]):
                        pen //= 2
                    mods.append((f'control: {self.E[c]["name"]}', -pen))
                    break
        if r["recon"] and tactic == "initial-access":
            mods.append(("did reconnaissance", 2))
        return sum(m[1] for m in mods), mods, used

    def _stream(self, *key) -> random.Random:
        """Separate random stream per (round, agent, purpose...). A what-if fix then changes only the
        dice that involve it, instead of reshuffling every later roll (common random numbers)."""
        h = hashlib.sha256(("|".join(str(k) for k in (self.seed,) + key)).encode()).hexdigest()
        return random.Random(int(h[:16], 16))

    def _mfa_on(self, uuids: List[str]) -> bool:
        """MFA counts as on if a 'no MFA' weakness on these things was fixed, or an account says mfa: yes."""
        for u in uuids:
            if str(self.E[u]["attributes"].get("mfa", "")).lower() in ("yes", "true", "on"):
                return True
            for w in self.world["weaknesses_of"].get(u, []):
                if w in self.patched and _has(self._text(w), ["no mfa", "mfa"]):
                    return True
        return False

    def roll(self, *key) -> int:
        return self._stream(*key).randint(1, 20)

    @staticmethod
    def chance(total_mod: int) -> float:
        return min(0.95, max(0.05, (21 - (DC - total_mod)) / 20))

    # ------------------------------------------------------------ red options
    def _reachable_from_inside(self, r, x: str) -> bool:
        if any(x in self.adj[c] for c in r["controls"]):
            return True
        zones = set(r["zones"])
        for c in r["controls"]:
            for z in self.zones_of[c]:
                if z != self.internet:
                    zones |= self.zone_bridge.get(z, {z})
        return any(z in zones for z in self.zones_of.get(x, set()))

    def _opt(self, r, kind, tid, target, label_target, extra=(), data=None):
        total, mods, used = self.assess(r, tid, target, extra)
        p = self.chance(total)
        return {"kind": kind, "tid": tid, "target": target, "total": total, "mods": mods, "used": used, "p": p,
                "label": f'{tid} {TECHNIQUES[tid][0]} -> {label_target}', "data": data or {}}

    def red_options(self, r) -> List[Dict[str, Any]]:
        E = self.E
        kinds = KINDS.get(r["arch"], KINDS["opportunist"])
        opts = []
        ctl = r["controls"]
        free = lambda u: u not in self.contained and u not in ctl
        if "recon" in kinds and not r["recon"]:
            tid = "T1589" if r["arch"] == "fraudster" else "T1595"
            opts.append(self._opt(r, "recon", tid, self.internet or self.jewels[0], "the organisation"))
        for e in sorted(self.entry):
            if not free(e) or E[e]["type"] not in ("Asset", "Service", "Account"):
                continue
            text = self._text(e)
            if "exploit" in kinds and self._weak_hit([e] + sorted(self.hosts[e]), HELPS["T1190"]):
                opts.append(self._opt(r, "exploit", "T1190", e, E[e]["name"]))
            if "default_login" in kinds and self._weak_hit([e] + sorted(self.hosts[e]), HELPS["T1078.001"]):
                opts.append(self._opt(r, "default_login", "T1078.001", e, E[e]["name"]))
            if "spray" in kinds and _has(text, LOGIN_WORDS) and (
                    self.accounts_for[e] or self._weak_hit([e], ["no mfa", "password"])):
                tid = "T1110.003"
                opts.append(self._opt(r, "spray", tid, e, E[e]["name"]))
        if "phish" in kinds:
            factor = 0.5 if self.staff_warned else 1.0
            for p in self.persons:
                st = self.staff.get(p)
                if not st or not st["habits"].get("reads_email"):
                    continue
                for tid in ("T1566.002", "T1566.001"):
                    o = self._opt(r, "phish", tid, p, E[p]["name"])
                    skill = r["skills"]["initial_access"]
                    pr = st["habits"]["click_risk"] * (0.7 + 0.15 * skill) * factor
                    if tid == "T1566.001" and any(self.world["controls_of"].get(d) for d in self.person_access[p]):
                        pr *= 0.5
                    if tid == "T1566.002" and self._mfa_on(self.email_accounts + self.email_services):
                        pr *= 0.3
                        o["mods"].append(("multi-factor sign-in on email", 0))
                    o["p"] = round(min(0.9, pr), 3)
                    opts.append(o)
        if "use_creds" in kinds or "lateral" in kinds:
            for c in sorted(r["creds"]):
                if c in self.contained:
                    continue
                for x in sorted(self.account_access.get(c, set())):
                    if not free(x):
                        continue
                    inside = self._reachable_from_inside(r, x)
                    remote = x in self.entry or _has(self._text(x), REMOTE_WORDS) or any(
                        h in self.entry for h in self.hosts[x])
                    if inside and "lateral" in kinds:
                        tid = "T1021.001" if _has(self._text(x), ["rdp", "remote desktop", "pc", "windows"]) else "T1021.002"
                        opts.append(self._opt(r, "lateral", tid, x, E[x]["name"], [("valid credentials", 6)], {"cred": c}))
                    elif (inside or remote) and "use_creds" in kinds:
                        tid = "T1133" if _has(self._text(x), REMOTE_WORDS) else "T1078"
                        opts.append(self._opt(r, "use_creds", tid, x, E[x]["name"], [("valid credentials", 6)], {"cred": c}))
        if "discover" in kinds:
            for c in sorted(ctl):
                if E[c]["type"] == "Asset" and c not in r["discovered"]:
                    opts.append(self._opt(r, "discover", "T1046", c, f'network around {E[c]["name"]}'))
        if "lateral" in kinds and ctl:
            for x in sorted(r["known"]):
                if not free(x) or E[x]["type"] not in ("Asset", "Service"):
                    continue
                if self._reachable_from_inside(r, x):
                    tid = "T1021.001" if _has(self._text(x), ["rdp", "remote desktop", "pc", "windows"]) else "T1021.002"
                    opts.append(self._opt(r, "lateral", tid, x, E[x]["name"], [("no credentials", -4)]))
        if "dump" in kinds:
            for c in sorted(ctl):
                if E[c]["type"] == "Asset" and c not in r["dumped"] and self.accounts_for[c] - r["creds"]:
                    opts.append(self._opt(r, "dump", "T1003", c, E[c]["name"]))
        data_reach = self._data_reach(r)
        if "collect" in kinds:
            for d in data_reach:
                if d not in r["collected"] and d not in self.encrypted:
                    host = next(iter(sorted(self.hosts[d])), d)
                    htext = self._text(host) + self._text(d)
                    tid = "T1039" if _has(htext, ["nas", "share", "file"]) else (
                        "T1213" if "database" in htext else "T1005")
                    opts.append(self._opt(r, "collect", tid, d, E[d]["name"]))
        if "exfil" in kinds:
            for d in sorted(r["collected"]):
                if d not in self.stolen:
                    opts.append(self._opt(r, "exfil", "T1567", d, E[d]["name"]))
        if "inhibit" in kinds and not self.backups_destroyed:
            for d in self.backup_stores:
                if d in data_reach:
                    opts.append(self._opt(r, "inhibit", "T1490", d, E[d]["name"]))
        if "encrypt" in kinds:
            for c in sorted(ctl):
                if E[c]["type"] == "Asset" and c not in self.encrypted and not _has(
                        self._text(c), ["router", "switch", "firewall", "access point", "modem", "printer"]):
                    bonus = [("backups already destroyed", 2)] if self.backups_destroyed else []
                    opts.append(self._opt(r, "encrypt", "T1486", c, E[c]["name"], bonus))
        for kind, tid in (("destroy", "T1485"), ("manipulate", "T1565")):
            if kind in kinds:
                for d in data_reach:
                    if d not in self.destroyed and d not in self.manipulated:
                        opts.append(self._opt(r, kind, tid, d, E[d]["name"]))
        if "email_collect" in kinds and not r["email"]:
            for s in self.email_services:
                if s in ctl or any(a in r["creds"] for a in self.accounts_for[s]):
                    opts.append(self._opt(r, "email_collect", "T1114", s, E[s]["name"]))
        if "fraud" in kinds and (r["email"] or any(a in ctl for a in self.email_accounts)):
            payers = [p for p in self.persons if self.staff.get(p, {}).get("habits", {}).get("handles_payments")]
            for p in payers:
                extra = [("read the mailbox first", 3)] if r["email"] else []
                opts.append(self._opt(r, "fraud", "T1657", p, f'fake invoice to {E[p]["name"]}', extra))

        # no-repeat rule: a failed move is not offered again until the attacker has learned something new
        prog = self._progress(r)
        opts = [o for o in opts if r["failed"].get((o["tid"], o["target"]), -1) != prog]
        pref = {t["id"] for t in r["agent"].get("techniques", [])}
        tol = r["agent"].get("noise_tolerance", 3)
        for o in opts:
            v = VALUE[o["kind"]]
            if o["kind"] in ("exploit", "default_login", "spray", "use_creds", "lateral"):
                t = o["target"]
                if t in self.leads_to_data or any(h in self.leads_to_data for h in self.hosts[t]):
                    v += 3
                elif t in self.email_services or t in self.email_accounts:
                    v += 3 if r["arch"] in ("fraudster", "opportunist", "targeted_group") else 0
                else:
                    v -= 2
            if r["arch"] == "ransomware_crew" and o["kind"] == "encrypt" and not self.backups_destroyed and self.backup_stores:
                v -= 3
            noise = NOISE.get(o["tid"], 2)
            nf = 0.3 if noise > tol + 1 else 1.0
            o["score"] = v * o["p"] * (1.5 if o["tid"] in pref else 1.0) * nf
        return opts

    def _data_reach(self, r) -> List[str]:
        out = set()
        for d in self.world["by_type"].get("DataStore", []):
            if d in self.contained:
                continue
            if d in r["controls"] or any(h in r["controls"] and h not in self.contained for h in self.hosts[d]):
                out.add(d)
            elif any(self.E[c]["type"] == "Service" and self.hosts[c] & self.hosts[d] for c in r["controls"]):
                out.add(d)   # e.g. an exploited web app reaches the database on the same server
            elif any(d in self.account_access.get(c, set()) for c in r["creds"] if c not in self.contained):
                out.add(d)
        return sorted(out)

    # ------------------------------------------------------------ red turn
    def red_turn(self, r):
        opts = self.red_options(r)
        if not opts:
            r["fails_in_row"] += 1
            if r["fails_in_row"] > r["agent"].get("patience", 3) * 2:
                r["status"] = "gave_up"
                self._event("red", r["id"], "gives up", note="no moves left")
            return
        ctx = {"round": self.round, "time": self.clock_label(self.round), "goal": GOALS.get(r["arch"]),
               "has_access_to": [self.E[u]["name"] for u in sorted(r["controls"])],
               "credentials": [self.E[u]["name"] for u in sorted(r["creds"])],
               "data_collected": [self.E[u]["name"] for u in sorted(r["collected"])]}
        i, reason = self.red_brain.choose(r["agent"], opts, self._stream(self.round, r["id"], "choose"), ctx)
        o = opts[i]
        if o["kind"] == "phish":
            roll_pct = self._stream(self.round, r["id"], "phish").random()
            success = roll_pct < o["p"]
            roll_info = {"roll": round(roll_pct, 3), "needed": f'< {o["p"]}'}
        else:
            die = self.roll(self.round, r["id"], "attack")
            success = die == 20 or (die != 1 and die + o["total"] >= DC)
            roll_info = {"roll": die, "modifier": o["total"], "needed": DC}
        ev = self._event("red", r["id"], o["kind"], tid=o["tid"], target=o["target"], success=success,
                         roll=roll_info, mods=o["mods"], reason=reason)
        if success:
            r["fails_in_row"] = 0
            self.used_weakness.setdefault(r["id"], []).extend(o["used"])
            had_access = r["first_access"] is not None
            self._apply_red(r, o, ev)
            if not had_access and r["first_access"] is not None:
                r["first_access"]["technique"] = o["tid"]
        else:
            r["fails_in_row"] += 1
            r["failed"][(o["tid"], o["target"])] = self._progress(r)
            if o["kind"] == "phish":
                st = self.staff.get(o["target"])
                rate = st["habits"]["report_rate"] if st else 0
                if self._stream(self.round, r["id"], "report").random() < rate:
                    self._raise_alert(o["target"], None, "staff report", o["tid"], r, ev, obvious=False,
                                      reporter=o["target"])
            if r["fails_in_row"] > r["agent"].get("patience", 3) * 2:
                r["status"] = "gave_up"
                self._event("red", r["id"], "gives up", note=f'{r["fails_in_row"]} failures in a row')
        self._detect(r, o, ev, success)

    def _gain(self, r, u):
        if u in self.contained:
            return
        r["controls"].add(u)
        r["known"] |= self.adj[u]
        if r["first_access"] is None:
            r["first_access"] = {"round": self.round, "target": self.E[u]["name"]}

    def _remote_host(self, r, u):
        """Signing in to a remote-access service (RDP, TeamViewer...) puts the attacker on its host."""
        if self.E[u]["type"] == "Service" and _has(self._text(u), REMOTE_WORDS):
            for h in sorted(self.hosts[u]):
                self._gain(r, h)

    def _apply_red(self, r, o, ev):
        k, t = o["kind"], o["target"]
        if k == "recon":
            r["recon"] = True
        elif k in ("exploit", "default_login", "lateral"):
            self._gain(r, t)
            self._remote_host(r, t)
        elif k == "spray":
            accts = sorted(self.accounts_for[t])
            if accts:
                r["creds"].add(accts[0])
                ev["gained_credentials"] = self.E[accts[0]]["name"]
            self._gain(r, t)
            self._remote_host(r, t)
        elif k == "use_creds":
            self._gain(r, t)
            self._remote_host(r, t)
        elif k == "phish":
            access = self.person_access.get(t, set())
            if o["tid"] == "T1566.002":
                got = [a for a in self.email_accounts if a in access] or self.email_accounts[:1]
                got += [a for a in sorted(access) if self.E[a]["type"] == "Account" and a not in got][:1]
                for a in got:
                    r["creds"].add(a)
                    self._gain(r, a)
                ev["gained_credentials"] = [self.E[a]["name"] for a in got]
            else:
                devices = [d for d in sorted(access) if self.E[d]["type"] == "Asset"]
                if devices:
                    self._gain(r, devices[0])
                    ev["gained_access"] = self.E[devices[0]]["name"]
        elif k == "discover":
            r["discovered"].add(t)
            for z in self.zones_of[t]:
                if z != self.internet:
                    for zz in self.zone_bridge.get(z, {z}):
                        r["known"] |= self.zone_members.get(zz, set())
        elif k == "dump":
            r["dumped"].add(t)
            new = sorted(self.accounts_for[t] - r["creds"])
            r["creds"] |= set(new)
            ev["gained_credentials"] = [self.E[a]["name"] for a in new]
        elif k == "collect":
            r["collected"].add(t)
        elif k == "exfil":
            self.stolen.setdefault(t, r["id"])
            self._check_goal(r, "stolen")
        elif k == "inhibit":
            self.backups_destroyed = True
            self.destroyed.add(t)
        elif k == "encrypt":
            hit = {t} | {d for d in self.world["by_type"].get("DataStore", []) if t in self.hosts[d]}
            self.encrypted |= hit
            ev["encrypted"] = [self.E[u]["name"] for u in sorted(hit)]
            self._raise_alert(t, None, "ransom note", o["tid"], r, ev, obvious=True)
            self._check_goal(r, "encrypted")
        elif k == "destroy":
            self.destroyed.add(t)
            self._check_goal(r, "destroyed")
        elif k == "manipulate":
            self.manipulated.add(t)
            self._check_goal(r, "manipulated")
        elif k == "email_collect":
            r["email"] = True
        elif k == "fraud":
            self.fraud.append({"round": self.round, "by": r["id"], "victim": self.E[t]["name"], "recalled": False})
            self._check_goal(r, "fraud")

    def _check_goal(self, r, what):
        arch = r["arch"]
        done = (
            (arch == "ransomware_crew" and what == "encrypted") or
            (arch == "fraudster" and what == "fraud") or
            (arch == "opportunist" and what in ("stolen", "fraud")) or
            (arch == "insider" and what in ("stolen", "destroyed", "manipulated")) or
            (arch == "targeted_group" and what == "stolen")
        )
        if done and r["status"] == "active":
            r["status"] = "done"
            r["goal_round"] = self.round
            r["goal"] = what
            self._event("red", r["id"], "goal reached", note=what)

    # ------------------------------------------------------------ detection
    def _detect(self, r, o, ev, success):
        fam = _family(o["tid"])
        target = o["target"]
        cands = set()
        for u in [target] + sorted(self.hosts.get(target, set())):
            cands |= set(self.world["detections_of"].get(u, []))
        for d in self.world["by_type"].get("Detection", []):
            if _has(self._text(d), NETWORK_WIDE):
                cands.add(d)
        noise = NOISE.get(o["tid"], 2) + (0 if success else 1)
        if noise == 0:
            return
        for d in sorted(cands):
            dtext = self._text(d)
            if not any(_has(dtext, words) and (fam in fams or o["tid"] in fams) for words, fams in SEES):
                continue
            if o["kind"] == "fraud" and not success:
                continue
            if self.roll(self.round, r["id"], "detect", d) + noise * 2 - r["skills"].get("evasion", 2) >= 12:
                self._raise_alert(target, d, self.E[d]["name"], o["tid"], r, ev, obvious=False)

    def _watchers(self, det: Optional[str], obvious: bool, reporter: Optional[str]) -> List[Dict[str, Any]]:
        if obvious:
            return list(self.blue)
        if reporter is not None:
            order = ("incident_lead", "approver", "sysadmin")
            lead = sorted((b for b in self.blue if b["role"] in order), key=lambda b: order.index(b["role"]))
            return lead[:1]
        out = []
        who = self.world["watchers_of"].get(det, []) if det else []
        for b in self.blue:
            if b["role"] == "soc_analyst" or b["agent"].get("source_entity") in who:
                out.append(b)
        if det in self.fixes["watch"] and not out:
            # what-if: the sysadmin (or else the approver) now reads this source
            for role in ("sysadmin", "approver", "incident_lead"):
                pick = [b for b in self.blue if b["role"] == role]
                if pick:
                    out.append(pick[0])
                    break
        return out

    def _raise_alert(self, target, det, source, tid, r, ev, obvious, reporter=None):
        watchers = self._watchers(det, obvious, reporter)
        alert = {"id": len(self.alerts) + 1, "round": self.round, "time": self.clock_label(self.round),
                 "source": source, "target": target, "target_name": self.E[target]["name"], "technique": tid,
                 "red": r["id"], "event": ev["n"], "obvious": obvious,
                 "watchers": [b["id"] for b in watchers], "seen_by": [], "seen_round": None,
                 "status": "missed" if not watchers else "waiting"}
        self.alerts.append(alert)
        for b in watchers:
            b["inbox"].append(alert)

    # ------------------------------------------------------------ blue turn
    def _red_on(self, u) -> List[Dict[str, Any]]:
        return [r for r in self.red if u in r["controls"] or u in r["creds"]]

    def blue_turn(self, b, acted: Optional[Set[str]] = None):
        """One defender's turn. `acted` holds the people who already acted this round: a person who fills
        two roles (e.g. owner and incident lead) still does only one thing per round."""
        a = b["agent"]
        if not self.available(a, self.round):
            return
        delay = a.get("availability", {}).get("response_delay_rounds") or 1
        if self._lead_engaged() and b["role"] != "incident_lead":
            delay = max(1, delay - 1)
        ready = []
        for al in b["inbox"]:
            if al["seen_round"] is None:
                al["seen_round"] = self.round
                al["status"] = "seen"
            if b["id"] not in al["seen_by"]:
                al["seen_by"].append(b["id"])
            if self.round - al["round"] >= delay - 1 or al["obvious"]:
                ready.append(al)
        if not ready:
            return
        person = a.get("source_entity") or b["id"]
        if acted is not None and person in acted:
            return
        acts = {x["id"] for x in a.get("actions", [])}
        opts = []
        for al in ready:
            t = al["target"]
            tt = self.E[t]["type"]
            if al["technique"] == "T1657" and "contact_bank" in acts:
                opts.append(("contact_bank", t, 10))
            if al["source"] == "staff report" and "warn_staff" in acts and not self.staff_warned:
                opts.append(("warn_staff", t, 6))
            if t not in b["investigated"] and "investigate" in acts and tt != "Person":
                opts.append(("investigate", t, 5))
            if t in b["confirmed"] or al["obvious"]:
                if t not in self.contained:
                    if tt == "Account" and "disable_account" in acts:
                        opts.append(("disable_account", t, 8))
                    elif tt == "Asset" and "isolate_host" in acts:
                        opts.append(("isolate_host", t, 8))
                    elif tt == "Service" and "block_access" in acts:
                        opts.append(("block_access", t, 7))
                    elif tt == "DataStore" and "isolate_host" in acts:
                        for h in sorted(self.hosts[t]):
                            opts.append(("isolate_host", h, 7))
                if "reset_credentials" in acts:
                    opts.append(("reset_credentials", t, 6))
                if "patch_or_update" in acts and any(
                        w not in self.patched for w in self.world["weaknesses_of"].get(t, [])):
                    opts.append(("patch_or_update", t, 4))
                if t in self.encrypted and "restore_from_backup" in acts:
                    opts.append(("restore_from_backup", t, 9))
            if (al["obvious"] or t in b["confirmed"]) and "escalate" in acts:
                opts.append(("escalate", t, 3))
        opts = [o for o in opts if (b["id"], o[0], o[1]) not in self.blue_actions_done]
        if not opts:
            return
        options = [{"label": f'{act} -> {self.E[t]["name"]}', "score": float(v), "p": 1.0, "act": act, "target": t}
                   for act, t, v in opts]
        best = max(o["score"] for o in options)
        top = [o for o in options if o["score"] == best] if self.blue_brain.name == "rules" else options
        ctx = {"round": self.round, "time": self.clock_label(self.round),
               "alerts": [f'{al["source"]} on {al["target_name"]} ({al["technique"]})' for al in ready[-5:]]}
        i, reason = self.blue_brain.choose(a, top, self._stream(self.round, b["id"], "choose"), ctx)
        choice = top[i]
        self._do_blue(b, choice["act"], choice["target"], reason)
        if acted is not None:
            acted.add(person)

    def _lead_engaged(self) -> bool:
        return any(e["actor"].startswith("blue") and e["kind"] == "escalate" for e in self.events)

    def _approver_ok(self, b) -> Tuple[bool, str]:
        if b["role"] == "approver":
            return True, ""
        appr = [x for x in self.blue if x["role"] == "approver"]
        if not appr:
            return True, "no approver in the documents"
        if self.available(appr[0]["agent"], self.round):
            return True, f'approved by {appr[0]["agent"]["name"]}'
        return False, "waiting for approval"

    def _do_blue(self, b, act, t, reason=""):
        E = self.E
        result, note = True, ""
        if act in ("isolate_host", "block_access", "disable_account", "restore_from_backup"):
            ok, note = self._approver_ok(b)
            if not ok:
                self._event("blue", b["id"], act, target=t, success=False, note=note, reason=reason)
                return
        self.blue_actions_done.add((b["id"], act, t))
        skills = b["agent"].get("skills", {})
        if act == "investigate":
            b["investigated"].add(t)
            die = self.roll(self.round, b["id"], act)
            result = die + skills.get("triage", 2) >= 11
            if result and self._red_on(t):
                for x in self.blue:
                    x["confirmed"].add(t)
                note = "attacker found"
            elif result:
                note = "nothing found"
            else:
                note = "missed the signs"
        elif act in ("isolate_host", "block_access", "disable_account"):
            self.contained.add(t)
            for r in self.red:
                r["controls"].discard(t)
                r["creds"].discard(t)
            note = (note + "; " if note else "") + "taken offline / locked"
        elif act == "reset_credentials":
            accts = self.accounts_for.get(t, set()) | ({t} if E[t]["type"] == "Account" else set())
            for r in self.red:
                r["creds"] -= accts
            note = f'reset {len(accts)} account(s)'
        elif act == "patch_or_update":
            ws = [w for w in self.world["weaknesses_of"].get(t, []) if w not in self.patched]
            self.patched |= set(ws)
            note = "fixed: " + ", ".join(E[w]["name"] for w in ws)
        elif act == "restore_from_backup":
            if self.backups_destroyed:
                result, note = False, "backups were destroyed"
            else:
                self.encrypted.discard(t)
                self.restored.add(t)
                self.contained.discard(t)
                note = "restored"
        elif act == "contact_bank":
            die = self.roll(self.round, b["id"], act)
            pending = [f for f in self.fraud if not f["recalled"]]
            result = bool(pending) and die + skills.get("communicate", 2) >= 13
            if result:
                pending[0]["recalled"] = True
                note = "payment recalled"
            else:
                note = "too late to recall"
        elif act == "warn_staff":
            self.staff_warned = True
            note = "staff warned about the scam"
        self._event("blue", b["id"], act, target=t, success=result, note=note, reason=reason)

    # ------------------------------------------------------------ run
    def _event(self, team, actor, kind, tid=None, target=None, success=None, roll=None, mods=None, note="",
               reason=""):
        ev = {"n": len(self.events) + 1, "round": self.round, "time": self.clock_label(max(self.round, 1)),
              "team": team, "actor": actor, "kind": kind}
        if tid:
            ev["technique"] = tid
            ev["technique_name"] = TECHNIQUES[tid][0]
        if target:
            ev["target"] = target
            ev["target_name"] = self.E[target]["name"]
        if success is not None:
            ev["success"] = success
        if roll:
            ev["roll"] = roll
        if mods:
            ev["modifiers"] = [{"why": m[0], "value": m[1]} for m in mods]
        if note:
            ev["note"] = note
        if reason:
            ev["reason"] = reason
        self.events.append(ev)
        if self.log:
            self.log(self._line(ev))
        return ev

    def _line(self, ev) -> str:
        s = f'[{ev["time"]}] {ev["actor"]} {ev["kind"]}'
        if ev.get("technique"):
            s += f' {ev["technique"]}'
        if ev.get("target_name"):
            s += f' -> {ev["target_name"]}'
        if "success" in ev:
            s += " OK" if ev["success"] else " failed"
        if ev.get("note"):
            s += f' ({ev["note"]})'
        return s

    def run(self) -> Dict[str, Any]:
        for rnd in range(1, self.max_rounds + 1):
            self.round = rnd
            active = [r for r in self.red if r["status"] == "active"]
            if not active:
                break
            for r in active:
                self.red_turn(r)
            acted: Set[str] = set()
            for b in self.blue:
                self.blue_turn(b, acted)
        return self.result()

    def result(self) -> Dict[str, Any]:
        E = self.E
        reds = []
        for r in self.red:
            seen = [al for al in self.alerts if al["red"] == r["id"] and al["status"] == "seen"]
            reds.append({
                "id": r["id"], "name": r["agent"]["name"], "archetype": r["arch"], "status": r["status"],
                "goal": GOALS.get(r["arch"]), "goal_reached": r["status"] == "done", "goal_round": r["goal_round"],
                "outcome": r.get("goal"), "first_access": r["first_access"],
                "detected": bool(seen), "first_seen_round": min((al["seen_round"] for al in seen), default=None),
                "weaknesses_used": sorted({E[w]["name"] for w in self.used_weakness.get(r["id"], [])}),
                "path": [f'{e["technique"]} {e["target_name"]}' for e in self.events
                         if e["actor"] == r["id"] and e.get("success") and e.get("technique")
                         and e["kind"] not in ("recon",)],
            })
        names = lambda us: sorted(E[u]["name"] for u in us)
        return {
            "seed": self.seed, "rounds_played": self.round, "max_rounds": self.max_rounds,
            "start": self.clock_label(1), "end": self.clock_label(self.round),
            "brains": {"red": self.red_brain.name, "blue": self.blue_brain.name},
            "red": reds,
            "impact": {
                "stolen": names(self.stolen), "encrypted": names(self.encrypted - self.restored),
                "restored": names(self.restored), "destroyed": names(self.destroyed),
                "manipulated": names(self.manipulated), "backups_destroyed": self.backups_destroyed,
                "fraud": self.fraud,
            },
            "alerts": {"raised": len(self.alerts), "seen": sum(1 for a in self.alerts if a["status"] == "seen"),
                       "missed": sum(1 for a in self.alerts if a["status"] == "missed"),
                       "waiting": sum(1 for a in self.alerts if a["status"] == "waiting"),
                       "by_source": self._alert_sources()},
            "contained": names(self.contained), "patched": names(self.patched),
            "events": self.events, "alert_log": self.alerts,
        }

    def _alert_sources(self) -> Dict[str, Dict[str, int]]:
        out: Dict[str, Dict[str, int]] = {}
        for a in self.alerts:
            d = out.setdefault(a["source"], {"raised": 0, "seen": 0, "missed": 0})
            d["raised"] += 1
            if a["status"] == "seen":
                d["seen"] += 1
            elif a["status"] == "missed":
                d["missed"] += 1
        return dict(sorted(out.items()))
