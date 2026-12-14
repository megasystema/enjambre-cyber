# Security policy

Enjambre is a tool for security exercises, so we take problems in it seriously.

## Reporting a problem

Please **do not open a public issue** for a security problem. Use GitHub's private report instead:
the repository's **Security** tab → **Report a vulnerability**. We aim to answer within 7 days.

Useful to include: what an attacker could do, the steps to reproduce it (with the sample company if
possible), and the version or commit you tested.

Examples of what we want to hear about:

- a way to make the code review (mode B) read files outside the folders allowed in `CYBER_REVIEW_ROOTS`,
  open secret files such as `.env`, or show a secret value unmasked;
- a way to make any mode act on a real system (send a message, open a connection, run code);
- AI text that gets past the safety filters and produces working exploit code or commands;
- an API key showing up in logs, reports, `npm run doctor` output or the web page.

## Running it safely

- Enjambre is meant to run **on your own computer**. By default the web page and the backend listen only on
  `127.0.0.1`. Do not expose them to the internet: there is no login.
- Your AI key lives only in `.env`, which git ignores. Never paste it into an issue.
- Use Enjambre only on organisations and code you are responsible for, or have permission to assess.
