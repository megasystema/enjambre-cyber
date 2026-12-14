# Incident response drill

> **SIMULATION.** A tabletop drill run by a model with made-up dice. Times are estimates of how the written plan would play out, not predictions. Nothing touched a real system.

## Summary

The tabletop drill revealed significant gaps in the cybersecurity response plan for your business. Key issues included a lack of available personnel during nights and weekends, resulting in approximately 38 hours lost per incident, and delayed technical support, which caused an additional 16 hours of waiting time. Furthermore, there was no designated person to handle fraudulent payments or notify customers about data breaches, impacting 13 and 17 incidents respectively. The reliance on a single backup system led to failures in restoring data in 13 out of 20 ransomware scenarios. Immediate improvements should focus on establishing an emergency response team, designating specific roles for critical duties, and diversifying backup solutions.

## The plan as written

Read from the documents (by the AI, checked by rules):

1. Whoever notices a problem tells the Owner.
2. The Owner calls the IT Contractor.
3. The IT Contractor decides what to do and restores from the NAS backups if needed.

| Duty | Who the plan names |
|---|---|
| First person told when someone notices a problem | Owner |
| Leads the response and makes decisions | IT Contractor |
| Investigates, contains and fixes the systems | IT Contractor |
| Restores systems and data from backups | IT Contractor |
| Calls the bank to stop or recall a fraudulent payment | **nobody** |
| Informs customers (and authorities if required) when their data leaks | **nobody** |

Cover at night and on weekends: **no**. Emergency response contract: **no**.

## Gaps the drill found

| Gap | Evidence | Does the plan admit it? |
|---|---|---|
| No one is reachable at night or on weekends | Fake invoice through a hijacked mailbox: the step "help arrives" waited for IT Contractor (outside working hours) in 18 of 20 runs, about 38 h lost per run. | stated |
| Technical help arrives late (no emergency response contract) | Former employee on a Sunday: waited about 16 h for help in 14 of 20 runs. | stated |
| Nobody owns this duty: calls the bank to stop or recall a fraudulent payment | Fake invoice through a hijacked mailbox: the duty was needed in 13 of 20 runs and the plan names no one. | stated |
| Nobody owns this duty: informs customers (and authorities if required) when their data leaks | Customer data stolen from the web shop: the duty was needed in 17 of 20 runs and the plan names no one. | stated |
| Restoring from backup fails | Ransomware on a Friday night: restore failed in 13 of 20 runs because the only backups were encrypted or destroyed with the NAS. | not stated (the plan relies on the NAS backups) |

## How each incident went

Median hours from the start of the incident, over 20 runs per scenario (when a step happened in only some runs, the median is over those runs).

### Ransomware on a Friday night

A ransomware crew is already inside through remote access and starts moving on Friday at 20:00.

| Step | When |
|---|---|
| Noticed | 60 h (2.5 days) |
| Owner of first contact told | 60 h (2.5 days) |
| Technical help at work | 68 h (2.8 days) |
| Attacker shut out | 108 h (4.5 days) · 19/20 runs |
| Systems back | 108 h (4.5 days) · 6/20 runs |
| Customers informed | never |

Losses: systems still encrypted at the end in 14 of 20 runs; restore from backup failed in 13; customer or business data stolen in 4 of 20 runs; the attacker reached its goal in 20 of 20 runs.

| Where the response stalled | Runs | Median hours lost per run |
|---|---|---|
| help arrives: IT Contractor (12 h response time, no emergency contract) | 20 | 8 |
| help arrives: IT Contractor (outside working hours) | 20 | 24 |
| notice: nobody (nobody at work to see it) | 13 | 16 |
| report: Owner (not reachable at this hour) | 2 | 42 |

### Customer data stolen from the web shop

Attackers have broken into the web shop on Tuesday at noon and go after customer data.

| Step | When |
|---|---|
| Noticed | 56 h (2.3 days) · 17/20 runs |
| Owner of first contact told | 68 h (2.8 days) · 17/20 runs |
| Technical help at work | 76 h (3.2 days) · 17/20 runs |
| Attacker shut out | 144 h (6.0 days) · 15/20 runs |
| Systems back | 144 h (6.0 days) · 15/20 runs |
| Customers informed | never |

Losses: customer or business data stolen in 17 of 20 runs; the attacker reached its goal in 17 of 20 runs.

| Where the response stalled | Runs | Median hours lost per run |
|---|---|---|
| help arrives: IT Contractor (12 h response time, no emergency contract) | 17 | 8 |
| help arrives: IT Contractor (outside working hours) | 15 | 60 |
| report: Owner (not reachable at this hour) | 6 | 8 |

### Fake invoice through a hijacked mailbox

Fraudsters control a staff mailbox on Thursday at noon and prepare a fake supplier invoice.

| Step | When |
|---|---|
| Noticed | 24 h · 19/20 runs |
| Owner of first contact told | 24 h · 19/20 runs |
| Technical help at work | 92 h (3.8 days) · 19/20 runs |
| Attacker shut out | 120 h (5.0 days) · 19/20 runs |
| Systems back | 120 h (5.0 days) · 19/20 runs |
| Bank called | 92 h (3.8 days) · 13/20 runs |

Losses: 13 fraudulent payments, 4 recalled in time; the attacker reached its goal in 13 of 20 runs.

| Where the response stalled | Runs | Median hours lost per run |
|---|---|---|
| help arrives: IT Contractor (12 h response time, no emergency contract) | 19 | 8 |
| help arrives: IT Contractor (outside working hours) | 18 | 38 |
| call bank: IT Contractor (not reachable at this hour) | 5 | 44 |

### Former employee on a Sunday

A former employee who still knows a shared password acts on a Sunday morning.

| Step | When |
|---|---|
| Noticed | 44 h · 14/20 runs |
| Owner of first contact told | 48 h (2.0 days) · 14/20 runs |
| Technical help at work | 56 h (2.3 days) · 14/20 runs |
| Attacker shut out | 78 h (3.2 days) · 14/20 runs |
| Systems back | 78 h (3.2 days) · 14/20 runs |

Losses: the attacker reached its goal in 18 of 20 runs.

| Where the response stalled | Runs | Median hours lost per run |
|---|---|---|
| help arrives: IT Contractor (12 h response time, no emergency contract) | 14 | 16 |
| help arrives: IT Contractor (outside working hours) | 7 | 12 |
| report: Owner (not reachable at this hour) | 4 | 10 |

## What plan improvements would change

The same runs (same dice) repeated with each improvement. Cells: median hours until the attacker was shut out / until systems were back; restore failures; customers informed.

| Improvement | Ransomware on a Friday night | Customer data stolen from the web shop | Fake invoice through a hijacked mailbox | Former employee on a Sunday |
|---|---|---|---|---|
| *Plan as written* | 108 / 108 h; restore failed 13/20; customers told 0/4 | 144 / 144 h; customers told 0/17 | 120 / 120 h; payments recalled 4/13 | 78 / 78 h |
| Name a person (and phone number) for problems at night and on weekends | 78 / 56 h; restore failed 14/20; customers told 0/3 | 76 / 76 h; customers told 0/17 | 44 / 44 h; payments recalled 5/7 | 66 / 66 h |
| Sign an emergency response-time contract with the IT provider | 90 / 92 h; restore failed 14/20; customers told 0/4 | 76 / 76 h; customers told 0/17 | 100 / 100 h; payments recalled 6/12 | 66 / 66 h |
| Keep a backup copy offline or in the cloud, and test restores | 108 / 112 h; customers told 0/4 | 144 / 144 h; customers told 0/17 | 120 / 120 h; payments recalled 4/13 | 78 / 78 h |
| Name who informs customers if their data leaks | 108 / 108 h; restore failed 13/20; customers told 4/4 | 144 / 144 h; customers told 17/17 | 120 / 120 h; payments recalled 4/13 | 78 / 78 h |
| **All four together** | 68 / 72 h; customers told 3/3 | 72 / 72 h; customers told 17/17 | 32 / 32 h; payments recalled 4/6 | 54 / 54 h |

## Example: Ransomware on a Friday night (seed 7)

Attacker steps that failed are left out; every response step is shown.

- `Fri 20:00` **red-3** incident starts — A ransomware crew is already inside through remote access and starts moving on Friday at 20:00.
- `Fri 20:00` **red-3** lateral: Remote Services: SMB/Windows Admin Shares Web shop ✓
- `Sat 04:00` **red-3** recon: Active Scanning Internet ✓
- `Sat 08:00` **red-3** phish: Phishing: Spearphishing Link Accountant ✓
- `Sat 12:00` **red-3** lateral: Remote Services: SMB/Windows Admin Shares Office email ✓
- `Sat 20:00` **red-3** lateral: Remote Services: SMB/Windows Admin Shares Web server ✓
- `Sun 00:00` **red-3** lateral: Remote Services: SMB/Windows Admin Shares NAS ✓
- `Sun 04:00` **red-3** discover: Network Service Discovery Web server ✓
- `Sun 16:00` **red-3** dump: OS Credential Dumping NAS ✓
- `Sun 20:00` **red-3** collect: Data from Information Repositories Accounting data ✓
- `Mon 04:00` **red-3** inhibit: Inhibit System Recovery Nightly backups ✓
- `Mon 12:00` **red-3** lateral: Remote Services: Remote Desktop Protocol Office PCs ✓
- `Mon 16:00` **red-3** exfil: Exfiltration Over Web Service Accounting data ✓
- `Tue 00:00` **red-3** default_login: Valid Accounts: Default Accounts Router ✓
- `Tue 04:00` **red-3** discover: Network Service Discovery NAS ✓
- `Tue 08:00` **red-3** discover: Network Service Discovery Accounting PC ✓
- `Tue 12:00` **red-3** phish: Phishing: Spearphishing Link Accountant ✓
- `Tue 20:00` **red-3** encrypt: Data Encrypted for Impact Accounting PC ✓
- `Tue 20:00` **red-3** goal reached — encrypted
- `Wed 08:00` **plan** problem reported — to Owner
- `Wed 08:00` **plan** technical help called — IT Contractor calls IT Contractor
- `Wed 16:00` **blue-2** investigate ✓ — found the attacker's footholds
- `Thu 08:00` **blue-2** block_access: Office email ✓ — approved by Owner; taken offline / locked
- `Thu 08:00` **blue-2** isolate_host: Router ✓ — approved by Owner; taken offline / locked
- `Thu 08:00` **blue-2** block_access: Web shop ✓ — approved by Owner; taken offline / locked
- `Thu 12:00` **blue-2** block_access: Remote Desktop (RDP) ✓ — approved by Owner; taken offline / locked
- `Thu 12:00` **blue-2** disable_account: Accountant's RDP account ✓ — approved by Owner; taken offline / locked
- `Thu 12:00` **blue-2** isolate_host: Web server ✓ — approved by Owner; taken offline / locked
- `Thu 16:00` **blue-2** disable_account: Email accounts ✓ — approved by Owner; taken offline / locked
- `Thu 16:00` **blue-2** isolate_host: Office PCs ✓ — approved by Owner; taken offline / locked
- `Thu 16:00` **blue-2** isolate_host: Accounting PC ✓ — approved by Owner; taken offline / locked
- `Fri 08:00` **blue-2** isolate_host: NAS ✓ — approved by Owner; taken offline / locked
- `Fri 08:00` **blue-2** reset_credentials: IT Contractor's TeamViewer access ✓ — reset 1 account(s)
- `Fri 08:00` **plan** contained — attacker has no access left
- `Fri 08:00` **blue-2** restore_from_backup ✗ — backups were on the encrypted NAS or destroyed; nothing to restore from

## Method

- The attacker acts with the same round engine as the attack/defense simulation (4-hour rounds, ATT&CK techniques, dice), starting already inside.
- The response follows the plan's own steps. A step waits until the person who owns it is reachable (working hours, weekends, contract response time). A duty nobody owns is not done, except calling the bank, which the coordinator does late and without a plan.
- Improvements are tested with the same dice, so differences come from the improvement, not luck.
- Simulation only; technique level; nothing was run against a real system.
