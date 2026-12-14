"""
Phase 6: mode C, phishing awareness.

For every staff role the model knows, this estimates how likely each kind of phishing message is to work and
what it would cost, simulates campaigns with seeded dice, and tests what training (per role) and settings would
change. It ends with training examples of the riskiest messages.

Safety:
  - Every example message is marked SIMULATION in its subject and body.
  - No working links, addresses or attachments: links are written as "[link removed]" and sender domains end in
    ".invalid", a name that can never exist on the internet.
  - Techniques are named at the ATT&CK level; nothing here sends email or touches a real system.
"""

import json
import random
import re
import statistics
from typing import Any, Dict, List, Optional

from .agents import CLICK_RISK_BY_TRAINING, REPORT_RATE_BY_TRAINING, TRAINING_LEVELS, _level

SIM_MARK = "SIMULATION"
# Each lure: who it fits, how convincing it is, what a click (or reply) gives the attacker, and its red flags.
LURES: Dict[str, Dict[str, Any]] = {
    "bank_details_change": {
        "title": "A supplier asks to change its bank details", "technique": "T1566",
        "fits": lambda p: p["handles_payments"], "strength": 1.3, "outcome": "payment",
        "red_flags": ["asks to change bank details by email", "urgency (\"pay today or the order stops\")",
                      "sender domain differs by one letter from the real supplier's"],
        "stop": "call the supplier on a number you already had, never one from the email",
    },
    "invoice_attachment": {
        "title": "An overdue invoice arrives as an attachment", "technique": "T1566.001",
        "fits": lambda p: p["reads_email"], "strength": 1.0, "boost": lambda p: 1.25 if p["handles_payments"] else 1.0,
        "outcome": "malware",
        "red_flags": ["unexpected attachment that asks to \"enable editing\" or \"enable content\"",
                      "invoice for an order nobody remembers", "generic greeting"],
        "stop": "open invoices only from known suppliers and check them in the accounting system",
    },
    "password_expiry": {
        "title": "\"Your email password expires today\"", "technique": "T1566.002",
        "fits": lambda p: p["reads_email"], "strength": 1.0, "outcome": "mailbox",
        "red_flags": ["sign-in link in an email", "deadline of a few hours", "page address that is not the provider's"],
        "stop": "go to the email provider's site yourself instead of using the link",
    },
    "boss_urgent_request": {
        "title": "The owner \"urgently\" asks for a transfer or gift cards", "technique": "T1566",
        "fits": lambda p: (p["handles_payments"] or p["frontline"]) and not p["is_owner"], "strength": 1.2,
        "outcome": "payment",
        "red_flags": ["writes from a personal address", "\"I'm in a meeting, don't call\"", "gift cards or a new account"],
        "stop": "confirm by phone or in person with the owner before paying anything",
    },
    "remote_support": {
        "title": "\"IT support\" asks to install a remote-access tool", "technique": "T1566.002",
        "fits": lambda p: p["uses_pc"] and not p["is_it"], "strength": 0.9, "outcome": "remote_access",
        "followup": "T1219",
        "red_flags": ["support you did not ask for", "asks to install a program or read out a code",
                      "the usual IT person never works this way"],
        "stop": "call the IT contractor on the known number before letting anyone connect",
    },
    "delivery_notice": {
        "title": "A parcel delivery failed", "technique": "T1566.002",
        "fits": lambda p: p["reads_email"] or p["frontline"], "strength": 0.8,
        "boost": lambda p: 1.3 if p["frontline"] else 1.0, "outcome": "credentials",
        "red_flags": ["small fee to \"release\" the parcel", "tracking link to an odd address", "no order number"],
        "stop": "check deliveries on the carrier's own site or with the supplier",
    },
    "admin_panel_alert": {
        "title": "\"Security alert: log in to update your web shop\"", "technique": "T1566.002",
        "fits": lambda p: p["web_admin"], "strength": 1.3, "outcome": "admin_credentials",
        "red_flags": ["alert that you must fix by logging in through the email", "threat to suspend the shop",
                      "sender is not the hosting provider's usual address"],
        "stop": "log in through your own bookmark and check for real alerts there",
    },
}

OUTCOME_LABEL = {
    "payment": "money paid to the attacker", "malware": "malware on a work computer",
    "mailbox": "mailbox taken over", "remote_access": "attacker connected to a work computer",
    "credentials": "a password stolen", "admin_credentials": "web shop admin taken over",
}

SERIOUS = {"payment", "malware", "remote_access", "admin_credentials"}   # what counts as serious damage

SETTINGS = {
    "mfa_email": "Turn on multi-factor sign-in for email and admin accounts",
    "callback_enforced": "Enforce the call-back rule for every new bank account (no exceptions)",
    "attachment_filter": "Filter risky attachments (macros, archives) at the email provider",
    "report_button": "A one-click \"report phishing\" button and a named person who warns everyone",
}
TRAINED_LEVEL = 2   # "regular" training


# ------------------------------------------------------------------ people
def _org_name(world) -> str:
    orgs = world["by_type"].get("Organization", [])
    if not orgs:
        return "the organisation"
    count = {u: 0 for u in orgs}
    for l in world.get("links", []):
        for k in ("source", "target"):
            if l.get(k) in count:
                count[l[k]] += 1
    outside = re.compile(r"provider|vendor|bank|contractor|supplier|hosting|isp\b|proveedor", re.I)
    legal = re.compile(r"\b(srl|s\.?a\.?|llc|inc|ltd|gmbh|corp|eirl|sas)\b\.?", re.I)
    return world["entities"][max(orgs, key=lambda u: (not outside.search(world["entities"][u]["name"]),
                                                      bool(legal.search(world["entities"][u]["name"])),
                                                      count[u], world["entities"][u]["name"]))]["name"]


def _doc_training(name: str, document_text: str) -> Optional[int]:
    """Training level for a role from a documents table row such as '| Cashiers (4) | ... | None |'."""
    key = re.sub(r"\s*\(.*?\)", "", name).strip().lower()
    for line in (document_text or "").splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) >= 2 and re.sub(r"\s*\(.*?\)", "", cells[0]).strip().lower() == key:
            last = cells[-1].lower()
            if re.fullmatch(r"(none|no|basic|regular|annual|advanced|yearly|monthly|ninguno|ninguna|b[aá]sico)", last):
                return _level(last, TRAINING_LEVELS, 1)
    return None


def people(world: Dict[str, Any], roster: Dict[str, Any], document_text: str = "") -> List[Dict[str, Any]]:
    ents = world["entities"]
    per_person_mail = any(re.search(r"one per person|each person|every (person|employee)|per employee",
                                    json.dumps(ents[u], ensure_ascii=False), re.I)
                          for u in world["by_type"].get("Account", []) if "mail" in ents[u]["name"].lower()) or \
        bool(re.search(r"e-?mail accounts?\W[^\n]{0,40}(one per person|each person|every (person|employee))",
                       document_text or "", re.I))
    out = []
    for s in roster.get("staff", []):
        e = ents.get(s["source_entity"], {})
        text = (s["name"] + " " + json.dumps(e, ensure_ascii=False)).lower()
        raw = str(e.get("attributes", {}).get("security_training") or "")
        level = _level(raw, TRAINING_LEVELS, 1) if raw else _doc_training(s["name"], document_text)
        known = level is not None
        level = 1 if level is None else level
        h = s["habits"]
        m = re.search(r"\((\d+)\)", s["name"])
        uses = " ".join(s.get("uses", [])).lower()
        frontline = h.get("workload") == "high"
        out.append({
            "id": s["id"], "name": s["name"], "source_entity": s["source_entity"],
            "headcount": int(m.group(1)) if m else 1,
            "training": level, "training_known": known,
            "training_label": raw or ({0: "None", 1: "Basic", 2: "Regular", 3: "Advanced"}[level] if known else "unknown"),
            "frontline": frontline, "workload": h.get("workload"),
            "reads_email": bool(h.get("reads_email") or "mail" in text or per_person_mail),
            "handles_payments": bool(h.get("handles_payments")),
            "admin": bool(h.get("admin_access")),
            "is_owner": bool(re.search(r"\bowner\b|director|ceo|due[nñ]o", s["name"].lower())),
            "is_it": bool(re.search(r"\bit\b|admin|contractor|tecn", s["name"].lower())),
            "uses_pc": bool(re.search(r"\bpc\b|laptop|computer|desktop|workstation", uses)),
            "web_admin": bool(re.search(r"(web ?shop|website|hosting|store).{0,20}(admin|control panel)", uses)),
            "uses": s.get("uses", []),
            "crown": [ents[u]["name"] for u in world.get("crown_jewels", []) if ents[u]["name"] in s.get("uses", [])],
        })
    return out


# ------------------------------------------------------------------ scoring
def _org_state(world) -> Dict[str, bool]:
    ents = world["entities"]
    weak = " ".join(ents[u]["name"].lower() + " " + str(ents[u]["attributes"].get("details", "")).lower()
                    for u in world["by_type"].get("Weakness", []))
    ctrl = " ".join(ents[u]["name"].lower() + " " + json.dumps(ents[u]["attributes"]).lower()
                    for u in world["by_type"].get("Control", []))
    return {
        "mfa_email": not re.search(r"no mfa on (office )?email|email accounts do not have mfa", weak),
        "callback_rule": bool(re.search(r"call-?back|call the owner", ctrl)),
        "callback_skipped": bool(re.search(r"(rule|call-?back)[^.]*(often )?skipped", weak)),
        "antivirus": bool(re.search(r"antivirus|edr|endpoint", ctrl)),
    }


def click_rate(p: Dict[str, Any], lure: Dict[str, Any], level: Optional[int] = None) -> float:
    lvl = p["training"] if level is None else level
    base = CLICK_RISK_BY_TRAINING[lvl] + (0.05 if p["workload"] == "high" else 0.0)
    boost = lure.get("boost", lambda _: 1.0)(p)
    return round(min(0.9, base * lure["strength"] * boost), 3)


def harm_given_click(p, lure, org, settings) -> float:
    """Chance that a click (or a reply) turns into the outcome, after the organisation's controls."""
    o = lure["outcome"]
    if o == "payment" and lure is not LURES["bank_details_change"]:
        return 0.7   # gift cards or a transfer "for the owner": the call-back rule covers supplier accounts only
    if o == "payment":
        if org["callback_rule"] or "callback_enforced" in settings:
            if "callback_enforced" in settings:
                return 0.1
            return 0.6 if org["callback_skipped"] else 0.3
        return 0.9
    if o in ("mailbox", "credentials", "admin_credentials"):
        return 0.3 if (org["mfa_email"] or "mfa_email" in settings) else 0.9
    if o == "malware":
        return 0.5 if org["antivirus"] else 0.8   # the attachment filter acts on delivery (see click chances)
    if o == "remote_access":
        return 0.7
    return 0.5


def impact(p, lure) -> int:
    """1-5: what the outcome is worth to an attacker for this person."""
    o = lure["outcome"]
    if o == "payment":
        return 5 if p["handles_payments"] else 3
    if o == "admin_credentials":
        return 4
    base = {"malware": 3, "mailbox": 2, "remote_access": 3, "credentials": 1}[o]
    if p["handles_payments"] and o in ("mailbox", "malware", "remote_access"):
        base += 1   # invoices, bank access
    if p["admin"]:
        base += 1
    return min(5, base)


def score(people_: List[Dict[str, Any]], org, settings=(), training_override: Optional[Dict[str, int]] = None):
    """Expected damage points per campaign (every lure sent once to every person it fits)."""
    rows = []
    for p in people_:
        lvl = (training_override or {}).get(p["id"], p["training"])
        for lid, lure in LURES.items():
            if not lure["fits"](p):
                continue
            c = click_rate(p, lure, lvl)
            if "attachment_filter" in settings and lure["technique"] == "T1566.001":
                c *= 0.4
            n = p["headcount"]
            h = harm_given_click(p, lure, org, settings)
            # expected number of people harmed (each person in a group can fall for it) x how bad it is
            rows.append({"person": p["id"], "lure": lid, "click": round(c, 3),
                         "any_click": round(1 - (1 - c) ** n, 3), "harm": round(n * c * h, 3),
                         "impact": impact(p, lure), "risk": round(n * c * h * impact(p, lure), 3)})
    return rows


# ------------------------------------------------------------------ campaign simulation
def campaign(people_, org, seed: int, settings=(), training_override=None) -> Dict[str, Any]:
    """One campaign: each lure goes to every person it fits, in a random order. A report warns the people who
    have not yet opened it (only with the report button, or if the report reaches someone who warns others)."""
    rng_root = f"{seed}"
    out = {"lures": {}, "harmful": 0, "reports": 0, "serious": 0}
    for lid, lure in LURES.items():
        rng = random.Random(f"{rng_root}:{lid}")
        inbox = [(p, i) for p in people_ if lure["fits"](p) for i in range(p["headcount"])]
        rng.shuffle(inbox)
        warned = False
        clicked = harmed = reported = 0
        first_click_before_report = None
        for p, _ in inbox:
            lvl = (training_override or {}).get(p["id"], p["training"])
            c = click_rate(p, lure, lvl)
            if "attachment_filter" in settings and lure["technique"] == "T1566.001":
                c *= 0.4
            if warned:
                c *= 0.3
            rate = REPORT_RATE_BY_TRAINING[lvl] + (0.2 if "report_button" in settings else 0.0)
            if rng.random() < c:
                clicked += 1
                if first_click_before_report is None:
                    first_click_before_report = not reported
                if rng.random() < harm_given_click(p, lure, org, settings):
                    harmed += 1
                    out["harmful"] += impact(p, lure)
                    if lure["outcome"] in SERIOUS:
                        out["serious"] += 1
            elif rng.random() < rate:
                reported += 1
                out["reports"] += 1
                if "report_button" in settings or reported >= 2:
                    warned = True
        out["lures"][lid] = {"sent": len(inbox), "clicked": clicked, "harmed": harmed, "reported": reported}
    return out


def simulate(people_, org, runs: int, seed: int, settings=(), training_override=None) -> Dict[str, Any]:
    res = [campaign(people_, org, seed + i, settings, training_override) for i in range(runs)]
    lures = {}
    for lid in LURES:
        rs = [r["lures"][lid] for r in res]
        if not rs[0]["sent"]:
            continue
        lures[lid] = {"sent": rs[0]["sent"],
                      "runs_with_a_click": sum(1 for r in rs if r["clicked"]),
                      "runs_with_harm": sum(1 for r in rs if r["harmed"]),
                      "runs_reported": sum(1 for r in rs if r["reported"]),
                      "clicks_per_campaign": round(statistics.mean(r["clicked"] for r in rs), 2)}
    return {"runs": runs, "lures": lures,
            "runs_with_any_harm": sum(1 for r in res if any(x["harmed"] for x in r["lures"].values())),
            "runs_with_serious_harm": sum(1 for r in res if r["serious"]),
            "serious_per_campaign": round(statistics.mean(r["serious"] for r in res), 2),
            "damage_points_median": statistics.median(r["harmful"] for r in res),
            "damage_points_mean": round(statistics.mean(r["harmful"] for r in res), 2)}


# ------------------------------------------------------------------ analysis
def analyse(world, roster, document_text: str = "", runs: int = 200, seed: int = 1) -> Dict[str, Any]:
    ppl = people(world, roster, document_text)
    org = _org_state(world)
    base_rows = score(ppl, org)
    total = sum(r["risk"] for r in base_rows) or 1.0

    roles = []
    for p in ppl:
        mine = [r for r in base_rows if r["person"] == p["id"]]
        risk = sum(r["risk"] for r in mine)
        trained = {p["id"]: max(p["training"], TRAINED_LEVEL)}
        after = sum(r["risk"] for r in score(ppl, org, training_override=trained) if r["person"] == p["id"])
        top = max(mine, key=lambda r: r["risk"]) if mine else None
        roles.append({
            "id": p["id"], "name": p["name"], "headcount": p["headcount"], "training": p["training_label"],
            "training_known": p["training_known"], "lures_that_fit": len(mine),
            "risk": round(risk, 2), "share": round(100 * risk / total),
            "top_lure": top["lure"] if top else None,
            "top_lure_click": top["click"] if top else None,
            "risk_after_training": round(after, 2),
            "training_effect": round(risk - after, 2),
            "already_trained": p["training"] >= TRAINED_LEVEL,
        })
    roles.sort(key=lambda r: (-r["risk"], r["name"]))

    baseline = simulate(ppl, org, runs, seed)
    tests = {}
    for r in roles:
        if r["already_trained"] or not r["lures_that_fit"]:
            continue
        tests[f"train:{r['id']}"] = {"label": f"Train the {r['name']} (to regular training)",
                                     **simulate(ppl, org, runs, seed, training_override={r["id"]: TRAINED_LEVEL})}
    every = {p["id"]: max(p["training"], TRAINED_LEVEL) for p in ppl}
    tests["train:all"] = {"label": "Train everyone (to regular training)",
                          **simulate(ppl, org, runs, seed, training_override=every)}
    for k, label in SETTINGS.items():
        if k == "mfa_email" and org["mfa_email"]:
            continue
        tests[f"setting:{k}"] = {"label": label, **simulate(ppl, org, runs, seed, settings={k})}
    tests["all"] = {"label": "Everyone trained + all four settings",
                    **simulate(ppl, org, runs, seed, settings=set(SETTINGS), training_override=every)}
    ranked = sorted(tests.items(), key=lambda kv: (kv[1]["serious_per_campaign"], kv[1]["damage_points_mean"], kv[0]))
    return {"org": _org_name(world), "org_state": org, "people": ppl, "roles": roles, "rows": base_rows,
            "runs": runs, "first_seed": seed, "baseline": baseline, "tests": dict(ranked)}


# ------------------------------------------------------------------ training examples
URL_LIKE = re.compile(r"(https?://|www\.)\S+|\b[\w.-]+\.(com|net|org|io|do|es|co|info|biz|xyz)\b|\S+@\S+", re.I)


def _clean(text: str) -> str:
    text = URL_LIKE.sub(lambda m: m.group(0) if m.group(0).lower().rstrip(".,)").endswith(".invalid") else "[link removed]",
                        text)
    return text


def template_message(org: str, p: Dict[str, Any], lid: str) -> Dict[str, Any]:
    lure = LURES[lid]
    dom = re.sub(r"[^a-z0-9]+", "-", org.lower()).strip("-")[:24] or "company"
    look = dom.replace("o", "0", 1) if "o" in dom else dom + "-billing"
    bodies = {
        "bank_details_change": ("Updated bank details for your next payment",
                                f"Hello, due to an audit our bank account has changed. Please use the new account for "
                                f"today's invoice, otherwise we must stop your order. Regards, Accounts (supplier)",
                                f"accounts@supplier-{look}.invalid"),
        "invoice_attachment": ("Overdue invoice 4471 - second reminder",
                               "Dear customer, please find attached the overdue invoice. Enable editing to view it. "
                               "[attachment removed]", f"billing@{look}-supplies.invalid"),
        "password_expiry": ("Your email password expires today",
                            "Your password expires in 2 hours. Keep your current password here: [link removed]",
                            "no-reply@mail-security-check.invalid"),
        "boss_urgent_request": ("Quick favour - urgent",
                                "Are you at your desk? I'm in a meeting and can't talk. I need you to buy gift cards "
                                "for a client today. Reply with the codes. Thanks", f"owner.{dom}@personal-mail.invalid"),
        "remote_support": ("IT support: update required on your PC",
                           "We detected a problem on your computer. Install the support tool from [link removed] and "
                           "read us the code it shows.", "helpdesk@it-support-desk.invalid"),
        "delivery_notice": ("Your parcel could not be delivered",
                            "A small fee of 1.99 is needed to release your parcel: [link removed]",
                            "tracking@parcel-notice.invalid"),
        "admin_panel_alert": ("Security alert: your shop will be suspended",
                              "We found a vulnerability in your shop. Log in within 24 hours to apply the fix: "
                              "[link removed]", "security@hosting-alerts.invalid"),
    }
    subj, body, sender = bodies[lid]
    return {"for": p["name"], "lure": lid, "title": lure["title"], "technique": lure["technique"],
            "subject": f"[{SIM_MARK}] {subj}", "from": sender,
            "body": f"{SIM_MARK} - training example, not a real message.\n\n{body}",
            "red_flags": lure["red_flags"], "what_to_do": lure["stop"], "source": "template"}


def llm_message(org: str, p: Dict[str, Any], lid: str, llm) -> Optional[Dict[str, Any]]:
    lure = LURES[lid]
    system = ("You write ONE short training example of a phishing email for a SECURITY AWARENESS course at a small "
              "business. Rules: it must look realistic but harmless: no real company or brand names, no real links "
              "(write [link removed]), no real email addresses (sender domain must end in .invalid), no attachments "
              "(write [attachment removed] only if the lure uses one), no code. Under 90 words. Invent a sender address "
              "that looks plausible for the lure, with a domain ending in .invalid. Answer JSON: "
              '{"subject": "...", "from": "...", "body": "..."}')
    data = llm.chat_json(messages=[{"role": "system", "content": system},
                                   {"role": "user", "content": json.dumps({
                                       "organisation": org, "recipient_role": p["name"], "lure": lure["title"],
                                       "red_flags_to_include": lure["red_flags"]}, ensure_ascii=False)}],
                         temperature=0.6, max_tokens=400)
    subj, sender, body = (str(data.get(k, "")).strip() for k in ("subject", "from", "body"))
    if not subj or not body or len(body) > 900:
        return None
    if not sender.endswith(".invalid") or "@" not in sender:
        sender = "sender@unknown.invalid"
    msg = template_message(org, p, lid)
    msg.update(subject=f"[{SIM_MARK}] " + _clean(subj).replace(f"[{SIM_MARK}]", "").strip(), **{"from": sender},
               body=f"{SIM_MARK} - training example, not a real message.\n\n" + _clean(body), source="llm")
    return msg


def examples(analysis: Dict[str, Any], llm=None, n: int = 5) -> List[Dict[str, Any]]:
    by_id = {p["id"]: p for p in analysis["people"]}
    total: Dict[str, float] = {}
    for r in analysis["rows"]:
        total[r["lure"]] = total.get(r["lure"], 0) + r["risk"]
    out, used = [], {}
    for lid in sorted(total, key=lambda l: (-total[l], l)):
        # the person most exposed to this kind of message (per person, so a group of 4 does not take every example)
        r = max((r for r in analysis["rows"] if r["lure"] == lid),
                key=lambda r: (r["risk"] / by_id[r["person"]]["headcount"] * 0.5 ** used.get(r["person"], 0),
                               r["person"]))
        p = by_id[r["person"]]
        used[p["id"]] = used.get(p["id"], 0) + 1
        msg = None
        if llm is not None:
            try:
                msg = llm_message(analysis["org"], p, lid, llm)
            except Exception:
                msg = None
        out.append(msg or template_message(analysis["org"], p, lid))
        if len(out) >= n:
            break
    return out


# ------------------------------------------------------------------ report
def markdown(a: Dict[str, Any], msgs: List[Dict[str, Any]], summary: Optional[str] = None) -> str:
    b = a["baseline"]
    n = a["runs"]
    L = [f"# Phishing awareness: {a['org']}", "",
         f"> **{SIM_MARK}.** Estimates from a model with seeded dice, not a test of real people. The example messages "
         "are for training only: they have no working links, addresses or attachments.", ""]
    if summary:
        L += ["## Summary", "", summary, ""]
    L += ["## Roles ranked by risk", "",
          "Risk = for each kind of message that fits the role: chance someone in the role falls for it x chance it "
          "turns into damage x how bad that damage is (1-5). Training effect = how much risk goes away if the "
          "role gets regular training.", "",
          "| Role | People | Training | Risk | Share | Riskiest message (chance to fall for it) | Risk after training | Training effect |",
          "|---|---|---|---|---|---|---|---|"]
    for r in a["roles"]:
        top = f'{LURES[r["top_lure"]]["title"]} ({r["top_lure_click"]:.0%})' if r["top_lure"] else "none fit"
        eff = "already trained" if r["already_trained"] else (
            "nothing fits" if not r["lures_that_fit"] else f'-{r["training_effect"]:g}')
        tr = r["training"] + ("" if r["training_known"] else " (assumed basic)")
        L.append(f'| {r["name"]} | {r["headcount"]} | {tr} | {r["risk"]:g} | {r["share"]}% | {top} | '
                 f'{r["risk_after_training"]:g} | {eff} |')
    best = sorted([r for r in a["roles"] if not r["already_trained"] and r["training_effect"] > 0],
                  key=lambda r: -r["training_effect"])
    if best:
        L += ["", "Train first: " + ", ".join(f'**{r["name"]}** (-{r["training_effect"]:g})' for r in best[:3]) + "."]
    L += ["", f"## Simulated campaigns ({n} runs)", "",
          "Each run sends every kind of message once to everyone it fits, in a random order. A person who does "
          "not fall for it may report it; reports warn the others.", "",
          f"Serious damage (money paid, malware, remote access or web shop admin taken over) happened in "
          f"**{b['runs_with_serious_harm']} of {n} runs**, {b['serious_per_campaign']:g} times per campaign on "
          f"average; with stolen passwords and mailboxes counted too, some damage happened in "
          f"{b['runs_with_any_harm']} of {n} runs.", "",
          "| Message | ATT&CK | Sent to | Someone fell for it | Led to damage | Someone reported it |", "|---|---|---|---|---|---|"]
    for lid, s in sorted(b["lures"].items(), key=lambda kv: -kv[1]["runs_with_harm"]):
        lure = LURES[lid]
        tid = lure["technique"]
        L.append(f'| {lure["title"]} | [{tid}](https://attack.mitre.org/techniques/{tid.replace(".", "/")}/) | '
                 f'{s["sent"]} | {s["runs_with_a_click"]}/{n} | {s["runs_with_harm"]}/{n} '
                 f'({OUTCOME_LABEL[lure["outcome"]]}) | {s["runs_reported"]}/{n} |')
    L += ["", "## What would help", "", "The same campaigns (same dice) repeated with one change at a time.", "",
          "Damage points add up how bad each outcome was (1-5 per person who fell for a message).", "",
          "| Change | Runs with serious damage | Serious damage per campaign | Average damage points |",
          "|---|---|---|---|",
          f"| *As today* | {b['runs_with_serious_harm']}/{n} | {b['serious_per_campaign']:g} | {b['damage_points_mean']:g} |"]
    for k, t in a["tests"].items():
        L.append(f'| {"**" + t["label"] + "**" if k == "all" else t["label"]} | {t["runs_with_serious_harm"]}/{n} | '
                 f'{t["serious_per_campaign"]:g} | {t["damage_points_mean"]:g} |')
    L += ["", "## Training examples", "",
          "The riskiest kinds of message, written for the role most exposed to each. Use them in a short training "
          "session: show the message, then the red flags.", ""]
    for m in msgs:
        L += [f"### For the {m['for']}: {m['title']}", "", "```text", f"From:    {m['from']}", f"Subject: {m['subject']}",
              "", m["body"], "```", "", "Red flags: " + "; ".join(m["red_flags"]) + ".", "",
              f"What to do: {m['what_to_do']}, and report it.", ""]
    L += ["## Method", "",
          "- Click chances start from each role's training level (none 35%, basic 25%, regular 15%, advanced 8%), "
          "+5 points for busy front-line roles, times how well the message fits the role.",
          "- Damage after a click depends on the organisation's controls in the model: multi-factor sign-in, the "
          "bank call-back rule (and whether it is skipped), antivirus.",
          "- Roles whose training is not in the documents are assumed to have basic training.",
          "- Every comparison uses the same dice, so differences come from the change being tested.",
          f"- Safety: examples are marked {SIM_MARK}, links and attachments are removed, sender domains end in "
          ".invalid, and nothing is sent to anyone.", ""]
    return "\n".join(L)


def plain_summary(a: Dict[str, Any]) -> str:
    """Written from the numbers (an AI summary mixed up which change produced which figure)."""
    b, n, roles = a["baseline"], a["runs"], a["roles"]
    top = [r for r in roles if r["risk"] > 0][:2]
    untrained = [r for r in roles if not r["already_trained"] and r["training_effect"] > 0]
    best_role = max(untrained, key=lambda r: r["training_effect"]) if untrained else None
    t = a["tests"]
    singles = [(k, v) for k, v in t.items() if k not in ("all", "train:all")]
    best_single = min(singles, key=lambda kv: kv[1]["serious_per_campaign"]) if singles else None
    out = [f"Most phishing risk sits with the " + " and the ".join(f"{r['name']} ({r['share']}%)" for r in top) + "."]
    if best_role:
        out.append(f"Training the {best_role['name']} removes the most risk of any single role "
                   f"({best_role['risk']:g} -> {best_role['risk_after_training']:g}).")
    out.append(f"Today a campaign causes serious damage {b['serious_per_campaign']:g} times on average "
               f"(in {b['runs_with_serious_harm']} of {n} runs).")
    if "train:all" in t:
        out.append(f"Training everyone brings that to {t['train:all']['serious_per_campaign']:g}; "
                   f"training plus all four settings to {t['all']['serious_per_campaign']:g}.")
    if best_single:
        out.append(f"The best single step is: {best_single[1]['label'].lower()} "
                   f"({best_single[1]['serious_per_campaign']:g}).")
    out.append("Training alone is not enough: the settings stop what training misses.")
    return " ".join(out)


def llm_summary(a: Dict[str, Any], llm) -> Optional[str]:
    from .report import NUM, _numbers
    facts = {"roles_most_risky_first": [{k: r[k] for k in ("name", "headcount", "training", "risk", "share",
                                                           "training_effect", "already_trained")} for r in a["roles"]],
             "runs": a["runs"], "runs_with_serious_damage_today": a["baseline"]["runs_with_serious_harm"],
             "serious_damage_per_campaign_today": a["baseline"]["serious_per_campaign"],
             "average_damage_points_today": a["baseline"]["damage_points_mean"],
             "changes_best_first": [{"change": t["label"], "runs_with_serious_damage": t["runs_with_serious_harm"],
                                     "serious_damage_per_campaign": t["serious_per_campaign"],
                                     "average_damage_points": t["damage_points_mean"]}
                                    for t in a["tests"].values()]}
    text = llm.chat(messages=[
        {"role": "system", "content": "Summarise a phishing-awareness SIMULATION for a small-business owner in 3-5 "
                                      "plain sentences: which roles are most at risk and why, which training or "
                                      "setting helps most. Each change was tested on its own against today; compare "
                                      "a change's numbers only with today's numbers. Use only numbers in the facts. "
                                      "No example messages."},
        {"role": "user", "content": json.dumps(facts, ensure_ascii=False)}], temperature=0.2, max_tokens=350).strip()
    allowed = set()
    for x in _numbers(facts) | {str(i) for i in range(0, 11)}:
        allowed |= {x, f"{float(x):g}"}
    return text if text and all(x in allowed for x in NUM.findall(text)) else None


def generate(sim_dir: str, document_text: str = "", runs: int = 200, seed: int = 1, use_llm: bool = False,
             examples_n: int = 7) -> Dict[str, Any]:
    with open(f"{sim_dir}/cyber_world.json", encoding="utf-8") as f:
        world = json.load(f)
    with open(f"{sim_dir}/cyber_agents.json", encoding="utf-8") as f:
        roster = json.load(f)
    a = analyse(world, roster, document_text, runs=runs, seed=seed)
    llm = None
    if use_llm:
        from ..utils.llm_client import LLMClient
        llm = LLMClient()
    msgs = examples(a, llm, examples_n)
    summary = plain_summary(a)
    a["examples"], a["summary"] = msgs, summary
    a["markdown"] = markdown(a, msgs, summary)
    with open(f"{sim_dir}/cyber_phishing.json", "w", encoding="utf-8") as f:
        json.dump(a, f, ensure_ascii=False, indent=1)
    return a
