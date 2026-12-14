"""
Phase 5: mode D, incident response drill.

A drill starts in the middle of an incident at a chosen moment (for example ransomware on a Friday night).
The attacker keeps acting with the round engine, while the response team follows the organisation's own
response plan, read from its documents:

  noticed -> reported to the plan's first contact -> technical help called -> contained -> recovered,
  plus the communication duties the incident creates (call the bank, inform customers).

Every step waits for the person who owns it to be reachable (working hours, contracts). The drill measures
how long each step took, where the plan stalled, which duties had no owner, and what was lost meanwhile.
Then it re-runs with plan improvements (after-hours contact, emergency contract, offline backups, a named
person to inform customers) to show what each one changes.

Simulation only: nothing here touches a real system.
"""

import copy
import json
import re
import statistics
from typing import Any, Callable, Dict, List, Optional, Set

from .agents import _red_agent
from .engine import CyberRun, REMOTE_WORDS, ROUND_HOURS, _has, HELPS

DUTIES = {
    "receive_report": "First person told when someone notices a problem",
    "coordinate": "Leads the response and makes decisions",
    "technical_response": "Investigates, contains and fixes the systems",
    "restore": "Restores systems and data from backups",
    "contact_bank": "Calls the bank to stop or recall a fraudulent payment",
    "notify_customers": "Informs customers (and authorities if required) when their data leaks",
}

SCENARIOS: Dict[str, Dict[str, Any]] = {
    "ransomware_weekend": {
        "title": "Ransomware on a Friday night",
        "archetype": "ransomware_crew",
        "start_day": 4, "start_hour": 20,
        "foothold": "remote_access",
        "story": "A ransomware crew is already inside through remote access and starts moving on Friday at 20:00.",
    },
    "data_breach": {
        "title": "Customer data stolen from the web shop",
        "archetype": "opportunist",
        "start_day": 1, "start_hour": 12,
        "foothold": "web_app",
        "kinds": {"exploit", "spray", "use_creds", "collect", "exfil", "recon"},
        "story": "Attackers have broken into the web shop on Tuesday at noon and go after customer data.",
        "external_notice_rounds": 6,
        "external_notice_by": "a customer or the payment provider reports misuse of card or order data",
    },
    "invoice_fraud": {
        "title": "Fake invoice through a hijacked mailbox",
        "archetype": "fraudster",
        "start_day": 3, "start_hour": 12,
        "foothold": "email",
        "story": "Fraudsters control a staff mailbox on Thursday at noon and prepare a fake supplier invoice.",
    },
    "insider_sunday": {
        "title": "Former employee on a Sunday",
        "archetype": "insider",
        "start_day": 6, "start_hour": 8,
        "foothold": "none",
        "story": "A former employee who still knows a shared password acts on a Sunday morning.",
        "external_notice_rounds": 6,
        "external_notice_by": "staff notice altered or missing data",
    },
}

TECH_ACTIONS_PER_ROUND = 3

IMPROVEMENTS = {
    "after_hours_contact": "Name a person (and phone number) for problems at night and on weekends",
    "emergency_contract": "Sign an emergency response-time contract with the IT provider",
    "offline_backups": "Keep a backup copy offline or in the cloud, and test restores",
    "customer_notification_owner": "Name who informs customers if their data leaks",
}


# ------------------------------------------------------------------ plan
def _persons(world: Dict[str, Any]) -> Dict[str, str]:
    return {world["entities"][u]["name"]: u for u in world["by_type"].get("Person", [])}


def find_plan_text(document_text: str) -> str:
    """The response-plan section of the documents (heading containing 'response plan' or 'incident')."""
    lines = (document_text or "").splitlines()
    start = None
    for i, line in enumerate(lines):
        if line.lstrip().startswith("#") and re.search(r"response plan|incident response|respuesta", line, re.I):
            start = i
            break
    if start is None:
        return ""
    out = [lines[start]]
    level = len(lines[start]) - len(lines[start].lstrip("#"))
    for line in lines[start + 1:]:
        if line.startswith("#") and (len(line) - len(line.lstrip("#"))) <= level:
            break
        out.append(line)
    return "\n".join(out).strip()


def plan_rules(plan_text: str, world: Dict[str, Any]) -> Dict[str, Any]:
    """Read the plan without an LLM: numbered steps, role names, and what the text says is missing."""
    persons = _persons(world)
    text = plan_text.lower()
    duties: Dict[str, Optional[str]] = {d: None for d in DUTIES}
    steps = [re.sub(r"^\s*\d+[.)]\s*", "", l).strip() for l in plan_text.splitlines() if re.match(r"^\s*\d+[.)]", l)]

    def roles_in(s):
        found = []
        for name in sorted(persons, key=len, reverse=True):
            key = re.sub(r"\s*\(.*?\)", "", name).lower()
            if key and key in s.lower() and not any(key in f.lower() for f in found):
                found.append(name)
        return sorted(found, key=lambda n: s.lower().find(re.sub(r"\s*\(.*?\)", "", n).lower()))

    for s in steps:
        names = roles_in(s)
        low = s.lower()
        if re.search(r"\btell|\breport|\binform|\bnotif", low) and names and duties["receive_report"] is None:
            duties["receive_report"] = names[-1]
        if re.search(r"\bcalls?\b|\bcontacts?\b", low) and len(names) >= 2:
            duties["coordinate"] = duties["coordinate"] or names[0]
            duties["technical_response"] = duties["technical_response"] or names[1]
        if re.search(r"decide|lead|coordinat", low) and names:
            duties["technical_response"] = duties["technical_response"] or names[0]
            duties["coordinate"] = duties["coordinate"] or names[0]
        if re.search(r"restor|backup", low) and names:
            duties["restore"] = names[0]
        if re.search(r"\bbank\b", low) and names:
            duties["contact_bank"] = names[0]
        if re.search(r"customer", low) and names and not re.search(r"does not|doesn't|no one|nobody", low):
            duties["notify_customers"] = names[0]
    duties["coordinate"] = duties["coordinate"] or duties["receive_report"]
    stated = []
    if re.search(r"(nobody|no one)[^.]*(night|weekend)", text):
        stated.append("No one is named for nights and weekends.")
    if re.search(r"no contract|no sla|response time", text):
        stated.append("No contract for emergency response time.")
    if re.search(r"(does not|doesn't) say who (informs|tells|notifies) customers|customer", text) and not duties["notify_customers"]:
        stated.append("No one is named to inform customers about a data leak.")
    return {"source": "rules", "steps": steps, "duties": duties,
            "after_hours_cover": not bool(re.search(r"(nobody|no one)[^.]*(night|weekend)", text)),
            "emergency_contract": not bool(re.search(r"no contract", text)),
            "stated_gaps": stated, "text": plan_text}


def plan_llm(plan_text: str, world: Dict[str, Any], llm) -> Optional[Dict[str, Any]]:
    persons = sorted(_persons(world))
    system = ("You read an organisation's incident response plan for a cybersecurity TABLETOP DRILL. "
              "Map each duty to ONE role from the given list, or null if the plan does not give that duty to anyone. "
              "Do not guess: a duty is only assigned if the plan text says so. Answer JSON: "
              '{"steps": ["..."], "duties": {"<duty>": "<role or null>"}, "after_hours_cover": true|false, '
              '"emergency_contract": true|false, "stated_gaps": ["gaps the text itself admits"]}')
    data = llm.chat_json(messages=[{"role": "system", "content": system},
                                   {"role": "user", "content": json.dumps(
                                       {"plan": plan_text, "roles": persons, "duties": DUTIES}, ensure_ascii=False)}],
                         temperature=0.0, max_tokens=800)
    duties = {}
    for d in DUTIES:
        v = (data.get("duties") or {}).get(d)
        duties[d] = v if v in persons else None
    return {"source": "llm", "steps": [str(s) for s in data.get("steps") or []][:12], "duties": duties,
            "after_hours_cover": bool(data.get("after_hours_cover")),
            "emergency_contract": bool(data.get("emergency_contract")),
            "stated_gaps": [str(s) for s in data.get("stated_gaps") or []][:8], "text": plan_text}


def read_plan(document_text: str, world: Dict[str, Any], llm=None) -> Dict[str, Any]:
    text = find_plan_text(document_text)
    if not text:
        return {"source": "none", "steps": [], "duties": {d: None for d in DUTIES}, "after_hours_cover": False,
                "emergency_contract": False, "stated_gaps": ["No incident response plan was found in the documents."],
                "text": ""}
    rules = plan_rules(text, world)
    if llm is None:
        return rules
    try:
        got = plan_llm(text, world, llm)
    except Exception:
        return rules
    # The rules reading wins where the LLM left a duty empty but the steps clearly name someone.
    for d, v in rules["duties"].items():
        if got["duties"].get(d) is None and v is not None and d not in ("notify_customers",):
            got["duties"][d] = v
    got["after_hours_cover"] = got["after_hours_cover"] and rules["after_hours_cover"]
    got["emergency_contract"] = got["emergency_contract"] and rules["emergency_contract"]
    return got


# ------------------------------------------------------------------ the drill
class DrillRun(CyberRun):
    def __init__(self, world, roster, scenario: str, plan: Dict[str, Any], seed: int, max_rounds: int = 42,
                 improvements: Optional[Set[str]] = None):
        sc = SCENARIOS[scenario]
        self.scenario, self.sc = scenario, sc
        self.plan = copy.deepcopy(plan)
        self.improvements = set(improvements or ())
        persons = _persons(world)
        self.duty_owner: Dict[str, Optional[str]] = {d: persons.get(n) if n else None
                                                     for d, n in self.plan["duties"].items()}
        if "customer_notification_owner" in self.improvements and not self.duty_owner["notify_customers"]:
            self.duty_owner["notify_customers"] = self.duty_owner["coordinate"] or self.duty_owner["receive_report"]

        r2 = copy.deepcopy(roster)
        attacker = next((a for a in r2["red"] if a["archetype"] == sc["archetype"]), None)
        if attacker is None:
            attacker = _red_agent(1, sc["archetype"], world, None)
        r2["red"] = [attacker]
        tech = self.duty_owner["technical_response"]
        front = {self.duty_owner["receive_report"], self.duty_owner["coordinate"]}
        for b in r2["blue"]:
            av = b.setdefault("availability", {})
            if b.get("source_entity") in front and "after_hours_contact" in self.improvements:
                av["off_hours_cover"] = True
            if b.get("source_entity") == tech and "emergency_contract" in self.improvements:
                av["off_hours_cover"] = True
                av["response_delay_rounds"] = 1
            if not self.plan.get("after_hours_cover") and not (
                    "after_hours_contact" in self.improvements and b.get("source_entity") in front) and not (
                    "emergency_contract" in self.improvements and b.get("source_entity") == tech):
                av["off_hours_cover"] = False
        super().__init__(world, r2, seed=seed, max_rounds=max_rounds, start_day=sc["start_day"],
                         start_hour=sc["start_hour"])
        self.offline_backups = "offline_backups" in self.improvements
        self.m: Dict[str, Optional[int]] = {k: None for k in (
            "noticed", "reported", "help_called", "help_started", "contained", "recovered", "bank_contacted",
            "customers_notified", "data_stolen", "data_stolen_known", "encrypted", "fraud")}
        self.noticed_by = None
        self.waits: List[Dict[str, Any]] = []
        self.issues: List[str] = []
        self.unowned_needed: Set[str] = set()
        self.restore_failed = False
        self.external_due: Optional[int] = None
        self._place_attacker()

    # -------------------------------------------------- setup
    def _place_attacker(self):
        r = self.red[0]
        E = self.E
        how = self.sc["foothold"]
        if how == "remote_access":
            svc = [u for u in sorted(self.entry) if _has(self._text(u), REMOTE_WORDS)]
            for u in svc[:1]:
                self._gain(r, u)
                self._remote_host(r, u)
                for h in self.hosts[u]:
                    r["creds"] |= self.accounts_for[h]
        elif how == "web_app":
            apps = [u for u in sorted(self.entry) if E[u]["type"] == "Service" and
                    self._weak_hit([u] + sorted(self.hosts[u]), HELPS["T1190"])]
            for u in apps[:1]:
                self._gain(r, u)
        elif how == "email":
            for a in self.email_accounts[:1]:
                r["creds"].add(a)
                self._gain(r, a)
        if r["first_access"]:
            r["first_access"]["technique"] = "already inside"
        self._event("red", r["id"], "incident starts", note=self.sc["story"])

    def red_options(self, r):
        opts = super().red_options(r)
        kinds = self.sc.get("kinds")
        return [o for o in opts if o["kind"] in kinds] if kinds else opts

    # -------------------------------------------------- availability
    def shop_open(self, rnd: int) -> bool:
        d, h = self.clock(rnd)
        return d < 6 and 8 <= h < 18

    def person_ok(self, person: Optional[str], rnd: int) -> bool:
        if not person:
            return False
        agents = [b for b in self.blue if b["agent"].get("source_entity") == person]
        if agents:
            return any(self.available(b["agent"], rnd) for b in agents)
        return self.shop_open(rnd)

    def _blue_of(self, person: Optional[str], action: Optional[str] = None):
        for b in self.blue:
            if b["agent"].get("source_entity") == person and (
                    action is None or action in {a["id"] for a in b["agent"].get("actions", [])}):
                return b
        return None

    def _name(self, person: Optional[str]) -> str:
        return self.E[person]["name"] if person else "nobody"

    def _wait(self, step: str, who: Optional[str], reason: str):
        if self.waits and self.waits[-1]["step"] == step and self.waits[-1]["end"] == self.round - 1:
            self.waits[-1]["end"] = self.round
            self.waits[-1]["rounds"] += 1
        else:
            self.waits.append({"step": step, "who": self._name(who), "reason": reason, "start": self.round,
                               "end": self.round, "rounds": 1})

    # -------------------------------------------------- the loop
    def run(self) -> Dict[str, Any]:
        for rnd in range(1, self.max_rounds + 1):
            self.round = rnd
            r = self.red[0]
            if r["status"] == "active" and (r["controls"] or r["creds"] or r["arch"] == "insider"):
                self.red_turn(r)
            self._track_impact()
            self._respond()
            if self._finished():
                break
        return self.drill_result()

    def _track_impact(self):
        if self.stolen and self.m["data_stolen"] is None:
            self.m["data_stolen"] = self.round
            n = self.sc.get("external_notice_rounds")
            if n:
                self.external_due = self.round + n
        if (self.encrypted - self.restored) and self.m["encrypted"] is None:
            self.m["encrypted"] = self.round
        if self.fraud and self.m["fraud"] is None:
            self.m["fraud"] = self.round
        if self.manipulated and self.external_due is None and self.sc.get("external_notice_rounds"):
            self.external_due = self.round + self.sc["external_notice_rounds"]

    def _respond(self):
        rnd = self.round
        m = self.m
        # 1. noticing
        if m["noticed"] is None:
            for al in self.alerts:
                if al["obvious"] and (self.shop_open(rnd) or any(self.available(b["agent"], rnd) for b in self.blue)):
                    m["noticed"], self.noticed_by = rnd, "staff at work (" + al["source"] + ")"
                    break
                for wid in al["watchers"]:
                    b = next((x for x in self.blue if x["id"] == wid), None)
                    if b and self.available(b["agent"], rnd):
                        m["noticed"], self.noticed_by = rnd, f'{b["agent"]["name"]} ({al["source"]})'
                        break
                if m["noticed"]:
                    break
            if m["noticed"] is None and self.external_due is not None and rnd >= self.external_due:
                m["noticed"], self.noticed_by = rnd, self.sc.get("external_notice_by", "someone outside")
            if m["noticed"] is None:
                if any(al["obvious"] for al in self.alerts):
                    self._wait("notice", None, "nobody at work to see it")
                return
            if self.stolen:
                m["data_stolen_known"] = rnd
        elif self.stolen and m["data_stolen_known"] is None and (
                (self.external_due is not None and rnd >= self.external_due) or m["help_started"]):
            m["data_stolen_known"] = rnd

        # 2. report to the plan's first contact
        first = self.duty_owner["receive_report"] or self.duty_owner["coordinate"]
        if m["reported"] is None:
            if not first:
                self.unowned_needed.add("receive_report")
                first = self.duty_owner["technical_response"]
            if self.person_ok(first, rnd):
                m["reported"] = rnd
                self._event("blue", "plan", "problem reported", note=f"to {self._name(first)}")
            else:
                self._wait("report", first, "not reachable at this hour")
                return

        # 3. call technical help
        tech = self.duty_owner["technical_response"]
        coord = self.duty_owner["coordinate"] or first
        if m["help_called"] is None:
            if not tech:
                self.unowned_needed.add("technical_response")
                return
            if self.person_ok(coord, rnd):
                m["help_called"] = rnd
                self._event("blue", "plan", "technical help called", note=f"{self._name(coord)} calls {self._name(tech)}")
            else:
                self._wait("call help", coord, "not reachable at this hour")
        tb = self._blue_of(tech)
        if m["help_called"] is not None and tb:
            delay = tb["agent"].get("availability", {}).get("response_delay_rounds") or 1
            ready_at = m["help_called"] + delay - 1
            if rnd < ready_at:
                self._wait("help arrives", tech, f"{delay * ROUND_HOURS} h response time, no emergency contract"
                           if delay > 1 else "response delay")
            elif not self.available(tb["agent"], rnd):
                self._wait("help arrives", tech, "outside working hours")
            else:
                if m["help_started"] is None:
                    m["help_started"] = rnd
                for _ in range(TECH_ACTIONS_PER_ROUND):   # a 4-hour block of work
                    if not self._technical_step(tb):
                        break

        # 4. communication duties
        if self.fraud and m["bank_contacted"] is None:
            who = self.duty_owner["contact_bank"]
            if not who:
                self.unowned_needed.add("contact_bank")
                who = coord   # someone usually does it anyway, without a plan
            if self.person_ok(who, rnd):
                m["bank_contacted"] = rnd
                b = self._blue_of(who)
                skill = b["agent"].get("skills", {}).get("communicate", 2) if b else 2
                late = rnd - (m["fraud"] or rnd)
                ok = self.roll(rnd, "bank") + skill - late >= 12
                if ok:
                    self.fraud[0]["recalled"] = True
                self._event("blue", "plan", "bank contacted", success=ok,
                            note=("payment recalled" if ok else "too late to recall") + f" by {self._name(who)}")
            else:
                self._wait("call bank", who, "not reachable at this hour")
        if m["data_stolen_known"] is not None and m["customers_notified"] is None:
            who = self.duty_owner["notify_customers"]
            if not who:
                self.unowned_needed.add("notify_customers")
            elif self.person_ok(who, rnd):
                m["customers_notified"] = rnd
                self._event("blue", "plan", "customers informed", note=f"by {self._name(who)}")
            else:
                self._wait("inform customers", who, "not reachable at this hour")

    def _technical_step(self, tb):
        r = self.red[0]
        t_inv = "incident"
        if t_inv not in tb["investigated"]:
            tb["investigated"].add(t_inv)
            ok = self.roll(self.round, tb["id"], "investigate") + tb["agent"].get("skills", {}).get("triage", 2) >= 9
            self._event("blue", tb["id"], "investigate", success=ok,
                        note="found the attacker's footholds" if ok else "did not find everything yet")
            if not ok:
                tb["investigated"].discard(t_inv)
            return False
        for u in sorted(r["controls"]):
            if u in self.contained:
                continue
            tt = self.E[u]["type"]
            act = {"Account": "disable_account", "Asset": "isolate_host", "Service": "block_access"}.get(tt)
            if act:
                before = len(self.contained)
                self._do_blue(tb, act, u)
                return len(self.contained) > before   # False when waiting for approval
        if r["creds"]:
            target = sorted(r["creds"])[0]
            self._do_blue(tb, "reset_credentials", target)
            r["creds"] = set()
            return True
        if self.m["contained"] is None:
            self.m["contained"] = self.round
            self._event("blue", "plan", "contained", note="attacker has no access left")
        broken = sorted(self.encrypted - self.restored)
        if broken:
            usable = self.offline_backups or (not self.backups_destroyed and not any(
                d in self.encrypted for d in self.backup_stores))
            if not usable:
                if not self.restore_failed:
                    self.restore_failed = True
                    self._event("blue", tb["id"], "restore_from_backup", success=False,
                                note="backups were on the encrypted NAS or destroyed; nothing to restore from")
                return False
            u = broken[0]
            self.encrypted.discard(u)
            self.restored.add(u)
            self.contained.discard(u)
            self._event("blue", tb["id"], "restore_from_backup", target=u, success=True, note="restored")
            return True
        if self.m["recovered"] is None and not self.restore_failed:
            self.m["recovered"] = self.round
            self._event("blue", "plan", "recovered", note="systems back")
        return False

    def _finished(self) -> bool:
        m = self.m
        r = self.red[0]
        attacker_done = r["status"] != "active" or (not r["controls"] and not r["creds"] and m["contained"])
        comms = (not self.fraud or m["bank_contacted"]) and (m["data_stolen_known"] is None or m["customers_notified"]
                                                            or not self.duty_owner["notify_customers"])
        return bool(attacker_done and (m["recovered"] or self.restore_failed) and comms and m["contained"])

    # -------------------------------------------------- result
    def hours(self, rnd: Optional[int]) -> Optional[int]:
        return None if rnd is None else (rnd - 1) * ROUND_HOURS

    def drill_result(self) -> Dict[str, Any]:
        base = self.result()
        m = self.m
        return {
            "scenario": self.scenario, "seed": self.seed, "improvements": sorted(self.improvements),
            "start": self.clock_label(1), "rounds_played": self.round,
            "milestones_hours": {k: self.hours(v) for k, v in m.items()},
            "milestones_time": {k: (self.clock_label(v) if v else None) for k, v in m.items()},
            "noticed_by": self.noticed_by,
            "waits": [{**w, "hours": w["rounds"] * ROUND_HOURS, "from": self.clock_label(w["start"])} for w in self.waits],
            "restore_failed": self.restore_failed,
            "unowned_duties_needed": sorted(self.unowned_needed),
            "impact": base["impact"], "attacker": base["red"][0],
            "events": base["events"],
        }


# ------------------------------------------------------------------ batches and findings
def _median(xs: List[Optional[int]]) -> Optional[float]:
    xs = [x for x in xs if x is not None]
    return round(statistics.median(xs), 1) if xs else None


def drill_batch(world, roster, plan, scenario: str, runs: int, seed: int, max_rounds: int = 42,
                improvements: Optional[Set[str]] = None) -> Dict[str, Any]:
    res = [DrillRun(world, roster, scenario, plan, seed + i, max_rounds, improvements).run() for i in range(runs)]
    n = len(res)
    ms = {k: [r["milestones_hours"][k] for r in res] for k in res[0]["milestones_hours"]}
    waits: Dict[str, List[int]] = {}
    for r in res:
        per_run: Dict[str, int] = {}
        for w in r["waits"]:
            k = f'{w["step"]}: {w["who"]} ({w["reason"]})'
            per_run[k] = per_run.get(k, 0) + w["hours"]
        for k, h in per_run.items():
            waits.setdefault(k, []).append(h)
    unowned = {}
    for r in res:
        for d in r["unowned_duties_needed"]:
            unowned[d] = unowned.get(d, 0) + 1
    return {
        "scenario": scenario, "title": SCENARIOS[scenario]["title"], "runs": n, "first_seed": seed,
        "improvements": sorted(improvements or ()),
        "median_hours": {k: _median(v) for k, v in ms.items()},
        "reached": {k: sum(1 for x in v if x is not None) for k, v in ms.items()},
        "waits": {k: {"runs": len(v), "median_hours": _median(v), "total_hours": sum(v)}
                  for k, v in sorted(waits.items(), key=lambda x: (-len(x[1]), x[0]))},
        "restore_failed": sum(1 for r in res if r["restore_failed"]),
        "unowned_duties": unowned,
        "data_stolen": sum(1 for r in res if r["impact"]["stolen"]),
        "encrypted_at_end": sum(1 for r in res if r["impact"]["encrypted"]),
        "fraud": sum(len(r["impact"]["fraud"]) for r in res),
        "fraud_recalled": sum(1 for r in res for f in r["impact"]["fraud"] if f["recalled"]),
        "attacker_goal": sum(1 for r in res if r["attacker"]["goal_reached"]),
        "example": max(res, key=lambda r: (len(r["waits"]), r["rounds_played"])),
    }


def findings(plan: Dict[str, Any], batches: Dict[str, Dict[str, Any]]) -> List[Dict[str, str]]:
    """Gaps the drill exposed, each with the evidence that shows it."""
    out = []
    night = [(s, k, v) for s, b in batches.items() for k, v in b["waits"].items()
             if "not reachable" in k or "nobody at work" in k or "outside working hours" in k]
    if night:
        s, k, v = max(night, key=lambda x: x[2]["total_hours"])
        step, rest = k.split(": ", 1)
        who, why = rest.split(" (", 1)
        out.append({"gap": "No one is reachable at night or on weekends",
                    "evidence": f'{batches[s]["title"]}: the step "{step}" waited for {who} ({why} in '
                                f'{v["runs"]} of {batches[s]["runs"]} runs, about {v["median_hours"]:g} h lost per run.',
                    "in_plan": "stated" if not plan.get("after_hours_cover") else "not stated"})
    slow = [(s, k, v) for s, b in batches.items() for k, v in b["waits"].items() if "response time" in k]
    if slow:
        s, k, v = max(slow, key=lambda x: (x[2]["median_hours"] or 0))
        out.append({"gap": "Technical help arrives late (no emergency response contract)",
                    "evidence": f'{batches[s]["title"]}: waited about {v["median_hours"]:g} h for help in {v["runs"]} '
                                f'of {batches[s]["runs"]} runs.',
                    "in_plan": "stated" if not plan.get("emergency_contract") else "not stated"})
    for d, label in DUTIES.items():
        hits = [(s, b["unowned_duties"][d]) for s, b in batches.items() if b["unowned_duties"].get(d)]
        if hits:
            s, n = max(hits, key=lambda x: x[1])
            out.append({"gap": f"Nobody owns this duty: {label.lower()}",
                        "evidence": f'{batches[s]["title"]}: the duty was needed in {n} of {batches[s]["runs"]} runs '
                                    f'and the plan names no one.',
                        "in_plan": "stated" if any(w in " ".join(plan.get("stated_gaps", [])).lower()
                                                   for w in label.lower().split()[:2]) else "not stated"})
    fails = [(s, b["restore_failed"]) for s, b in batches.items() if b["restore_failed"]]
    if fails:
        s, n = max(fails, key=lambda x: x[1])
        out.append({"gap": "Restoring from backup fails",
                    "evidence": f'{batches[s]["title"]}: restore failed in {n} of {batches[s]["runs"]} runs because '
                                f'the only backups were encrypted or destroyed with the NAS.',
                    "in_plan": "not stated (the plan relies on the NAS backups)"})
    return out


def run_drill(world, roster, plan, scenarios: Optional[List[str]] = None, runs: int = 20, seed: int = 1,
              max_rounds: int = 42, progress: Optional[Callable[[str], None]] = None) -> Dict[str, Any]:
    scenarios = scenarios or list(SCENARIOS)
    base = {}
    for s in scenarios:
        if progress:
            progress(f"drill: {SCENARIOS[s]['title']}")
        base[s] = drill_batch(world, roster, plan, s, runs, seed, max_rounds)
    improved = {}
    for imp in list(IMPROVEMENTS) + ["all"]:
        if progress:
            progress(f"what-if: {imp}")
        imps = set(IMPROVEMENTS) if imp == "all" else {imp}
        improved[imp] = {s: drill_batch(world, roster, plan, s, runs, seed, max_rounds, imps) for s in scenarios}
    return {"plan": plan, "scenarios": scenarios, "runs": runs, "first_seed": seed, "max_rounds": max_rounds,
            "baseline": base, "improved": improved, "findings": findings(plan, base)}


# ------------------------------------------------------------------ report
MILESTONE_LABELS = [
    ("noticed", "Noticed"), ("reported", "Owner of first contact told"), ("help_started", "Technical help at work"),
    ("contained", "Attacker shut out"), ("recovered", "Systems back"), ("customers_notified", "Customers informed"),
    ("bank_contacted", "Bank called"),
]


def _h(v, reached, runs) -> str:
    if v is None:
        return "never"
    days = f" ({v / 24:.1f} days)" if v >= 48 else ""
    return f"{v:g} h{days}" + ("" if reached == runs else f" · {reached}/{runs} runs")


def drill_markdown(d: Dict[str, Any], llm_text: Optional[str] = None) -> str:
    plan, base = d["plan"], d["baseline"]
    L = ["# Incident response drill", "",
         "> **SIMULATION.** A tabletop drill run by a model with made-up dice. Times are estimates of how the "
         "written plan would play out, not predictions. Nothing touched a real system.", ""]
    if llm_text:
        L += ["## Summary", "", llm_text, ""]
    L += ["## The plan as written", ""]
    if plan.get("text"):
        L += [f"Read from the documents ({'by the AI, checked by rules' if plan['source'] == 'llm' else 'by rules'}):", ""]
        L += [f"{i}. {s}" for i, s in enumerate(plan["steps"], 1)] + [""]
    L += ["| Duty | Who the plan names |", "|---|---|"]
    L += [f"| {DUTIES[k]} | {v or '**nobody**'} |" for k, v in plan["duties"].items()]
    L += ["", f"Cover at night and on weekends: **{'yes' if plan['after_hours_cover'] else 'no'}**. "
              f"Emergency response contract: **{'yes' if plan['emergency_contract'] else 'no'}**.", ""]
    L += ["## Gaps the drill found", "", "| Gap | Evidence | Does the plan admit it? |", "|---|---|---|"]
    L += [f"| {f['gap']} | {f['evidence']} | {f['in_plan']} |" for f in d["findings"]] or ["| none | | |"]
    L += ["", "## How each incident went", "",
          f"Median hours from the start of the incident, over {d['runs']} runs per scenario "
          "(when a step happened in only some runs, the median is over those runs).", ""]
    for s, b in base.items():
        sc = SCENARIOS[s]
        n = b["runs"]
        L += [f"### {b['title']}", "", sc["story"], "", "| Step | When |", "|---|---|"]
        for k, label in MILESTONE_LABELS:
            if k in ("customers_notified",) and not b["reached"]["data_stolen_known"]:
                continue
            if k == "bank_contacted" and not b["fraud"]:
                continue
            L.append(f"| {label} | {_h(b['median_hours'][k], b['reached'][k], n)} |")
        L += [""]
        loss = []
        if b["encrypted_at_end"] or b["restore_failed"]:
            loss.append(f"systems still encrypted at the end in {b['encrypted_at_end']} of {n} runs; "
                        f"restore from backup failed in {b['restore_failed']}")
        if b["data_stolen"]:
            loss.append(f"customer or business data stolen in {b['data_stolen']} of {n} runs")
        if b["fraud"]:
            loss.append(f"{b['fraud']} fraudulent payments, {b['fraud_recalled']} recalled in time")
        if b["attacker_goal"]:
            loss.append(f"the attacker reached its goal in {b['attacker_goal']} of {n} runs")
        if loss:
            L += ["Losses: " + "; ".join(loss) + ".", ""]
        if b["waits"]:
            L += ["| Where the response stalled | Runs | Median hours lost per run |", "|---|---|---|"]
            L += [f"| {k} | {v['runs']} | {v['median_hours']:g} |" for k, v in list(b["waits"].items())[:6]]
            L += [""]
    L += ["## What plan improvements would change", "",
          "The same runs (same dice) repeated with each improvement. Cells: median hours until the attacker "
          "was shut out / until systems were back; restore failures; customers informed.", ""]
    cols = list(base)
    L += ["| Improvement | " + " | ".join(base[s]["title"] for s in cols) + " |", "|---|" + "---|" * len(cols)]

    def cell(b):
        mh, n = b["median_hours"], b["runs"]
        out = " / ".join("never" if mh[k] is None else f"{mh[k]:g}" for k in ("contained", "recovered")) + " h"
        if b["restore_failed"]:
            out += f"; restore failed {b['restore_failed']}/{n}"
        if b["reached"]["data_stolen_known"]:
            out += f"; customers told {b['reached']['customers_notified']}/{b['reached']['data_stolen_known']}"
        if b["fraud"]:
            out += f"; payments recalled {b['fraud_recalled']}/{b['fraud']}"
        return out
    L.append("| *Plan as written* | " + " | ".join(cell(base[s]) for s in cols) + " |")
    for imp, by in d["improved"].items():
        name = "**All four together**" if imp == "all" else IMPROVEMENTS[imp]
        L.append(f"| {name} | " + " | ".join(cell(by[s]) for s in cols) + " |")
    ex = max(base.values(), key=lambda b: (b["restore_failed"], b["runs"]))["example"]
    L += ["", f"## Example: {SCENARIOS[ex['scenario']]['title']} (seed {ex['seed']})", ""]
    L += ["Attacker steps that failed are left out; every response step is shown.", ""]
    shown = [e for e in ex["events"] if e["team"] != "red" or e.get("success") is not False]
    for e in shown[:60]:
        ok = "" if e.get("success") is None else (" ✓" if e["success"] else " ✗")
        what = " ".join(x for x in (e.get("technique_name") or e.get("technique") or "", e.get("target_name") or "") if x)
        L.append(f"- `{e['time']}` **{e['actor']}** {e['kind']}{(': ' + what) if what else ''}{ok}"
                 f"{(' — ' + e['note']) if e.get('note') else ''}")
    L += ["", "## Method", "",
          "- The attacker acts with the same round engine as the attack/defense simulation (4-hour rounds, "
          "ATT&CK techniques, dice), starting already inside.",
          "- The response follows the plan's own steps. A step waits until the person who owns it is reachable "
          "(working hours, weekends, contract response time). A duty nobody owns is not done, except calling the "
          "bank, which the coordinator does late and without a plan.",
          "- Improvements are tested with the same dice, so differences come from the improvement, not luck.",
          "- Simulation only; technique level; nothing was run against a real system.", ""]
    return "\n".join(L)


def llm_drill_summary(d: Dict[str, Any], llm) -> Optional[str]:
    from .report import NUM, _numbers   # same number guard as the attack/defense report
    facts = {"findings": d["findings"],
             "scenarios": {b["title"]: {"median_hours": b["median_hours"], "runs": b["runs"],
                                        "restore_failed": b["restore_failed"], "data_stolen": b["data_stolen"]}
                           for b in d["baseline"].values()},
             "all_improvements": {b["title"]: b["median_hours"]["contained"] for b in d["improved"]["all"].values()}}
    text = llm.chat(messages=[
        {"role": "system", "content": "You write the summary of a cybersecurity TABLETOP drill for a small-business "
                                      "owner. 4-6 plain sentences: the biggest gaps in the response plan, what they "
                                      "cost in hours or losses, and the first improvements to make. Use only numbers "
                                      "that appear in the facts. No technical commands."},
        {"role": "user", "content": json.dumps(facts, ensure_ascii=False)}], temperature=0.2, max_tokens=400).strip()
    allowed = set()
    for n in _numbers(facts) | {str(i) for i in range(0, 11)}:
        allowed |= {n, f"{float(n):g}"}
        if float(n) >= 24:
            allowed |= {f"{float(n) / 24:.1f}", f"{float(n) / 24:g}"}   # hours given as days
    return text if text and all(n in allowed for n in NUM.findall(text)) else None


def generate_drill(sim_dir: str, document_text: str, runs: int = 20, seed: int = 1, max_rounds: int = 42,
                   scenarios: Optional[List[str]] = None, use_llm: bool = False) -> Dict[str, Any]:
    with open(f"{sim_dir}/cyber_world.json", encoding="utf-8") as f:
        world = json.load(f)
    with open(f"{sim_dir}/cyber_agents.json", encoding="utf-8") as f:
        roster = json.load(f)
    llm = None
    if use_llm:
        from ..utils.llm_client import LLMClient
        llm = LLMClient()
    plan = read_plan(document_text, world, llm)
    d = run_drill(world, roster, plan, scenarios=scenarios, runs=runs, seed=seed, max_rounds=max_rounds)
    summary = None
    if llm:
        try:
            summary = llm_drill_summary(d, llm)
        except Exception:
            summary = None
    d["summary"] = summary
    d["markdown"] = drill_markdown(d, summary)
    for b in list(d["baseline"].values()) + [b for by in d["improved"].values() for b in by.values()]:
        if b is not d["baseline"].get(b["scenario"]):
            b.pop("example", None)
    with open(f"{sim_dir}/cyber_drill.json", "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False, indent=1)
    return d
