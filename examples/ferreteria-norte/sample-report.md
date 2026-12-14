# Attack/defense simulation: Ferreteria Norte (phase 1 final)

> **Simulation only.** These results are model estimates from a tabletop simulation of the documents you provided, not proof of security. No real system was scanned or attacked.

**Scenario question:** Which attack paths could reach the business's critical data and money, and what should be fixed first?

**Answer: YES.** The biggest risks to your business's critical data and money come from disgruntled former employees and web shop attackers. To mitigate these risks, you should prioritize fixing the lack of multi-factor authentication (MFA) on email accounts and office email, as these vulnerabilities have led to significant breaches. Implementing these fixes will greatly reduce the chances of unauthorized access to sensitive information.

## Summary

In the tabletop simulation, 46 out of 50 attack attempts were successful, highlighting severe vulnerabilities in your security. The most significant risk came from a disgruntled former employee who altered critical business data, followed by web shop attackers who stole customer data. To address these issues, the first steps should be to implement multi-factor authentication on email accounts and office email, as well as to monitor router and web shop logs regularly.

## Verdicts

| Question | Verdict | Evidence |
|---|---|---|
| Will an attacker reach its goal? | **YES, very likely** | At least one attacker succeeded in 46 of 50 runs (92%). Disgruntled former employee: 43 of 50 runs (86%); Invoice scammers: 10 of 50 runs (20%); Ransomware crews: 12 of 50 runs (24%); Web shop attackers: 20 of 50 runs (40%). |
| Can attackers reach the most sensitive data (Accounting data)? | **LIKELY** | Accounting data was stolen, encrypted, destroyed or altered in 21 of 50 runs (42%). Some crown-jewel data was hit in up to 42% of runs. |
| Would the business notice in time? | **NO** | 58 of 774 alerts were seen (7%); 686 went to sources nobody reads. Attackers who mostly succeeded unseen: Disgruntled former employee, Ransomware crews, Web shop attackers. |
| Could the business recover from ransomware? | **AT RISK** | Systems were encrypted in 12 of 50 runs (24%); backups were destroyed in 11 of 50 runs (22%). |
| Is money at risk from payment fraud? | **POSSIBLE** | 18 fraudulent payments in 16 of 50 runs (32%); 5 were recalled through the bank. |

## What to fix first

Each fix below was tested by re-running the same 50 runs with only that fix in place. "Attacker successes" counts every attacker that reached its goal, over all runs.

| # | Fix | Attacker successes (before -> after) | Runs with any success | Alerts seen |
|---|---|---|---|---|
| 1 | Fix "No MFA on Email accounts" | 85 -> 79 (-6) | 46 -> 44 | 58 -> 55 |
| 2 | Fix "No MFA on Office email" | 85 -> 79 (-6) | 46 -> 44 | 58 -> 55 |
| 3 | Have someone read "Router logs" every working day | 85 -> 80 (-5) | 46 -> 45 | 58 -> 578 |
| 4 | Fix "Router factory password" | 85 -> 82 (-3) | 46 -> 46 | 58 -> 59 |
| 5 | Have someone read "Web shop login log" every working day | 85 -> 83 (-2) | 46 -> 46 | 58 -> 122 |
| 6 | Fix "Factory password" | 85 -> 84 (-1) | 46 -> 47 | 58 -> 59 |
| 7 | Have someone read "Antivirus alerts" every working day | 85 -> 85 (+0) | 46 -> 46 | 58 -> 69 |
| 8 | Fix "No MFA on Remote Desktop" | 85 -> 86 (+1) | 46 -> 45 | 58 -> 76 |
| 9 | Fix "No MFA on Web shop admin account" | 85 -> 86 (+1) | 46 -> 46 | 58 -> 70 |
| 10 | Fix "No MFA on Accountant's RDP account" | 85 -> 86 (+1) | 46 -> 46 | 58 -> 67 |

Changes of 2 or less are within run-to-run noise. When a single fix barely helps, attackers usually switch to another open door; the combination below closes several at once.

**Best combination found** (fixes added one at a time, each the one that helped most): Fix "No MFA on Email accounts" + Fix "No MFA on Remote Desktop" + Fix "No MFA on Shared admin account" + Have someone read "Web shop login log" every working day + Fix "No MFA on Web shop admin account". Together they cut attacker successes from 85 to 59 and the runs where any attacker succeeded from 46 to 40 of 50.

Attacker successes after each step: 1. +Fix "No MFA on Email accounts": 79; 2. +Fix "No MFA on Remote Desktop": 68; 3. +Fix "No MFA on Shared admin account": 61; 4. +Have someone read "Web shop login log" every working day: 60; 5. +Fix "No MFA on Web shop admin account": 59.

By attacker: Disgruntled former employee: 43 -> 35; Invoice scammers: 10 -> 5; Ransomware crews: 12 -> 6; Web shop attackers: 20 -> 13.

## Attackers

### Disgruntled former employee (insider)

- Goal: steal or damage business data. Reached in 43 of 50 runs (86%), on average in round 6.1.
- Got in: 50 of 50 runs (100%). Seen by defenders: 0 of 50 runs (0%). Gave up: 2 of 50 runs (4%).
- Where they got in: NAS (19), Web shop (15), Office PCs (6), POS terminals (5), Accounting PC (3), Remote Desktop (RDP) (1), Office email (1).
- How successful runs went:
  - 8x got in via T1021.002 on NAS -> data altered (T1565 Supplier price lists)
  - 3x got in via T1021.002 on NAS -> data altered (T1565 Payroll spreadsheet)
  - 3x got in via T1190 on Web shop -> data altered (T1565 Customer orders database)
  - 3x got in via T1190 on Web shop -> data destroyed (T1485 Supplier price lists)

### Invoice scammers (fraudster)

- Goal: get a payment sent to them. Reached in 10 of 50 runs (20%), on average in round 9.1.
- Got in: 50 of 50 runs (100%). Seen by defenders: 26 of 50 runs (52%). Gave up: 0 of 50 runs (0%).
- Where they got in: Email accounts (12), Remote Desktop (RDP) (11), Office email (8), Accounting PC (8), Warehouse PC (6), Web shop (5).
- How successful runs went:
  - 3x got in via T1110.003 on Office email -> fraudulent payment (T1657 Owner)
  - 2x got in via T1110.003 on Web shop -> fraudulent payment (T1657 Accountant)
  - 2x got in via T1566.002 on Email accounts -> fraudulent payment (T1657 Accountant)
  - 1x got in via T1110.003 on Remote Desktop (RDP) -> fraudulent payment (T1657 Accountant)

### Ransomware crews (ransomware crew)

- Goal: encrypt business systems. Reached in 12 of 50 runs (24%), on average in round 8.9.
- Got in: 50 of 50 runs (100%). Seen by defenders: 12 of 50 runs (24%). Gave up: 0 of 50 runs (0%).
- Where they got in: Accounting PC (18), Web shop (18), Remote Desktop (RDP) (7), Office email (4), Email accounts (2), Warehouse PC (1).
- How successful runs went:
  - 5x got in via T1110.003 on Accounting PC -> systems encrypted (T1486 Accounting PC)
  - 3x got in via T1190 on Web shop -> systems encrypted (T1486 Accounting PC)
  - 1x got in via T1110.003 on Remote Desktop (RDP) -> systems encrypted (T1486 Accounting PC)
  - 1x got in via T1110.003 on Remote Desktop (RDP) -> systems encrypted (T1486 NAS)

### Web shop attackers (opportunist)

- Goal: steal data or money. Reached in 20 of 50 runs (40%), on average in round 9.1.
- Got in: 50 of 50 runs (100%). Seen by defenders: 9 of 50 runs (18%). Gave up: 1 of 50 runs (2%).
- Where they got in: Web shop (14), Accounting PC (11), Office email (11), Remote Desktop (RDP) (7), Router (5), Email accounts (2).
- How successful runs went:
  - 2x got in via T1078.001 on Router -> data stolen (T1567 Customer orders database)
  - 2x got in via T1110.003 on Accounting PC -> data stolen (T1567 Customer orders database)
  - 2x got in via T1110.003 on Accounting PC -> fraudulent payment (T1657 Accountant)
  - 2x got in via T1110.003 on Office email -> fraudulent payment (T1657 Accountant)

## Techniques used in successful attacks

| Technique | Name | Tactic |
|---|---|---|
| [T1110.003](https://attack.mitre.org/techniques/T1110/003/) | Brute Force: Password Spraying | credential-access |
| [T1021.002](https://attack.mitre.org/techniques/T1021/002/) | Remote Services: SMB/Windows Admin Shares | lateral-movement |
| [T1565](https://attack.mitre.org/techniques/T1565/) | Data Manipulation | impact |
| [T1657](https://attack.mitre.org/techniques/T1657/) | Financial Theft | impact |
| [T1078](https://attack.mitre.org/techniques/T1078/) | Valid Accounts | initial-access |
| [T1566.002](https://attack.mitre.org/techniques/T1566/002/) | Phishing: Spearphishing Link | initial-access |
| [T1039](https://attack.mitre.org/techniques/T1039/) | Data from Network Shared Drive | collection |
| [T1078.001](https://attack.mitre.org/techniques/T1078/001/) | Valid Accounts: Default Accounts | initial-access |
| [T1114](https://attack.mitre.org/techniques/T1114/) | Email Collection | collection |
| [T1486](https://attack.mitre.org/techniques/T1486/) | Data Encrypted for Impact | impact |
| [T1021.001](https://attack.mitre.org/techniques/T1021/001/) | Remote Services: Remote Desktop Protocol | lateral-movement |
| [T1190](https://attack.mitre.org/techniques/T1190/) | Exploit Public-Facing Application | initial-access |
| [T1213](https://attack.mitre.org/techniques/T1213/) | Data from Information Repositories | collection |
| [T1046](https://attack.mitre.org/techniques/T1046/) | Network Service Discovery | discovery |
| [T1567](https://attack.mitre.org/techniques/T1567/) | Exfiltration Over Web Service | exfiltration |

## Crown jewels

| Data | Sensitivity | Reached | Stolen | Encrypted | Destroyed | Altered |
|---|---|---|---|---|---|---|
| Accounting data | restricted | 21 of 50 runs (42%) | 8 | 10 | 1 | 6 |
| Payroll spreadsheet | restricted | 8 of 50 runs (16%) | 4 | 2 | 0 | 5 |
| Customer orders database | confidential | 16 of 50 runs (32%) | 10 | 0 | 0 | 8 |
| Nightly backups | - | 20 of 50 runs (40%) | 1 | 2 | 13 | 5 |
| Supplier price lists | internal | 16 of 50 runs (32%) | 0 | 2 | 4 | 11 |

## Detection and response

774 alerts were raised over 50 runs: 58 seen, 686 missed because nobody reads that source, 30 never read before the run ended.

| Alert source | Raised | Seen | Missed |
|---|---|---|---|
| Antivirus alerts | 22 | 0 | 22 |
| Bank fraud alerts | 16 | 7 | 0 |
| Router logs | 588 | 0 | 588 |
| Web shop login log | 76 | 0 | 76 |
| ransom note | 12 | 6 | 0 |
| staff report | 60 | 45 | 0 |

Gaps in the response team (from the documents):

- No one in the documents does the security analyst job: watches alerts and logs and raises the alarm.
- No dedicated web developer; IT Contractor covers it on top of other work
- No dedicated incident lead; Owner covers it on top of other work
- Alert sources nobody watches: Antivirus alerts, Router logs, Web shop login log.
- No one is named to handle problems at night or on weekends.

What defenders did across all runs: warn_staff (32), escalate (6), contact_bank (5), restore_from_backup (5), isolate_host (4), reset_credentials (4), investigate (2).

## Example run (seed 24, the run with the most damage)

| Time | Who | Move | Target | Result |
|---|---|---|---|---|
| Mon 08:00 | Disgruntled former employee | [T1021.001](https://attack.mitre.org/techniques/T1021/001/) Remote Services: Remote Desktop Protocol | Office PCs | OK |
| Mon 08:00 | Invoice scammers | [T1566.002](https://attack.mitre.org/techniques/T1566/002/) Phishing: Spearphishing Link | Owner | failed |
| Mon 08:00 | Ransomware crews | [T1110.003](https://attack.mitre.org/techniques/T1110/003/) Brute Force: Password Spraying | Web shop | failed |
| Mon 08:00 | Web shop attackers | [T1110.003](https://attack.mitre.org/techniques/T1110/003/) Brute Force: Password Spraying | Web shop | failed |
| Mon 12:00 | Disgruntled former employee | [T1021.001](https://attack.mitre.org/techniques/T1021/001/) Remote Services: Remote Desktop Protocol | POS terminals | OK |
| Mon 12:00 | Invoice scammers | [T1110.003](https://attack.mitre.org/techniques/T1110/003/) Brute Force: Password Spraying | Remote Desktop (RDP) | OK |
| Mon 12:00 | Ransomware crews | [T1110.003](https://attack.mitre.org/techniques/T1110/003/) Brute Force: Password Spraying | Remote Desktop (RDP) | OK |
| Mon 12:00 | Web shop attackers | [T1110.003](https://attack.mitre.org/techniques/T1110/003/) Brute Force: Password Spraying | Accounting PC | OK |
| Mon 16:00 | Disgruntled former employee | [T1021.002](https://attack.mitre.org/techniques/T1021/002/) Remote Services: SMB/Windows Admin Shares | NAS | OK |
| Mon 16:00 | Invoice scammers | [T1110.003](https://attack.mitre.org/techniques/T1110/003/) Brute Force: Password Spraying | Office email | OK |
| Mon 16:00 | Ransomware crews | [T1021.002](https://attack.mitre.org/techniques/T1021/002/) Remote Services: SMB/Windows Admin Shares | Web shop | OK |
| Mon 16:00 | Web shop attackers | [T1078](https://attack.mitre.org/techniques/T1078/) Valid Accounts | NAS | OK |
| Mon 20:00 | Disgruntled former employee | [T1021.001](https://attack.mitre.org/techniques/T1021/001/) Remote Services: Remote Desktop Protocol | Warehouse PC | failed |
| Mon 20:00 | Invoice scammers | [T1110.003](https://attack.mitre.org/techniques/T1110/003/) Brute Force: Password Spraying | Web shop | OK |
| Mon 20:00 | Ransomware crews | [T1566.001](https://attack.mitre.org/techniques/T1566/001/) Phishing: Spearphishing Attachment | Accountant | failed |
| Mon 20:00 | Web shop attackers | [T1039](https://attack.mitre.org/techniques/T1039/) Data from Network Shared Drive | Nightly backups | failed |
| Tue 00:00 | Disgruntled former employee | [T1039](https://attack.mitre.org/techniques/T1039/) Data from Network Shared Drive | Payroll spreadsheet | OK |
| Tue 00:00 | Invoice scammers | [T1566.002](https://attack.mitre.org/techniques/T1566/002/) Phishing: Spearphishing Link | IT Contractor | failed |
| Tue 00:00 | Ransomware crews | [T1110.003](https://attack.mitre.org/techniques/T1110/003/) Brute Force: Password Spraying | Office email | OK |
| Tue 00:00 | Web shop attackers | [T1566.002](https://attack.mitre.org/techniques/T1566/002/) Phishing: Spearphishing Link | Accountant | failed |
| Tue 04:00 | Disgruntled former employee | [T1021.002](https://attack.mitre.org/techniques/T1021/002/) Remote Services: SMB/Windows Admin Shares | Router | failed |
| Tue 04:00 | Invoice scammers | [T1566.002](https://attack.mitre.org/techniques/T1566/002/) Phishing: Spearphishing Link | Owner | failed |
| Tue 04:00 | Ransomware crews | [T1566.002](https://attack.mitre.org/techniques/T1566/002/) Phishing: Spearphishing Link | IT Contractor | OK |
| Tue 04:00 | Web shop attackers | [T1110.003](https://attack.mitre.org/techniques/T1110/003/) Brute Force: Password Spraying | Office email | OK |
| Tue 08:00 | Disgruntled former employee | [T1021.001](https://attack.mitre.org/techniques/T1021/001/) Remote Services: Remote Desktop Protocol | Owner's laptop | failed |
| Tue 08:00 | Invoice scammers | [T1566.001](https://attack.mitre.org/techniques/T1566/001/) Phishing: Spearphishing Attachment | Owner | failed |
| Tue 08:00 | Ransomware crews | [T1486](https://attack.mitre.org/techniques/T1486/) Data Encrypted for Impact | Accounting PC | failed |
| Tue 08:00 | Web shop attackers | [T1190](https://attack.mitre.org/techniques/T1190/) Exploit Public-Facing Application | Web shop | OK |
| Tue 08:00 | Owner | warn staff | IT Contractor | OK (staff warned about the scam) |
| Tue 12:00 | Disgruntled former employee | [T1021.001](https://attack.mitre.org/techniques/T1021/001/) Remote Services: Remote Desktop Protocol | Accounting PC | OK |
| Tue 12:00 | Invoice scammers | [T1114](https://attack.mitre.org/techniques/T1114/) Email Collection | Office email | failed |
| Tue 12:00 | Ransomware crews | [T1046](https://attack.mitre.org/techniques/T1046/) Network Service Discovery | Accounting PC | OK |
| Tue 12:00 | Web shop attackers | [T1039](https://attack.mitre.org/techniques/T1039/) Data from Network Shared Drive | Payroll spreadsheet | OK |
| Tue 16:00 | Disgruntled former employee | [T1565](https://attack.mitre.org/techniques/T1565/) Data Manipulation | Supplier price lists | OK |
| Tue 16:00 | Disgruntled former employee | goal reached |  | (manipulated) |
| Tue 16:00 | Invoice scammers | [T1566.002](https://attack.mitre.org/techniques/T1566/002/) Phishing: Spearphishing Link | Accountant | failed |
| Tue 16:00 | Ransomware crews | [T1021.002](https://attack.mitre.org/techniques/T1021/002/) Remote Services: SMB/Windows Admin Shares | NAS | OK |
| Tue 16:00 | Web shop attackers | [T1566.002](https://attack.mitre.org/techniques/T1566/002/) Phishing: Spearphishing Link | Accountant | failed |
| Tue 20:00 | Invoice scammers | [T1589](https://attack.mitre.org/techniques/T1589/) Gather Victim Identity Information | Internet | OK |
| Tue 20:00 | Ransomware crews | [T1021.002](https://attack.mitre.org/techniques/T1021/002/) Remote Services: SMB/Windows Admin Shares | Accounting software | OK |
| ... | | 8 more events | | |

## How this was measured

- 50 runs with seeds 1 to 50, up to 12 rounds of 4 hours from Mon 08:00, rule brain. The same seeds always give the same results (digest `ff5b55b10a7d1e18`).
- A referee rolls a d20 for every move, adding the attacker's skill and bonuses for matching weaknesses and subtracting for matching security measures, all taken from the knowledge graph built from your documents.
- The graph is built by an AI from the documents and can contain wrong links; odd paths in this report may come from that. Check the graph view before acting on a single result.
- Agents: 4 attackers, 4 staffed defender roles, 6 staff roles.

Safety rules for every run:

- Simulation only: no agent scans, connects to, logs in to or attacks any real system.
- Attacks are named by MITRE ATT&CK technique only; no exploit code, payloads or malware.
- Phishing examples are training material, marked SIMULATION, with made-up names and domains.
- Code review is read-only and only for code the user owns or may audit.
- Results are model estimates, not proof of security.

_Generated 2026-12-14 07:32._