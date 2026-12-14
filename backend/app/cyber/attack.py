"""
MITRE ATT&CK (Enterprise) techniques the simulation may use, and the defensive actions
blue agents may take.

Safety: agents name techniques only by ID and name, at this level. The simulation never
produces exploit code, payloads or step-by-step attack instructions; the referee only
decides whether a named technique works against the modelled system.

Names follow ATT&CK Enterprise (https://attack.mitre.org). ATT&CK is a trademark of
The MITRE Corporation and is used here for reference only.
"""

from typing import Dict, List

# Tactic order, as in the ATT&CK matrix (only the tactics used here).
TACTICS: List[str] = [
    "reconnaissance",
    "initial-access",
    "execution",
    "persistence",
    "privilege-escalation",
    "defense-evasion",
    "credential-access",
    "discovery",
    "lateral-movement",
    "collection",
    "command-and-control",
    "exfiltration",
    "impact",
]

# technique id -> (name, main tactic)
TECHNIQUES: Dict[str, tuple] = {
    "T1595": ("Active Scanning", "reconnaissance"),
    "T1589": ("Gather Victim Identity Information", "reconnaissance"),
    "T1598": ("Phishing for Information", "reconnaissance"),
    "T1190": ("Exploit Public-Facing Application", "initial-access"),
    "T1133": ("External Remote Services", "initial-access"),
    "T1078": ("Valid Accounts", "initial-access"),
    "T1078.001": ("Valid Accounts: Default Accounts", "initial-access"),
    "T1078.003": ("Valid Accounts: Local Accounts", "initial-access"),
    "T1566": ("Phishing", "initial-access"),
    "T1566.001": ("Phishing: Spearphishing Attachment", "initial-access"),
    "T1566.002": ("Phishing: Spearphishing Link", "initial-access"),
    "T1199": ("Trusted Relationship", "initial-access"),
    "T1204": ("User Execution", "execution"),
    "T1059": ("Command and Scripting Interpreter", "execution"),
    "T1053": ("Scheduled Task/Job", "persistence"),
    "T1136": ("Create Account", "persistence"),
    "T1098": ("Account Manipulation", "persistence"),
    "T1068": ("Exploitation for Privilege Escalation", "privilege-escalation"),
    "T1562": ("Impair Defenses", "defense-evasion"),
    "T1070": ("Indicator Removal", "defense-evasion"),
    "T1110": ("Brute Force", "credential-access"),
    "T1110.001": ("Brute Force: Password Guessing", "credential-access"),
    "T1110.003": ("Brute Force: Password Spraying", "credential-access"),
    "T1003": ("OS Credential Dumping", "credential-access"),
    "T1555": ("Credentials from Password Stores", "credential-access"),
    "T1552": ("Unsecured Credentials", "credential-access"),
    "T1087": ("Account Discovery", "discovery"),
    "T1046": ("Network Service Discovery", "discovery"),
    "T1135": ("Network Share Discovery", "discovery"),
    "T1083": ("File and Directory Discovery", "discovery"),
    "T1021.001": ("Remote Services: Remote Desktop Protocol", "lateral-movement"),
    "T1021.002": ("Remote Services: SMB/Windows Admin Shares", "lateral-movement"),
    "T1534": ("Internal Spearphishing", "lateral-movement"),
    "T1219": ("Remote Access Tools", "command-and-control"),
    "T1005": ("Data from Local System", "collection"),
    "T1039": ("Data from Network Shared Drive", "collection"),
    "T1213": ("Data from Information Repositories", "collection"),
    "T1114": ("Email Collection", "collection"),
    "T1041": ("Exfiltration Over C2 Channel", "exfiltration"),
    "T1567": ("Exfiltration Over Web Service", "exfiltration"),
    "T1486": ("Data Encrypted for Impact", "impact"),
    "T1490": ("Inhibit System Recovery", "impact"),
    "T1485": ("Data Destruction", "impact"),
    "T1565": ("Data Manipulation", "impact"),
    "T1657": ("Financial Theft", "impact"),
}

# Defensive actions blue agents may choose (our own short list, not a standard).
# id -> (description, phase)
DEFENSE_ACTIONS: Dict[str, tuple] = {
    "review_alerts": ("Look at the alerts and logs one can see", "detect"),
    "investigate": ("Check a device, account or service for signs of an attack", "triage"),
    "isolate_host": ("Take a device off the network", "contain"),
    "disable_account": ("Lock or disable an account", "contain"),
    "block_access": ("Close an exposed port or block a remote access path", "contain"),
    "reset_credentials": ("Change passwords and end sessions", "eradicate"),
    "patch_or_update": ("Update or remove the vulnerable software", "eradicate"),
    "enable_mfa": ("Turn on multi-factor sign-in for an account or service", "harden"),
    "restore_from_backup": ("Restore systems or data from a backup", "recover"),
    "escalate": ("Call in the incident lead, owner or an outside expert", "communicate"),
    "warn_staff": ("Warn staff about a scam or attack in progress", "communicate"),
    "contact_bank": ("Ask the bank to stop or recall a payment", "communicate"),
    "approve_change": ("Approve a disruptive fix (downtime, spending)", "decide"),
}


def technique(tid: str) -> Dict[str, str]:
    """Technique as a small dict, or raise KeyError for an unknown ID."""
    name, tactic = TECHNIQUES[tid]
    return {"id": tid, "name": name, "tactic": tactic}


def is_known_technique(tid: str) -> bool:
    return tid in TECHNIQUES
