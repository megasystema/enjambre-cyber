"""
Phase 11: mode E, breach aftermath.

After an incident, a swarm of agents (customers, staff, press, a regulator, a competitor, a security researcher,
a local community page, the attacker) react on a simulated local social network for about two days. The same
cast and the same dice are played once for each way the company can answer (silence, early honest disclosure,
denial, late disclosure), so the answers can be compared: how far the news spreads, how trust moves, how many
rumours appear, how many customers say they will leave, whether the press and the regulator get involved.

Two ways to decide what each agent does:
  - "rules": free and repeatable (same seed = same feed); short template posts.
  - "llm": each active agent reads its feed and writes its own post, and labels it (mood, trust, claims,
    leaving). The labels, not a second AI pass, are what gets counted.

Safety:
  - Everything is fictional: made-up handles, no real platform, nothing is posted anywhere.
  - The company's and the attacker's posts are fixed templates. Attacker posts never contain data or links.
  - AI posts are cleaned: links, e-mail addresses, long numbers and code-like text are removed or the post is
    replaced by the rule-based one.
"""

import hashlib
import json
import os
import random
import re
import statistics
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple

SIM_MARK = "SIMULATION"
ROUND_HOURS = 4
FEED_SIZE = 8
STRATEGIES = ("silence", "early", "denial", "late")
DAYS = {"en": ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"], "es": ["lun", "mar", "mié", "jue", "vie", "sáb", "dom"]}

# Claims an agent's post can make. Factual ones are checked against what really happened in the scenario;
# a factual claim that is not true is counted as a rumour.
FACT_CLAIMS = ("data_stolen", "cards_stolen", "passwords_stolen", "systems_down", "money_stolen", "insider_did_it")
OPINION_CLAIMS = ("company_hiding", "company_open")
CLAIM_WORDS = {
    "data_stolen": "customer data was stolen", "cards_stolen": "card numbers were stolen",
    "passwords_stolen": "passwords were stolen", "systems_down": "the shop's systems are down",
    "money_stolen": "money was stolen", "insider_did_it": "an employee did it",
    "company_hiding": "the company is hiding something", "company_open": "the company is being open",
}

STRATEGY_TITLES = {
    "silence": {"en": "Silence", "es": "Silencio"},
    "early": {"en": "Early, honest disclosure", "es": "Aviso temprano y honesto"},
    "denial": {"en": "Denial", "es": "Negarlo"},
    "late": {"en": "Late disclosure (day 2)", "es": "Aviso tardío (día 2)"},
}

SCENARIOS: Dict[str, Dict[str, Any]] = {
    "data_leak": {"title": {"en": "Customer data leak", "es": "Fuga de datos de clientes"},
                  "start_day": 0, "start_hour": 8, "attacker_archetypes": ("targeted_group", "opportunist", "insider")},
    "ransomware": {"title": {"en": "Ransomware over the weekend", "es": "Ransomware el fin de semana"},
                   "start_day": 5, "start_hour": 8, "attacker_archetypes": ("ransomware_crew",)},
    "invoice_fraud": {"title": {"en": "Invoice fraud (a payment diverted)", "es": "Fraude de factura (un pago desviado)"},
                      "start_day": 1, "start_hour": 8, "attacker_archetypes": ()},
}

# How each kind of agent behaves by default (chance of checking the feed in a 4-hour round, chance of acting
# once it knows, how many people follow it).
KINDS = {
    "company": {"check": 0.0, "act": 0.0, "followers": (60, 120)},
    "staff": {"check": 0.45, "act": 0.25, "followers": (20, 80)},
    "customer": {"check": 0.30, "act": 0.30, "followers": (5, 150)},
    "press": {"check": 0.80, "act": 0.55, "followers": (400, 900)},
    "regulator": {"check": 0.35, "act": 0.35, "followers": (150, 400)},
    "competitor": {"check": 0.30, "act": 0.25, "followers": (50, 150)},
    "researcher": {"check": 0.60, "act": 0.45, "followers": (300, 700)},
    "community": {"check": 0.70, "act": 0.50, "followers": (600, 1500)},
    "attacker": {"check": 0.0, "act": 0.0, "followers": (30, 120)},
    "supplier": {"check": 0.0, "act": 0.0, "followers": (20, 60)},
}

NAMES = ["Ana", "Luis", "Carmen", "Jose", "Maria", "Pedro", "Rosa", "Juan", "Elena", "Rafael", "Laura", "Miguel",
         "Sofia", "Daniel", "Paula", "Andres", "Lucia", "Diego", "Marta", "Hector", "Isabel", "Pablo", "Teresa",
         "Ramon", "Julia", "Victor", "Clara", "Ivan", "Nora", "Felix", "Alba", "Oscar", "Irene", "Tomas", "Eva",
         "Mario", "Gloria", "Ruben", "Silvia", "Adrian", "Pilar", "Sergio", "Beatriz", "Raul", "Noelia", "Alex",
         "Sam", "Jordan", "Robin", "Chris"]
STYLES = ["short and blunt, a few words", "angry, uses capitals for one word", "worried, asks questions",
          "practical, gives a tip to others", "sarcastic", "calm and fair-minded", "chatty, a bit off-topic",
          "skeptical of everyone, including the press", "loyal regular, gives the benefit of the doubt",
          "lowercase, no punctuation, typed on a phone"]
HANDLE_TAILS = ["_diy", "_builds", "_home", "_rd", "_works", "_daily", "_fix", "_garden", "_shop", "_says",
                "_local", "_north", "_pro", "_life", "_notes", "_ok"]

SEGMENTS = [  # name, share, affected by: data_leak / ransomware / invoice_fraud, privacy care
    {"id": "online", "label": {"en": "online shopper", "es": "compra en línea"}, "share": 0.30,
     "affected": {"data_leak": True, "ransomware": True, "invoice_fraud": False}, "privacy": 0.8},
    {"id": "regular", "label": {"en": "regular walk-in customer", "es": "cliente habitual de la tienda"},
     "share": 0.30, "affected": {"data_leak": False, "ransomware": True, "invoice_fraud": False}, "privacy": 0.5},
    {"id": "trade", "label": {"en": "trade customer (builder, contractor)", "es": "cliente profesional (obras, contratista)"},
     "share": 0.25, "affected": {"data_leak": True, "ransomware": True, "invoice_fraud": False}, "privacy": 0.5},
    {"id": "occasional", "label": {"en": "occasional customer", "es": "cliente ocasional"}, "share": 0.15,
     "affected": {"data_leak": False, "ransomware": False, "invoice_fraud": False}, "privacy": 0.4},
]


# ---------------------------------------------------------------- dice

def _rng(seed: int, *key) -> random.Random:
    """Dice that depend only on the seed and the key, never on the company's answer: every answer is played
    with exactly the same dice."""
    h = hashlib.sha256("|".join(str(k) for k in (seed,) + key).encode()).hexdigest()
    return random.Random(int(h[:16], 16))


# ---------------------------------------------------------------- the incident

def _org(world) -> Dict[str, Any]:
    orgs = [e for e in world["entities"].values() if e["type"] == "Organization"]
    own = [o for o in orgs if str(o["attributes"].get("org_role", "")).lower() in ("self", "own", "company", "target")]
    if not own:   # the organisation whose name appears first in the documents is usually the company itself
        own = [o for o in orgs if not re.search(r"provider|vendor|bank|supplier|insurer", o["name"], re.I)] or orgs
    return own[0] if own else {"name": "the company", "attributes": {}}


def _payment_provider(world) -> Optional[str]:
    for e in world["entities"].values():
        if e["type"] == "Organization" and re.search(r"payment|card|pago", e["name"], re.I):
            return e["name"]
    return None


def _customer_store(world) -> Optional[str]:
    stores = [world["entities"][u] for u in world["by_type"].get("DataStore", [])]
    for s in stores:
        if re.search(r"customer|client|order|pedido", s["name"], re.I):
            return s["name"]
    return None


def scenario_rates(results: Optional[Dict[str, Any]]) -> Dict[str, Optional[float]]:
    """How often mode A's attack runs ended in each kind of incident (None when there are no results)."""
    if not results:
        return {k: None for k in SCENARIOS}
    runs = results.get("runs") or 1
    stolen = max([c.get("stolen", 0) for n, c in results.get("crown_jewels", {}).items()
                  if re.search(r"customer|client|order", n, re.I)] or [0])
    ransom = max([a["goal_reached"]["rate"] for a in results.get("attackers", {}).values()
                  if a.get("archetype") == "ransomware_crew"] or [0.0])
    fraud = results.get("fraud", {}).get("runs_with_fraud", {}).get("rate", 0.0)
    return {"data_leak": round(stolen / runs, 2), "ransomware": ransom, "invoice_fraud": fraud}


def pick_scenario(results: Optional[Dict[str, Any]]) -> str:
    """The most likely incident that would become public (a diverted payment rarely does; pick it by hand)."""
    rates = scenario_rates(results)
    if rates["data_leak"] is None:
        return "data_leak"
    return "ransomware" if (rates["ransomware"] or 0) > (rates["data_leak"] or 0) else "data_leak"


def incident(world, scenario: str, results: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """What really happened: the ground truth the posts are checked against."""
    org = _org(world)["name"]
    pay = _payment_provider(world)
    store = _customer_store(world) or "customer records"
    truth = {"data_leak": {"data_stolen"}, "ransomware": {"systems_down"}, "invoice_fraud": {"money_stolen"}}[scenario]
    false = set(FACT_CLAIMS) - truth
    if scenario == "data_leak" and not pay:
        false.discard("cards_stolen")   # nobody knows where the card numbers are kept: not counted either way
    if scenario == "invoice_fraud":
        false.discard("insider_did_it")
    facts = {
        "data_leak": {"en": f"Attackers copied {store} from {org}'s web shop: names, contact details and order history."
                            + (f" Card numbers were not taken: payments go through {pay}." if pay else ""),
                      "es": f"Los atacantes copiaron {store} de la tienda en línea de {org}: nombres, datos de contacto e "
                            "historial de pedidos." + (f" No se llevaron números de tarjeta: los pagos pasan por {pay}." if pay else "")},
        "ransomware": {"en": f"Ransomware locked {org}'s computers overnight. The shop can only sell with manual tills and "
                             "the web shop is offline. There is no sign that customer data was taken.",
                       "es": f"Un ransomware bloqueó las computadoras de {org} durante la noche. La tienda solo puede vender "
                             "con cajas manuales y la tienda en línea está fuera de servicio. No hay señales de que se "
                             "llevaran datos de clientes."},
        "invoice_fraud": {"en": f"A supplier payment from {org} was sent to a scammer's account after a fake e-mail asked to "
                                "change the supplier's bank details. Customers and their data are not affected.",
                          "es": f"Un pago de {org} a un proveedor se envió a la cuenta de un estafador después de un correo falso "
                                "que pedía cambiar los datos bancarios del proveedor. Los clientes y sus datos no están afectados."},
    }[scenario]
    return {"scenario": scenario, "title": SCENARIOS[scenario]["title"], "org": org, "store": store,
            "payment_provider": pay, "true_claims": sorted(truth), "false_claims": sorted(false), "facts": facts,
            "from_attack_results": scenario_rates(results).get(scenario)}


# ---------------------------------------------------------------- the cast

def _handle(name: str, rng: random.Random, used: set) -> str:
    base = re.sub(r"[^a-z0-9]+", "", name.lower())[:12] or "user"
    for _ in range(50):
        h = f"{base}{rng.choice(HANDLE_TAILS)}{rng.randint(1, 99)}"
        if h not in used:
            used.add(h)
            return h
    used.add(base + str(len(used)))
    return base + str(len(used))


def _staff_people(world) -> List[Tuple[str, str]]:
    out = []
    for u in world["by_type"].get("Person", []):
        e = world["entities"][u]
        name = e["name"]
        m = re.match(r"(.+?)\s*\((\d+)\)\s*$", name)   # "Cashiers (4)" = four people
        if m:
            role = re.sub(r"s$", "", m.group(1).strip())
            out += [(f"{role} {i + 1}", role) for i in range(min(int(m.group(2)), 6))]
        else:
            out.append((name, e["attributes"].get("role") or name))
    return out


def build_cast(world, scenario: str, n_agents: int = 40, seed: int = 1, roster: Optional[Dict[str, Any]] = None
               ) -> List[Dict[str, Any]]:
    rng = _rng(seed, "cast")
    used: set = set()
    org = _org(world)["name"]
    cast: List[Dict[str, Any]] = []

    def add(kind, name, role, **extra):
        k = KINDS[kind]
        a = {"id": f"e-{len(cast) + 1}", "kind": kind, "name": name, "role": role,
             "handle": _handle(name if kind != "company" else org, rng, used),
             "followers": rng.randint(*k["followers"]), "check": k["check"], "act": k["act"],
             "trust": 7.0, "affected": False, "loyalty": 0.5, "privacy": 0.5, "persona": "",
             "style": rng.choice(STYLES)}
        a.update(extra)
        cast.append(a)
        return a

    add("company", org, "official account", trust=10.0)
    staff = _staff_people(world)
    key = lambda x: 0 if re.search(r"owner|director|ceo|gerente|dueñ|\bit\b|contractor|manager", x[0], re.I) else 1  # noqa: E731
    staff = sorted(staff, key=key)[:max(3, n_agents // 4)]   # staff never crowd out the customers
    for name, role in staff:
        is_boss = bool(re.search(r"owner|director|ceo|gerente|dueñ", name + role, re.I))
        is_it = bool(re.search(r"\bit\b|contractor|admin|tech", name + role, re.I))
        add("staff", name, role, knows_truth=is_boss or is_it, loyalty=round(rng.uniform(0.75, 0.95) if is_boss
                                                                                   else rng.uniform(0.4, 0.85), 2),
            trust=8.0, spokesperson=is_boss)
    add("press", "Local news desk", "local journalist")
    add("researcher", "Security researcher", "independent security researcher")
    add("community", "Neighbourhood page", "local community page")
    add("competitor", "Rival store", "a competing shop nearby")
    if scenario == "data_leak":
        add("regulator", "Data Protection Office (fictional)", "data protection regulator")
    if scenario == "invoice_fraud":
        add("supplier", "Supplier (fictional)", "a regular supplier")
    archetypes = SCENARIOS[scenario]["attacker_archetypes"]
    actor = None
    if archetypes and roster:
        actor = next((r for r in roster.get("red", []) if r.get("archetype") in archetypes), None)
    if archetypes:
        add("attacker", actor["name"] if actor else "Extortion group", "the attackers")
    # customers fill the rest
    left = max(4, n_agents - len(cast))
    counts = [int(round(left * s["share"])) for s in SEGMENTS]
    counts[0] += left - sum(counts)
    for seg, count in zip(SEGMENTS, counts):
        for _ in range(count):
            name = rng.choice(NAMES)
            outspoken = rng.random()
            add("customer", name, seg["id"], segment=seg["label"], affected=seg["affected"][scenario],
                privacy=round(min(1, max(0, seg["privacy"] + rng.uniform(-0.2, 0.2))), 2),
                loyalty=round(rng.uniform(0.2, 0.9), 2), trust=round(rng.uniform(5.5, 8.5), 1),
                act=round(0.15 + 0.35 * outspoken, 2), check=round(0.15 + 0.3 * rng.random(), 2),
                followers=int(5 + 200 * outspoken ** 2))
    # who follows whom
    ids = {a["kind"]: a["id"] for a in cast}
    by_kind: Dict[str, List[str]] = {}
    for a in cast:
        by_kind.setdefault(a["kind"], []).append(a["id"])
    for a in cast:
        f = set()
        r = _rng(seed, "follows", a["id"])
        if a["kind"] != "company" and (a["kind"] != "customer" or r.random() < 0.3 + 0.6 * a["loyalty"]):
            f.add(ids["company"])
        for kind, p in (("community", 0.65), ("press", 0.5), ("competitor", 0.15), ("researcher", 0.1)):
            if kind in ids and r.random() < p:
                f.add(ids[kind])
        if a["kind"] == "staff":
            f.update(by_kind["staff"])
        if a["kind"] in ("press", "researcher", "regulator", "community") and "attacker" in ids:
            f.add(ids["attacker"])
        if a["kind"] in ("press", "regulator", "researcher", "community"):
            f.update(by_kind.get("press", []) + by_kind.get("researcher", []))
        others = by_kind.get("customer", [])
        f.update(r.sample(others, min(len(others), r.randint(2, 6))))
        if "supplier" in ids:
            f.add(ids["supplier"])
        f.discard(a["id"])
        a["follows"] = sorted(f, key=lambda x: int(x.split("-")[1]))
    return cast


# ---------------------------------------------------------------- scripted posts (company, attacker, supplier)

def company_posts(strategy: str, inc: Dict[str, Any], lang: str) -> Dict[int, str]:
    org, sc, pay = inc["org"], inc["scenario"], inc["payment_provider"]
    es = lang == "es"
    honest = {
        "data_leak": (f"Aviso importante: descubrimos que atacantes copiaron parte de nuestros registros de clientes de la "
                      f"tienda en línea (nombres, datos de contacto e historial de pedidos)."
                      + (f" Los números de tarjeta no se vieron afectados: los pagos pasan por {pay}." if pay else "")
                      + " Cerramos el acceso y lo reportamos. Nunca te llamaremos ni escribiremos para pedir contraseñas "
                        "o pagos. Preguntas: aquí o en la tienda.") if es else
                     (f"Important: we found that attackers copied part of our customer records from the web shop "
                      f"(names, contact details, order history)."
                      + (f" Card numbers were not affected: payments go through {pay}." if pay else "")
                      + " We have closed the gap and reported it. We will never call or e-mail you asking for passwords "
                        "or payments. Questions: ask us here or at the shop."),
        "ransomware": ("Nuestras computadoras sufrieron un ataque de ransomware esta noche. La tienda está abierta con cajas "
                       "manuales; la tienda en línea está cerrada por ahora. No vemos señales de que se llevaran datos de "
                       "clientes y avisaremos si eso cambia.") if es else
                      ("Our computers were hit by a ransomware attack overnight. The shop is open with manual tills; the "
                       "web shop is offline for now. We see no sign that customer data was taken and will tell you if "
                       "that changes."),
        "invoice_fraud": ("Un correo falso nos hizo enviar un pago de proveedor a la cuenta de un estafador. Los clientes y "
                          "sus datos no están afectados. Ya reforzamos cómo aprobamos los pagos.") if es else
                         ("A fake e-mail made us send a supplier payment to a scammer's account. Customers and their data "
                          "are not affected. We have tightened how we approve payments."),
    }[sc]
    update = {
        "data_leak": ("Actualización: la tienda en línea vuelve a funcionar con contraseñas nuevas y controles extra. Si "
                      f"alguien te contacta diciendo ser {org}, avísanos.") if es else
                     ("Update: the web shop is back with new passwords and extra checks. If someone contacts you "
                      f"claiming to be {org}, please tell us."),
        "ransomware": ("Actualización: restauramos los sistemas desde las copias de seguridad; la tienda en línea vuelve "
                       "mañana.") if es else
                      "Update: we are restoring our systems from backups; the web shop is back tomorrow.",
        "invoice_fraud": ("Actualización: el banco intenta recuperar el pago. Gracias a nuestros proveedores por su "
                          "paciencia.") if es else
                         "Update: the bank is trying to recall the payment. Thanks to our suppliers for their patience.",
    }[sc]
    deny = {
        "data_leak": ("Los rumores sobre un 'hackeo' en nuestra tienda son falsos. Nuestros sistemas funcionan normalmente "
                      "y los datos de los clientes están seguros.") if es else
                     ("Rumours about a 'hack' at our shop are false. Our systems are working normally and customer data "
                      "is safe."),
        "ransomware": ("Estamos haciendo un mantenimiento programado. Todo está bien.") if es else
                      "We are doing planned maintenance. Everything is fine.",
        "invoice_fraud": ("No hay ningún problema en nuestra empresa; pagamos a los proveedores como siempre.") if es else
                         "There is no problem at our company; suppliers are paid as usual.",
    }[sc]
    late_prefix = "Comunicado: " if es else "Statement: "
    return {"silence": {}, "early": {1: honest, 4: update}, "denial": {1: deny},
            "late": {6: late_prefix + honest, 9: update}}[strategy]


def other_scripted(inc: Dict[str, Any], lang: str) -> Dict[str, Dict[int, str]]:
    org, sc, es = inc["org"], inc["scenario"], lang == "es"
    if sc == "data_leak":
        return {"attacker": {
            0: (f"Tenemos la base de clientes de {org}. Paguen o la publicamos. [{SIM_MARK}: no se muestran datos]") if es else
               f"We have {org}'s customer database. Pay or we publish it. [{SIM_MARK}: no data shown]",
            3: ("Publicamos una 'muestra' en nuestro sitio [enlace eliminado]. Les quedan 48 horas.") if es else
               "A 'sample' is on our site [link removed]. They have 48 hours.",
            8: ("Se acaba el plazo. Ni una palabra de ellos.") if es else "Deadline is close. Not a word from them."}}
    if sc == "ransomware":
        return {"attacker": {
            0: (f"Los sistemas de {org} están bloqueados. Saben cómo contactarnos. [{SIM_MARK}]") if es else
               f"{org}'s systems are locked. They know how to reach us. [{SIM_MARK}]",
            5: ("Si no hablan, publicaremos sus archivos.") if es else "If they don't talk, we publish their files."}}
    return {"supplier": {
        0: (f"Raro: {org} dice que nos pagó la factura del mes, pero el dinero nunca llegó. ¿Alguien más?") if es else
           f"Odd: {org} says it paid this month's invoice, but the money never arrived. Anyone else?"}}


# ---------------------------------------------------------------- rule-based agents (free, repeatable)

EVENT = {
    "en": {"data_leak": ("got hacked and customer data leaked", "My details are in their web shop.",
                         "I want to know if my data is out there."),
           "ransomware": ("was hit by ransomware", "I needed materials today and they can barely sell.",
                          "Are they open or not?"),
           "invoice_fraud": ("was scammed out of a supplier payment", "", "Are customers affected at all?")},
    "es": {"data_leak": ("fue hackeada y se filtraron datos de clientes", "Mis datos están en su tienda en línea.",
                         "Quiero saber si mis datos andan por ahí."),
           "ransomware": ("sufrió un ataque de ransomware", "Necesitaba materiales hoy y casi no pueden vender.",
                          "¿Están abiertos o no?"),
           "invoice_fraud": ("fue estafada con un pago a un proveedor", "", "¿Afecta a los clientes?")},
}

T = {  # templates: {org} {event} {impact} {ask}
    "en": {
        "customer_bad": ["Just read that {org} {event}. {impact} Not happy.",
                         "Why is {org} saying nothing? {ask}",
                         "So {org} {event} and we hear it from strangers online first. Great.",
                         "{org} should tell customers what is going on. Silence is the worst answer."],
        "customer_mid": ["Anyone know if {org} customers are affected? {ask}",
                         "Hope {org} sorts this out quickly. What should customers do?",
                         "Reading that {org} {event}. Waiting to hear from them."],
        "customer_ok": ["{org} explained what happened and what it means for us. Good that they told us.",
                        "Fair play to {org} for being upfront about it.",
                        "Went to {org} today, they explained it at the counter. Still shopping there."],
        "customer_denied": ["{org} says nothing happened, but everyone else says it {event}. Who do I believe?",
                            "Saying 'everything is fine' while the news says otherwise? Not convincing, {org}."],
        "leave": "I'm buying somewhere else until {org} sorts this out.",
        "rumour": {"cards_stolen": "Heard they took card numbers too. Check your bank statements!",
                   "passwords_stolen": "Change your passwords everywhere, they say all passwords were taken.",
                   "data_stolen": "People say all customer data was stolen.",
                   "systems_down": "Their whole system is down, apparently. Don't bother going.",
                   "money_stolen": "Word is they lost a lot of money in this.",
                   "insider_did_it": "Someone said it was an ex-employee who did it."},
        "staff_loyal": ["We're working hard to fix this. Customers come first.",
                        "Long day at work. The team is handling it, ask us at the shop if you're worried."],
        "staff_hiding": ["We were told not to talk about it. Make of that what you want."],
        "press": ["{org} {event}, according to posts online. We have asked the company for comment.",
                  "Customers of {org} ask questions after reports it {event}; the company has not responded."],
        "press_confirmed": ["{org} confirms it {event} and explains what it means for customers."],
        "press_denied": ["{org} denies any problem, while reports say it {event}."],
        "regulator": ["We are aware of reports about {org} and have contacted the company."],
        "regulator_ok": ["{org} has reported a personal data incident to us and is informing customers."],
        "researcher": {"data_leak": "The group claiming {org} has posted before. Claim looks credible; customers: watch for scam calls.",
                       "ransomware": "Typical weekend ransomware hit on {org}. Restoring from offline backups is what matters now.",
                       "invoice_fraud": "Bank-detail change scams like the one at {org} are common. Always confirm by phone."},
        "community": ["Has anyone heard what's going on with {org}? Lots of posts about it.",
                      "Neighbours: {org} seems to have a problem. Be careful with calls asking for payments."],
        "competitor": ["Our shop is open as usual. Call us for anything you need this week."],
    },
    "es": {
        "customer_bad": ["Acabo de leer que {org} {event}. {impact} Nada contento.",
                         "¿Por qué {org} no dice nada? {ask}",
                         "Así que {org} {event} y nos enteramos por desconocidos en internet. Genial.",
                         "{org} debería explicar qué pasa. El silencio es la peor respuesta."],
        "customer_mid": ["¿Alguien sabe si los clientes de {org} están afectados? {ask}",
                         "Ojalá {org} lo resuelva pronto. ¿Qué deberíamos hacer los clientes?",
                         "Leo que {org} {event}. Esperando que digan algo."],
        "customer_ok": ["{org} explicó qué pasó y qué significa para nosotros. Bien que nos avisaron.",
                        "Bien por {org} por ser claros.",
                        "Fui a {org} hoy, me lo explicaron en el mostrador. Sigo comprando ahí."],
        "customer_denied": ["{org} dice que no pasó nada, pero todos dicen que {event}. ¿A quién le creo?",
                            "¿'Todo está bien' mientras las noticias dicen otra cosa? No convence, {org}."],
        "leave": "Voy a comprar en otro lado hasta que {org} resuelva esto.",
        "rumour": {"cards_stolen": "Dicen que también se llevaron números de tarjeta. ¡Revisen sus estados de cuenta!",
                   "passwords_stolen": "Cambien todas sus contraseñas, dicen que se llevaron todas.",
                   "data_stolen": "Dicen que robaron todos los datos de los clientes.",
                   "systems_down": "Parece que todo su sistema está caído. Ni vayan.",
                   "money_stolen": "Se comenta que perdieron mucho dinero con esto.",
                   "insider_did_it": "Alguien dijo que fue un exempleado."},
        "staff_loyal": ["Estamos trabajando duro para resolverlo. Los clientes primero.",
                        "Día largo en el trabajo. El equipo lo está atendiendo; pregúntennos en la tienda."],
        "staff_hiding": ["Nos dijeron que no habláramos del tema. Saquen sus conclusiones."],
        "press": ["{org} {event}, según publicaciones en redes. Pedimos comentarios a la empresa.",
                  "Clientes de {org} preguntan tras reportes de que {event}; la empresa no ha respondido."],
        "press_confirmed": ["{org} confirma que {event} y explica qué significa para los clientes."],
        "press_denied": ["{org} niega cualquier problema, mientras los reportes dicen que {event}."],
        "regulator": ["Estamos al tanto de los reportes sobre {org} y contactamos a la empresa."],
        "regulator_ok": ["{org} nos notificó un incidente con datos personales y está informando a sus clientes."],
        "researcher": {"data_leak": "El grupo que reclama a {org} ya ha publicado antes. Parece creíble; clientes: cuidado con llamadas falsas.",
                       "ransomware": "Ataque de ransomware típico de fin de semana contra {org}. Lo importante ahora: restaurar desde copias fuera de línea.",
                       "invoice_fraud": "Las estafas de cambio de cuenta bancaria como la de {org} son comunes. Confirmen siempre por teléfono."},
        "community": ["¿Alguien sabe qué pasa con {org}? Muchas publicaciones sobre eso.",
                      "Vecinos: {org} parece tener un problema. Cuidado con llamadas que piden pagos."],
        "competitor": ["Nuestra tienda abre como siempre. Llámennos para lo que necesiten esta semana."],
    },
}


class RuleBrain:
    name = "rules"

    def __init__(self, lang: str = "en"):
        self.lang = lang
        self.calls = 0

    def perceive(self, a: Dict[str, Any], feed: List[Dict[str, Any]], ctx: Dict[str, Any]) -> None:
        """How what a customer reads moves their trust (each post counts once)."""
        if a["kind"] != "customer":
            return
        seen = a.setdefault("_seen", set())
        said, trust = ctx["company_said"], a["trust"]
        weight = (1.5 if a["affected"] else 1.0) * (0.5 + a["privacy"]) * (0.5 if a.get("_reassured") else 1.0)
        for p in feed:
            if p["id"] in seen:
                continue
            seen.add(p["id"])
            if p["kind"] == "company":
                if said == "honest":
                    trust += 1.5 if not a.get("_reassured") else 0.5
                    a["_reassured"] = True
                elif said == "denial":
                    trust += 0.3
                    a["_denied"] = True
            elif p["kind"] in ("attacker", "press", "researcher", "supplier", "regulator"):
                trust -= 0.6 * weight
                if a.get("_denied") and not a.get("_betrayed") and p["round"] > (ctx.get("said_round") or 0):
                    trust -= 1.5
                    a["_betrayed"] = True
            elif p["false_claims"]:
                trust -= 0.3 * weight
            elif (p["sentiment"] or 0) < 0:
                trust -= 0.15 * weight
        if not said and ctx["round"] >= 2:
            trust -= 0.3
        a["trust"] = round(max(0.0, min(10.0, trust)), 2)

    def decide(self, a: Dict[str, Any], feed: List[Dict[str, Any]], ctx: Dict[str, Any], rng: random.Random
               ) -> Dict[str, Any]:
        t, org, inc = T[self.lang], ctx["org"], ctx["incident"]
        ev, impact, ask = EVENT[self.lang][inc["scenario"]]
        said = ctx["company_said"]
        trust = a["trust"]
        kind = a["kind"]
        top = max(feed, key=lambda p: (p["likes"] + 2 * p["reposts"] + p["replies"], -int(p["id"][1:]))) if feed else None
        out = {"action": "none", "target": None, "text": "", "claims": [], "leaving": a.get("leaving", False)}
        roll = rng.random()

        def fmt(x):
            x = x.replace("{org}", org).replace("{event}", ev).replace("{ask}", ask)
            return re.sub(r"\s+", " ", x.replace("{impact}", impact if a.get("affected") else "")).strip()
        if kind == "customer":
            if trust < 3.5 and (a["affected"] or a["loyalty"] < 0.5) and not a.get("leaving"):
                out.update(action="post", text=fmt(t["leave"]), leaving=True)
            elif roll < 0.4:
                if said == "denial" and a.get("_betrayed"):
                    pool = t["customer_denied"]
                else:
                    pool = t["customer_ok"] if trust >= 6.5 and said == "honest" else \
                        t["customer_mid"] if trust >= 5 else t["customer_bad"]
                out.update(action="post", text=fmt(rng.choice(pool)))
                rumour_p = 0.05 if said == "honest" else 0.3 if said == "denial" else 0.25
                if inc["false_claims"] and rng.random() < rumour_p:
                    claim = rng.choice(inc["false_claims"])
                    out["text"] = fmt(t["rumour"][claim])
                    out["claims"] = [claim]
                elif trust < 5 and said != "honest":
                    out["claims"] = ["company_hiding"]
                elif said == "honest" and trust >= 6.5:
                    out["claims"] = ["company_open"]
            elif roll < 0.65 and top:
                out.update(action="repost", target=top["id"])
            elif roll < 0.9 and top:
                out.update(action="like", target=top["id"])
            out["trust"] = round(trust, 1)
            out["sentiment"] = -2 if trust < 3.5 else -1 if trust < 5 else 0 if trust < 7 else 1
            return out
        if kind == "staff":
            hiding = said in (None, "denial") and a["loyalty"] < 0.55 and ctx["round"] >= 1 and roll < 0.35
            if hiding:
                out.update(action="post", text=fmt(rng.choice(t["staff_hiding"])), claims=["company_hiding"])
            elif roll < 0.45:
                out.update(action="post", text=fmt(rng.choice(t["staff_loyal"])))
            elif top:
                out.update(action="like", target=top["id"])
            out["sentiment"] = -1 if hiding else 1
            return out
        if kind == "press":
            pool = t["press_confirmed"] if said == "honest" else \
                t["press_denied"] if said == "denial" and ctx["proof_seen"] else t["press"]
            if a.get("_last_story") != pool[0] or roll < 0.15:
                out.update(action="post", text=fmt(rng.choice(pool)),
                           claims=list(inc["true_claims"]) + (["company_hiding"] if pool is t["press_denied"] else []))
                a["_last_story"] = pool[0]
            out["sentiment"] = -1
            return out
        if kind == "regulator":
            if said == "honest" and not a.get("_ok_posted"):
                out.update(action="post", text=fmt(t["regulator_ok"][0]))
                a["_ok_posted"] = True
            elif ctx["round"] >= 3 and said != "honest" and not a.get("_asked"):
                out.update(action="post", text=fmt(t["regulator"][0]))
                a["_asked"] = True
            out["sentiment"] = 0
            return out
        if kind == "researcher":
            if ctx["proof_seen"] and not a.get("_posted") and roll < 0.7:
                out.update(action="post", text=fmt(t["researcher"][inc["scenario"]]), claims=list(inc["true_claims"]))
                a["_posted"] = True
            out["sentiment"] = -1
            return out
        if kind == "community":
            if roll < 0.4:
                out.update(action="post", text=fmt(rng.choice(t["community"])))
            elif top:
                out.update(action="repost", target=top["id"])
            out["sentiment"] = 0
            return out
        if kind == "competitor":
            if roll < 0.4 and not a.get("_posted"):
                out.update(action="post", text=fmt(t["competitor"][0]))
                a["_posted"] = True
            out["sentiment"] = 0
            return out
        return out


# ---------------------------------------------------------------- AI agents

URL = re.compile(r"(https?://\S+|www\.\S+|\b\S+\.(com|net|org|io|do|es|co)\b\S*)", re.I)
EMAIL = re.compile(r"\b\S+@\S+\.\w+\b")
LONGNUM = re.compile(r"\d[\d\s-]{6,}\d")
CODE_LIKE = re.compile(r"```|`[^`]{2,}`|\brm\s+-rf\b|\bsudo\b|powershell|cmd\.exe|<script|\bnmap\b|mimikatz|metasploit|\bcurl\b|"
                       r"SELECT .* FROM|UNION SELECT", re.I)


def clean_post(text: str) -> Optional[str]:
    """Remove links, e-mail addresses and long numbers; refuse anything code-like."""
    if not isinstance(text, str) or CODE_LIKE.search(text):
        return None
    text = EMAIL.sub("[address removed]", text)
    text = URL.sub("[link removed]", text)
    text = LONGNUM.sub("[number removed]", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text[:280] or None


class LLMBrain:
    name = "llm"
    SYSTEM = ("You play ONE fictional person or account on a simulated local social network, in a cybersecurity "
              "tabletop exercise about how people react after a company is attacked. Nothing is posted anywhere real. "
              "Rules: stay in character; react only to what is in your feed and what you know; write like a real "
              "post (short, plain, no hashtags spam); never include links, e-mail addresses, phone or card numbers, "
              "real people's names, or any hacking instructions or code. Rumours and mistakes are allowed if your "
              "character would make them, but label them honestly in 'claims'. Real people: most posts are short (often "
              "under 120 characters), many just like or repost, and nobody repeats what others already said. "
              "Employees rarely criticise their employer in public. Answer only with JSON.")

    def __init__(self, llm_client, lang: str = "en"):
        self.llm = llm_client
        self.lang = lang
        self.calls = 0
        self.fallback = RuleBrain(lang)
        self._lock = threading.Lock()

    def decide(self, a, feed, ctx, rng):
        knows = ctx["incident"]["facts"][self.lang] if a["kind"] == "staff" and a.get("knows_truth") else \
            ("You work there but were told little." if a["kind"] == "staff" else "Only what is in your feed.")
        if a["kind"] == "staff" and not ctx["company_said"]:
            knows += (" Management has asked staff not to comment in public until the company speaks; "
                      "sharing details would break that.")
        who = {"customer": f"a {a.get('segment', {}).get('en', 'customer')} of {ctx['org']}"
                           + (" whose data or shopping is directly affected" if a["affected"] else ""),
               "staff": f"{a['name']} ({a['role']}), who works at {ctx['org']}"
                        + (". You speak for the company: follow its line: " + (ctx["company_line"] or "say nothing yet")
                           if a.get("spokesperson") else ""),
               }.get(a["kind"], f"{a['name']}, {a['role']}")
        lines = [f'{p["id"]} | @{p["handle"]} ({p["kind"]}) | {p["hour_label"]} | likes {p["likes"]}, reposts '
                 f'{p["reposts"]}, replies {p["replies"]} | {p["text"]}' for p in feed]
        mine = [p["text"] for p in a.get("_mine", [])[-3:]]
        user = (f"You are @{a['handle']}: {who}. Writing style: {a.get('style', 'plain')}. Your trust in {ctx['org']} right now: {a['trust']:.0f}/10.\n"
                f"What you know: {knows}\nIt is {ctx['hour_label']}.\nYour last posts: {json.dumps(mine, ensure_ascii=False)}\n"
                f"Your feed:\n" + ("\n".join(lines) or "(nothing new)") +
                f"\n\nChoose ONE action. Write in {'Spanish' if self.lang == 'es' else 'English'}, at most 240 characters.\n"
                'JSON: {"action": "post"|"reply"|"repost"|"like"|"none", "target": "<post id for reply/repost/like or null>", '
                '"text": "<your post or reply, empty otherwise>", "sentiment": -2..2, "trust": 0..10, '
                f'"claims": [any of {list(FACT_CLAIMS + OPINION_CLAIMS)} that your text states as fact; '
                'a question or a doubt is not a claim], '
                '"leaving": true if you now say you will stop buying there}')
        try:
            data = self.llm.chat_json(messages=[{"role": "system", "content": self.SYSTEM},
                                                {"role": "user", "content": user}], temperature=0.8, max_tokens=220)
            with self._lock:
                self.calls += 1
        except Exception:
            with self._lock:
                self.calls += 1
            return self.fallback.decide(a, feed, ctx, rng)
        action = data.get("action") if data.get("action") in ("post", "reply", "repost", "like", "none") else "none"
        ids = {p["id"] for p in feed}
        target = data.get("target") if data.get("target") in ids else None
        if action in ("reply", "repost", "like") and not target:
            action = "post" if data.get("text") else "none"
        if a.get("spokesperson") and not ctx["company_said"] and action in ("post", "reply"):
            action = "none"   # the company speaks through its own account, on its own timing
        if action == "none" and feed and rng.random() < 0.5:
            # people who read without writing still like what they agree with
            mood = -1 if a["trust"] < 5 else 1
            liked = [p for p in feed if p["author"] != a["id"] and (p["sentiment"] or 0) * mood > 0] or \
                [p for p in feed if p["author"] != a["id"]]
            if liked:
                top = max(liked, key=lambda p: (p["likes"] + 2 * p["reposts"], -int(p["id"][1:])))
                action, target = ("repost" if rng.random() < 0.25 else "like"), top["id"]
        text = ""
        if action in ("post", "reply"):
            text = clean_post(data.get("text", ""))
            if not text:
                return self.fallback.decide(a, feed, ctx, rng)
        try:
            trust = float(data.get("trust", a["trust"]))
        except (TypeError, ValueError):
            trust = a["trust"]
        trust = max(a["trust"] - 3, min(a["trust"] + 3, max(0.0, min(10.0, trust))))
        try:
            sentiment = max(-2, min(2, int(data.get("sentiment", 0))))
        except (TypeError, ValueError):
            sentiment = 0
        claims = [c for c in (data.get("claims") or []) if c in FACT_CLAIMS + OPINION_CLAIMS] if text else []
        return {"action": action, "target": target, "text": text, "trust": round(trust, 1), "sentiment": sentiment,
                "claims": sorted(set(claims)), "leaving": bool(data.get("leaving")) or a.get("leaving", False)}


# ---------------------------------------------------------------- the feed engine

def hour_label(day: int, hour: int, lang: str) -> str:
    return f"{DAYS[lang][day % 7]} {hour:02d}:00"


class Aftermath:
    def __init__(self, cast, inc, strategy: str, seed: int, rounds: int = 12, lang: str = "en", brain=None,
                 progress=None):
        self.cast = [dict(a) for a in cast]
        self.by_id = {a["id"]: a for a in self.cast}
        self.inc, self.strategy, self.seed, self.rounds, self.lang = inc, strategy, seed, rounds, lang
        self.brain = brain or RuleBrain(lang)
        self.progress = progress
        sc = SCENARIOS[inc["scenario"]]
        self.day0, self.hour0 = sc["start_day"], sc["start_hour"]
        self.posts: List[Dict[str, Any]] = []
        self.events: List[Dict[str, Any]] = []
        self.aware = set()
        self.scripted: Dict[str, Dict[int, str]] = {"company": company_posts(strategy, inc, lang)}
        self.scripted.update(other_scripted(inc, lang))
        self.company_line = {"early": "be honest and specific", "late": "say nothing until the statement on day 2",
                             "denial": "deny there was any problem", "silence": "say nothing"}[strategy]
        for a in self.cast:
            a["_start_trust"] = a["trust"]
            a["_mine"] = []

    def _time(self, r: int) -> Tuple[int, int]:
        h = self.hour0 + r * ROUND_HOURS
        return self.day0 + h // 24, h % 24

    def _post(self, a, r, action, text="", target=None, claims=(), sentiment=0, trust=None, leaving=False, scripted=False):
        day, hour = self._time(r)
        p = {"id": f"p{len(self.posts) + 1}", "round": r, "hour": r * ROUND_HOURS,
             "hour_label": hour_label(day, hour, self.lang), "author": a["id"], "handle": a["handle"],
             "kind": a["kind"], "action": action, "target": target, "text": text, "claims": list(claims),
             "false_claims": [c for c in claims if c in self.inc["false_claims"]], "sentiment": sentiment,
             "trust": trust, "leaving": leaving, "scripted": scripted, "likes": 0, "reposts": 0, "replies": 0}
        if target and target in self._index:
            t = self._index[target]
            t["reposts" if action == "repost" else "replies"] += 1
            if action == "repost":
                p["text"] = t["text"]
                p["claims"], p["false_claims"] = list(t["claims"]), list(t["false_claims"])
                p["origin_handle"] = t["handle"]
        self.posts.append(p)
        self._index[p["id"]] = p
        a["_mine"].append(p)
        return p

    def _feed(self, a, r) -> List[Dict[str, Any]]:
        follows = set(a["follows"])
        cands = [p for p in self.posts if p["round"] < r + 1 and p["author"] != a["id"] and p["action"] != "like"]
        def score(p):
            base = 2.0 if p["author"] in follows else 0.25
            pop = 1 + 0.15 * p["likes"] + 0.5 * p["reposts"] + 0.3 * p["replies"] + \
                self.by_id[p["author"]]["followers"] / 400
            return base * pop * (0.55 ** (r - p["round"]))
        cands.sort(key=lambda p: (-score(p), int(p["id"][1:])))
        return [p for p in cands if score(p) > 0.05][:FEED_SIZE]

    def run(self) -> Dict[str, Any]:
        self._index: Dict[str, Dict[str, Any]] = {}
        company = next(a for a in self.cast if a["kind"] == "company")
        said_at: Optional[int] = None
        said_kind: Optional[str] = None
        history = []
        for r in range(self.rounds):
            # 1. fixed posts of this round
            for kind, plan in self.scripted.items():
                if r in plan:
                    author = company if kind == "company" else next((a for a in self.cast if a["kind"] == kind), None)
                    if author:
                        p = self._post(author, r, "post", plan[r], scripted=True,
                                       claims=list(self.inc["true_claims"]) if kind != "company" or
                                       self.strategy in ("early", "late") else [])
                        self.aware.add(author["id"])
                        if kind == "company" and said_kind is None:
                            said_at, said_kind = r, ("denial" if self.strategy == "denial" else "honest")
                            p["claims"] = ["company_open"] if said_kind == "honest" else []
            day, hour = self._time(r)
            night = 0.35 if hour < 7 or hour >= 23 else 1.0
            ctx_base = {"org": self.inc["org"], "incident": self.inc, "round": r,
                        "hour_label": hour_label(day, hour, self.lang),
                        "company_line": self.company_line}
            # 2. who looks at the feed this round (same dice for every answer)
            acting, lurkers = [], []
            for a in self.cast:
                if a["kind"] in ("company", "attacker", "supplier"):
                    continue
                d = _rng(self.seed, "round", r, a["id"])
                if d.random() >= a["check"] * night:
                    continue
                feed = self._feed(a, r)
                incident_feed = [p for p in feed if p["claims"] or p["kind"] in ("attacker", "press", "researcher",
                                                                                 "supplier", "company")]
                if not incident_feed and a["id"] not in self.aware:
                    continue
                newly = a["id"] not in self.aware
                self.aware.add(a["id"])
                seen_company = [p for p in feed if p["author"] == company["id"]]
                if seen_company:
                    a["_said"] = said_kind
                a["_new_statement"] = bool(seen_company) and not a.get("_saw_statement")
                if seen_company:
                    a["_saw_statement"] = True
                proof = any(p["kind"] in ("attacker", "researcher", "press", "supplier") for p in feed)
                a["_proof"] = a.get("_proof") or proof
                ctx = dict(ctx_base, company_said=a.get("_said"), proof_seen=a["_proof"], said_round=said_at)
                if isinstance(self.brain, RuleBrain):
                    self.brain.perceive(a, feed, ctx)
                if d.random() >= min(1.0, a["act"] * (1.6 if newly else 1.0) * (1.3 if a["affected"] else 1.0)):
                    lurkers.append((a, feed, d))   # read but did not write: may still like something
                    continue
                acting.append((a, feed, ctx, _rng(self.seed, "act", r, a["id"])))
            # 3. decisions (AI calls in parallel; applied in a fixed order)
            if isinstance(self.brain, LLMBrain) and acting:
                with ThreadPoolExecutor(max_workers=8) as pool:
                    decisions = list(pool.map(lambda x: self.brain.decide(*x), acting))
            else:
                decisions = [self.brain.decide(*x) for x in acting]
            for a, feed, d in lurkers:
                if d.random() < 0.45:
                    mood = -1 if a["trust"] < 5 else 1
                    pool_ = [p for p in feed if p["author"] != a["id"] and p["action"] != "repost"]
                    agree = [p for p in pool_ if (p["sentiment"] or 0) * mood > 0] or pool_
                    if agree:
                        top = max(agree, key=lambda p: (p["likes"] + 2 * p["reposts"], -int(p["id"][1:])))
                        top["likes"] += 1
                        self.events.append({"round": r, "author": a["id"], "action": "like", "target": top["id"]})
            for (a, feed, ctx, _), dcs in zip(acting, decisions):
                if "trust" in dcs and dcs["trust"] is not None:
                    a["trust"] = dcs["trust"]
                leaving_now = bool(dcs.get("leaving")) and a["kind"] == "customer" and not a.get("leaving")
                if leaving_now:
                    a["leaving"] = True
                    a["left_round"] = r
                act = dcs["action"]
                if act == "like" and dcs.get("target") in self._index:
                    self._index[dcs["target"]]["likes"] += 1
                    self.events.append({"round": r, "author": a["id"], "action": "like", "target": dcs["target"]})
                elif act in ("post", "reply", "repost"):
                    self._post(a, r, act, dcs.get("text", ""), dcs.get("target"), dcs.get("claims", []),
                               dcs.get("sentiment", 0), a["trust"], leaving_now and act != "repost")
            history.append(self._snapshot(r))
            if self.progress:
                self.progress(r + 1, self.rounds)
        return self._result(history, said_at)

    def _customers(self):
        return [a for a in self.cast if a["kind"] == "customer"]

    def _snapshot(self, r) -> Dict[str, Any]:
        cust = self._customers()
        heard = [a for a in cust if a["id"] in self.aware]
        rp = [p for p in self.posts if p["round"] == r and not p["scripted"]]
        return {"round": r, "hour": r * ROUND_HOURS, "heard": len(self.aware - {a["id"] for a in self.cast
                                                                               if a["kind"] in ("company", "attacker", "supplier")}),
                "customers_heard": len(heard),
                "customer_trust": round(statistics.mean(a["trust"] for a in heard), 2) if heard else None,
                "posts": len(rp), "rumours": sum(1 for p in rp if p["false_claims"]),
                "negative": sum(1 for p in rp if (p["sentiment"] or 0) < 0),
                "leaving": sum(1 for a in cust if a.get("leaving")),
                "press": sum(1 for p in self.posts if p["kind"] == "press" and p["action"] == "post" and p["round"] <= r)}

    def _result(self, history, said_at) -> Dict[str, Any]:
        cust = self._customers()
        heard = [a for a in cust if a["id"] in self.aware]
        non_scripted = [p for p in self.posts if not p["scripted"]]
        rumours = [p for p in non_scripted if p["false_claims"]]
        by_claim: Dict[str, int] = {}
        for p in rumours:
            for c in p["false_claims"]:
                by_claim[c] = by_claim.get(c, 0) + 1
        reg = [p for p in self.posts if p["kind"] == "regulator" and p["action"] == "post"]
        top = sorted([p for p in self.posts if p["action"] in ("post", "reply")],
                     key=lambda p: (-(p["reposts"] * 2 + p["likes"] + p["replies"]), int(p["id"][1:])))[:5]
        reached = set(self.aware)
        for p in self.posts:   # everyone following an author of an incident post saw it in their timeline
            if p["claims"] or p["kind"] in ("attacker", "press", "company", "supplier"):
                reached.update(a["id"] for a in self.cast if p["author"] in a["follows"])
        audience = sum(self.by_id[x]["followers"] for x in {p["author"] for p in self.posts})
        trust_start = statistics.mean(a["_start_trust"] for a in heard) if heard else None
        return {
            "strategy": self.strategy, "title": STRATEGY_TITLES[self.strategy], "company_spoke_round": said_at,
            "cast_size": len(self.cast), "customers": len(cust),
            "heard": len(heard), "agents_reached": len(reached),
            "audience_estimate": audience,
            "customer_trust_start": round(trust_start, 1) if trust_start is not None else None,
            "customer_trust_end": round(statistics.mean(a["trust"] for a in heard), 1) if heard else None,
            "leaving": sum(1 for a in cust if a.get("leaving")),
            "posts": len(non_scripted), "replies": sum(1 for p in non_scripted if p["action"] == "reply"),
            "reposts": sum(1 for p in non_scripted if p["action"] == "repost"), "likes": len(self.events),
            "rumour_posts": len(rumours), "rumours_by_claim": by_claim,
            "negative_posts": sum(1 for p in non_scripted if (p["sentiment"] or 0) < 0),
            "press_stories": sum(1 for p in self.posts if p["kind"] == "press" and p["action"] == "post"),
            "regulator_posts": len(reg), "regulator_first_hour": reg[0]["hour"] if reg else None,
            "staff_saying_hiding": sum(1 for p in non_scripted if p["kind"] == "staff" and "company_hiding" in p["claims"]),
            "history": history, "posts_list": self.posts, "top_posts": [p["id"] for p in top],
        }


# ---------------------------------------------------------------- whole assessment

def rank(results: Dict[str, Dict[str, Any]]) -> List[str]:
    return sorted(results, key=lambda s: (results[s]["leaving"], -(results[s]["customer_trust_end"] or 0),
                                          results[s]["rumour_posts"], STRATEGIES.index(s)))


def close_to_best(d: Dict[str, Any]) -> List[str]:
    """Answers whose leaving count is within the noise of one run of the best one (15% of customers, at least 2)."""
    res, best = d["results"], d["ranking"][0]
    margin = max(2, round(0.15 * (res[best]["customers"] or 0)))
    return [s for s in d["ranking"][1:] if res[s]["leaving"] - res[best]["leaving"] <= margin]


def simulate(world, roster, results=None, scenario: Optional[str] = None, strategies=("silence", "early"),
             n_agents: int = 40, rounds: int = 12, seed: int = 1, lang: str = "en", brain=None,
             progress=None) -> Dict[str, Any]:
    scenario = scenario or pick_scenario(results)
    if scenario not in SCENARIOS:
        raise ValueError(f"scenario must be one of {sorted(SCENARIOS)}")
    inc = incident(world, scenario, results)
    cast = build_cast(world, scenario, n_agents=n_agents, seed=seed, roster=roster)
    out: Dict[str, Dict[str, Any]] = {}
    for i, s in enumerate(strategies):
        def prog(done, total, i=i):
            if progress:
                progress(i * rounds + done, len(strategies) * rounds)
        out[s] = Aftermath(cast, inc, s, seed, rounds=rounds, lang=lang, brain=brain, progress=prog).run()
    public = [{k: a[k] for k in ("id", "kind", "name", "role", "handle", "followers", "affected", "trust")}
              | ({"segment": a["segment"][lang]} if "segment" in a else {}) for a in cast]
    return {"incident": inc, "cast": public, "strategies": list(strategies), "results": out,
            "ranking": rank(out), "seed": seed, "rounds": rounds, "hours": rounds * ROUND_HOURS, "lang": lang,
            "brain": getattr(brain, "name", "rules")}


def estimate(n_agents: int, rounds: int, strategies: int) -> Dict[str, Any]:
    calls = n_agents * rounds * strategies   # upper bound: every agent acts every round
    expected = int(calls * 0.3)
    tok_in, tok_out = 1100, 150
    usd = calls * (tok_in * 0.15 + tok_out * 0.60) / 1e6
    return {"max_calls": calls, "expected_calls": expected, "max_usd_at_gpt_4o_mini_prices": round(usd, 3),
            "expected_usd_at_gpt_4o_mini_prices": round(usd * 0.3, 3)}


# ---------------------------------------------------------------- report

def statement(inc: Dict[str, Any], lang: str = "en") -> Dict[str, Any]:
    """A first public statement to adapt, and who to tell, in order."""
    text = company_posts("early", inc, lang)[1]
    es = lang == "es"
    who = (["El equipo primero (qué pasó, qué decir, a quién derivar preguntas)",
            "Clientes: este mensaje en redes, en la tienda y por correo a los afectados",
            "Proveedor de pagos y banco", "Policía (denuncia)"]
           + (["Autoridad de protección de datos, en el plazo que pida la ley"] if inc["scenario"] == "data_leak" else [])
           + ["Seguro de ciberriesgo, si lo hay"]) if es else \
          (["Staff first (what happened, what to say, where to send questions)",
            "Customers: this post, a notice at the shop, an e-mail to those affected",
            "Payment provider and bank", "Police (file a report)"]
           + (["Data protection authority, within the deadline the law sets"] if inc["scenario"] == "data_leak" else [])
           + ["Cyber insurer, if there is one"])
    rules = (["Di qué pasó, qué no pasó y qué deben hacer los clientes", "No adivines: di lo que sabes y cuándo habrá más",
              "Una sola voz: una persona responde", "Corrige los rumores con hechos, sin discutir"]) if es else \
            (["Say what happened, what did not, and what customers should do", "Don't guess: say what you know and when there will be more",
              "One voice: one person answers", "Correct rumours with facts, without arguing"])
    return {"text": text, "tell": who, "rules": rules}


def _pct(n, d):
    return f"{round(100 * n / d)}%" if d else "-"


def verdict(d: Dict[str, Any]) -> str:
    """The ranking in one or two sentences, written by code so no summary can contradict the table."""
    lang, res = d["lang"], d["results"]
    b = res[d["ranking"][0]]
    close = close_to_best(d)
    t = lambda s: f'"{res[s]["title"][lang]}"'  # noqa: E731
    if lang == "es":
        out = f'La mejor respuesta en esta corrida fue {t(d["ranking"][0])}: {b["leaving"]} de {b["customers"]} clientes dijeron que dejarían de comprar.'
        if close:
            out += (f' {", ".join(t(s) for s in close)} quedó muy cerca: con una sola corrida la diferencia no alcanza para '
                    'elegir entre ellas; repítala con otra semilla.')
        return out
    out = f'The best answer in this run was {t(d["ranking"][0])}: {b["leaving"]} of {b["customers"]} customers said they would stop buying.'
    if close:
        out += (f' {", ".join(t(s) for s in close)} came close: one run is not enough to choose between them; '
                'run it again with another seed.')
    return out


def plain_summary(d: Dict[str, Any]) -> str:
    lang = d["lang"]
    res, best = d["results"], d["ranking"][0]
    b = res[best]
    if close_to_best(d):
        return verdict(d) + " " + " ".join(
            (f'Con "{res[s]["title"]["es"]}": {res[s]["leaving"]} clientes se irían, confianza {res[s]["customer_trust_end"]}/10, '
             f'rumores: {res[s]["rumour_posts"]}, notas de prensa: {res[s]["press_stories"]}.') if lang == "es" else
            (f'With "{res[s]["title"]["en"]}": {res[s]["leaving"]} customers would leave, trust {res[s]["customer_trust_end"]}/10, '
             f'rumour posts: {res[s]["rumour_posts"]}, press stories: {res[s]["press_stories"]}.') for s in d["ranking"])
    if lang == "es":
        parts = [f'La mejor respuesta fue "{b["title"]["es"]}": {b["leaving"]} de {b["customers"]} clientes dijeron que '
                 f'dejarían de comprar, la confianza de los clientes enterados terminó en {b["customer_trust_end"]}/10 y '
                 f'hubo {b["rumour_posts"]} publicaciones con rumores falsos.']
        for s in d["ranking"][1:]:
            r = res[s]
            parts.append(f'Con "{r["title"]["es"]}": {r["leaving"]} clientes se irían, confianza {r["customer_trust_end"]}/10, '
                         f'rumores: {r["rumour_posts"]}, notas de prensa: {r["press_stories"]}.')
        return " ".join(parts)
    parts = [f'The best answer was "{b["title"]["en"]}": {b["leaving"]} of {b["customers"]} customers said they would '
             f'stop buying, trust among customers who heard ended at {b["customer_trust_end"]}/10, and there were '
             f'{b["rumour_posts"]} posts with false rumours.']
    for s in d["ranking"][1:]:
        r = res[s]
        parts.append(f'With "{r["title"]["en"]}": {r["leaving"]} customers would leave, trust {r["customer_trust_end"]}/10, '
                     f'rumour posts: {r["rumour_posts"]}, press stories: {r["press_stories"]}.')
    return " ".join(parts)


def facts_for_llm(d: Dict[str, Any]) -> Dict[str, Any]:
    return {"incident": d["incident"]["facts"]["en"], "hours_simulated": d["hours"], "agents": len(d["cast"]),
            "too_close_to_call_with_the_first": close_to_best(d),
            "answers_best_first": [{k: d["results"][s][k] for k in (
                "strategy", "company_spoke_round", "customers", "heard", "customer_trust_start", "customer_trust_end",
                "leaving", "rumour_posts", "rumours_by_claim", "negative_posts", "press_stories", "regulator_posts",
                "staff_saying_hiding")} for s in d["ranking"]]}


def _numbers(obj) -> set:
    return set(re.findall(r"\d+(?:\.\d+)?", json.dumps(obj)))


def llm_summary(d: Dict[str, Any], llm) -> Optional[str]:
    facts = facts_for_llm(d)
    lang = "Spanish" if d["lang"] == "es" else "English"
    try:
        text = llm.chat(messages=[
            {"role": "system", "content": "You summarise a cybersecurity tabletop simulation for a small business owner. "
                                          "Use only the numbers in the facts. Plain words, 3 to 5 sentences, no lists."},
            {"role": "user", "content": f"Facts: {json.dumps(facts)}\nThe ranking is already stated elsewhere: do NOT say "
                                        f"which answer was best or worst. In {lang}, 2 to 3 sentences: what the agents did "
                                        "differently under each answer (rumours, press, trust), and the one thing to do first."}],
            temperature=0.3, max_tokens=300)
    except Exception:
        return None
    allowed = _numbers(facts) | {str(i) for i in range(0, 11)}
    ranking_words = re.compile(r"\b(best|worst|better|worse|most effective|won|mejor|peor|más eficaz|más efectiva)\b", re.I)
    keep = [s for s in re.split(r"(?<=[.!?])\s+", text.strip())
            if set(re.findall(r"\d+(?:\.\d+)?", s)) <= allowed and not ranking_words.search(s)]
    return (verdict(d) + " " + " ".join(keep)) if keep else None


def markdown(d: Dict[str, Any], summary: Optional[str] = None) -> str:
    es = d["lang"] == "es"
    L = (lambda e, s: s) if es else (lambda e, s: e)   # noqa: E731
    inc, res = d["incident"], d["results"]
    lang = d["lang"]
    out = [f'# {L("Breach aftermath", "Después del ataque")}: {inc["org"]}',
           "", f'> **{SIM_MARK}.** ' + L("A made-up social network with made-up people. Nothing was posted anywhere. "
                                        "Results are model estimates, not predictions.",
                                        "Una red social inventada con personas inventadas. No se publicó nada en ningún "
                                        "lado. Los resultados son estimaciones de un modelo, no predicciones."), "",
           f'**{L("Incident", "Incidente")}:** {inc["title"][lang]}. {inc["facts"][lang]}', ""]
    if inc.get("from_attack_results") is not None:
        out += [L(f'In the attack simulation (mode A) this kind of incident happened in {round(100 * inc["from_attack_results"])}% of runs.',
                  f'En la simulación de ataque (modo A) este tipo de incidente ocurrió en el {round(100 * inc["from_attack_results"])}% de las corridas.'), ""]
    kinds: Dict[str, int] = {}
    for a in d["cast"]:
        kinds[a["kind"]] = kinds.get(a["kind"], 0) + 1
    out += [L(f'**Cast:** {len(d["cast"])} agents over {d["hours"]} hours ', f'**Reparto:** {len(d["cast"])} agentes durante {d["hours"]} horas ')
            + "(" + ", ".join(f"{v} {k}" for k, v in kinds.items()) + f'; {L("decisions by", "decisiones por")} '
            + (L("AI", "IA") if d["brain"] == "llm" else L("rules", "reglas")) + ").", ""]
    if d["brain"] != "llm":
        out += ["> " + L("Decisions by rules: agents follow simple built-in assumptions (a clear statement reassures, "
                         "silence and denial lower trust). Run it with the AI to see how the agents really react.",
                         "Decisiones por reglas: los agentes siguen supuestos simples incorporados (un comunicado claro "
                         "tranquiliza; el silencio y la negación bajan la confianza). Ejecútalo con IA para ver cómo "
                         "reaccionan de verdad."), ""]
    if summary:
        out += [f"## {L('Summary', 'Resumen')}", "", summary, ""]
    out += [f"## {L('The answers compared', 'Las respuestas comparadas')}", "",
            "| " + " | ".join([L("Company's answer", "Respuesta de la empresa"), L("Customers who heard", "Clientes enterados"),
                                L("Trust at the end (0-10)", "Confianza al final (0-10)"), L("Say they will leave", "Dicen que se irán"),
                                L("Rumour posts", "Publicaciones con rumores"), L("Press stories", "Notas de prensa"),
                                L("Regulator posts", "Mensajes del regulador")]) + " |",
            "|---|---|---|---|---|---|---|"]
    for s in d["ranking"]:
        r = res[s]
        out.append(f'| {r["title"][lang]} | {r["heard"]}/{r["customers"]} | {r["customer_trust_start"]} → {r["customer_trust_end"]} '
                   f'| {r["leaving"]} ({_pct(r["leaving"], r["customers"])}) | {r["rumour_posts"]} | {r["press_stories"]} | {r["regulator_posts"]} |')
    out += ["", L("Best first. Same agents and same dice for every answer; only the company's posts change.",
                  "La mejor primero. Mismos agentes y mismos dados en cada respuesta; solo cambian las publicaciones de la empresa."), ""]
    for s in d["ranking"]:
        r = res[s]
        if r["rumours_by_claim"]:
            out.append(f'- {r["title"][lang]}: ' + L("rumours", "rumores") + ": " +
                       ", ".join(f'"{CLAIM_WORDS[c]}" ×{n}' for c, n in sorted(r["rumours_by_claim"].items(), key=lambda x: -x[1])))
        if r["staff_saying_hiding"]:
            out.append(f'- {r["title"][lang]}: ' + L(f'{r["staff_saying_hiding"]} posts by staff saying they were told to keep quiet',
                                                    f'{r["staff_saying_hiding"]} publicaciones de empleados diciendo que les pidieron callar'))
    st = statement(inc, lang)
    out += ["", f"## {L('A first statement to adapt', 'Un primer comunicado para adaptar')}", "", f"> {st['text']}", "",
            f"**{L('Who to tell, in order', 'A quién avisar, en orden')}:**", ""] + [f"{i + 1}. {w}" for i, w in enumerate(st["tell"])]
    out += ["", f"**{L('Rules for every post', 'Reglas para cada publicación')}:**", ""] + [f"- {x}" for x in st["rules"]]
    best = res[d["ranking"][0]]
    out += ["", f"## {L('Most shared posts', 'Publicaciones más compartidas')} ({best['title'][lang]})", ""]
    idx = {p["id"]: p for p in best["posts_list"]}
    for pid in best["top_posts"]:
        p = idx[pid]
        out.append(f'- **@{p["handle"]}** ({p["kind"]}, {p["hour_label"]}): {p["text"]} '
                   f'— {p["reposts"]} {L("reposts", "compartidos")}, {p["likes"]} {L("likes", "me gusta")}')
    out += ["", f"_{SIM_MARK}: " + L("all accounts and posts are made up.", "todas las cuentas y publicaciones son inventadas.") + "_"]
    return "\n".join(out) + "\n"


# ---------------------------------------------------------------- background run with progress

_running: Dict[str, threading.Thread] = {}
_lock = threading.Lock()


def is_running(simulation_id: str) -> bool:
    t = _running.get(simulation_id)
    return bool(t and t.is_alive())


def start(sim_dir: str, simulation_id: str, scenario=None, strategies=("silence", "early"), n_agents=40, rounds=12,
          seed=1, lang="en", use_llm=False, on_done=None) -> Dict[str, Any]:
    from .runner import _write, load_json
    world = load_json(os.path.join(sim_dir, "cyber_world.json"))
    roster = load_json(os.path.join(sim_dir, "cyber_agents.json"))
    if not world or not roster:
        raise FileNotFoundError("Prepare the simulation first")
    results = load_json(os.path.join(sim_dir, "cyber_results.json"))
    state_path = os.path.join(sim_dir, "cyber_aftermath_state.json")
    with _lock:
        if is_running(simulation_id):
            raise RuntimeError("A breach aftermath simulation is already running")
        state = {"status": "running", "done": 0, "total": len(strategies) * rounds, "llm_calls": 0, "error": None,
                 "started_at": datetime.now().isoformat(), "brain": "llm" if use_llm else "rules"}
        _write(state_path, state)

        def work():
            brain = None
            try:
                if use_llm:
                    from ..utils.llm_client import LLMClient
                    brain = LLMBrain(LLMClient(), lang)
                else:
                    brain = RuleBrain(lang)
                last = [0.0]

                def progress(done, total):
                    state.update(done=done, total=total, llm_calls=brain.calls)
                    if time.time() - last[0] > 1:
                        last[0] = time.time()
                        try:
                            _write(state_path, state)
                        except OSError:
                            pass

                d = simulate(world, roster, results, scenario=scenario, strategies=strategies, n_agents=n_agents,
                             rounds=rounds, seed=seed, lang=lang, brain=brain, progress=progress)
                d["summary"] = (llm_summary(d, brain.llm) if use_llm else None) or plain_summary(d)
                d["statement"] = statement(d["incident"], lang)
                d["markdown"] = markdown(d, d["summary"])
                d["llm_calls"] = brain.calls + (1 if use_llm else 0)
                d["finished_at"] = datetime.now().isoformat()
                _write(os.path.join(sim_dir, "cyber_aftermath.json"), d)
                state.update(status="completed", done=state["total"], llm_calls=d["llm_calls"],
                             finished_at=d["finished_at"])
            except Exception as exc:  # noqa: BLE001 - shown on the page
                state.update(status="failed", error=f"{type(exc).__name__}: {exc}", finished_at=datetime.now().isoformat())
            finally:
                if brain:
                    state["llm_calls"] = max(state.get("llm_calls", 0), brain.calls)
                _write(state_path, state)
                if on_done:
                    on_done(state)

        t = threading.Thread(target=work, daemon=True, name=f"aftermath-{simulation_id}")
        _running[simulation_id] = t
        t.start()
    return state
