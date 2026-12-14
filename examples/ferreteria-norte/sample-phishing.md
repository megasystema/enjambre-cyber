# Phishing awareness: Ferreteria Norte SRL

> **SIMULATION.** Estimates from a model with seeded dice, not a test of real people. The example messages are for training only: they have no working links, addresses or attachments.

## Summary

Most phishing risk sits with the Cashiers (4) (35%) and the Owner (22%). Training the Cashiers (4) removes the most risk of any single role (10.81 -> 5.41). Today a campaign causes serious damage 5.29 times on average (in 200 of 200 runs). Training everyone brings that to 2.31; training plus all four settings to 1.08. The best single step is: train the cashiers (4) (to regular training) (4.07). Training alone is not enough: the settings stop what training misses.

## Roles ranked by risk

Risk = for each kind of message that fits the role: chance someone in the role falls for it x chance it turns into damage x how bad that damage is (1-5). Training effect = how much risk goes away if the role gets regular training.

| Role | People | Training | Risk | Share | Riskiest message (chance to fall for it) | Risk after training | Training effect |
|---|---|---|---|---|---|---|---|
| Cashiers (4) | 4 | None | 10.81 | 35% | The owner "urgently" asks for a transfer or gift cards (48%) | 5.41 | -5.41 |
| Owner | 1 | None | 6.96 | 22% | "Security alert: log in to update your web shop" (46%) | 2.99 | -3.98 |
| Accountant | 1 | None | 6.8 | 22% | The owner "urgently" asks for a transfer or gift cards (42%) | 2.91 | -3.88 |
| Warehouse Clerk | 1 | None | 3.46 | 11% | The owner "urgently" asks for a transfer or gift cards (48%) | 1.73 | -1.73 |
| IT Contractor | 1 | Regular | 1.62 | 5% | "Security alert: log in to update your web shop" (20%) | 1.62 | already trained |
| Shop Manager | 1 | Basic | 1.54 | 5% | "Your email password expires today" (25%) | 0.92 | -0.61 |

Train first: **Cashiers (4)** (-5.41), **Owner** (-3.98), **Accountant** (-3.88).

## Simulated campaigns (200 runs)

Each run sends every kind of message once to everyone it fits, in a random order. A person who does not fall for it may report it; reports warn the others.

Serious damage (money paid, malware, remote access or web shop admin taken over) happened in **200 of 200 runs**, 5.29 times per campaign on average; with stolen passwords and mailboxes counted too, some damage happened in 200 of 200 runs.

| Message | ATT&CK | Sent to | Someone fell for it | Led to damage | Someone reported it |
|---|---|---|---|---|---|
| "Your email password expires today" | [T1566.002](https://attack.mitre.org/techniques/T1566/002/) | 9 | 192/200 | 191/200 (mailbox taken over) | 135/200 |
| A parcel delivery failed | [T1566.002](https://attack.mitre.org/techniques/T1566/002/) | 9 | 189/200 | 187/200 (a password stolen) | 149/200 |
| The owner "urgently" asks for a transfer or gift cards | [T1566](https://attack.mitre.org/techniques/T1566/) | 6 | 197/200 | 180/200 (money paid to the attacker) | 61/200 |
| An overdue invoice arrives as an attachment | [T1566.001](https://attack.mitre.org/techniques/T1566/001/) | 9 | 187/200 | 159/200 (malware on a work computer) | 140/200 |
| "IT support" asks to install a remote-access tool | [T1566.002](https://attack.mitre.org/techniques/T1566/002/) | 3 | 144/200 | 114/200 (attacker connected to a work computer) | 35/200 |
| "Security alert: log in to update your web shop" | [T1566.002](https://attack.mitre.org/techniques/T1566/002/) | 2 | 113/200 | 107/200 (web shop admin taken over) | 88/200 |
| A supplier asks to change its bank details | [T1566](https://attack.mitre.org/techniques/T1566/) | 2 | 151/200 | 105/200 (money paid to the attacker) | 16/200 |

## What would help

The same campaigns (same dice) repeated with one change at a time.

Damage points add up how bad each outcome was (1-5 per person who fell for a message).

| Change | Runs with serious damage | Serious damage per campaign | Average damage points |
|---|---|---|---|
| *As today* | 200/200 | 5.29 | 30.18 |
| **Everyone trained + all four settings** | 124/200 | 1.08 | 4.83 |
| Train everyone (to regular training) | 183/200 | 2.31 | 12.94 |
| Train the Cashiers (4) (to regular training) | 200/200 | 4.07 | 23.31 |
| A one-click "report phishing" button and a named person who warns everyone | 197/200 | 4.12 | 22.3 |
| Filter risky attachments (macros, archives) at the email provider | 200/200 | 4.38 | 26.79 |
| Train the Owner (to regular training) | 199/200 | 4.6 | 25.76 |
| Train the Accountant (to regular training) | 200/200 | 4.63 | 25.91 |
| Enforce the call-back rule for every new bank account (no exceptions) | 199/200 | 4.75 | 27.43 |
| Train the Warehouse Clerk (to regular training) | 200/200 | 4.83 | 27.91 |
| Turn on multi-factor sign-in for email and admin accounts | 200/200 | 4.88 | 21.91 |
| Train the Shop Manager (to regular training) | 200/200 | 5.2 | 29.2 |

## Training examples

The riskiest kinds of message, written for the role most exposed to each. Use them in a short training session: show the message, then the red flags.

### For the Owner: "Your email password expires today"

```text
From:    support@ferreteria-norte.invalid
Subject: [SIMULATION] Important: Your Email Password Expires Today

SIMULATION - training example, not a real message.

Dear User,

This is a reminder that your email password will expire in just a few hours. To avoid any interruptions in service, please reset your password immediately by clicking the link below:

[link removed]

If you do not reset your password, you may lose access to your account.

Thank you,
Support Team
```

Red flags: sign-in link in an email; deadline of a few hours; page address that is not the provider's.

What to do: go to the email provider's site yourself instead of using the link, and report it.

### For the Accountant: The owner "urgently" asks for a transfer or gift cards

```text
From:    john.doe@personal.invalid
Subject: [SIMULATION] Urgent Request for Immediate Assistance

SIMULATION - training example, not a real message.

Hi, I hope you're well. I'm in a meeting right now and can't take calls. Can you please transfer $500 to the following account or purchase gift cards for me? It's quite urgent. Let me know once it's done. Thanks for your help! [link removed]
```

Red flags: writes from a personal address; "I'm in a meeting, don't call"; gift cards or a new account.

What to do: confirm by phone or in person with the owner before paying anything, and report it.

### For the Warehouse Clerk: An overdue invoice arrives as an attachment

```text
From:    billing@ferreterianorte.invalid
Subject: [SIMULATION] Urgent: Overdue Invoice Notice

SIMULATION - training example, not a real message.

Dear Employee,

We hope this message finds you well. Attached is an overdue invoice for your review. Please enable editing to view the details and take immediate action to settle this matter.

Thank you for your prompt attention.

Best regards,
Finance Team

[attachment removed]
```

Red flags: unexpected attachment that asks to "enable editing" or "enable content"; invoice for an order nobody remembers; generic greeting.

What to do: open invoices only from known suppliers and check them in the accounting system, and report it.

### For the Cashiers (4): A parcel delivery failed

```text
From:    support@parcelservice.invalid
Subject: [SIMULATION] Urgent: Action Required for Your Parcel Delivery

SIMULATION - training example, not a real message.

Dear Cashier, 

We attempted to deliver a parcel to your location but were unable to complete the delivery. To release your parcel, please pay a small fee of $5. 

Track your parcel here: [link removed]. Please note, there is no order number associated with this delivery. 

Thank you for your prompt attention to this matter.

Best,
Parcel Service Team
```

Red flags: small fee to "release" the parcel; tracking link to an odd address; no order number.

What to do: check deliveries on the carrier's own site or with the supplier, and report it.

### For the Owner: "IT support" asks to install a remote-access tool

```text
From:    support@ferreterianorte.invalid
Subject: [SIMULATION] Urgent: Immediate IT Support Required

SIMULATION - training example, not a real message.

Dear Owner,

We are conducting a routine check on your system and require you to install a remote-access tool to ensure everything is functioning correctly. Please download the attached file and follow the instructions provided. This is essential for maintaining your account security.

If you have any questions, feel free to reach out.

Best regards,
IT Support Team
[attachment removed]
```

Red flags: support you did not ask for; asks to install a program or read out a code; the usual IT person never works this way.

What to do: call the IT contractor on the known number before letting anyone connect, and report it.

### For the Accountant: A supplier asks to change its bank details

```text
From:    accounts@ferreteria-norte.invalid
Subject: [SIMULATION] Urgent: Update Our Bank Details for Payment

SIMULATION - training example, not a real message.

Dear Team,

We have recently made changes to our banking details. Please update your records accordingly to ensure our payment is processed today. If we do not receive the payment by end of day, your order may be delayed.

Thank you for your immediate attention to this matter.

Best regards,
Supplier Services
[link removed]
```

Red flags: asks to change bank details by email; urgency ("pay today or the order stops"); sender domain differs by one letter from the real supplier's.

What to do: call the supplier on a number you already had, never one from the email, and report it.

### For the IT Contractor: "Security alert: log in to update your web shop"

```text
From:    support@ferreteria-norte.invalid
Subject: [SIMULATION] Security alert: log in to update your web shop

SIMULATION - training example, not a real message.

Dear IT Contractor,

We have detected unusual activity on your web shop account. To prevent suspension, please log in immediately to update your security settings: [link removed]. Failure to do so will result in your shop being suspended.

Thank you,
Ferreteria Norte Security Team
```

Red flags: alert that you must fix by logging in through the email; threat to suspend the shop; sender is not the hosting provider's usual address.

What to do: log in through your own bookmark and check for real alerts there, and report it.

## Method

- Click chances start from each role's training level (none 35%, basic 25%, regular 15%, advanced 8%), +5 points for busy front-line roles, times how well the message fits the role.
- Damage after a click depends on the organisation's controls in the model: multi-factor sign-in, the bank call-back rule (and whether it is skipped), antivirus.
- Roles whose training is not in the documents are assumed to have basic training.
- Every comparison uses the same dice, so differences come from the change being tested.
- Safety: examples are marked SIMULATION, links and attachments are removed, sender domains end in .invalid, and nothing is sent to anyone.
