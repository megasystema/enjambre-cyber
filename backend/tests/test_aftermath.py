"""Offline checks of the breach aftermath (mode E): rule brain only, no AI calls, no cost."""
import json

from app.cyber import aftermath as am
from tests.test_offline import _sample


def _run(**kw):
    world, roster = _sample()
    args = dict(scenario="data_leak", strategies=am.STRATEGIES, n_agents=40, rounds=12, seed=3)
    args.update(kw)
    return am.simulate(world, roster, None, **args)


def test_aftermath_is_repeatable():
    a, b = _run(), _run()
    assert json.dumps(a["results"], sort_keys=True) == json.dumps(b["results"], sort_keys=True)


def test_every_answer_meets_the_same_people():
    d = _run()
    casts = {s: sorted({p["author"] for p in d["results"][s]["posts_list"] if p["kind"] == "attacker"})
             for s in d["strategies"]}
    assert len({json.dumps(v) for v in casts.values()}) == 1   # the attacker posts the same in every run
    assert all(d["results"][s]["customers"] == d["results"]["silence"]["customers"] for s in d["strategies"])


def test_cast_size_and_mix():
    world, roster = _sample()
    for n in (20, 40, 100):
        cast = am.build_cast(world, "data_leak", n, 1, roster)
        kinds = [a["kind"] for a in cast]
        assert len(cast) == n
        assert kinds.count("company") == 1 and kinds.count("customer") >= n // 3
        assert "regulator" in kinds   # a personal-data leak brings the regulator in


def test_honest_early_answer_keeps_more_trust_than_silence_or_denial():
    d = _run()
    r = d["results"]
    assert r["early"]["customer_trust_end"] > r["silence"]["customer_trust_end"]
    assert r["early"]["customer_trust_end"] > r["denial"]["customer_trust_end"]
    assert d["ranking"][0] in ("early", "late")


def test_company_posts_follow_the_strategy():
    d = _run()
    company = lambda s: [p for p in d["results"][s]["posts_list"] if p["kind"] == "company"]  # noqa: E731
    assert company("silence") == []
    assert company("early") and company("early")[0]["round"] <= 1
    assert company("late") and company("late")[0]["round"] >= 6


def test_clean_post_removes_links_numbers_and_code():
    assert "[link removed]" in am.clean_post("see https://evil.example/x now")
    assert "[address removed]" in am.clean_post("write to someone@example.com")
    assert "[number removed]" in am.clean_post("card 4111111111111111 leaked")
    assert am.clean_post("run `rm -rf /` to fix") is None


def test_cost_estimate_and_report():
    est = am.estimate(40, 12, 4)
    assert est["max_calls"] == 40 * 12 * 4 and 0 < est["expected_usd_at_gpt_4o_mini_prices"] < est["max_usd_at_gpt_4o_mini_prices"]
    d = _run(lang="es", strategies=("silence", "early"))
    md = am.markdown(d, am.plain_summary(d))
    assert "SIMUL" in md and "Ferreteria Norte" in md


def test_unknown_scenario_is_refused():
    try:
        _run(scenario="moon_attack")
    except (KeyError, ValueError):
        return
    raise AssertionError("an unknown scenario should be refused")


def test_verdict_is_written_from_the_ranking():
    d = _run()
    best = d["results"][d["ranking"][0]]["title"]["en"]
    assert am.verdict(d).startswith(f'The best answer in this run was "{best}"')
    for s in am.close_to_best(d):
        assert d["results"][s]["title"]["en"] in am.verdict(d)


class _FakeLLM:
    def chat(self, **kw):
        return "Silence was the best answer by far. Under denial 99 people left. Rumours spread less after a statement."


def test_ai_summary_cannot_rank_or_invent_numbers():
    d = _run()
    s = am.llm_summary(d, _FakeLLM())
    assert s.startswith(am.verdict(d))
    assert "by far" not in s and "99" not in s and "Rumours spread less" in s
