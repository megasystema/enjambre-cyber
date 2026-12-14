"""
Fixed security ontology for cyber mode.

Social mode asks the LLM to invent an ontology for each document. Cyber mode always uses this
one, so the agents, the referee and the reports of later phases can rely on the same types.
The shape matches what OntologyGenerator returns (entity_types / edge_types), plus
"extraction_hints", which NERExtractor adds to its prompt.
"""

import copy
from typing import Any, Dict, List


def _attr(name: str, description: str) -> Dict[str, str]:
    return {"name": name, "type": "text", "description": description}


def _pairs(*pairs: str) -> List[Dict[str, str]]:
    """'A>B' strings to source_targets entries."""
    out = []
    for p in pairs:
        source, target = p.split(">")
        out.append({"source": source, "target": target})
    return out


SECURITY_ONTOLOGY: Dict[str, Any] = {
    "entity_types": [
        {
            "name": "Asset",
            "description": "A device or host: server, PC, laptop, phone, router, NAS, point-of-sale terminal, cloud VM.",
            "attributes": [
                _attr("asset_kind", "server, workstation, laptop, phone, network device, storage, pos, cloud vm"),
                _attr("criticality", "low, medium, high or critical for the business"),
                _attr("operating_system", "operating system and version if stated"),
            ],
            "examples": ["accounting PC", "web server", "NAS backup box"],
        },
        {
            "name": "Service",
            "description": "Software that offers something over a network: web shop, email, remote desktop, VPN, API, admin panel.",
            "attributes": [
                _attr("protocol", "e.g. HTTPS, RDP, SSH, SMB, IMAP"),
                _attr("exposure", "internet, internal or vendor"),
                _attr("auth_method", "how users log in, e.g. password, password+MFA, none"),
            ],
            "examples": ["web shop", "Remote Desktop", "office email"],
        },
        {
            "name": "DataStore",
            "description": "Where data is kept: database, file share, spreadsheet, backup set, cloud folder.",
            "attributes": [
                _attr("data_kind", "e.g. customer orders, card data, payroll, invoices, backups"),
                _attr("sensitivity", "public, internal, confidential or restricted"),
            ],
            "examples": ["orders database", "payroll spreadsheet", "nightly backups"],
        },
        {
            "name": "Account",
            "description": "A login or role: user account, admin account, shared account, service account, API key.",
            "attributes": [
                _attr("privilege", "user, admin, domain admin, service"),
                _attr("mfa", "yes or no"),
                _attr("shared", "yes if several people use it"),
            ],
            "examples": ["shared admin account", "web shop admin", "accountant email account"],
        },
        {
            "name": "Person",
            "description": "A role in the organization (owner, accountant, cashier, IT contractor). Roles only, no private details.",
            "attributes": [
                _attr("role", "job or function"),
                _attr("security_training", "none, basic or regular"),
            ],
            "examples": ["owner", "accountant", "IT contractor"],
        },
        {
            "name": "Organization",
            "description": "The organization being modelled, or a vendor, provider or partner it depends on.",
            "attributes": [
                _attr("org_role", "self, hosting provider, IT vendor, payment provider, partner"),
            ],
            "examples": ["the company itself", "hosting provider", "payment processor"],
        },
        {
            "name": "TrustBoundary",
            "description": "A network zone or boundary: internet, office LAN, guest Wi-Fi, store network, cloud account, VPN.",
            "attributes": [
                _attr("zone_kind", "internet, lan, guest, dmz, cloud, vpn"),
            ],
            "examples": ["office LAN", "guest Wi-Fi", "internet"],
        },
        {
            "name": "Weakness",
            "description": "A security weakness stated in the text: missing patch, weak or reused password, exposed port, no MFA, untested backups.",
            "attributes": [
                _attr("cwe_id", "matching CWE id if clear, e.g. CWE-521"),
                _attr("severity", "low, medium, high or critical as stated or clearly implied"),
                _attr("details", "short description of the weakness"),
            ],
            "examples": ["outdated web shop plugin", "shared admin password", "RDP open to the internet"],
        },
        {
            "name": "Control",
            "description": "A security measure in place: firewall, antivirus, MFA, backups, patching routine, training, policy.",
            "attributes": [
                _attr("control_kind", "preventive, detective or recovery"),
                _attr("coverage", "what it covers and its gaps, as stated"),
            ],
            "examples": ["router firewall", "antivirus on PCs", "weekly backup"],
        },
        {
            "name": "ThreatActor",
            "description": "A kind of attacker named or implied in the text: ransomware crew, scammer, insider, opportunist bot.",
            "attributes": [
                _attr("motivation", "money, revenge, espionage, fun"),
                _attr("skill", "low, medium or high"),
            ],
            "examples": ["ransomware crew", "phishing scammer", "disgruntled ex-employee"],
        },
        {
            "name": "Detection",
            "description": "Something that could notice an attack: log, alert, monitoring service, a person who checks something.",
            "attributes": [
                _attr("source", "what produces it, e.g. router logs, antivirus alert, bank alert"),
                _attr("reviewed", "how often someone looks at it, e.g. never, weekly, real time"),
            ],
            "examples": ["antivirus alerts", "web shop login log", "bank fraud alert"],
        },
    ],
    "edge_types": [
        {"name": "CONNECTS_TO", "description": "Network path from one thing to another.",
         "source_targets": _pairs("Asset>Asset", "Asset>Service", "TrustBoundary>Asset", "TrustBoundary>Service",
                                  "TrustBoundary>TrustBoundary"),
         "attributes": []},
        {"name": "RUNS_ON", "description": "A service or data store is hosted on an asset.",
         "source_targets": _pairs("Service>Asset", "DataStore>Asset", "Service>Organization"),
         "attributes": []},
        {"name": "STORES", "description": "A service or asset keeps a data store.",
         "source_targets": _pairs("Service>DataStore", "Asset>DataStore"),
         "attributes": []},
        {"name": "LOCATED_IN", "description": "An asset or service sits inside a network zone.",
         "source_targets": _pairs("Asset>TrustBoundary", "Service>TrustBoundary"),
         "attributes": []},
        {"name": "HAS_ACCESS_TO", "description": "An account, person or vendor can reach or log in to something.",
         "source_targets": _pairs("Account>Service", "Account>Asset", "Account>DataStore", "Person>Asset",
                                  "Person>DataStore", "Person>Service", "Person>Account", "Person>Detection",
                                  "Organization>Asset", "Organization>Service", "ThreatActor>Account"),
         "attributes": []},
        {"name": "USES", "description": "A person uses an account or device.",
         "source_targets": _pairs("Person>Account", "Person>Asset", "Organization>Account"),
         "attributes": []},
        {"name": "HAS_WEAKNESS", "description": "Something has a stated weakness.",
         "source_targets": _pairs("Asset>Weakness", "Service>Weakness", "Account>Weakness", "DataStore>Weakness",
                                  "Person>Weakness", "Control>Weakness", "TrustBoundary>Weakness"),
         "attributes": []},
        {"name": "PROTECTED_BY", "description": "Something is covered by a security control.",
         "source_targets": _pairs("Asset>Control", "Service>Control", "Account>Control", "DataStore>Control",
                                  "TrustBoundary>Control"),
         "attributes": []},
        {"name": "MONITORED_BY", "description": "Something is watched by a detection source; a detection source is watched by a person or vendor.",
         "source_targets": _pairs("Asset>Detection", "Service>Detection", "Account>Detection", "DataStore>Detection",
                                  "Control>Detection", "TrustBoundary>Detection", "Detection>Person",
                                  "Detection>Organization"),
         "attributes": []},
        {"name": "TARGETS", "description": "A threat actor is interested in or aims at something.",
         "source_targets": _pairs("ThreatActor>Asset", "ThreatActor>Service", "ThreatActor>DataStore",
                                  "ThreatActor>Person", "ThreatActor>Organization"),
         "attributes": []},
        {"name": "OWNS", "description": "A person or organization owns or manages something.",
         "source_targets": _pairs("Person>Asset", "Person>Service", "Organization>Asset", "Organization>Service",
                                  "Organization>DataStore", "Person>Control", "Organization>Control"),
         "attributes": []},
    ],
    # Relations must follow source_targets (wrong-way ones are turned around, impossible ones dropped)
    # and entities must use the types above. See NERExtractor._apply_strict.
    "strict": True,
    # Extra extraction passes over each chunk, merged with the general pass: a general pass with
    # a small model tends to skip weaknesses, network zones and attacker targets.
    "focus_passes": [
        "Only WEAKNESSES. Find every security problem in the text: anything missing, outdated, unsupported,"
        " shared or reused, left at factory defaults, untested, not separated, skipped in practice, never"
        " reviewed, open to the internet or without MFA. For each give a Weakness entity with a short specific"
        " name, its cwe_id, severity and details attributes, the thing that has it (Asset, Service, Account,"
        " DataStore, Person, Control or TrustBoundary) and a HAS_WEAKNESS relation from that thing to it.",
        "Only NETWORK ZONES, ACCESS and THREATS. Give the TrustBoundary entities (always include 'Internet' if"
        " anything is reachable from it, plus LANs, Wi-Fi and cloud), CONNECTS_TO from a zone to what it"
        " reaches, LOCATED_IN from devices and services to their zone; HAS_ACCESS_TO and USES from people,"
        " accounts and vendors to what they reach; and for each ThreatActor a TARGETS relation to every"
        " service, data store, account, asset or person it could attack, scam or steal from.",
    ],
    "extraction_hints": [
        "This is a security model of an organization. Extract every device, service, data store, account,"
        " role, network zone, vendor, weakness, control, attacker type and detection source that is stated.",
        "WEAKNESSES: every statement that something is missing, outdated, unsupported, shared, reused, default,"
        " untested, not separated, skipped in practice, not reviewed, open to the internet or without MFA is a"
        " Weakness. Make each one its own Weakness entity with a short specific name that names the thing"
        " (e.g. 'RDP open to internet', 'No MFA on office email', 'Router factory password',"
        " 'Backups not tested and kept on the NAS') and link the thing to it with HAS_WEAKNESS"
        " (thing -> Weakness). One Weakness per problem; do not merge different problems. Never use a bare"
        " name such as 'No MFA' or 'Factory password': always say what it applies to. A component with a"
        " known flaw (e.g. an outdated plugin) is a Service, and its flaw is a separate Weakness"
        " (e.g. 'Quick Quote plugin SQL injection'). An unsupported operating system, a network that is not"
        " separated and a guest network shared with the office are Weaknesses too. Past incidents are"
        " not Weaknesses: extract the weakness they reveal instead.",
        "CONTROLS: a security measure that exists is a Control even if it has gaps (e.g. 'Nightly backups',"
        " 'Bank call-back rule', 'Antivirus'). Its gaps are separate Weakness entities linked from the"
        " Control with HAS_WEAKNESS. A measure that does not exist (e.g. no MFA) is a Weakness, not a Control.",
        "PROTECTED_BY goes from the protected thing to the Control; MONITORED_BY from the watched thing to the"
        " Detection; HAS_ACCESS_TO and USES go from the person or account to what they reach; STORES goes from"
        " the service or asset to the DataStore; RUNS_ON goes from the service or data store to the asset.",
        "THREATS: when the text says an attacker type could break in through, scam, steal or encrypt"
        " something, link the ThreatActor with TARGETS to each of those things (services, data, people).",
        "NETWORK: anything reachable from the internet is linked to a TrustBoundary named 'Internet'"
        " (Internet CONNECTS_TO the service or asset). Devices on a network get LOCATED_IN that zone.",
        "Give people as roles (e.g. 'Owner', 'Accountant', 'Cashiers'), never private details such as"
        " addresses, phone numbers or ID numbers.",
        "Use one name per thing across the whole document, as written in its headings and tables"
        " (e.g. always 'Accounting PC'). Identical devices listed together (e.g. 'POS terminals (2)')"
        " are one entity named in the plural ('POS terminals').",
        "Record exposure (internet/internal), MFA yes/no, privilege, shared yes/no and data sensitivity in"
        " attributes when stated.",
    ],
}

# Text chunk size for cyber projects: security facts depend on the surrounding table or section,
# so chunks are much larger than social mode's 500 characters.
CYBER_CHUNK_SIZE = 1500
CYBER_CHUNK_OVERLAP = 200


def security_ontology() -> Dict[str, Any]:
    """A fresh copy of the security ontology (callers may change their copy)."""
    return copy.deepcopy(SECURITY_ONTOLOGY)


SECURITY_ANALYSIS_SUMMARY = (
    "Cyber mode: fixed security ontology (assets, services, data stores, accounts, roles, vendors,"
    " network zones, weaknesses, controls, threat actors, detection sources)."
)
