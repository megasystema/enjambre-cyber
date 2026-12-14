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
                   seed=seed)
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
