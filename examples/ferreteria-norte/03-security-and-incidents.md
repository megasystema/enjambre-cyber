# Ferreteria Norte SRL: security measures, past incidents and response plan

> FICTIONAL. Made up for testing the cybersecurity swarm.

## Security measures in place (controls)

- **Router firewall**: blocks incoming traffic except the RDP port forward.
- **Antivirus**: free antivirus on the office PCs and the Owner's laptop. Not on the POS terminals or the
  Warehouse PC.
- **Nightly backups**: the NAS copies the Accounting PC, the shared folders and a web shop export every night.
  The backups stay on the NAS itself. No copy is kept offline or in the cloud. A restore has never been tested.
- **Web shop security plugin**: blocks repeated failed logins on the web shop admin page.
- **Bank call-back rule**: the Accountant must call the Owner before paying a new supplier bank account.
  In practice this rule is often skipped when the Owner is busy.

## What could notice an attack (detection)

- **Antivirus alerts** show a pop-up on the PC. Nobody collects them centrally.
- **Router logs** are kept for 24 hours. Nobody reads them.
- **Web shop login log** from the security plugin; the IT Contractor looks at it on monthly visits.
- **Bank fraud alerts**: the bank emails the Owner about unusual transfers.

## Threats the business worries about

- **Ransomware crews** that break in through Remote Desktop or email and encrypt files.
- **Invoice scammers** who send fake supplier emails asking to change bank details (business email compromise).
- **Web shop attackers** who steal customer data through the outdated plugin.
- **A disgruntled former employee**: a cashier left last month on bad terms and still knows the shared admin
  password.

## Past incidents

- **March 2026**: a fake "supplier" email asked the Accountant to update bank details. The Accountant noticed a
  spelling mistake in the domain and did not pay.
- **August 2026**: the Owner's laptop showed antivirus alerts about a cracked program downloaded at home.
  The IT Contractor removed it a week later.

## Incident response plan

1. Whoever notices a problem tells the Owner.
2. The Owner calls the IT Contractor.
3. The IT Contractor decides what to do and restores from the NAS backups if needed.

Nobody is named to handle problems at night or on weekends, and the IT Contractor has no contract for
emergency response time. The plan does not say who informs customers if their data leaks.
