# Changes

Changes made in this fork, starting from MiroFish-Offline (nikmcfly) at commit 313fe64.
Working name: Cyber Swarm (the final name is still to be chosen). Plan: [docs/CYBER-SWARM-PLAN.md](./docs/CYBER-SWARM-PLAN.md).

## Phase 0: base (2026-12-13)

- **Embeddings from OpenAI or Ollama.** New `EMBEDDING_PROVIDER` setting (`ollama` stays the default,
  `openai` uses any OpenAI-style `/embeddings` API, `text-embedding-3-small` by default).
  `EMBEDDING_DIMENSIONS` (768) keeps vectors the size of the Neo4j indexes, and a mismatch gives a clear error.
  `EMBEDDING_API_KEY` is optional and defaults to `LLM_API_KEY`. With `openai`, Ollama isn't needed at all.
- **One-command start on every system.** `npm run dev` now runs `scripts/dev.js`, which:
  - runs the backend with `uv` when it's on PATH, otherwise with `backend/.venv` (the old command failed on
    Windows when `uv` wasn't on PATH);
  - starts a local Neo4j first when `NEO4J_HOME` is set and Neo4j isn't already running
    (`NEO4J_JAVA_HOME` picks its Java);
  - reads `FRONTEND_HOST` so the web page can listen only on this computer (the default is unchanged, for Docker);
  - stops everything it started when one part exits or on Ctrl+C;
  - runs Python and Node directly (no `cmd.exe` wrapper) and saves their ids in `.dev-pids.json`.
- **`npm run stop`** stops what a start left running, for example after its window was closed. It only stops
  saved ids whose command line still names this project folder, then any leftover process still running
  this project's own backend, Vite or Neo4j (for example Flask's reloader child).
- `backend/uv.lock` updated: the old lock still named the package `mirofish-backend 0.1.0`.
- Added NOTICE.md (credits and AGPL duties) and this file.

## Phase 1: security knowledge graph (2026-12-13)

- **Project mode.** Upload accepts `mode=social` (default, unchanged) or `mode=cyber`; it is saved on the project.
- **Fixed security ontology** (`backend/app/cyber/ontology.py`): 11 entity types (Asset, Service, DataStore,
  Account, Person, Organization, TrustBoundary, Weakness, Control, ThreatActor, Detection) and 11 link types
  with their allowed directions. Cyber mode uses it instead of asking the LLM to design one.
- **Extraction for cyber mode** (all switched on by the ontology's `strict` flag, so social mode is unchanged):
  - 1,500-character chunks instead of 500, so facts stay with their section;
  - two extra focused passes per chunk (weaknesses; network zones, access and threats), merged with the general pass;
  - each link states the types of its ends; links must match the allowed directions (backwards ones are turned
    around, impossible ones dropped); a missing end type is filled in when only one type fits;
  - names already in the graph are given to later chunks and keep their first type;
  - names are tidied ("A ...", "Weakness: ...") and a link that already exists is not added again.
- **Fixes in the shared graph storage:**
  - entity type labels are written into Cypher text, so only plain names (letters, digits, `_`) are accepted now;
  - when an entity is seen again with no attributes, its saved attributes are kept instead of being wiped.
- **Fictional example** `examples/ferreteria-norte/` with an answer key, and two tools:
  `scripts/cyber/pipeline.py` (upload, build, prepare, run, report from the command line) and
  `scripts/cyber/check_graph.py` (score a graph against an answer key).

## Phase 2: security agents (2026-12-14)

- **World model** (`backend/app/cyber/world.py`): turns the security graph into what the agents use: entry points
  reachable from the Internet, crown-jewel data ranked by sensitivity, and each thing's weaknesses, controls,
  alert sources, who watches the alerts, who has access, and what each threat actor targets. Near-identical
  names of the same type are merged ("Remote Desktop (RDP)" and "Remote Desktop").
- **ATT&CK list** (`backend/app/cyber/attack.py`): 45 Enterprise techniques by ID, name and tactic, plus 13
  defensive actions. Agents may only name techniques from this list; nothing produces exploit code.
- **Agents** (`backend/app/cyber/agents.py`):
  - red team: one attacker per threat actor in the documents, matched to an archetype (opportunist,
    payment fraudster, ransomware crew, malicious insider, targeted group) and adjusted by the actor's skill.
    Insiders start knowing shared passwords. With no threat actors in the documents, two defaults are used;
  - blue team: security analyst, sysadmin, web developer, incident lead and owner/approver, each filled by a role
    from the documents, by another role as a fallback, or marked **unstaffed** (a gap the report will show),
    with availability, response delay and the alerts each one actually watches;
  - staff: every role, with habits for the phishing mode (click risk, reporting rate, workload, payments, admin access);
  - referee: neutral, with the run's seed.
  - Without the LLM the roster is the same every time. With it, each agent gets a short persona and red agents get
    up to three opening moves, checked against the allowed techniques, systems and people.
- **Prepare** for cyber projects: `/api/simulation/prepare` writes `cyber_world.json`, `cyber_agents.json` and
  `cyber_config.json` (seed, safety rules) instead of the OASIS files; `/profiles` returns the agents. Starting a
  cyber simulation is refused until the Phase 3 engine exists.
- `scripts/cyber/pipeline.py prepare` prints the roster (`--seed`, `--no-llm`); `scripts/cyber/show_agents.py`
  builds it offline from `examples/ferreteria-norte/sample-graph.json`.

## Phase 3: round engine and mode A, attack/defense (2026-12-14)

- **Round engine** (`backend/app/cyber/engine.py`). Each round is 4 simulated hours (default start Monday 08:00):
  - every active attacker picks one legal move (an ATT&CK technique against something in the model);
  - the **referee** rolls a seeded d20 + skill + modifiers: +4 for each matching weakness (two at most),
    -4 for each matching control (-2 if that control has its own weakness), +6 with valid credentials;
  - detection sources roll to raise alerts. An alert counts as *seen* only if a staffed defender who watches
    that source is at work; otherwise it is recorded as *missed*. Ransom notes are seen by everyone, and staff
    may report phishing to the incident lead;
  - defenders act on the alerts they have seen, after their response delay: investigate, isolate, lock accounts,
    block access, reset passwords, patch, restore from backup, call the bank, warn staff, escalate. Disruptive
    steps wait for the approver's working hours. A person holding two roles still acts once per round.
  - Attackers move from outside to footholds, discovery, password theft, lateral movement, data collection and
    exfiltration, backup destruction, encryption or invoice fraud, depending on their type. Signing in to remote
    access lands on its host; a hacked web app reaches data on the same server; zones joined by a
    "not separated" weakness count as one network.
  - **No-repeat rule:** a failed move is not offered again until the attacker has learned something new.
    Attackers give up after too many failures in a row (their patience).
- **Brains:** the default rule brain picks by value × chance with the run's seeded random numbers, so the same
  seed gives the same run. The optional LLM brain picks from the same list of legal moves (it cannot invent
  moves) and records a one-line reason; it falls back to the rules if the answer is unusable.
- **Batch runs** (`backend/app/cyber/batch.py`): N runs with consecutive seeds give rates per attacker and per
  crown jewel, how attackers got in, the most common paths, alerts raised/seen/missed by source, fraudulent
  payments and recalls, and the weaknesses used in successful attacks. A digest proves a batch is repeatable.
- **API:** `POST /api/simulation/<id>/cyber/start` (runs, seed, max_rounds, brain, start day and hour), plus
  `/cyber/status`, `/cyber/results` and `/cyber/runs/<seed>`. LLM-driven batches return a cost estimate and
  start only with `approve_cost: true`. Results are saved in the simulation folder.
- `scripts/cyber/pipeline.py batch` runs a batch from the command line and prints the summary.
- Result on the sample company (20 runs, rule brain): at least one attacker succeeded in 19 of 20 runs; the former
  employee succeeded in 16 of 20 and was never seen; 270 of 303 alerts were missed because nobody reads the router
  or web shop logs. The same batch run twice, from the API or offline, gives the same digest.

## Phase 4: attack/defense report and chat (2026-12-14)

- **Report** (`backend/app/cyber/report.py`), made by `POST /api/report/generate` for cyber simulations and saved
  like any other report:
  - a verdict with numbers for each key question: will an attacker reach its goal, can it reach the most sensitive
    data, would the business notice, could it recover from ransomware, is money at risk;
  - **fixes ranked by what-if runs:** the same batch (default 50 runs) is re-run with one fix at a time (each of up
    to 20 weaknesses, or "someone reads this alert source"), then a best combination of up to five is built one fix
    at a time;
  - attack paths grouped by how each attacker got in and how it ended; ATT&CK technique table with links;
    crown-jewel table; alerts by source and the response-team gaps; an example run as a timeline;
  - a banner that results are model estimates, the method, digest and safety rules;
  - optional LLM summary and answer to the scenario question, kept only if every number in it is in the results.
- **Chat** (`backend/app/cyber/chat.py`, `POST /api/simulation/<id>/cyber/chat`): ask the analyst about the
  results, or interview any attacker, defender or staff agent about a run. Technique level only; requests for
  commands get a defensive answer, and code-like replies are replaced.
- **Engine changes for fair what-if comparisons:** every die roll has its own random stream (seed, round, agent,
  purpose), so a fix changes only the rolls it affects; breaking in with no known weakness is harder (-4); MFA that
  has been turned on blocks password attacks and stolen passwords (-8) and weakens email phishing; a fixed password
  weakness invalidates passwords an insider knew; network devices are not "encrypted". The Phase 3 digests change
  because of this; batches are still repeatable.
- Fixed in the original code: `/api/report/generate/status` said "completed" for a forced regeneration as soon as an
  older report existed; it now reports the task when a task id is given.
- `pipeline.py report` has `--runs`, `--no-llm`, `--force`; new `pipeline.py chat`.
- Sample company, 50 runs: an attacker succeeded in 46 of 50 runs; MFA on email alone cut attacker successes from
  85 to 79; the best five fixes together cut them to 59. One fix alone rarely stops the former employee, who
  switches to another open door.

## Phase 5: incident response drill (2026-12-14)

- **Drill** (`backend/app/cyber/drill.py`, `POST /api/simulation/<id>/cyber/drill`, `pipeline.py drill`): starts in
  the middle of an incident and plays the organisation's own written response plan against it. Four scenarios:
  ransomware on a Friday night, customer data stolen from the web shop, a fake invoice through a hijacked mailbox,
  a former employee on a Sunday.
- The plan is read from the documents' "response plan" section: by rules, and by the AI when allowed, with the
  rules as a check. Each duty (first contact, coordination, technical response, restore, calling the bank,
  informing customers) gets the person the plan names, or nobody.
- The attacker keeps acting with the round engine. Each response step waits until its owner is reachable
  (working hours, weekends, contract response time); a duty nobody owns is not done.
- The report gives the time of each step (noticed, reported, help at work, attacker shut out, systems back,
  customers informed, bank called), where the response stalled and for how long, the losses, the gaps found
  (and whether the plan admits them), and the same runs repeated with four plan improvements: an after-hours
  contact, an emergency IT contract, offline backups, a named person to inform customers.
- The analyst in chat can answer questions about the drill.
- Sample company, 20 runs per scenario: the drill finds the three gaps planted in the plan (no night or weekend
  cover, no emergency contract, nobody to inform customers), plus two the plan does not mention: nobody is named
  to call the bank (13 of 20 invoice-fraud runs needed it), and restoring from the NAS backups failed in 13 of 20
  ransomware runs. All four improvements together cut the time until the attacker is shut out in every scenario
  (ransomware 108 -> 68 h, invoice fraud 120 -> 32 h by the rules reading of the plan).
  Sample report: `examples/ferreteria-norte/sample-drill.md`.

## Phase 6: phishing awareness (2026-12-14)

- **Phishing awareness** (`backend/app/cyber/phishing.py`, `POST /api/simulation/<id>/cyber/phishing`,
  `pipeline.py phishing`): seven kinds of phishing message (supplier bank-details change, invoice attachment,
  password expiry, "urgent request from the owner", fake IT support, parcel delivery, web shop admin alert), each
  matched to the roles it fits.
- **Roles ranked by risk and training effect:** risk = chance each person in the role falls for a message x
  chance it turns into damage (after the organisation's controls: multi-factor sign-in, the bank call-back rule
  and whether it is skipped, antivirus) x how bad that is. Training effect = the risk removed if the role gets
  regular training. Training levels come from the model, or from the documents' roles table.
- **Simulated campaigns** with seeded dice (default 200): every message to everyone it fits, in random order;
  reports warn the others. Then the same campaigns with each role trained, everyone trained, and four settings
  (MFA, enforced call-back, attachment filter, report button).
- **Training examples** of each kind of message for the most exposed role, written by the AI or from templates:
  marked SIMULATION in the subject and body, links and attachments removed, sender domains ending in `.invalid`,
  with the red flags and what to do. The summary is written from the numbers in code (an AI summary mixed up
  which change gave which figure).
- The chat analyst can answer questions about it.
- Sample company: the 4 cashiers carry the most risk (35%) and are the best first training (risk 10.81 -> 5.41);
  serious damage per campaign falls from 5.29 to 2.31 with everyone trained and to 1.08 with the settings too.
  Sample report: `examples/ferreteria-norte/sample-phishing.md`.

## Phase 7: code security review (2026-12-14)

- **Code review** (`backend/app/cyber/codereview.py`, `POST /api/simulation/cyber/review`, `pipeline.py review`):
  a read-only review of a local folder by a panel:
  - a rule pass with no AI: SQL, command and code injection, template injection and unescaped output, path
    traversal, request forgery, open redirects, unsafe deserialization, hard-coded secrets, weak password
    hashing, predictable random tokens, debug mode, certificate checks, open CORS, and private-looking routes
    without the login check the project uses elsewhere. Values that come from the request are tracked within
    each function;
  - three AI reviewers (input handling; access control; secrets, crypto and configuration) given numbered code
    with secrets masked;
  - a referee in code that keeps a finding only if the code it quotes is on the line it names, merges
    duplicates (related CWEs count as the same problem) and marks findings from two or more members as high
    confidence; a skeptical AI referee may dismiss AI-only findings, which the report lists.
- Safety: files are only read, nothing is run; `.env`, key and credential files are listed but never opened;
  secret values are masked for the AI and in the report; text that looks like an attack payload is removed; the
  API reads only folders under `CYBER_REVIEW_ROOTS` (default: `examples/`), checked after resolving links and
  `..`; AI cost is estimated first and needs `approve_cost` above $0.05.
- Sample: `examples/ferreteria-norte/sample-webshop/` (a deliberately insecure fictional Flask plugin), with its
  answer key kept outside the folder (`sample-webshop-PLANTED.md`). The panel finds all 9 planted problems with
  no false findings (`sample-review.md`). The AI reviewers alone (gpt-4o-mini) find 5 of 9; the rule pass
  alone finds 9 of 9, but its rules were written with this sample in view. On this project's own backend the
  rule pass reports nothing after tuning.
- Fixed in the original code (found while testing the review): project, simulation and report ids sent in the
  URL, query or JSON body were joined into folder paths unchecked, so an id containing "../" could read, create
  or delete folders outside the data folder (the backend listens on every interface by default). Every id is
  now checked before a view runs (letters, digits, "_" and "-" only), and the three folder helpers check again.

## Phase 8: web page and Spanish (2026-12-14)

- **Cyber pages** (`/cyber`, `/cyber/<simulation>`), linked from the home page, in English and Spanish (switch in
  the top bar, remembered in the browser; `frontend/src/i18n.js`):
  - start page: load the sample company in a few seconds from its saved graph (no graph build, no AI cost), or
    start a new assessment from documents (graph build, then agents); list of assessments;
  - workspace with a tab per mode: overview (attackers, defenders with their gaps, staff, the security graph),
    A attack and defense (run a batch with a progress bar, results, the report), D incident drill, C phishing,
    B code review (folder under `CYBER_REVIEW_ROOTS`, or the sample web shop), and chat with the analyst or any
    agent;
  - **timeline and attack-graph views** of any run: step through or play the events; the graph shows what the
    attacker holds, what was contained and the current target;
  - AI cost is asked before LLM batches and large code reviews (the server's estimate is shown).
- **Reports in Spanish:** any report can be shown in Spanish. The AI translates it section by section and a
  section is kept in English if any number changed; translations are cached.
- Reports render with a small markdown renderer that escapes everything first (`frontend/src/utils_markdown.js`).
- New endpoints: `POST /api/simulation/cyber/sample`, `GET /api/simulation/cyber/list`,
  `GET /api/simulation/<id>/cyber/overview`, `POST /api/simulation/cyber/translate`. `prepare_cyber_simulation`
  can take a saved graph instead of reading Neo4j.
- Tested in the browser with the sample company: all four modes, the run viewer, chat, and Spanish (page and two
  translated reports with every number unchanged). Not tested in the browser: a new assessment from uploaded
  documents (it uses the same endpoints as `pipeline.py graph` and `prepare`).

## Phase 9: Enjambre, ready for release (2026-12-14)

- **New name and logo: Enjambre** (Spanish for "swarm"), "an AI agent swarm for cybersecurity tabletop
  exercises". Logo files and the script that draws them are in `docs/brand/`.
- The app opens on the Enjambre start page (`/` goes to `/cyber`). The original social-simulation mode moved to
  `/social`; its pages say "Enjambre · Social sim" instead of MiroFish, and its two "MiroFish" phrases were
  reworded. Browser tab: new title and icon.
- Workspace links: `?tab=attack|drill|phish|review|chat` opens a tab, `?lang=en|es` picks the language.
- New README in English and Spanish, with screenshots (`docs/screenshots/`). The MiroFish-Offline README is
  kept as `docs/UPSTREAM-README.md`.
- NOTICE names Enjambre and explains the remaining internal "mirofish" names; `.env.example` shows the tested
  OpenAI setup.
- Code review: the referee now drops AI claims of SQL injection on a line whose query is a fixed string with no
  formatting (one AI reviewer had flagged `SELECT COUNT(*) FROM orders`). The sample web shop review is back to
  its 9 planted problems and nothing else.

## Phase 10: a first run that just works (2026-12-14)

Goal: nobody should hit what made MiroFish hard to start (a cloud sign-up that was closed, `uv` missing,
Neo4j/Java by hand, two keys, errors that say only "status code 500").

- `npm run setup:all` (scripts/setup.js): four numbered steps; installs uv with pip when it is missing and
  lets uv fetch Python 3.12; stops with one plain fix when a step fails; safe to run again.
- `npm run init`: asks for the provider and ONE key (hidden as you type), writes `.env`, keeps other
  settings, saves `.env.bak`, then tests the key. `OPENAI_API_KEY` / `OPENAI_API_BASE_URL` now default
  to the LLM ones.
- `npm run doctor` and a setup panel on the start page: Node, packages, Python, `.env`, key, key works and
  model exists (free: model list only), Neo4j, embeddings, ports. One fix per problem in EN/ES; keys never
  printed. `GET /api/setup/check[?live=1]`.
- The backend starts without a key or Neo4j (the page explains); Neo4j started later is picked up
  without a restart; any API error returns JSON with its message; Flask debug off by default.
- Error box on every cyber page turns raw errors into a plain cause and fix (no key, key refused, no
  credit, wrong model, rate limit, Neo4j off, backend off, provider unreachable).
- `npm run neo4j:install`: Neo4j 5.26 + Java 21 into `tools/` from the official sites, password set,
  `.env` updated; `npm run dev` then starts it. Docker: `docker compose up --build` (app + Neo4j; Ollama
  as an optional profile). Not tested here (no Docker on this PC).
- Offline tests (`npm test`), CI on Windows and Linux, issue forms (setup problem asks for the doctor
  output), SECURITY.md, CONTRIBUTING.md, README install rewritten in EN/ES.
- Logo: symmetric shield; the icon's cells sit like a hive.

Clean-clone test on Windows 11: setup 68 s (packages cached), init + key check OK, sample company loads
with no key and no Neo4j, drill without a key says "No AI key: run npm run init", neo4j:install 18 s,
`npm run dev` starts Neo4j, doctor all green. Four snags found and fixed on the way (bare 500 error,
wrong "key set" message, Node warning, Git's tar on Windows).

## Phase 11: E · breach aftermath, the social mode (2026-12-14)

Goal: bring back what MiroFish's social simulation did well (many people reacting to each other on a feed)
for the question a small company actually faces: the attack is public, what do we say?

- New light feed engine (`backend/app/cyber/aftermath.py`) instead of OASIS: no torch, and the same people
  and the same dice for every answer, so the only thing that changes between runs is what the company says.
- Cast from the security graph: the company account, its real staff, customers in four segments, a local
  journalist, a regulator (personal-data leaks only), a competitor, a security researcher, a neighbourhood
  page, the attacker or the supplier. Staff never take more than a quarter of the places.
- Three incidents (data leak, ransomware over the weekend, diverted supplier payment); by default the one
  most likely to become public, from the attack runs. Four answers: silence, early and honest, denial,
  late (day 2). Rounds of 4 hours, two days by default.
- Rules brain (free, repeatable) or AI brain (each agent writes its own posts in its own style; posts are
  cleaned of links, addresses, long numbers and code). Agents label their own trust, claims and whether they
  will leave; rumours are claims that are false for this incident. People who only read still like posts.
- Report: answers ranked by customers who say they will leave, trust hour by hour, rumours by claim, press
  and regulator posts; a summary kept only if its numbers are in the results; a first statement to adapt,
  who to tell in order and rules for every post. Chat with any account in the feed ("why did you post that?").
- `POST/GET /api/simulation/<id>/cyber/aftermath`, `.../status`, `.../options`; with the AI, the first call
  answers 402 with a cost estimate and the page asks before running.
- Page tab "E · Breach aftermath" in EN/ES: comparison cards, trust chart, feed replay with a time slider,
  statement with a copy button.

- The ranking sentence is written by code from the table; the AI may only explain what differed, and a
  sentence that ranks or uses a number not in the results is dropped. Answers within 15% of the customers of
  the best are marked "too close to call" (one AI run varies), with a seed field to run it again.
- 10 offline tests.

AI runs on the sample (ransomware, 40 agents, 4 answers, gpt-4o-mini): 249 calls, about 7 cents, 75 s each.
Customers who said they would leave, of 25: first run early 3, late 3, silence 7, denial 11; second run
late 5, early 9, silence 11, denial 12. Silence and denial lost the most both times; early vs late is
within the noise of one run, which is why the page now says so.
