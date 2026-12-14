# Cyber Swarm: plan for a cybersecurity fork of MiroFish-Offline

Status: Phases 0-10 done locally (2026-12-14); publishing on GitHub waits for the go-ahead. See CHANGES.md.
Name: **Enjambre** (Spanish for "swarm"), chosen 2026-12-14. Subtitle: "an AI agent swarm for cybersecurity tabletop exercises". Planned repository name: `enjambre-cyber`. It must not use "MiroFish".

## Goal

Turn the MiroFish-Offline swarm engine into an open-source **cybersecurity agent swarm** with four modes,
all sharing one core:

| Mode | What the agents do | Input | Output |
|---|---|---|---|
| A. Attack/defense simulation | Red-team attackers vs blue-team defenders, round by round, on a model of a system | Architecture notes, asset list, roles, controls | Attack paths, how often key assets fall across many runs, detection gaps, ranked fixes |
| B. Code security review | A panel of reviewer agents reads a code repository, argues, and agrees on findings | A local repository the user owns | Findings with file and line, severity, fix suggestions |
| C. Phishing / staff awareness | Staff agents with different habits receive simulated scam messages | Org chart (roles only), training level, policies | Who falls for what, which training and controls help most |
| D. Incident response drill | Agents play the response team and the attacker during a past or invented incident | Incident description and/or log excerpts, response plan | Response timeline, where the plan broke, improvements |

## Safety rules (built into the code, not optional)

1. **Simulation only.** No agent scans, connects to, logs in to or attacks any real system. The only "world" is the model in the graph.
2. **No working attack material.** Attacks are described at the MITRE ATT&CK technique level (for example "T1566 Phishing"). No exploit code, no payloads, no malware.
3. **Phishing mode makes training examples only.** Every generated message is marked SIMULATION, uses made-up names and domains, and can't be exported as a ready-to-send campaign.
4. **Code review is read-only** and is meant for code the user owns or may audit. It never changes, runs or uploads the code.
5. Every report has a banner saying the results are model estimates, not proof of security.

## Architecture

```
Seed documents ──> Knowledge graph (Neo4j) ──> Agent profiles ──> Mode engine ──> Report ──> Chat with agents
   (kept)            (new security ontology)     (new personas)     (new; replaces    (reworked)   (kept)
                                                                     OASIS social media)
```

### What we keep from MiroFish-Offline
- Flask backend, Vue web page, project and task handling
- Neo4j graph storage and hybrid search (vector + keyword)
- The report agent's search tools and the "interview an agent" feature

### What we replace
- **OASIS** (Twitter and Reddit simulation) is replaced by our own turn-based engine for modes A, C and D.
  Mode B doesn't use rounds; it's a review panel.
- The social-media persona generator becomes a security persona generator.
- The report prompts and outline become security reports.
- The Twitter/Reddit feed views become an attack timeline and graph view.

### Security knowledge graph (ontology)
Entity types: Asset, Service, DataStore, Account/Role, Person (role only), TrustBoundary,
Weakness (CWE), Control, ThreatActor, Detection.
Links: CONNECTS_TO, RUNS_ON, STORES, HAS_ACCESS_TO, PROTECTED_BY, EXPOSED_TO, HAS_WEAKNESS,
MONITORED_BY, OWNS.

### Agents
- **Red team:** opportunist, payment fraudster, ransomware crew, malicious insider, targeted group. Each has skills, goals,
  patience and how much noise it accepts.
- **Blue team:** SOC analyst, sysadmin, developer, incident lead, manager who approves changes.
- **Staff (mode C):** roles with different habits, workload and training level.
- **Referee:** a neutral agent that decides whether each step works, using the graph's controls and
  weaknesses plus seeded dice, so a run can be repeated exactly.

### Round engine (modes A, C, D)
Each round:
1. Attackers pick an ATT&CK technique against a target in the graph.
2. The referee decides the result and records the new state (what's compromised, what alerts fired).
3. Defenders see only the alerts their controls would raise, then pick responses.
4. The no-repeat rule blocks the same technique on the same target unless something changed.

**Batch mode:** run the same scenario N times with different dice to get rates ("database reached in 7 of 20 runs").

## The five improvements from the trial runs
1. **Clear answers.** Batch runs give rates and the report must state a verdict per key question.
2. **No repeated actions.** The no-repeat rule, plus filtering duplicate posts and messages.
3. **One-command start on Windows.** Fix `npm run dev` (`uv` not on PATH) and add a start script for Neo4j.
4. **OpenAI embeddings option**, so Ollama is optional (`EMBEDDING_PROVIDER=openai|ollama`, 768 dimensions).
5. **Spanish and English** interface and report language.

## Phases

| # | Phase | Main work | Done when |
|---|---|---|---|
| 0 | Base | Branch `cyber-swarm`; Windows start fix; OpenAI embeddings; new name, notices and credits | The current app runs from one command without Ollama |
| 1 | Security graph | New ontology, sample fictional company "Ferreteria Norte SRL" (made-up) | The sample builds a correct security graph |
| 2 | Agents | Red, blue, staff and referee profiles | Profiles generate from the sample graph |
| 3 | Round engine and mode A | Turn engine, referee, state, no-repeat, batch runs | 20 seeded runs finish with repeatable results |
| 4 | Mode A report and chat | Attack paths, rates, ranked fixes, ATT&CK references | The report answers the scenario's questions with numbers |
| 5 | Mode D, incident drill | Reuses the engine with a timeline start and a response plan | The drill finds the planted gap in the sample response plan |
| 6 | Mode C, phishing awareness | Staff agents and simulated messages with SIMULATION marking | The report ranks roles by risk and training effect |
| 7 | Mode B, code review | Reviewer panel on a local repo, read-only | Finds the planted bugs in a small sample repo |
| 8 | Web page and Spanish | Mode picker, timeline and attack-graph views, EN/ES | All four modes run from the web page |
| 9 | Public release | README EN/ES, AGPL notices, credits, screenshots, GitHub repo | Published under the user's account after their go-ahead |

## Open-source duties (AGPL-3.0)
- Keep the original copyright and license notices; credit MiroFish (666ghj), MiroFish-Offline (nikmcfly) and OASIS (CAMEL-AI).
- List our changes in a CHANGES file.
- The whole fork stays AGPL-3.0, and anyone running it as a service must share the source.
- Use our own name and logo, not "MiroFish".

## Costs
- Development test runs are small (a few agents, few rounds) on gpt-4o-mini.
- Batch runs multiply cost by N. The expected cost is shown before any batch, and the user approves it.
