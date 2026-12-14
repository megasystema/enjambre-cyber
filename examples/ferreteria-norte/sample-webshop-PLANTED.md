# Planted problems in sample-webshop (answer key for the mode B test)

> FICTIONAL. Kept outside `sample-webshop/` so the reviewers cannot read it.

| # | File | Line | Problem | CWE |
|---|---|---|---|---|
| 1 | quotes.py | 11 | SQL built from the search text (SQL injection) | CWE-89 |
| 2 | quotes.py | 13 | Search text put into a template string (cross-site scripting / template injection) | CWE-79 |
| 3 | invoices.py | 15 | File name from the request joined to a folder (path traversal) | CWE-22 |
| 4 | admin.py | 17 | Order details with no login check (missing authorization) | CWE-862 |
| 5 | auth.py | 12-13 | Admin password written in the code | CWE-798 |
| 6 | auth.py | 17 | Passwords hashed with MD5, no salt | CWE-328 |
| 7 | auth.py | 21 | Reset tokens from `random` (predictable) | CWE-338 |
| 8 | app.py | 9 | Secret key written in the code | CWE-798 |
| 9 | app.py | 18 | Debug mode on, listening on every network interface | CWE-489 |

Safe on purpose (should not be reported): `db.get_product` and `quotes.quote` use parameterised queries.
