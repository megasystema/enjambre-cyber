"""Score a built graph against an answer key (expected-graph.json).

  python scripts/cyber/check_graph.py GRAPH_ID examples/ferreteria-norte/expected-graph.json [--show]

An expected entity is found when a node of the expected type (or one of the listed types) has a name containing every word of one
of its alternatives. An expected link is found when an edge of that type joins a source and a
target whose names match. --show prints the whole graph too. Exit code 1 if anything is missing.
"""
import argparse
import json
import os
import sys
import urllib.request

BASE = os.environ.get("BACKEND_URL", "http://127.0.0.1:5001")


def name_matches(name, alternatives):
    n = name.lower()
    return any(all(word in n for word in alt) for alt in alternatives)


def node_type(node):
    labels = [l for l in node.get("labels", []) if l not in ("Entity", "Node")]
    return labels[0] if labels else "?"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("graph_id")
    ap.add_argument("expected")
    ap.add_argument("--show", action="store_true")
    a = ap.parse_args()

    with urllib.request.urlopen(f"{BASE}/api/graph/data/{a.graph_id}", timeout=120) as r:
        data = json.load(r)["data"]
    nodes, edges = data["nodes"], data["edges"]
    expected = json.load(open(a.expected, encoding="utf-8"))
    types = {n["uuid"]: node_type(n) for n in nodes}

    if a.show:
        print(f"== {len(nodes)} entities")
        for n in sorted(nodes, key=lambda n: (node_type(n), n["name"])):
            print(f"  {node_type(n):14} {n['name']}")
        print(f"== {len(edges)} links")
        for e in sorted(edges, key=lambda e: e["name"]):
            print(f"  {e['source_node_name']}  -{e['name']}->  {e['target_node_name']}")
        print()

    missing_e = []
    for ex in expected["entities"]:
        wanted = ex["type"] if isinstance(ex["type"], list) else [ex["type"]]
        if not any(types[n["uuid"]] in wanted and name_matches(n["name"], ex["name"]) for n in nodes):
            missing_e.append(ex)
    missing_r = []
    for ex in expected["relations"]:
        rtypes = ex["type"] if isinstance(ex["type"], list) else [ex["type"]]
        # a link may be stored in either direction for symmetric pairs like STORES/RUNS_ON
        if not any(e["name"] in rtypes and (
                (name_matches(e["source_node_name"], ex["source"]) and name_matches(e["target_node_name"], ex["target"]))
                or (len(rtypes) > 1 and name_matches(e["target_node_name"], ex["source"])
                    and name_matches(e["source_node_name"], ex["target"])))
                   for e in edges):
            missing_r.append(ex)

    ne, nr = len(expected["entities"]), len(expected["relations"])
    print(f"entities found: {ne - len(missing_e)}/{ne}")
    for m in missing_e:
        print(f"  MISSING {'/'.join(m['type']) if isinstance(m['type'], list) else m['type']}: {' / '.join(' '.join(alt) for alt in m['name'])}")
    print(f"links found:    {nr - len(missing_r)}/{nr}")
    for m in missing_r:
        print(f"  MISSING {' / '.join(' '.join(x) for x in m['source'])} -{'/'.join(m['type']) if isinstance(m['type'], list) else m['type']}-> "
              f"{' / '.join(' '.join(x) for x in m['target'])}")
    sys.exit(1 if missing_e or missing_r else 0)


if __name__ == "__main__":
    main()
