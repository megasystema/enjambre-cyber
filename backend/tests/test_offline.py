"""Offline checks of the cyber engine and the setup check: no AI calls, no Neo4j, no cost."""
import json
import os

from app.cyber.agents import build_roster
from app.cyber.batch import run_batch
from app.cyber.world import build_world

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SAMPLE = os.path.join(ROOT, "examples", "ferreteria-norte", "sample-graph.json")


def _sample():
    with open(SAMPLE, encoding="utf-8") as f:
        world = build_world(json.load(f))
    return world, build_roster(world, seed=1)


def test_sample_world_has_targets_and_entry_points():
    world, roster = _sample()
    assert world["entities"]
    assert world["crown_jewels"] and world["entry_points"]
    assert roster["red"] and roster["blue"]


def test_batch_is_repeatable_with_rule_brain():
    world, roster = _sample()
    a = run_batch(world, roster, runs=5, seed=7, max_rounds=8)
    b = run_batch(world, roster, runs=5, seed=7, max_rounds=8)
    strip = lambda r: json.dumps(r, sort_keys=True, default=str)  # noqa: E731
    assert strip(a) == strip(b)


def test_one_key_feeds_the_simulation_engine(monkeypatch):
    from app.config import apply_one_key
    monkeypatch.setenv("LLM_API_KEY", "k-123")
    monkeypatch.setenv("LLM_BASE_URL", "https://example.test/v1")
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.setenv("OPENAI_API_BASE_URL", "")
    apply_one_key()
    assert os.environ["OPENAI_API_KEY"] == "k-123"
    assert os.environ["OPENAI_API_BASE_URL"] == "https://example.test/v1"


def test_setup_check_flags_placeholder_key(monkeypatch):
    from app import doctor
    monkeypatch.setattr(doctor.Config, "LLM_API_KEY", "your-key")
    assert doctor.check_key()["level"] == "fail"
    monkeypatch.setattr(doctor.Config, "LLM_API_KEY", "sk-abcdefghijklmnop")
    monkeypatch.setattr(doctor.Config, "LLM_BASE_URL", "https://api.openai.com/v1")
    res = doctor.check_key()
    assert res["level"] == "ok" and "abcdefghijklmnop" not in json.dumps(res)


def test_setup_check_neo4j_down_is_only_a_warning(monkeypatch):
    from app import doctor
    monkeypatch.setattr(doctor.Config, "NEO4J_URI", "bolt://127.0.0.1:9")
    assert doctor.check_neo4j()["level"] == "warn"


def test_explain_llm_error_quota():
    from app import doctor
    res = doctor.explain_llm_error(Exception("Error code: 429 - insufficient_quota"))
    assert "credit" in res["detail"]
