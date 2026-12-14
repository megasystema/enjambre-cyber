# Contributing to Enjambre

Thank you for helping. Pull requests in English or Spanish are welcome.

## Getting started

```bash
npm run setup:all      # installs everything
npm run init           # asks for your AI key, writes .env
npm run doctor         # checks the setup
npm run dev            # http://localhost:3000
npm test               # offline tests: no AI calls, no Neo4j, no cost
```

If any of these steps confused you, that is a bug too: please open an issue. A painless first run is one
of the project's goals.

## The safety rules are not negotiable

Pull requests that weaken these will not be merged:

1. **Simulation only.** Nothing may scan, attack, send to or run against a real system.
2. **Technique level only.** Attacks are described as MITRE ATT&CK techniques, never as working exploit code,
   payloads or commands. AI output is filtered for this; do not loosen the filters.
3. **Phishing examples are for training.** Marked SIMULATION, made-up names, `.invalid` domains, links removed.
4. **The code review is read-only.** Only allowed folders, never secret files, secret values masked, nothing run.
5. **Numbers are checked.** AI-written report text is kept only if its numbers come from the simulation.

## Good to know

- The sample company in `examples/ferreteria-norte/` is made up. Do not add real organisations, real people
  or real personal data to the repository, and do not add real working credentials, even expired ones.
- Keep the rule-based ("rules") brain deterministic: same world, roster and seed must give the same run
  (`npm test` checks this).
- New page text goes in `frontend/src/i18n.js` in both English and Spanish.
- Keep user-facing messages plain: say what happened and the one thing to do about it.
- Internal names still say `mirofish` (package names, the default Neo4j password, log names); see `NOTICE.md`.

## License

By contributing you agree that your contribution is licensed under the AGPL-3.0, like the rest of the project.
