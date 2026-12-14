"""
Cybersecurity mode ("cyber") for the swarm engine.

Everything here works on a model of a system built from documents. Nothing in this package
scans, connects to or attacks a real system.
"""

PROJECT_MODES = ("social", "cyber")
DEFAULT_MODE = "social"

# Shown in every cyber simulation's config and report (see docs/CYBER-SWARM-PLAN.md).
SAFETY_RULES = [
    "Simulation only: no agent scans, connects to, logs in to or attacks any real system.",
    "Attacks are named by MITRE ATT&CK technique only; no exploit code, payloads or malware.",
    "Phishing examples are training material, marked SIMULATION, with made-up names and domains.",
    "Code review is read-only and only for code the user owns or may audit.",
    "Results are model estimates, not proof of security.",
]
