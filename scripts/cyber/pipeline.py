"""Drive the backend API from the command line (the backend must be running: npm run dev).

  python scripts/cyber/pipeline.py graph   --mode cyber --name NAME --question Q FILE [FILE ...]
  python scripts/cyber/pipeline.py prepare --project PROJECT_ID
  python scripts/cyber/pipeline.py run     --simulation SIM_ID --rounds N        (social mode)
  python scripts/cyber/pipeline.py batch   --simulation SIM_ID --runs 20       (cyber mode)
  python scripts/cyber/pipeline.py report  --simulation SIM_ID --out report.md [--runs 50] [--no-llm] [--force]
  python scripts/cyber/pipeline.py chat    --simulation SIM_ID [--agent red-1] "question"
  python scripts/cyber/pipeline.py drill   --simulation SIM_ID --out drill.md [--runs 20] [--scenario ransomware_weekend] [--no-llm]
  python scripts/cyber/pipeline.py phishing --simulation SIM_ID --out phishing.md [--runs 200] [--no-llm]
  python scripts/cyber/pipeline.py review  PATH --out review.md [--no-llm] [--approve-cost]   (PATH under CYBER_REVIEW_ROOTS)

`graph` uploads documents and builds the knowledge graph; it prints the project and graph ids.
Only the standard library is used.
"""
import argparse
import json
import mimetypes
import os
import sys
import time
import urllib.error
import urllib.request
import uuid
from pathlib import Path

BASE = os.environ.get("BACKEND_URL", "http://127.0.0.1:5001")


def call(method, path, data=None, timeout=600):
    req = urllib.request.Request(
        BASE + path,
        data=json.dumps(data).encode() if data is not None else None,
        method=method,
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.load(r)


def upload(files, fields):
    boundary = uuid.uuid4().hex
    body = []
    for k, v in fields.items():
        body.append(f'--{boundary}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode())
    for f in files:
        p = Path(f)
        ctype = mimetypes.guess_type(p.name)[0] or "text/plain"
        body.append(
            f'--{boundary}\r\nContent-Disposition: form-data; name="files"; filename="{p.name}"\r\n'
            f"Content-Type: {ctype}\r\n\r\n".encode() + p.read_bytes() + b"\r\n"
        )
    body.append(f"--{boundary}--\r\n".encode())
    req = urllib.request.Request(
        BASE + "/api/graph/ontology/generate", data=b"".join(body), method="POST",
        headers={"Content-Type": f"multipart/form-data; boundary={boundary}"},
    )
    with urllib.request.urlopen(req, timeout=600) as r:
        return json.load(r)


def wait(fetch, done, every=5, label=""):
    last = None
    while True:
        state = fetch()
        msg = f"{state.get('status')} {state.get('progress', '')} {str(state.get('message', ''))[:90]}"
        if msg != last and label:
            print(f"  [{label}] {msg}", flush=True)
            last = msg
        if done(state):
            return state
        time.sleep(every)


def cmd_graph(a):
    r = upload(a.files, {"project_name": a.name, "simulation_requirement": a.question, "mode": a.mode})
    if not r.get("success"):
        sys.exit(f"upload failed: {r.get('error')}")
    pid = r["data"]["project_id"]
    print("project", pid, "mode", r["data"].get("mode"))
    tid = call("POST", "/api/graph/build", {"project_id": pid})["data"]["task_id"]
    t = wait(lambda: call("GET", f"/api/graph/task/{tid}")["data"],
             lambda s: s["status"] in ("completed", "failed"), label="graph")
    if t["status"] != "completed":
        sys.exit(f"graph build failed: {t.get('error')}")
    res = t["result"]
    print(f"graph {res['graph_id']}: {res['node_count']} entities, {res['edge_count']} links")


def cmd_prepare(a):
    sim = call("POST", "/api/simulation/create", {"project_id": a.project})["data"]
    sid = sim["simulation_id"]
    body = {"simulation_id": sid, "use_llm_for_profiles": not a.no_llm}
    if a.seed is not None:
        body["seed"] = a.seed
    tid = call("POST", "/api/simulation/prepare", body)["data"].get("task_id")
    s = wait(lambda: call("POST", "/api/simulation/prepare/status", {"task_id": tid, "simulation_id": sid})["data"],
             lambda s: s.get("status") in ("completed", "failed") or s.get("already_prepared"), label="prepare")
    if s.get("status") == "failed":
        sys.exit(f"prepare failed: {s.get('error') or s.get('message')}")
    if sim.get("mode") == "cyber":
        agents = call("GET", f"/api/simulation/{sid}/profiles")["data"]["profiles"]
        print("simulation", sid, "agents", len(agents))
        for ag in agents:
            label = ag.get("archetype_label") or ag.get("role_label") or ag["team"]
            gap = "" if ag.get("staffed", True) else "  << GAP"
            print(f'  {ag["id"]:9} {label:22} {ag["name"]}{gap}')
            if ag.get("persona"):
                print(f'            {ag["persona"]}')
            for mv in ag.get("first_moves", []):
                print(f'            -> {mv["id"]} {mv["name"]} on {mv["target"]}')
        return
    c = call("GET", f"/api/simulation/{sid}/config")["data"]
    print("simulation", sid, "agents", len(c.get("agent_configs", [])))


def cmd_run(a):
    r = call("POST", "/api/simulation/start", {"simulation_id": a.simulation, "max_rounds": a.rounds})
    print("started, max_rounds_applied:", r["data"].get("max_rounds_applied"))
    s = wait(lambda: call("GET", f"/api/simulation/{a.simulation}/run-status")["data"] | {
                 "status": None, "message": None},
             lambda s: s.get("runner_status") in ("completed", "stopped", "failed"), every=5)
    print("end:", s.get("runner_status"), "rounds", s.get("current_round"), "actions", s.get("total_actions_count"))


def cmd_batch(a):
    body = {"runs": a.runs, "max_rounds": a.rounds, "brain": a.brain}
    if a.seed is not None:
        body["seed"] = a.seed
    if a.approve_cost:
        body["approve_cost"] = True
    try:
        call("POST", f"/api/simulation/{a.simulation}/cyber/start", body)
    except urllib.error.HTTPError as e:
        err = json.loads(e.read() or b"{}")
        if err.get("needs_approval"):
            sys.exit(f"Not started. Estimate: {err['estimate']}\nRun again with --approve-cost to accept it.")
        sys.exit(f"Not started: {err.get('error') or e}")
    s = wait(lambda: call("GET", f"/api/simulation/{a.simulation}/cyber/status")["data"] | {
                 "status": None, "message": None},
             lambda s: s.get("runner_status") in ("completed", "failed", "interrupted"), every=2)
    if s.get("runner_status") != "completed":
        sys.exit(f"batch {s.get('runner_status')}: {s.get('error')}")
    res = call("GET", f"/api/simulation/{a.simulation}/cyber/results")["data"]
    print(res["text"])
    if s.get("llm_calls"):
        print(f"LLM calls: {s['llm_calls']}")
    if a.out:
        Path(a.out).write_text(json.dumps(res, ensure_ascii=False, indent=2), encoding="utf-8")


def cmd_report(a):
    body = {"simulation_id": a.simulation, "force_regenerate": a.force, "use_llm": not a.no_llm}
    if a.runs:
        body["runs"] = a.runs
    d = call("POST", "/api/report/generate", body)["data"]
    rid, tid = d.get("report_id"), d.get("task_id")
    wait(lambda: call("POST", "/api/report/generate/status", {"task_id": tid, "simulation_id": a.simulation})["data"],
         lambda s: s.get("status") in ("completed", "failed"), every=6, label="report")
    rep = call("GET", f"/api/report/{rid}")["data"]
    Path(a.out).write_text(rep.get("markdown_content") or json.dumps(rep), encoding="utf-8")
    print("report", rid, "saved to", a.out)


def cmd_chat(a):
    body = {"agent_id": a.agent, "message": " ".join(a.message)}
    if a.seed is not None:
        body["seed"] = a.seed
    try:
        d = call("POST", f"/api/simulation/{a.simulation}/cyber/chat", body)["data"]
    except urllib.error.HTTPError as e:
        sys.exit(json.loads(e.read() or b"{}").get("error") or str(e))
    print(d["answer"])


def cmd_drill(a):
    body = {"runs": a.runs, "use_llm": not a.no_llm}
    if a.scenario:
        body["scenarios"] = a.scenario
    try:
        d = call("POST", f"/api/simulation/{a.simulation}/cyber/drill", body, timeout=600)["data"]
    except urllib.error.HTTPError as e:
        sys.exit(json.loads(e.read() or b"{}").get("error") or str(e))
    for f in d["findings"]:
        print(f"- {f['gap']}: {f['evidence']}")
    if a.out:
        with open(a.out, "w", encoding="utf-8") as fh:
            fh.write(d["markdown"])
        print(f"drill report saved to {a.out}")


def cmd_phishing(a):
    try:
        d = call("POST", f"/api/simulation/{a.simulation}/cyber/phishing",
                 {"runs": a.runs, "use_llm": not a.no_llm}, timeout=600)["data"]
    except urllib.error.HTTPError as e:
        sys.exit(json.loads(e.read() or b"{}").get("error") or str(e))
    for r in d["roles"]:
        print(f"- {r['name']}: risk {r['risk']:g} ({r['share']}%), training effect "
              f"{'already trained' if r['already_trained'] else '-' + format(r['training_effect'], 'g')}")
    if a.out:
        with open(a.out, "w", encoding="utf-8") as fh:
            fh.write(d["markdown"])
        print(f"phishing report saved to {a.out}")


def cmd_review(a):
    body = {"path": os.path.abspath(a.path), "use_llm": not a.no_llm, "approve_cost": a.approve_cost}
    try:
        d = call("POST", "/api/simulation/cyber/review", body, timeout=900)["data"]
    except urllib.error.HTTPError as e:
        err = json.loads(e.read() or b"{}")
        if "estimate" in err:
            sys.exit(f"{err['error']}\nEstimate: {err['estimate']}")
        sys.exit(err.get("error", str(e)) + (f"\nAllowed: {err['allowed_roots']}" if "allowed_roots" in err else ""))
    for f in d["findings"]:
        print(f"- [{f['severity']}] {f['file']}:{f['line']} {f['title']} ({f['cwe']}; {', '.join(f['found_by'])})")
    if a.out:
        with open(a.out, "w", encoding="utf-8") as fh:
            fh.write(d["markdown"])
        print(f"review {d['review_id']} saved to {a.out}")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    g = sub.add_parser("graph")
    g.add_argument("--mode", default="social", choices=["social", "cyber"])
    g.add_argument("--name", required=True)
    g.add_argument("--question", required=True)
    g.add_argument("files", nargs="+")
    p = sub.add_parser("prepare")
    p.add_argument("--project", required=True)
    p.add_argument("--seed", type=int)
    p.add_argument("--no-llm", action="store_true", help="cyber mode: rule-based agents only, no LLM personas")
    r = sub.add_parser("run")
    r.add_argument("--simulation", required=True)
    r.add_argument("--rounds", type=int, required=True)
    b = sub.add_parser("batch", help="cyber mode: run the round engine N times")
    b.add_argument("--simulation", required=True)
    b.add_argument("--runs", type=int, default=20)
    b.add_argument("--rounds", type=int, default=12)
    b.add_argument("--seed", type=int)
    b.add_argument("--brain", choices=["rules", "llm"], default="rules")
    b.add_argument("--approve-cost", action="store_true")
    b.add_argument("--out")
    rp = sub.add_parser("report")
    rp.add_argument("--simulation", required=True)
    rp.add_argument("--out", required=True)
    rp.add_argument("--runs", type=int, help="cyber: runs per what-if batch (default 50)")
    rp.add_argument("--no-llm", action="store_true", help="cyber: skip the LLM summary")
    rp.add_argument("--force", action="store_true", help="make a new report even if one exists")
    dr = sub.add_parser("drill", help="cyber: incident response drill against the documents' response plan")
    dr.add_argument("--simulation", required=True)
    dr.add_argument("--runs", type=int, default=20)
    dr.add_argument("--scenario", action="append", help="repeatable; default: all scenarios")
    dr.add_argument("--no-llm", action="store_true", help="read the plan with rules only and skip the AI summary")
    dr.add_argument("--out", help="save the drill report (markdown) here")
    ph = sub.add_parser("phishing", help="cyber: phishing awareness by role, with SIMULATION training examples")
    ph.add_argument("--simulation", required=True)
    ph.add_argument("--runs", type=int, default=200)
    ph.add_argument("--no-llm", action="store_true", help="template examples only (no AI-written examples)")
    ph.add_argument("--out", help="save the report (markdown) here")
    rv = sub.add_parser("review", help="cyber: read-only code security review of a local folder")
    rv.add_argument("path")
    rv.add_argument("--no-llm", action="store_true", help="rule pass only (no AI panel, no cost)")
    rv.add_argument("--approve-cost", action="store_true", help="approve the AI cost shown by a previous attempt")
    rv.add_argument("--out", help="save the review (markdown) here")
    c = sub.add_parser("chat", help="cyber: ask the analyst or interview an agent")
    c.add_argument("--simulation", required=True)
    c.add_argument("--agent", default="analyst")
    c.add_argument("--seed", type=int)
    c.add_argument("message", nargs="+")
    a = ap.parse_args()
    {"graph": cmd_graph, "prepare": cmd_prepare, "run": cmd_run, "batch": cmd_batch, "report": cmd_report, "chat": cmd_chat, "drill": cmd_drill, "phishing": cmd_phishing, "review": cmd_review}[a.cmd](a)


if __name__ == "__main__":
    main()
