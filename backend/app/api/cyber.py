"""
Cyber mode API (on the simulation blueprint, under /api/simulation/<id>/cyber/...).

POST /api/simulation/<id>/cyber/start     {"runs": 20, "seed": 1, "max_rounds": 12, "brain": "rules"|"llm",
                                            "start_day": 0, "start_hour": 8, "approve_cost": false}
GET  /api/simulation/<id>/cyber/status
GET  /api/simulation/<id>/cyber/results
GET  /api/simulation/<id>/cyber/runs/<seed>
POST /api/simulation/<id>/cyber/chat      {"agent_id": "analyst" | "red-1" | ..., "message": "...",
                                            "history": [{"role": "user"|"assistant", "content": "..."}], "seed": n}
The report itself is made with POST /api/report/generate (cyber simulations get the attack/defense report).
"""

import os

from flask import jsonify, request

from . import simulation_bp
from ..cyber import runner
from ..services.simulation_manager import SimulationManager, SimulationStatus
from ..utils.logger import get_logger

logger = get_logger('mirofish.api.cyber')

MAX_RUNS = 500
MAX_ROUNDS = 60


def _cyber_sim(simulation_id):
    manager = SimulationManager()
    state = manager.get_simulation(simulation_id)
    if not state:
        return None, None, (jsonify({"success": False, "error": f"Simulation does not exist: {simulation_id}"}), 404)
    if state.mode != "cyber":
        return None, None, (jsonify({"success": False, "error": "Not a cyber simulation"}), 400)
    return manager, state, None


def _int(data, key, default, low, high):
    try:
        value = int(data.get(key, default))
    except (TypeError, ValueError):
        raise ValueError(f"{key} must be a whole number")
    if not low <= value <= high:
        raise ValueError(f"{key} must be between {low} and {high}")
    return value


@simulation_bp.route('/<simulation_id>/cyber/start', methods=['POST'])
def cyber_start(simulation_id):
    manager, state, err = _cyber_sim(simulation_id)
    if err:
        return err
    if state.status not in (SimulationStatus.READY, SimulationStatus.COMPLETED, SimulationStatus.STOPPED,
                            SimulationStatus.FAILED, SimulationStatus.RUNNING):
        return jsonify({"success": False, "error": f"Simulation is {state.status.value}; prepare it first"}), 400
    data = request.get_json() or {}
    sim_dir = manager._get_simulation_dir(simulation_id)
    config = runner.load_json(os.path.join(sim_dir, "cyber_config.json")) or {}
    try:
        runs = _int(data, "runs", config.get("runs", 20), 1, MAX_RUNS)
        max_rounds = _int(data, "max_rounds", config.get("max_rounds", 12), 1, MAX_ROUNDS)
        seed = _int(data, "seed", config.get("seed", 1), 0, 2**31 - 1)
        start_day = _int(data, "start_day", 0, 0, 6)
        start_hour = _int(data, "start_hour", 8, 0, 23)
    except ValueError as e:
        return jsonify({"success": False, "error": str(e)}), 400
    brain = data.get("brain", "rules")
    if brain not in ("rules", "llm"):
        return jsonify({"success": False, "error": "brain must be 'rules' or 'llm'"}), 400

    if brain == "llm":
        roster = runner.load_json(os.path.join(sim_dir, "cyber_agents.json"))
        if not roster:
            return jsonify({"success": False, "error": "Prepare the simulation first"}), 400
        estimate = runner.estimate_llm_cost(roster, runs, max_rounds)
        if not data.get("approve_cost"):
            return jsonify({"success": False, "needs_approval": True,
                            "error": "LLM-driven runs cost money; resend with approve_cost: true",
                            "estimate": estimate}), 402

    def on_finish(run_state):
        st = manager.get_simulation(simulation_id)
        if st:
            st.status = SimulationStatus.COMPLETED if run_state["runner_status"] == "completed" else SimulationStatus.FAILED
            st.error = run_state.get("error")
            manager._save_simulation_state(st)

    try:
        run_state = runner.start(sim_dir, simulation_id, runs=runs, seed=seed, max_rounds=max_rounds, brain=brain,
                                 start_day=start_day, start_hour=start_hour, on_finish=on_finish)
    except RuntimeError as e:
        return jsonify({"success": False, "error": str(e)}), 409
    except ValueError as e:
        return jsonify({"success": False, "error": str(e)}), 400
    state.status = SimulationStatus.RUNNING
    state.error = None
    manager._save_simulation_state(state)
    logger.info(f"Cyber batch started: {simulation_id} runs={runs} seed={seed} rounds={max_rounds} brain={brain}")
    return jsonify({"success": True, "data": run_state})


@simulation_bp.route('/<simulation_id>/cyber/status', methods=['GET'])
def cyber_status(simulation_id):
    manager, state, err = _cyber_sim(simulation_id)
    if err:
        return err
    sim_dir = manager._get_simulation_dir(simulation_id)
    run_state = runner.load_json(os.path.join(sim_dir, "cyber_run_state.json"))
    if not run_state:
        return jsonify({"success": True, "data": {"simulation_id": simulation_id, "runner_status": "idle"}})
    if run_state.get("runner_status") == "running" and not runner.is_running(simulation_id):
        run_state["runner_status"] = "interrupted"   # server restarted mid-batch
    return jsonify({"success": True, "data": run_state})


@simulation_bp.route('/<simulation_id>/cyber/results', methods=['GET'])
def cyber_results(simulation_id):
    manager, state, err = _cyber_sim(simulation_id)
    if err:
        return err
    res = runner.load_json(os.path.join(manager._get_simulation_dir(simulation_id), "cyber_results.json"))
    if not res:
        return jsonify({"success": False, "error": "No results yet"}), 404
    return jsonify({"success": True, "data": res})


@simulation_bp.route('/<simulation_id>/cyber/runs/<int:seed>', methods=['GET'])
def cyber_run(simulation_id, seed):
    manager, state, err = _cyber_sim(simulation_id)
    if err:
        return err
    path = os.path.join(manager._get_simulation_dir(simulation_id), "cyber_runs", f"seed_{seed}.json")
    res = runner.load_json(path)
    if not res:
        return jsonify({"success": False, "error": f"No run with seed {seed}"}), 404
    return jsonify({"success": True, "data": res})


@simulation_bp.route('/<simulation_id>/cyber/chat', methods=['POST'])
def cyber_chat(simulation_id):
    manager, state, err = _cyber_sim(simulation_id)
    if err:
        return err
    data = request.get_json() or {}
    agent_id = data.get("agent_id") or "analyst"
    message = (data.get("message") or "").strip()
    if not message:
        return jsonify({"success": False, "error": "message is required"}), 400
    seed = data.get("seed")
    try:
        seed = int(seed) if seed is not None else None
    except (TypeError, ValueError):
        return jsonify({"success": False, "error": "seed must be a whole number"}), 400
    from ..cyber.chat import chat
    from ..utils.llm_client import LLMClient
    try:
        out = chat(manager._get_simulation_dir(simulation_id), agent_id, message, data.get("history"), LLMClient(),
                   seed=seed, strategy=data.get("strategy"))
    except ValueError as e:
        return jsonify({"success": False, "error": str(e)}), 400
    return jsonify({"success": True, "data": out})


@simulation_bp.route('/<simulation_id>/cyber/drill', methods=['POST'])
def cyber_drill(simulation_id):
    """Incident response drill (mode D): runs in a few seconds, so it answers directly."""
    manager, state, err = _cyber_sim(simulation_id)
    if err:
        return err
    data = request.get_json() or {}
    from ..cyber import drill
    try:
        runs = _int(data, "runs", 20, 1, 200)
        seed = _int(data, "seed", 1, 0, 10 ** 9)
        max_rounds = _int(data, "max_rounds", 42, 6, 84)
    except ValueError as e:
        return jsonify({"success": False, "error": str(e)}), 400
    scenarios = data.get("scenarios") or None
    if scenarios and (not isinstance(scenarios, list) or any(s not in drill.SCENARIOS for s in scenarios)):
        return jsonify({"success": False, "error": f"scenarios must be a list from {sorted(drill.SCENARIOS)}"}), 400
    from ..models.project import ProjectManager
    text = ProjectManager.get_extracted_text(state.project_id) or ""
    try:
        d = drill.generate_drill(manager._get_simulation_dir(simulation_id), text, runs=runs, seed=seed,
                                 max_rounds=max_rounds, scenarios=scenarios, use_llm=bool(data.get("use_llm", True)))
    except FileNotFoundError:
        return jsonify({"success": False, "error": "Prepare the simulation first"}), 400
    return jsonify({"success": True, "data": {"findings": d["findings"], "plan": {k: d["plan"][k] for k in (
        "source", "steps", "duties", "after_hours_cover", "emergency_contract", "stated_gaps")},
        "summary": d["summary"], "markdown": d["markdown"]}})


@simulation_bp.route('/<simulation_id>/cyber/drill', methods=['GET'])
def cyber_drill_get(simulation_id):
    manager, state, err = _cyber_sim(simulation_id)
    if err:
        return err
    d = runner.load_json(os.path.join(manager._get_simulation_dir(simulation_id), "cyber_drill.json"))
    if not d:
        return jsonify({"success": False, "error": "No drill yet: POST to this address to run one"}), 404
    return jsonify({"success": True, "data": {"findings": d["findings"], "summary": d.get("summary"),
                                              "markdown": d["markdown"]}})


@simulation_bp.route('/<simulation_id>/cyber/phishing', methods=['POST'])
def cyber_phishing(simulation_id):
    """Phishing awareness (mode C): roles ranked by risk and training effect, plus SIMULATION training examples."""
    manager, state, err = _cyber_sim(simulation_id)
    if err:
        return err
    data = request.get_json() or {}
    from ..cyber import phishing
    try:
        runs = _int(data, "runs", 200, 10, 2000)
        seed = _int(data, "seed", 1, 0, 10 ** 9)
        examples_n = _int(data, "examples", 7, 0, 7)
    except ValueError as e:
        return jsonify({"success": False, "error": str(e)}), 400
    from ..models.project import ProjectManager
    text = ProjectManager.get_extracted_text(state.project_id) or ""
    try:
        a = phishing.generate(manager._get_simulation_dir(simulation_id), text, runs=runs, seed=seed,
                              use_llm=bool(data.get("use_llm", True)), examples_n=examples_n)
    except FileNotFoundError:
        return jsonify({"success": False, "error": "Prepare the simulation first"}), 400
    return jsonify({"success": True, "data": {"roles": a["roles"], "summary": a["summary"],
                                              "examples": a["examples"], "markdown": a["markdown"]}})


@simulation_bp.route('/<simulation_id>/cyber/phishing', methods=['GET'])
def cyber_phishing_get(simulation_id):
    manager, state, err = _cyber_sim(simulation_id)
    if err:
        return err
    a = runner.load_json(os.path.join(manager._get_simulation_dir(simulation_id), "cyber_phishing.json"))
    if not a:
        return jsonify({"success": False, "error": "No phishing analysis yet: POST to this address to run one"}), 404
    return jsonify({"success": True, "data": {"roles": a["roles"], "summary": a.get("summary"),
                                              "examples": a["examples"], "markdown": a["markdown"]}})


# ---------------------------------------------------------------- mode E: breach aftermath
@simulation_bp.route('/<simulation_id>/cyber/aftermath/options', methods=['GET'])
def cyber_aftermath_options(simulation_id):
    """Incidents to choose from (with how often mode A ended in each), answers, and the default."""
    manager, state, err = _cyber_sim(simulation_id)
    if err:
        return err
    from ..cyber import aftermath
    results = runner.load_json(os.path.join(manager._get_simulation_dir(simulation_id), "cyber_results.json"))
    rates = aftermath.scenario_rates(results)
    return jsonify({"success": True, "data": {
        "scenarios": {k: {"title": v["title"], "rate_in_attack_runs": rates[k]} for k, v in aftermath.SCENARIOS.items()},
        "default_scenario": aftermath.pick_scenario(results),
        "strategies": {k: aftermath.STRATEGY_TITLES[k] for k in aftermath.STRATEGIES}}})


@simulation_bp.route('/<simulation_id>/cyber/aftermath', methods=['POST'])
def cyber_aftermath(simulation_id):
    """Breach aftermath (mode E). Runs in the background: poll .../aftermath/status, then GET .../aftermath.
    With the AI deciding, the first call answers 402 with a cost estimate; resend with approve_cost: true."""
    manager, state, err = _cyber_sim(simulation_id)
    if err:
        return err
    from ..cyber import aftermath
    data = request.get_json() or {}
    try:
        n_agents = _int(data, "agents", 40, 20, 100)
        rounds = _int(data, "rounds", 12, 6, 18)
        seed = _int(data, "seed", 1, 0, 10 ** 9)
    except ValueError as e:
        return jsonify({"success": False, "error": str(e)}), 400
    scenario = data.get("scenario") or None
    if scenario in ("auto", ""):
        scenario = None
    if scenario and scenario not in aftermath.SCENARIOS:
        return jsonify({"success": False, "error": f"scenario must be one of {sorted(aftermath.SCENARIOS)}"}), 400
    strategies = data.get("strategies") or ["silence", "early"]
    if not isinstance(strategies, list) or not strategies or any(x not in aftermath.STRATEGIES for x in strategies):
        return jsonify({"success": False, "error": f"strategies must be a list from {list(aftermath.STRATEGIES)}"}), 400
    strategies = [x for x in aftermath.STRATEGIES if x in strategies]
    lang = data.get("lang") if data.get("lang") in ("en", "es") else "en"
    use_llm = bool(data.get("use_llm", False))
    if use_llm and not data.get("approve_cost"):
        return jsonify({"success": False, "needs_approval": True,
                        "error": "AI-driven agents cost money; resend with approve_cost: true",
                        "estimate": aftermath.estimate(n_agents, rounds, len(strategies))}), 402
    try:
        st = aftermath.start(manager._get_simulation_dir(simulation_id), simulation_id, scenario=scenario,
                             strategies=strategies, n_agents=n_agents, rounds=rounds, seed=seed, lang=lang,
                             use_llm=use_llm)
    except FileNotFoundError:
        return jsonify({"success": False, "error": "Prepare the simulation first"}), 400
    except RuntimeError as e:
        return jsonify({"success": False, "error": str(e)}), 409
    return jsonify({"success": True, "data": st})


@simulation_bp.route('/<simulation_id>/cyber/aftermath/status', methods=['GET'])
def cyber_aftermath_status(simulation_id):
    manager, state, err = _cyber_sim(simulation_id)
    if err:
        return err
    from ..cyber import aftermath
    st = runner.load_json(os.path.join(manager._get_simulation_dir(simulation_id), "cyber_aftermath_state.json"))
    if not st:
        return jsonify({"success": True, "data": {"status": "idle"}})
    if st.get("status") == "running" and not aftermath.is_running(simulation_id):
        st["status"] = "interrupted"   # the backend was restarted during the run
    return jsonify({"success": True, "data": st})


@simulation_bp.route('/<simulation_id>/cyber/aftermath', methods=['GET'])
def cyber_aftermath_get(simulation_id):
    manager, state, err = _cyber_sim(simulation_id)
    if err:
        return err
    d = runner.load_json(os.path.join(manager._get_simulation_dir(simulation_id), "cyber_aftermath.json"))
    if not d:
        return jsonify({"success": False, "error": "No breach aftermath yet: POST to this address to run one"}), 404
    return jsonify({"success": True, "data": d})


# ---------------------------------------------------------------- mode B: code security review
def _review_dir():
    return os.path.join(os.path.dirname(SimulationManager.SIMULATION_DATA_DIR), "cyber_reviews")


@simulation_bp.route('/cyber/review', methods=['POST'])
def cyber_review():
    """Read-only security review of a local folder under CYBER_REVIEW_ROOTS. With the AI panel, the cost is
    estimated first; above a few cents it needs approve_cost=true."""
    from ..cyber import codereview as cr
    data = request.get_json() or {}
    path = (data.get("path") or "").strip()
    if not path:
        return jsonify({"success": False, "error": "path is required", "allowed_roots": cr.allowed_roots()}), 400
    try:
        root = cr.check_path(path)
    except PermissionError as e:
        return jsonify({"success": False, "error": str(e), "allowed_roots": cr.allowed_roots()}), 403
    except ValueError as e:
        return jsonify({"success": False, "error": str(e)}), 400
    use_llm = bool(data.get("use_llm", True))
    llm = None
    if use_llm:
        est = cr.estimate_cost(cr.collect(root)["files"])
        if est["needs_approval"] and not data.get("approve_cost"):
            return jsonify({"success": False, "error": "This review needs approval: resend with approve_cost=true",
                            "estimate": est}), 402
        from ..utils.llm_client import LLMClient
        llm = LLMClient()
    r = cr.review(root, llm)
    md = cr.save(r, _review_dir())
    return jsonify({"success": True, "data": {"review_id": r["review_id"], "findings": r["findings"],
                                              "files_reviewed": len(r["files_reviewed"]), "markdown": md}})


@simulation_bp.route('/cyber/review/<review_id>', methods=['GET'])
def cyber_review_get(review_id):
    import re as _re
    if not _re.fullmatch(r"rev_[0-9a-f]{10}", review_id):
        return jsonify({"success": False, "error": "Bad review id"}), 400
    r = runner.load_json(os.path.join(_review_dir(), review_id + ".json"))
    if not r:
        return jsonify({"success": False, "error": "Review not found"}), 404
    return jsonify({"success": True, "data": {"review_id": review_id, "findings": r["findings"],
                                              "markdown": r["markdown"]}})


# ---------------------------------------------------------------- web page support (Phase 8)
SAMPLE_DIR = os.path.normpath(os.path.join(os.path.dirname(__file__), "..", "..", "..", "examples", "ferreteria-norte"))
SAMPLE_QUESTION = "Which attack paths could reach the business's critical data and money?"


@simulation_bp.route('/cyber/sample', methods=['POST'])
def cyber_sample():
    """Load the fictional sample company from its saved graph: no graph build, no AI cost."""
    import json as _json
    from ..models.project import ProjectManager, ProjectStatus
    with open(os.path.join(SAMPLE_DIR, "sample-graph.json"), encoding="utf-8") as f:
        graph = _json.load(f)
    text = ""
    for name in sorted(os.listdir(SAMPLE_DIR)):
        if name[:2].isdigit() and name.endswith(".md"):
            with open(os.path.join(SAMPLE_DIR, name), encoding="utf-8") as f:
                text += f.read() + "\n\n"
    project = ProjectManager.create_project("Ferreteria Norte SRL (sample)")
    project.mode = "cyber"
    project.simulation_requirement = SAMPLE_QUESTION
    project.graph_id = "sample_ferreteria_norte"
    project.status = ProjectStatus.GRAPH_COMPLETED
    project.total_text_length = len(text)
    ProjectManager.save_project(project)
    ProjectManager.save_extracted_text(project.project_id, text)
    manager = SimulationManager()
    state = manager.create_simulation(project.project_id, project.graph_id, mode="cyber")
    state = manager.prepare_cyber_simulation(state.simulation_id, SAMPLE_QUESTION, use_llm_for_profiles=False,
                                             graph_data=graph)
    return jsonify({"success": True, "data": {"simulation_id": state.simulation_id,
                                              "project_id": project.project_id}})


@simulation_bp.route('/cyber/list', methods=['GET'])
def cyber_list():
    from ..models.project import ProjectManager
    manager = SimulationManager()
    out = []
    for s in manager.list_simulations():
        if getattr(s, "mode", "social") != "cyber":
            continue
        d = manager._get_simulation_dir(s.simulation_id)
        p = ProjectManager.get_project(s.project_id)
        out.append({"simulation_id": s.simulation_id, "project_id": s.project_id,
                    "name": p.name if p else s.project_id, "question": p.simulation_requirement if p else "",
                    "status": s.status.value if hasattr(s.status, "value") else str(s.status),
                    "created_at": s.created_at,
                    "has": {k: os.path.exists(os.path.join(d, f)) for k, f in (
                        ("batch", "cyber_results.json"), ("report", "cyber_report.json"),
                        ("drill", "cyber_drill.json"), ("phishing", "cyber_phishing.json"),
                        ("aftermath", "cyber_aftermath.json"))}})
    out.sort(key=lambda x: x["created_at"] or "", reverse=True)
    return jsonify({"success": True, "data": out})


@simulation_bp.route('/<simulation_id>/cyber/overview', methods=['GET'])
def cyber_overview(simulation_id):
    """Everything the web page needs to draw the workspace: scenario, roster, world graph, what exists."""
    manager, state, err = _cyber_sim(simulation_id)
    if err:
        return err
    from ..models.project import ProjectManager
    d = manager._get_simulation_dir(simulation_id)
    world = runner.load_json(os.path.join(d, "cyber_world.json"))
    roster = runner.load_json(os.path.join(d, "cyber_agents.json"))
    config = runner.load_json(os.path.join(d, "cyber_config.json")) or {}
    if not world or not roster:
        return jsonify({"success": False, "error": "Prepare the simulation first"}), 400
    p = ProjectManager.get_project(state.project_id)
    nodes = [{"id": u, "name": e["name"], "type": e["type"],
              "crown": u in world.get("crown_jewels", []), "entry": u in world.get("entry_points", [])}
             for u, e in world["entities"].items()]
    links = [{"source": l["source"], "target": l["target"], "type": l["type"]} for l in world["links"]
             if l["source"] in world["entities"] and l["target"] in world["entities"]]
    agents = [{k: a.get(k) for k in ("id", "team", "name", "archetype_label", "role_label", "goal", "persona",
                                     "staffed", "gap", "skills", "habits", "security_training")}
              for team in ("red", "blue", "staff") for a in roster.get(team, [])]
    files = {k: os.path.exists(os.path.join(d, f)) for k, f in (
        ("batch", "cyber_results.json"), ("report", "cyber_report.json"),
        ("drill", "cyber_drill.json"), ("phishing", "cyber_phishing.json"),
                        ("aftermath", "cyber_aftermath.json"))}
    return jsonify({"success": True, "data": {
        "simulation_id": simulation_id, "name": p.name if p else "", "question": config.get("scenario") or
        (p.simulation_requirement if p else ""), "seed": config.get("seed"), "summary": config.get("summary"),
        "safety_rules": config.get("safety_rules"), "agents": agents, "graph": {"nodes": nodes, "links": links},
        "has": files, "running": runner.is_running(simulation_id)}})


@simulation_bp.route('/cyber/translate', methods=['POST'])
def cyber_translate():
    """Translate a report (markdown) for the web page, checking that every number survives unchanged."""
    import hashlib
    import re as _re
    data = request.get_json() or {}
    md = data.get("markdown") or ""
    lang = data.get("lang") or "es"
    if lang not in ("es",):
        return jsonify({"success": False, "error": "Only Spanish (es) is supported"}), 400
    if not md or len(md) > 300_000:
        return jsonify({"success": False, "error": "markdown is required (at most 300 000 characters)"}), 400
    cache_dir = os.path.join(os.path.dirname(SimulationManager.SIMULATION_DATA_DIR), "cyber_translations")
    os.makedirs(cache_dir, exist_ok=True)
    key = hashlib.sha256((lang + "\n" + md).encode("utf-8")).hexdigest()[:32]
    cached = os.path.join(cache_dir, key + ".md")
    if os.path.exists(cached):
        with open(cached, encoding="utf-8") as f:
            return jsonify({"success": True, "data": {"markdown": f.read(), "cached": True}})
    from ..utils.llm_client import LLMClient
    llm = LLMClient()
    num = _re.compile(r"\d+(?:[.,]\d+)?")
    parts, cur = [], ""
    for block in _re.split(r"(?m)^(?=## )", md):
        if cur and len(cur) + len(block) > 6000:
            parts.append(cur)
            cur = ""
        cur += block
    if cur:
        parts.append(cur)
    system = ("Translate this cybersecurity report from English to Spanish (neutral Latin American). Keep the "
              "markdown exactly: headings, tables (same number of columns), lists, links, code blocks. Do not "
              "translate: code inside backticks, file names, ATT&CK and CWE ids, agent ids like red-1, the word "
              "SIMULATION, email addresses, names of systems in the tables if they are proper names. Keep every "
              "number exactly as written (do not change decimal points). Reply with the translation only.")
    out, kept_english = [], 0
    for part in parts:
        done = None
        for _ in range(2):
            t = llm.chat(messages=[{"role": "system", "content": system}, {"role": "user", "content": part}],
                         temperature=0.0, max_tokens=4000)
            t = _re.sub(r"^```(?:markdown)?\n|\n```$", "", t.strip())
            if sorted(num.findall(t)) == sorted(num.findall(part)):
                done = t
                break
        if done is None:
            kept_english += 1
            done = part
        out.append(done)
    result = "\n".join(out)
    if kept_english:
        result = (f"> Nota: {kept_english} sección(es) se dejaron en inglés porque la traducción cambiaba algún "
                  "número.\n\n") + result
    else:
        with open(cached, "w", encoding="utf-8") as f:
            f.write(result)
    return jsonify({"success": True, "data": {"markdown": result, "cached": False, "kept_english": kept_english}})
