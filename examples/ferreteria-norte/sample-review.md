# Code security review: sample-webshop

> Read-only review. Nothing was run or changed. Findings are leads to check, not proof; secret values are masked.

**9 findings**: 8 high, 1 medium. 7 files reviewed by the rule pass and three AI reviewers, checked by a referee.

| # | Severity | Where | Problem | CWE | Found by | Confidence |
|---|---|---|---|---|---|---|
| 1 | high | `admin.py:17` | Private page without a login check | [CWE-862](https://cwe.mitre.org/data/definitions/862.html) | rules | medium |
| 2 | high | `app.py:9` | Secret written in the code | [CWE-798](https://cwe.mitre.org/data/definitions/798.html) | rules, secrets reviewer | high |
| 3 | high | `app.py:18` | Debug mode on | [CWE-489](https://cwe.mitre.org/data/definitions/489.html) | rules | medium |
| 4 | high | `auth.py:13` | Secret written in the code | [CWE-798](https://cwe.mitre.org/data/definitions/798.html) | rules | medium |
| 5 | high | `auth.py:17` | Passwords hashed with a fast, unsalted hash | [CWE-328](https://cwe.mitre.org/data/definitions/328.html) | rules, secrets reviewer | high |
| 6 | high | `invoices.py:15` | File path from user input | [CWE-22](https://cwe.mitre.org/data/definitions/22.html) | rules, input reviewer | high |
| 7 | high | `quotes.py:11` | SQL built from user input | [CWE-89](https://cwe.mitre.org/data/definitions/89.html) | rules, input reviewer | high |
| 8 | high | `quotes.py:13` | User input inside a template string | [CWE-79](https://cwe.mitre.org/data/definitions/79.html) | rules | medium |
| 9 | medium | `auth.py:21` | Predictable random value used for a secret | [CWE-338](https://cwe.mitre.org/data/definitions/338.html) | rules, secrets reviewer | high |

## Details

### 1. Private page without a login check (high)

`admin.py:17` · [CWE-862](https://cwe.mitre.org/data/definitions/862.html) (Missing authorization check)

```
def order_detail(order_id):
```

**Why:** The route /admin/orders/<int:order_id> looks private, but unlike other routes here it has no login check, so anyone can open it.

**Fix:** Add the same login (and role) check the other private routes use.

### 2. Secret written in the code (high)

`app.py:9` · [CWE-798](https://cwe.mitre.org/data/definitions/798.html) (Hard-coded secret)

```
app.config["SECRET_KEY"] = "<secret removed>"
```

**Why:** A value that looks like a secret is in the source (fe…(21 chars)). Anyone with the code has it, and it cannot be changed without a release.

**Fix:** Load it from an environment variable or a secrets store, and change it.

### 3. Debug mode on (high)

`app.py:18` · [CWE-489](https://cwe.mitre.org/data/definitions/489.html) (Debug mode left on)

```
app.run(host="0.0.0.0", port=8080, debug=True)
```

**Why:** Debug mode shows internal details and, in Flask, an interactive console on errors, and the app listens on every network interface.

**Fix:** Turn debug off outside development; take it from configuration.

### 4. Secret written in the code (high)

`auth.py:13` · [CWE-798](https://cwe.mitre.org/data/definitions/798.html) (Hard-coded secret)

```
ADMIN_PASSWORD = "<secret removed>"
```

**Why:** A value that looks like a secret is in the source (No…(10 chars)). Anyone with the code has it, and it cannot be changed without a release.

**Fix:** Load it from an environment variable or a secrets store, and change it.

### 5. Passwords hashed with a fast, unsalted hash (high)

`auth.py:17` · [CWE-328](https://cwe.mitre.org/data/definitions/328.html) (Weak password hash)

```
return hashlib.md5(password.encode()).hexdigest()
```

**Why:** MD5/SHA-1 can be cracked quickly once the password table leaks.

**Fix:** Use a password hash (bcrypt, scrypt, argon2, or werkzeug's generate_password_hash).

### 6. File path from user input (high)

`invoices.py:15` · [CWE-22](https://cwe.mitre.org/data/definitions/22.html) (Path traversal)

```
return send_file(os.path.join(INVOICE_DIR, name))
```

**Why:** A file name from the request is joined to a folder, so it can point outside that folder.

**Fix:** Use send_from_directory / a safe join, or look files up by id in an allow-list.

### 7. SQL built from user input (high)

`quotes.py:11` · [CWE-89](https://cwe.mitre.org/data/definitions/89.html) (SQL injection)

```
rows = get_db().execute(f"SELECT name, price FROM products WHERE name LIKE '%{term}%'").fetchall()
```

**Why:** The query text is put together from request data, so the input can change the query.

**Fix:** Use parameterised queries (placeholders) and pass the values separately.

### 8. User input inside a template string (high)

`quotes.py:13` · [CWE-79](https://cwe.mitre.org/data/definitions/79.html) (Cross-site scripting / template injection)

```
return render_template_string("<h1>Results for " + term + "</h1><ul>" + items + "</ul>")
```

**Why:** Request data becomes part of the template, so it can inject markup or template code.

**Fix:** Render a fixed template file and pass the values as variables (auto-escaped).

### 9. Predictable random value used for a secret (medium)

`auth.py:21` · [CWE-338](https://cwe.mitre.org/data/definitions/338.html) (Predictable random values for secrets)

```
return "".join(random.choice(string.ascii_letters + string.digits) for _ in range(12))
```

**Why:** This random generator is predictable; tokens made with it can be guessed.

**Fix:** Use the secrets module (or crypto.randomBytes).

## Scope

Files reviewed: `admin.py`, `app.py`, `auth.py`, `db.py`, `invoices.py`, `quotes.py`, `templates/base.html`.

## Method and safety

- Rule pass: known risky patterns, with a per-file tracker of values that come from the request.
- AI panel: three reviewers (input handling; access control; secrets, crypto and configuration), each given the numbered code with secrets masked.
- Referee: a finding is kept only if the code it quotes is on the line it names; duplicates are merged; findings by two or more panel members get high confidence; a skeptical AI referee may dismiss AI-only findings, and those are listed above.
- Files are only read. Descriptions avoid attack payloads; fixes are described in words.
