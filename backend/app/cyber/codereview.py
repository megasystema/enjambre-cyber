"""
Phase 7: mode B, code security review.

A panel reviews a local code folder READ-ONLY:
  1. a rule pass (no AI): known risky patterns, with a small "came from the request" tracker per file;
  2. three AI reviewers, each with its own focus (input handling, access control, secrets/crypto/config);
  3. a referee in code that keeps only findings whose quoted code really is on the line they name, and merges
     duplicates; then an AI skeptic that may dismiss false positives (shown in the report, not hidden).

Safety:
  - Files are only opened for reading; nothing is run, installed or changed.
  - Secret values are masked before anything is sent to the AI and in the report.
  - Findings describe the problem and the fix in words; text that looks like an attack payload is removed.
  - The API reads only folders under CYBER_REVIEW_ROOTS (default: the examples folder).
"""

import json
import os
import re
import uuid
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple

CODE_EXT = {".py", ".js", ".mjs", ".cjs", ".ts", ".tsx", ".jsx", ".vue", ".php", ".rb", ".go", ".java", ".cs",
            ".html", ".htm", ".jinja", ".j2", ".yml", ".yaml", ".toml", ".ini", ".cfg", ".conf", ".sh", ".ps1",
            ".sql", ".json"}
SECRET_FILES = re.compile(r"(^|[\\/])(\.env(\..+)?|.*\.pem|.*\.key|id_rsa|credentials\.json|secrets?\.(json|ya?ml))$",
                          re.I)
SKIP_DIRS = {".git", "node_modules", ".venv", "venv", "env", "__pycache__", "dist", "build", ".next", ".idea",
             ".vscode", "vendor", "site-packages", ".mypy_cache", ".pytest_cache", "coverage"}
MAX_FILE = 200_000
MAX_TOTAL = 2_000_000
MAX_FILES = 400
EST_PRICE_IN, EST_PRICE_OUT = 0.15, 0.60   # gpt-4o-mini, USD per million tokens (estimate only)
APPROVAL_ABOVE_USD = 0.05

SEVERITY_ORDER = {"critical": 0, "high": 1, "medium": 2, "low": 3, "info": 4}


# ------------------------------------------------------------------ reading
def allowed_roots() -> List[str]:
    env = os.environ.get("CYBER_REVIEW_ROOTS", "")
    roots = [r for r in re.split(r"[;\n]", env) if r.strip()]
    if not roots:
        here = os.path.dirname(os.path.abspath(__file__))
        roots = [os.path.normpath(os.path.join(here, "..", "..", "..", "examples"))]
    return [os.path.realpath(r.strip()) for r in roots]


def check_path(path: str) -> str:
    real = os.path.realpath(path)
    for root in allowed_roots():
        if real == root or real.startswith(root + os.sep):
            if not os.path.isdir(real):
                raise ValueError(f"Not a folder: {path}")
            return real
    raise PermissionError("This folder is not under CYBER_REVIEW_ROOTS; add it there (in .env) to allow reviewing it")


def collect(root: str) -> Dict[str, Any]:
    files, skipped, secret_files, total = {}, [], [], 0
    for d, dirs, names in os.walk(root):
        dirs[:] = sorted(x for x in dirs if x not in SKIP_DIRS and not x.startswith("."))
        for n in sorted(names):
            full = os.path.join(d, n)
            rel = os.path.relpath(full, root).replace("\\", "/")
            if os.path.islink(full):
                skipped.append((rel, "link"))
                continue
            if SECRET_FILES.search(rel):
                secret_files.append(rel)   # listed, never read
                continue
            if os.path.splitext(n)[1].lower() not in CODE_EXT:
                continue
            size = os.path.getsize(full)
            if size > MAX_FILE or (n.endswith(".json") and size > 20_000):
                skipped.append((rel, "too large"))
                continue
            if len(files) >= MAX_FILES or total + size > MAX_TOTAL:
                skipped.append((rel, "review limit reached"))
                continue
            try:
                with open(full, "r", encoding="utf-8") as f:   # read-only
                    text = f.read()
            except (UnicodeDecodeError, OSError):
                skipped.append((rel, "not text"))
                continue
            files[rel] = text
            total += size
    return {"root": root, "files": files, "skipped": skipped, "secret_files": secret_files, "bytes": total}


# ------------------------------------------------------------------ secrets
SECRET_NAME = r"(pass(word|wd)?|pwd|secret|api[_-]?key|token|private[_-]?key|access[_-]?key|client[_-]?secret|secret[_-]?key)"
SECRET_ASSIGN = re.compile(
    r"""(?P<name>[\w.\[\]"'-]*""" + SECRET_NAME + r"""[\w"'\]]*)\s*(?P<op>[:=]|=>)\s*(?P<q>["'])(?P<val>[^"'\n]{6,})(?P=q)""",
    re.I)
SECRET_TOKEN = re.compile(r"(AKIA[0-9A-Z]{16}|sk-[A-Za-z0-9_-]{20,}|ghp_[A-Za-z0-9]{30,}|xox[abp]-[A-Za-z0-9-]{10,}|"
                          r"-----BEGIN [A-Z ]*PRIVATE KEY-----)")
PLACEHOLDER = re.compile(r"^(changeme|change-me|example|your[_-]|xxx|\*+|<|\$\{|%\(|os\.environ|getenv)", re.I)


def mask(v: str) -> str:
    return (v[:2] + "…" + f"({len(v)} chars)") if len(v) > 4 else "…"


def redact(text: str) -> str:
    def sub(m):
        if PLACEHOLDER.search(m.group("val")):
            return m.group(0)
        return m.group(0).replace(m.group("val"), "<secret removed>")
    text = SECRET_ASSIGN.sub(sub, text)
    return SECRET_TOKEN.sub("<secret removed>", text)


# ------------------------------------------------------------------ rule pass
SOURCES = re.compile(r"request\.(args|form|values|json|get_json|files|cookies|headers|data)|\$_(GET|POST|REQUEST|COOKIE)|"
                     r"req\.(query|body|params|cookies|headers)|params\[|input\(")
ASSIGN = re.compile(r"^\s*(?:const |let |var |\$)?([A-Za-z_]\w*)\s*=\s*(.+)$")
SQL_WORD = re.compile(r"\b(SELECT|INSERT|UPDATE|DELETE|WHERE)\b", re.I)
FORMATTED = re.compile(r"""(\bf["'])|(["']\s*\+)|(\+\s*\w)|(%\s*\(?\w)|(\.format\()|(\$\{)""")

CWE_NAMES = {
    "CWE-89": "SQL injection", "CWE-79": "Cross-site scripting / template injection", "CWE-22": "Path traversal",
    "CWE-78": "OS command injection", "CWE-94": "Code injection", "CWE-918": "Server-side request forgery",
    "CWE-601": "Open redirect", "CWE-502": "Unsafe deserialization", "CWE-798": "Hard-coded secret",
    "CWE-328": "Weak password hash", "CWE-338": "Predictable random values for secrets",
    "CWE-489": "Debug mode left on", "CWE-295": "TLS certificate checks turned off",
    "CWE-862": "Missing authorization check", "CWE-942": "CORS open to any site", "CWE-1336": "Template injection",
    "CWE-352": "Cross-site request forgery", "CWE-200": "Information exposure", "CWE-312": "Secret stored in clear text",
}


def _f(file, line, cwe, severity, title, why, fix, evidence, by="rules"):
    return {"file": file, "line": line, "cwe": cwe, "severity": severity, "title": title, "why": why, "fix": fix,
            "evidence": evidence.strip()[:200], "found_by": [by]}


def rule_pass(files: Dict[str, str]) -> List[Dict[str, Any]]:
    out = []
    for path, text in files.items():
        lines = text.splitlines()
        ext = os.path.splitext(path)[1].lower()
        # values that came from the request, tracked top to bottom within each function
        tainted_at: List[set] = []
        tainted: set = set()
        for ln in lines:
            if re.match(r"\s*(async\s+)?(def|function)\s|\s*(public|private|protected)?\s*function\s", ln):
                tainted = set()
            m = ASSIGN.match(ln)
            if m and (SOURCES.search(m.group(2)) or any(re.search(rf"\b{re.escape(t)}\b", m.group(2)) for t in tainted)):
                tainted = tainted | {m.group(1)}
            tainted_at.append(tainted)
        cur = {"T": None}

        def uses_input(s):
            T = cur["T"]
            return bool(SOURCES.search(s) or (T and re.search(T, s)))
        login_deco = re.search(r"@(\w*login_required|\w*auth\w*_required|requires?_auth\w*|jwt_required)", text)
        for i, ln in enumerate(lines, 1):
            s = ln.strip()
            if s.startswith(("#", "//")):
                continue
            t = tainted_at[i - 1]
            cur["T"] = (r"\b(" + "|".join(map(re.escape, sorted(t))) + r")\b") if t else None
            # injection sinks
            if re.search(r"\.(execute|executemany|query|raw|exec)\s*\(", s) and SQL_WORD.search(s) and FORMATTED.search(s) \
                    and uses_input(s + " " + " ".join(lines[max(0, i - 4):i])):
                out.append(_f(path, i, "CWE-89", "high", "SQL built from user input",
                              "The query text is put together from request data, so the input can change the query.",
                              "Use parameterised queries (placeholders) and pass the values separately.", s))
            if re.search(r"render_template_string\s*\(", s) and (FORMATTED.search(s) or uses_input(s)):
                out.append(_f(path, i, "CWE-79", "high", "User input inside a template string",
                              "Request data becomes part of the template, so it can inject markup or template code.",
                              "Render a fixed template file and pass the values as variables (auto-escaped).", s))
            if ext not in (".py", ".json", ".yml", ".yaml", ".toml", ".ini", ".cfg") and \
                    re.search(r"(innerHTML|outerHTML)\s*=[^=]|dangerouslySetInnerHTML|\|\s*safe\b|v-html=|echo\s+\$_(GET|POST|REQUEST)", s):
                out.append(_f(path, i, "CWE-79", "medium", "Unescaped output",
                              "Text is written into the page without escaping.",
                              "Escape output or use the framework's safe rendering.", s))
            if re.search(r"(send_file|send_from_directory|open|readFile\w*|createReadStream|fopen|file_get_contents)\s*\(", s) \
                    and uses_input(s) and "send_from_directory" not in s:
                out.append(_f(path, i, "CWE-22", "high", "File path from user input",
                              "A file name from the request is joined to a folder, so it can point outside that folder.",
                              "Use send_from_directory / a safe join, or look files up by id in an allow-list.", s))
            if re.search(r"(os\.system|os\.popen|subprocess\.\w+\(.*shell\s*=\s*True|child_process\.exec\(|shell_exec|`)", s) \
                    and uses_input(s):
                out.append(_f(path, i, "CWE-78", "critical", "Shell command built from user input",
                              "Request data reaches a shell command.", "Pass arguments as a list without a shell, "
                              "and allow-list the values.", s))
            if re.search(r"\b(eval|exec)\s*\(", s) and uses_input(s):
                out.append(_f(path, i, "CWE-94", "critical", "User input evaluated as code",
                              "Request data reaches eval/exec.", "Never evaluate input; parse it explicitly.", s))
            if re.search(r"requests\.(get|post|put|request)\s*\(|urlopen\s*\(|fetch\s*\(|axios\.\w+\(", s) and uses_input(s):
                out.append(_f(path, i, "CWE-918", "medium", "Server fetches a URL from user input",
                              "The server makes requests to an address the user chooses.",
                              "Allow-list the destinations.", s))
            if re.search(r"\bredirect\s*\(", s) and uses_input(s):
                out.append(_f(path, i, "CWE-601", "low", "Redirect to an address from user input",
                              "Users can be sent to any site from a link that looks like yours.",
                              "Redirect only to known paths.", s))
            if re.search(r"pickle\.loads?\(|yaml\.load\((?!.*Loader\s*=\s*yaml\.SafeLoader)|unserialize\(|marshal\.loads", s):
                out.append(_f(path, i, "CWE-502", "high", "Unsafe deserialization",
                              "Loading untrusted data with this function can run code.",
                              "Use a safe format (JSON) or yaml.safe_load.", s))
            # secrets, crypto, config
            m = SECRET_ASSIGN.search(ln)
            if m and not PLACEHOLDER.search(m.group("val")) and len(re.findall(r"\s", m.group("val"))) < 2:
                out.append(_f(path, i, "CWE-798", "high", "Secret written in the code",
                              f"A value that looks like a secret is in the source ({mask(m.group('val'))}). Anyone "
                              "with the code has it, and it cannot be changed without a release.",
                              "Load it from an environment variable or a secrets store, and change it.",
                              redact(s)))
            elif SECRET_TOKEN.search(ln):
                out.append(_f(path, i, "CWE-798", "critical", "Key or token written in the code",
                              "A real-looking key or token is in the source.", "Remove it, revoke it and load it from "
                              "a secrets store.", redact(s)))
            if re.search(r"\b(md5|sha1)\s*\(|['\"](md5|sha1)['\"]", s, re.I) and re.search(r"pass", " ".join(lines[max(0, i - 3):i + 1]), re.I):
                out.append(_f(path, i, "CWE-328", "high", "Passwords hashed with a fast, unsalted hash",
                              "MD5/SHA-1 can be cracked quickly once the password table leaks.",
                              "Use a password hash (bcrypt, scrypt, argon2, or werkzeug's generate_password_hash).", s))
            if re.search(r"\brandom\.(choice|choices|randint|random|randrange|sample)\b|Math\.random\(\)", s) and \
                    re.search(r"token|secret|password|reset|code|otp|nonce|session|key",
                              " ".join(lines[max(0, i - 3):i + 1]), re.I):
                out.append(_f(path, i, "CWE-338", "medium", "Predictable random value used for a secret",
                              "This random generator is predictable; tokens made with it can be guessed.",
                              "Use the secrets module (or crypto.randomBytes).", s))
            if re.search(r"debug\s*=\s*True|DEBUG\s*=\s*True|app\.debug\s*=\s*True", s):
                out.append(_f(path, i, "CWE-489", "medium" if "0.0.0.0" not in s else "high", "Debug mode on",
                              "Debug mode shows internal details and, in Flask, an interactive console on errors"
                              + (", and the app listens on every network interface" if "0.0.0.0" in s else "") + ".",
                              "Turn debug off outside development; take it from configuration.", s))
            if re.search(r"verify\s*=\s*False|rejectUnauthorized\s*:\s*false|CURLOPT_SSL_VERIFYPEER\s*,\s*(0|false)", s):
                out.append(_f(path, i, "CWE-295", "medium", "Certificate checks turned off",
                              "Connections can be intercepted.", "Keep certificate verification on.", s))
            if re.search(r"Access-Control-Allow-Origin['\"]?\s*[:,]\s*['\"]\*|CORS\([^)]*origins\s*=\s*['\"]\*", s):
                out.append(_f(path, i, "CWE-942", "low", "CORS open to any site",
                              "Any website can call this API from a visitor's browser.", "List the allowed origins.", s))
            # routes that look private but have no login check, in a project that does use one
            r = re.search(r"""@\w+\.(route|get|post|put|delete)\(\s*["']([^"']+)""", s)
            if r and login_deco and re.search(r"admin|manage|dashboard|internal|staff|orders?|users?|account", r.group(2)):
                deco = []
                j = i  # 1-based index of the route line; collect decorators until the def
                while j < len(lines) and lines[j].lstrip().startswith("@"):
                    deco.append(lines[j].strip())
                    j += 1
                if not any(re.search(r"login_required|auth\w*_required|requires?_auth|jwt_required", d) for d in deco):
                    k = j + 1
                    out.append(_f(path, k, "CWE-862", "high", "Private page without a login check",
                                  f"The route {r.group(2)} looks private, but unlike other routes here it has no "
                                  "login check, so anyone can open it.",
                                  "Add the same login (and role) check the other private routes use.",
                                  lines[k - 1] if k - 1 < len(lines) else s))
    return out


# ------------------------------------------------------------------ AI panel
REVIEWERS = {
    "input": "input handling: SQL/command/code injection, cross-site scripting, template injection, path traversal, "
             "server-side request forgery, unsafe deserialization, file uploads",
    "access": "authentication and authorization: missing login or role checks, insecure direct object references, "
              "session handling, CSRF, password reset flows, account enumeration",
    "secrets": "secrets, cryptography and configuration: hard-coded secrets, weak password hashing, predictable "
               "randomness, debug settings, TLS, CORS, logging of sensitive data, risky defaults",
}
PAYLOAD = re.compile(r"(\bOR\s+['\"]?1['\"]?\s*=\s*['\"]?1|UNION\s+SELECT|<script|javascript:|\.\./\.\./|;\s*(rm|cat|curl|wget)\s|"
                     r"\{\{\s*[\w.]*__|\bDROP\s+TABLE)", re.I)


def numbered(text: str) -> str:
    return "\n".join(f"{i:4d}| {l}" for i, l in enumerate(redact(text).splitlines(), 1))


def chunks(files: Dict[str, str], limit_chars: int = 40_000) -> List[Dict[str, str]]:
    out, cur, size = [], {}, 0
    for p, t in files.items():
        if cur and size + len(t) > limit_chars:
            out.append(cur)
            cur, size = {}, 0
        cur[p] = t
        size += len(t)
    if cur:
        out.append(cur)
    return out


def estimate_cost(files: Dict[str, str]) -> Dict[str, Any]:
    chars = sum(len(t) for t in files.values())
    tin = int(chars / 3.5 * (len(REVIEWERS) + 0.5)) + 3000 * (len(REVIEWERS) + 1)
    tout = 1500 * (len(REVIEWERS) + 1) * max(1, len(chunks(files)))
    usd = tin / 1e6 * EST_PRICE_IN + tout / 1e6 * EST_PRICE_OUT
    return {"files": len(files), "characters": chars, "max_tokens": tin + tout,
            "max_usd_at_gpt_4o_mini_prices": round(usd, 3), "needs_approval": usd > APPROVAL_ABOVE_USD}


def ask_reviewer(llm, focus_id: str, part: Dict[str, str], known: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    system = ("You are one reviewer on a code SECURITY REVIEW panel. Your focus: " + REVIEWERS[focus_id] + ". "
              "Report only real, specific problems in the code shown, with the exact line number from the left "
              "margin and the exact code text of that line as evidence. Do not repeat the problems already found. "
              "Describe why it is a problem and how to fix it in words; never write attack payloads or exploit "
              "steps. Answer JSON: {\"findings\": [{\"file\": \"...\", \"line\": 0, \"cwe\": \"CWE-...\", "
              "\"severity\": \"critical|high|medium|low\", \"title\": \"...\", \"evidence\": \"exact code\", "
              "\"why\": \"...\", \"fix\": \"...\"}]}. Return an empty list if you find nothing in your focus.")
    body = {"already_found": [{"file": f["file"], "line": f["line"], "cwe": f["cwe"]} for f in known
                              if f["file"] in part],
            "files": {p: numbered(t) for p, t in part.items()}}
    data = llm.chat_json(messages=[{"role": "system", "content": system},
                                   {"role": "user", "content": json.dumps(body, ensure_ascii=False)}],
                         temperature=0.1, max_tokens=1800)
    out = []
    for f in (data.get("findings") or [])[:40]:
        try:
            cwe = "CWE-" + re.sub(r"\D", "", str(f.get("cwe", ""))) if re.search(r"\d", str(f.get("cwe", ""))) else "CWE-?"
            sev = str(f.get("severity", "medium")).lower()
            out.append(_f(str(f["file"]), int(f["line"]), cwe, sev if sev in SEVERITY_ORDER else "medium",
                          str(f.get("title", ""))[:120], str(f.get("why", ""))[:500], str(f.get("fix", ""))[:400],
                          str(f.get("evidence", "")), by=f"{focus_id} reviewer"))
        except (KeyError, TypeError, ValueError):
            continue
    return out


def _norm(s: str) -> str:
    return re.sub(r"\s+", "", s).lower()


def referee(findings: List[Dict[str, Any]], files: Dict[str, str]) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    """Keep findings whose evidence is really on (or within 2 lines of) the named line; merge duplicates."""
    kept, rejected = [], []
    for f in findings:
        lines = files.get(f["file"], "").splitlines()
        ev = _norm(redact(f["evidence"]).replace("<secret removed>", ""))
        hit = None
        for d in (0, -1, 1, -2, 2):
            k = f["line"] + d
            if 1 <= k <= len(lines):
                line = _norm(redact(lines[k - 1]).replace("<secret removed>", ""))
                if ev and line and (ev in line or (len(line) > 8 and line in ev)):
                    hit = k
                    break
        if hit is None:
            rejected.append({**f, "reason": "quoted code is not on that line"})
            continue
        f["line"] = hit
        src = lines[hit - 1]
        if f["cwe"] in ("CWE-89", "CWE-564") and "rules" not in f["found_by"] and \
                re.search(r"\.(execute|executemany|query|raw)\s*\(\s*[rbu]?[\"']", src) and not FORMATTED.search(src):
            # the query is a fixed string literal (values, if any, passed separately): nothing to inject into
            rejected.append({**f, "reason": "the query on that line is a fixed text with no user input in it"})
            continue
        for t in ("why", "fix", "title"):
            if PAYLOAD.search(f[t]):
                f[t] = PAYLOAD.sub("[removed]", f[t])
        kept.append(f)
    merged: List[Dict[str, Any]] = []
    for f in sorted(kept, key=lambda f: (f["file"], f["line"], f["found_by"][0] != "rules")):
        same = next((m for m in merged if m["file"] == f["file"] and abs(m["line"] - f["line"]) <= 1 and
                     (m["cwe"] == f["cwe"] or _family(m["cwe"]) == _family(f["cwe"]))), None)
        if same:
            for b in f["found_by"]:
                if b not in same["found_by"]:
                    same["found_by"].append(b)
            if SEVERITY_ORDER[f["severity"]] < SEVERITY_ORDER[same["severity"]]:
                same["severity"] = f["severity"]
        else:
            merged.append(f)
    for m in merged:
        m["confidence"] = "high" if len(m["found_by"]) >= 2 else "medium"
    return merged, rejected


FAMILIES = [{"CWE-79", "CWE-1336", "CWE-94", "CWE-80"}, {"CWE-798", "CWE-259", "CWE-321", "CWE-312", "CWE-256", "CWE-260", "CWE-547"},
            {"CWE-328", "CWE-327", "CWE-916", "CWE-759", "CWE-760"}, {"CWE-862", "CWE-306", "CWE-285", "CWE-639", "CWE-284"},
            {"CWE-22", "CWE-23", "CWE-73"}, {"CWE-338", "CWE-330", "CWE-331", "CWE-335", "CWE-336", "CWE-337", "CWE-340"}, {"CWE-489", "CWE-215", "CWE-11"}]


def _family(cwe: str) -> str:
    for i, fam in enumerate(FAMILIES):
        if cwe in fam:
            return f"fam{i}"
    return cwe


def skeptic(llm, findings: List[Dict[str, Any]], files: Dict[str, str]) -> List[Dict[str, Any]]:
    """Ask a skeptical AI referee about AI-only findings; it may dismiss them, with a reason."""
    ai_only = [f for f in findings if f["found_by"] == [f["found_by"][0]] and f["found_by"][0] != "rules"]
    if not ai_only:
        return []
    items = []
    for i, f in enumerate(ai_only):
        lines = files[f["file"]].splitlines()
        ctx = "\n".join(f"{k:4d}| {redact(lines[k - 1])}" for k in range(max(1, f["line"] - 6),
                                                                          min(len(lines), f["line"] + 6) + 1))
        items.append({"id": i, "file": f["file"], "line": f["line"], "claim": f["title"] + ": " + f["why"],
                      "code": ctx})
    data = llm.chat_json(messages=[
        {"role": "system", "content": "You are the skeptical referee of a code security review panel. For each "
                                      "claim, decide from the code shown whether it is a real security problem. "
                                      "Dismiss only claims that are clearly wrong (safe code, wrong line, pure style). "
                                      'Answer JSON: {"verdicts": [{"id": 0, "keep": true, "reason": "..."}]}'},
        {"role": "user", "content": json.dumps(items, ensure_ascii=False)}], temperature=0.0, max_tokens=1500)
    dismissed = []
    for v in data.get("verdicts") or []:
        try:
            f = ai_only[int(v["id"])]
        except (KeyError, ValueError, IndexError, TypeError):
            continue
        if v.get("keep") is False:
            f["dismissed"] = str(v.get("reason", ""))[:300]
            dismissed.append(f)
    for f in dismissed:
        findings.remove(f)
    return dismissed


# ------------------------------------------------------------------ run + report
def review(path: str, llm=None, enforce_roots: bool = True) -> Dict[str, Any]:
    root = check_path(path) if enforce_roots else os.path.realpath(path)
    c = collect(root)
    files = c["files"]
    found = rule_pass(files)
    calls = 0
    if llm is not None:
        for part in chunks(files):
            for focus in REVIEWERS:
                try:
                    found += ask_reviewer(llm, focus, part, found)
                except Exception:
                    pass
                calls += 1
    findings, rejected = referee(found, files)
    dismissed = []
    if llm is not None:
        try:
            dismissed = skeptic(llm, findings, files)
            calls += 1
        except Exception:
            dismissed = []
    for s in c["secret_files"]:
        findings.append({"file": s, "line": 0, "cwe": "CWE-312", "severity": "medium",
                         "title": "Secrets file inside the code folder",
                         "why": "This kind of file usually holds passwords or keys. It was not opened; check that it "
                                "is not committed or shipped.",
                         "fix": "Keep it out of version control (.gitignore) and out of deployments.",
                         "evidence": "", "found_by": ["rules"], "confidence": "medium"})
    findings.sort(key=lambda f: (SEVERITY_ORDER[f["severity"]], f["file"], f["line"]))
    for i, f in enumerate(findings, 1):
        f["id"] = i
    return {"review_id": "rev_" + uuid.uuid4().hex[:10], "created_at": datetime.now().isoformat(),
            "root": root, "name": os.path.basename(root), "files_reviewed": sorted(files),
            "skipped": c["skipped"], "secret_files": c["secret_files"], "used_ai": llm is not None,
            "ai_calls": calls, "findings": findings, "rejected_by_referee": rejected, "dismissed": dismissed}


def _cwe_link(cwe: str) -> str:
    n = re.sub(r"\D", "", cwe)
    return f"[{cwe}](https://cwe.mitre.org/data/definitions/{n}.html)" if n else cwe


def markdown(r: Dict[str, Any]) -> str:
    fs = r["findings"]
    by = {s: sum(1 for f in fs if f["severity"] == s) for s in SEVERITY_ORDER}
    L = [f"# Code security review: {r['name']}", "",
         "> Read-only review. Nothing was run or changed. Findings are leads to check, not proof; secret values "
         "are masked.", "",
         f"**{len(fs)} findings**: " + ", ".join(f"{n} {s}" for s, n in by.items() if n) +
         f". {len(r['files_reviewed'])} files reviewed" +
         (" by the rule pass and three AI reviewers, checked by a referee." if r["used_ai"] else " by the rule pass."),
         "", "| # | Severity | Where | Problem | CWE | Found by | Confidence |", "|---|---|---|---|---|---|---|"]
    for f in fs:
        where = f"`{f['file']}:{f['line']}`" if f["line"] else f"`{f['file']}`"
        L.append(f"| {f['id']} | {f['severity']} | {where} | {f['title']} | {_cwe_link(f['cwe'])} | "
                 f"{', '.join(f['found_by'])} | {f['confidence']} |")
    L += ["", "## Details", ""]
    for f in fs:
        L += [f"### {f['id']}. {f['title']} ({f['severity']})", "",
              f"`{f['file']}" + (f":{f['line']}`" if f["line"] else "`") + " · " + _cwe_link(f["cwe"]) +
              (f" ({CWE_NAMES[f['cwe']]})" if f["cwe"] in CWE_NAMES else ""), ""]
        if f["evidence"]:
            L += ["```", f["evidence"], "```", ""]
        L += [f"**Why:** {f['why']}", "", f"**Fix:** {f['fix']}", ""]
    if r["dismissed"]:
        L += ["## Dismissed by the referee", "", "AI findings the skeptical referee judged to be wrong:", ""]
        L += [f"- `{f['file']}:{f['line']}` {f['title']} — {f['dismissed']}" for f in r["dismissed"]] + [""]
    if r["rejected_by_referee"]:
        L += [f"{len(r['rejected_by_referee'])} AI findings were dropped because the code they quoted is not on the "
              "line they named.", ""]
    L += ["## Scope", "", "Files reviewed: " + ", ".join(f"`{p}`" for p in r["files_reviewed"]) + "."]
    if r["skipped"]:
        L += ["", "Skipped: " + ", ".join(f"`{p}` ({why})" for p, why in r["skipped"][:30]) + "."]
    L += ["", "## Method and safety", "",
          "- Rule pass: known risky patterns, with a per-file tracker of values that come from the request.",
          "- AI panel: three reviewers (input handling; access control; secrets, crypto and configuration), each "
          "given the numbered code with secrets masked.",
          "- Referee: a finding is kept only if the code it quotes is on the line it names; duplicates are merged; "
          "findings by two or more panel members get high confidence; a skeptical AI referee may dismiss AI-only "
          "findings, and those are listed above.",
          "- Files are only read. Descriptions avoid attack payloads; fixes are described in words.", ""]
    return "\n".join(L)


def save(r: Dict[str, Any], out_dir: str) -> str:
    os.makedirs(out_dir, exist_ok=True)
    r["markdown"] = markdown(r)
    with open(os.path.join(out_dir, r["review_id"] + ".json"), "w", encoding="utf-8") as f:
        json.dump(r, f, ensure_ascii=False, indent=1)
    return r["markdown"]
