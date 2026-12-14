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
