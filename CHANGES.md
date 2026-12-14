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
