<div align="center">

<img src="./docs/brand/enjambre-logo.png" alt="Enjambre" width="520"/>

**An AI agent swarm for cybersecurity tabletop exercises.**

[English](./README.md) · [Español](./README.es.md)

[![License: AGPL-3.0](https://img.shields.io/badge/License-AGPL--3.0-blue?style=flat-square)](./LICENSE)

</div>

> **Simulation only.** Enjambre plays a tabletop exercise about an organisation, using the documents you give it.
> Attackers, defenders and staff are AI agents; results are model estimates on made-up dice, not predictions and
> not proof of security. Nothing touches a real system: no scanning, no exploits, no messages are sent.

## What it does

You describe an organisation in a few documents: its systems, accounts, people, security measures and incident
response plan. Enjambre turns them into a **security graph**, creates a swarm of agents (attackers, defenders,
staff and a referee) and lets them play it out, many times, with seeded dice. Then it tells you, with numbers,
what is likely to go wrong and what to fix first.

It has four modes:

| Mode | What it answers |
|---|---|
| **A · Attack and defense** | Which attack paths reach the critical data and money, how often, and which fix cuts the most attacks (each fix is tested with a what-if batch). |
| **D · Incident drill** | Starts in the middle of an incident and tests the written response plan: who is called, who is available, how long each step takes, where the plan has gaps. |
| **C · Phishing awareness** | Which roles are most likely to fall for phishing, what damage a click leads to, and how much training would help. Training examples are marked SIMULATION and have their links removed. |
| **B · Code review** | A read-only security review of a local code folder by a rule pass, three AI reviewers and a referee. Secret values are masked; secret files are never opened; nothing is run. |

Every mode has a report in plain language, and you can **chat** with the analyst or interview any agent
("Why did you go after the accountant?"). The web page and the reports are in **English and Spanish**.

Each verdict comes with the counts behind it. For example, from the [sample report](./examples/ferreteria-norte/sample-report.md):
*"At least one attacker succeeded in 46 of 50 runs (92%)."* The AI may write summaries, but a summary is only
kept if every number in it is in the computed results.

## Screenshots

| | |
|---|---|
| ![Start page](./docs/screenshots/01-home.png) | ![Agents and security graph](./docs/screenshots/02-overview.png) |
| Start page: try the sample company or start from your documents | The agents and the security graph |
| ![Attack results](./docs/screenshots/03-attack-results.png) | ![Run viewer](./docs/screenshots/04-run-viewer.png) |
| A · results over many runs | A · step through one run: the timeline and what the attacker holds |
| ![Incident drill](./docs/screenshots/05-drill.png) | ![Phishing](./docs/screenshots/06-phishing.png) |
| D · incident drill | C · phishing awareness |
| ![Code review](./docs/screenshots/07-code-review.png) | ![Spanish](./docs/screenshots/08-drill-spanish.png) |
| B · code review of the sample web shop | The same page in Spanish |

## Try it with the sample company

[Ferreteria Norte SRL](./examples/ferreteria-norte/) is a **made-up** hardware store with 14 employees, with
weaknesses planted on purpose. On the start page, **Load the sample company** sets it up in a few seconds from
a saved graph, at no AI cost. Sample outputs of every mode are in that folder:
[attack and defense](./examples/ferreteria-norte/sample-report.md),
[drill](./examples/ferreteria-norte/sample-drill.md),
[phishing](./examples/ferreteria-norte/sample-phishing.md),
[code review](./examples/ferreteria-norte/sample-review.md).

The folder also holds a small, deliberately vulnerable web shop
([sample-webshop](./examples/ferreteria-norte/sample-webshop/)) with an
[answer key](./examples/ferreteria-norte/sample-webshop-PLANTED.md) of its 9 planted problems. In our tests the
code review found all 9; the AI reviewers alone found about half of them, and the rule pass found all 9.
**Do not deploy the sample web shop.**

## Install

Tested on Windows 11. You need:

- Python 3.11 or newer, with [uv](https://docs.astral.sh/uv/) (`pip install uv`)
- Node.js 18 or newer
- Neo4j 5 (Community edition is enough): with Docker, or a local install
- An API key for an OpenAI-compatible model. We tested with OpenAI `gpt-4o-mini`. A local model through
  Ollama works for the original modes; the cyber modes were not tested with it.

```bash
git clone https://github.com/OWNER/enjambre-cyber.git
cd enjambre-cyber
npm run setup:all
cp .env.example .env        # then fill in your key: see below
```

Start Neo4j, for example with Docker:

```bash
docker run -d --name enjambre-neo4j -p 7474:7474 -p 7687:7687 -e NEO4J_AUTH=neo4j/mirofish neo4j:5.18-community
```

(Or set `NEO4J_HOME` in `.env` and `npm run dev` starts a local Neo4j install for you.)

Then start everything with one command and open http://localhost:3000:

```bash
npm run dev       # npm run stop to stop it
```

### Settings (`.env`)

```ini
LLM_API_KEY=your-key            # never commit this file
LLM_BASE_URL=https://api.openai.com/v1
LLM_MODEL_NAME=gpt-4o-mini

EMBEDDING_PROVIDER=openai
EMBEDDING_MODEL=text-embedding-3-small
EMBEDDING_BASE_URL=https://api.openai.com/v1
EMBEDDING_DIMENSIONS=768

NEO4J_URI=bolt://localhost:7687
NEO4J_USER=neo4j
NEO4J_PASSWORD=mirofish         # change it if Neo4j is reachable from other computers

# Code review: folders it may read, separated by ";" (default: the examples folder only)
# CYBER_REVIEW_ROOTS=D:\code\my-app
```

`.env.example` lists every setting, including the local Ollama option.

### Costs

With `gpt-4o-mini`, everything is cheap, but not free:

| Action | Typical cost |
|---|---|
| Load the sample company; attack/defense batches with rule-based agents | free |
| Build the graph from your own documents | a few cents |
| Attack/defense report with AI summary; drill; phishing | about 1 cent each |
| Code review with the AI reviewers | a few cents for a small project; above $0.05 the page asks first |
| Batches where the AI decides every move | shown before the run; the page asks first |
| Spanish version of a report | about 1 cent, then saved |

## Command line

Everything on the web page can also be run from the command line while the app is running:

```bash
python scripts/cyber/pipeline.py --help
python scripts/cyber/pipeline.py review examples/ferreteria-norte/sample-webshop --out review.md
```

## Safety rules

These are built in, and pull requests that remove them will not be accepted:

1. **Simulation only.** Nothing is scanned, attacked, sent or run against a real system.
2. **Technique level only.** Attacks are described as [MITRE ATT&CK](https://attack.mitre.org/) techniques
   ("password spraying against the web shop"), never as working exploit code or commands.
3. **Phishing examples are for training.** They are marked SIMULATION, use made-up names and `.invalid`
   domains, and have their links removed.
4. **The code review is read-only.** It reads only folders you allow, never opens secret files such as `.env`,
   masks secret values, and runs nothing.
5. **Numbers are checked.** A report sentence written by the AI is kept only if its numbers come from the
   simulation.

Use Enjambre only on organisations and code you are responsible for, or have permission to assess.

## Limits

- The results are only as good as the documents. If a weakness is not written down, the swarm cannot find it.
- The dice and the agents' choices are models, not measurements of real attackers.
- AI reviewers and summaries can be wrong; the reports say which findings came from the rules and which from
  the AI, and how many agreed.
- Spanish reports are AI translations; a section whose numbers changed in translation is kept in English.
- The original social-simulation mode of MiroFish is still included at `/social`, in English only.

## Credits and license

Enjambre is a fork of [MiroFish-Offline](https://github.com/nikmcfly/MiroFish-Offline) by nikmcfly, which is a
fork of [MiroFish](https://github.com/666ghj/MiroFish) by 666ghj (supported by Shanda Group). The original
social-simulation mode uses [OASIS](https://github.com/camel-ai/oasis) by CAMEL-AI. Enjambre is not endorsed by
any of them. See [NOTICE.md](./NOTICE.md) and, for what changed, [CHANGES.md](./CHANGES.md).

Licensed under the [GNU AGPL-3.0](./LICENSE), like the projects it comes from. If you run a modified version
as a service for others, you must offer them its source code.
