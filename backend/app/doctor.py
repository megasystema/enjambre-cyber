"""
Setup check: is everything Enjambre needs in place?

Used by `npm run doctor` (python -m app.doctor --json) and by the start page (GET /api/setup/check).
Every check returns a plain-language result and, when something is wrong, one fix in English and Spanish.
Keys are never printed: only whether one is set, its length and its last 4 characters.

Levels: "ok", "warn" (some features will not work) and "fail" (nothing will work until fixed).
"""

import json
import os
import sys

from .config import Config, project_root_env

OPENAI_URL = "https://api.openai.com/v1"
PLACEHOLDERS = {"", "your-key", "your_api_key", "your-api-key", "sk-...", "changeme", "xxx"}


def _check(cid, level, title, detail, fix_en="", fix_es=""):
    return {"id": cid, "level": level, "title": title, "detail": detail, "fix_en": fix_en, "fix_es": fix_es}


def _mask(key):
    return f"set ({len(key)} characters)"


def _is_local(url):
    return any(h in (url or "") for h in ("localhost", "127.0.0.1", "0.0.0.0", "ollama:"))


def check_env_file():
    if os.path.exists(project_root_env):
        return _check("env", "ok", "Settings file", ".env found")
    return _check("env", "fail", "Settings file", ".env is missing",
                  "Run `npm run init`: it asks for your AI key and writes .env for you.",
                  "Ejecuta `npm run init`: te pide la clave de IA y crea el archivo .env.")


def check_key():
    key = (Config.LLM_API_KEY or "").strip()
    url = Config.LLM_BASE_URL or ""
    if key.lower() in PLACEHOLDERS:
        return _check("key", "fail", "AI key", "LLM_API_KEY is empty or still the example text",
                      "Run `npm run init` and paste your key when it asks (it is hidden as you type).",
                      "Ejecuta `npm run init` y pega tu clave cuando la pida (no se muestra al escribir).")
    if key.lower() == "ollama" and not _is_local(url):
        return _check("key", "fail", "AI key", f"LLM_API_KEY is 'ollama' but LLM_BASE_URL is {url}",
                      "Put your real key in LLM_API_KEY (or run `npm run init`).",
                      "Pon tu clave real en LLM_API_KEY (o ejecuta `npm run init`).")
    return _check("key", "ok", "AI key", f"LLM_API_KEY {_mask(key) if not _is_local(url) else 'set (local model)'}")


def check_model_live():
    """Ask the provider for its model list: proves the key works and the model exists, at no cost."""
    from openai import OpenAI
    import openai
    url, model = Config.LLM_BASE_URL, Config.LLM_MODEL_NAME
    try:
        client = OpenAI(api_key=Config.LLM_API_KEY or "none", base_url=url, timeout=20, max_retries=0)
        ids = [m.id for m in client.models.list()]
    except openai.AuthenticationError:
        return _check("live", "fail", "AI key works", f"{url} refused the key",
                      "The key is wrong or was deleted. Make a new one in your provider's dashboard "
                      "(OpenAI: platform.openai.com/api-keys) and run `npm run init` again.",
                      "La clave es incorrecta o fue borrada. Crea una nueva en el panel de tu proveedor "
                      "(OpenAI: platform.openai.com/api-keys) y ejecuta `npm run init` otra vez.")
    except openai.APIConnectionError:
        return _check("live", "fail", "AI key works", f"could not reach {url}",
                      "Check LLM_BASE_URL and your internet connection (for Ollama: is it running?).",
                      "Revisa LLM_BASE_URL y tu conexión a internet (para Ollama: ¿está abierto?).")
    except openai.NotFoundError:
        ids = None   # this provider has no model list: try one tiny request instead
    except Exception as e:  # noqa: BLE001 - shown to the user
        return _check("live", "warn", "AI key works", f"could not list models: {type(e).__name__}: {e}")
    if ids is not None:
        if model in ids or any(i.split(":")[0] == model for i in ids):
            return _check("live", "ok", "AI key works", f"key accepted; model {model} is available")
        hint = ", ".join(sorted(i for i in ids if "gpt-4o" in i or "chat" in i or "qwen" in i)[:5])
        return _check("live", "fail", "AI key works", f"key accepted, but there is no model named {model}",
                      f"Set LLM_MODEL_NAME to a model your provider has{' (for example ' + hint + ')' if hint else ''}.",
                      f"Pon en LLM_MODEL_NAME un modelo que tenga tu proveedor{' (por ejemplo ' + hint + ')' if hint else ''}.")
    try:
        client.chat.completions.create(model=model, messages=[{"role": "user", "content": "ok"}], max_tokens=1)
        return _check("live", "ok", "AI key works", f"key accepted; model {model} answered")
    except Exception as e:  # noqa: BLE001
        return explain_llm_error(e, "live")


def explain_llm_error(e, cid="live"):
    text = str(e)
    low = text.lower()
    if "insufficient_quota" in low or "exceeded your current quota" in low or "billing" in low:
        return _check(cid, "fail", "AI key works", "the key works but the account has no credit left",
                      "Add credit to your AI account (OpenAI: platform.openai.com/settings/organization/billing).",
                      "Agrega saldo a tu cuenta de IA (OpenAI: platform.openai.com/settings/organization/billing).")
    if "model" in low and ("not found" in low or "does not exist" in low):
        return _check(cid, "fail", "AI key works", f"there is no model named {Config.LLM_MODEL_NAME}",
                      "Set LLM_MODEL_NAME in .env to a model your provider offers.",
                      "Pon en LLM_MODEL_NAME (archivo .env) un modelo que ofrezca tu proveedor.")
    return _check(cid, "fail", "AI key works", f"{type(e).__name__}: {text[:200]}")


def check_neo4j():
    from neo4j import GraphDatabase
    from neo4j.exceptions import AuthError, ServiceUnavailable
    uri = Config.NEO4J_URI
    try:
        driver = GraphDatabase.driver(uri, auth=(Config.NEO4J_USER, Config.NEO4J_PASSWORD),
                                      connection_timeout=2, max_connection_lifetime=10)
        driver.verify_connectivity()
        driver.close()
        return _check("neo4j", "ok", "Neo4j (graph database)", f"connected to {uri}")
    except AuthError:
        return _check("neo4j", "warn", "Neo4j (graph database)", f"{uri} refused the user name or password",
                      "Make NEO4J_PASSWORD in .env match the Neo4j password (a new install from "
                      "`npm run neo4j:install` uses 'mirofish').",
                      "Haz que NEO4J_PASSWORD en .env sea la contraseña de Neo4j (una instalación nueva con "
                      "`npm run neo4j:install` usa 'mirofish').")
    except (ServiceUnavailable, OSError, ValueError) as e:
        home = os.environ.get("NEO4J_HOME")
        if home and os.path.isdir(os.path.join(os.path.dirname(project_root_env), home) if not os.path.isabs(home)
                                  else home):
            return _check("neo4j", "warn", "Neo4j (graph database)",
                          f"installed (NEO4J_HOME) but not running at {uri}. The sample company and all four "
                          "modes still work without it.",
                          "`npm run dev` starts it for you; if it was already running, give it a minute.",
                          "`npm run dev` lo inicia solo; si ya estaba en marcha, espera un minuto.")
        return _check("neo4j", "warn", "Neo4j (graph database)",
                      f"not reachable at {uri}. The sample company and all four modes still work; "
                      f"only building a graph from your own documents needs Neo4j. ({type(e).__name__})",
                      "Run `npm run neo4j:install` once (downloads Neo4j and Java into this folder, no Docker "
                      "needed); after that `npm run dev` starts it for you.",
                      "Ejecuta `npm run neo4j:install` una vez (descarga Neo4j y Java en esta carpeta, sin "
                      "Docker); después `npm run dev` lo inicia solo.")


def check_embeddings(live=False):
    prov, url, model = Config.EMBEDDING_PROVIDER, Config.EMBEDDING_BASE_URL, Config.EMBEDDING_MODEL
    title = "Embeddings (only for your own documents)"
    if prov not in ("ollama", "openai"):
        return _check("embed", "fail", title, f"EMBEDDING_PROVIDER is '{prov}'",
                      "Set EMBEDDING_PROVIDER=openai (uses your AI key) or ollama.",
                      "Pon EMBEDDING_PROVIDER=openai (usa tu clave de IA) u ollama.")
    if prov == "openai":
        if "api.openai.com" not in url and "deepseek" in (Config.LLM_BASE_URL or "") and url == Config.LLM_BASE_URL:
            return _check("embed", "warn", title, "DeepSeek has no embeddings service",
                          "For your own documents set EMBEDDING_PROVIDER=ollama, or add an OpenAI key in "
                          "EMBEDDING_API_KEY with EMBEDDING_BASE_URL=https://api.openai.com/v1.",
                          "Para tus propios documentos pon EMBEDDING_PROVIDER=ollama, o agrega una clave de "
                          "OpenAI en EMBEDDING_API_KEY con EMBEDDING_BASE_URL=https://api.openai.com/v1.")
        if not live:
            return _check("embed", "ok", title, f"{model} via {url} (uses the AI key)")
        try:
            from .storage.embedding_service import EmbeddingService
            vec = EmbeddingService().embed("setup check")
            if len(vec) != Config.EMBEDDING_DIMENSIONS:
                return _check("embed", "fail", title, f"vectors are {len(vec)} long, Neo4j needs "
                              f"{Config.EMBEDDING_DIMENSIONS}", "Set EMBEDDING_DIMENSIONS=768.",
                              "Pon EMBEDDING_DIMENSIONS=768.")
            return _check("embed", "ok", title, f"{model} answered ({len(vec)} numbers per text)")
        except Exception as e:  # noqa: BLE001
            return _check("embed", "warn", title, f"{type(e).__name__}: {str(e)[:200]}",
                          "Check EMBEDDING_MODEL / EMBEDDING_BASE_URL in .env.",
                          "Revisa EMBEDDING_MODEL / EMBEDDING_BASE_URL en .env.")
    import requests
    try:
        tags = requests.get(f"{url.rstrip('/')}/api/tags", timeout=4).json()
        names = [m.get("name", "") for m in tags.get("models", [])]
        if any(n.split(":")[0] == model.split(":")[0] for n in names):
            return _check("embed", "ok", title, f"Ollama has {model}")
        return _check("embed", "warn", title, f"Ollama is running but has no {model}",
                      f"Run `ollama pull {model}`, or set EMBEDDING_PROVIDER=openai to use your AI key.",
                      f"Ejecuta `ollama pull {model}`, o pon EMBEDDING_PROVIDER=openai para usar tu clave.")
    except Exception:  # noqa: BLE001
        return _check("embed", "warn", title, f"Ollama is not reachable at {url}",
                      "Easiest: set EMBEDDING_PROVIDER=openai in .env (uses your OpenAI key, costs a fraction "
                      "of a cent per document).",
                      "Lo más fácil: pon EMBEDDING_PROVIDER=openai en .env (usa tu clave de OpenAI, cuesta una "
                      "fracción de centavo por documento).")


def check_python():
    v = sys.version_info
    if v < (3, 11):
        return _check("python", "fail", "Python", f"{sys.version.split()[0]} (needs 3.11 or newer)",
                      "Run `npm run setup:all` again: it lets uv fetch a suitable Python.",
                      "Ejecuta `npm run setup:all` otra vez: uv descarga un Python adecuado.")
    return _check("python", "ok", "Python", sys.version.split()[0])


def run_checks(live=False):
    checks = [check_python(), check_env_file(), check_key()]
    key_ok = checks[-1]["level"] == "ok"
    if live and key_ok:
        checks.append(check_model_live())
    checks.append(check_neo4j())
    checks.append(check_embeddings(live=live and key_ok))
    worst = "fail" if any(c["level"] == "fail" for c in checks) else \
        "warn" if any(c["level"] == "warn" for c in checks) else "ok"
    return {"status": worst, "model": Config.LLM_MODEL_NAME, "base_url": Config.LLM_BASE_URL, "checks": checks}


if __name__ == "__main__":
    result = run_checks(live="--live" in sys.argv)
    if "--json" in sys.argv:
        print(json.dumps(result, ensure_ascii=False))
    else:
        for c in result["checks"]:
            print(f"[{c['level']:>4}] {c['title']}: {c['detail']}")
            if c["fix_en"]:
                print(f"       fix: {c['fix_en']}")
