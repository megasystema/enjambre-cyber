"""
The "world" of a cyber simulation: a compact model of the organisation built from the
security knowledge graph (Phase 1). Agents (Phase 2) and the round engine (Phase 3)
read only this model; nothing here touches a real system.
"""

import re
from collections import defaultdict
from typing import Any, Dict, List, Optional

SENSITIVITY_RANK = {"restricted": 4, "secret": 4, "confidential": 3, "internal": 2, "public": 1}
CRITICALITY_RANK = {"critical": 4, "high": 3, "medium": 2, "low": 1}

ACCESS_LINKS = ("HAS_ACCESS_TO", "USES", "OWNS")


def _entity_type(labels: List[str]) -> Optional[str]:
    for label in labels or []:
        if label not in ("Entity", "Node"):
            return label
    return None


def merge_key(name: str) -> str:
    """Key under which near-identical names of the same type are merged:
    'Remote Desktop (RDP)' ~ 'Remote Desktop', 'Cashiers (4)' ~ 'Cashiers' ~ 'Cashier'."""
    key = re.sub(r"\([^)]*\)", " ", name or "").lower()
    key = re.sub(r"[^a-z0-9' ]+", " ", key)
    words = key.split()
    if words and len(words[-1]) > 3 and words[-1].endswith("s") and not words[-1].endswith("ss"):
        words[-1] = words[-1][:-1]
    return " ".join(words)


def _text_of(entity: Dict[str, Any]) -> str:
    parts = [entity.get("name", ""), entity.get("summary", "")]
    parts += [str(v) for v in (entity.get("attributes") or {}).values() if v]
    return " ".join(parts).lower()


def build_world(graph_data: Dict[str, Any]) -> Dict[str, Any]:
    """Build the world model from /api/graph/data output ({nodes, edges, graph_id})."""
    entities: Dict[str, Dict[str, Any]] = {}
    alias: Dict[str, str] = {}          # any node uuid -> kept uuid
    by_key: Dict[tuple, str] = {}       # (type, merge key) -> kept uuid

    for node in graph_data.get("nodes", []):
        etype = _entity_type(node.get("labels", []))
        if not etype:
            continue
        key = (etype, merge_key(node.get("name", "")))
        kept = by_key.get(key)
        if kept:
            alias[node["uuid"]] = kept
            target = entities[kept]
            target["aliases"].append(node.get("name", ""))
            for k, v in (node.get("attributes") or {}).items():
                if v not in (None, "") and not target["attributes"].get(k):
                    target["attributes"][k] = v
            continue
        by_key[key] = node["uuid"]
        alias[node["uuid"]] = node["uuid"]
        entities[node["uuid"]] = {
            "uuid": node["uuid"],
            "name": node.get("name", ""),
            "type": etype,
            "summary": node.get("summary", ""),
            "attributes": dict(node.get("attributes") or {}),
            "aliases": [],
        }

    links: List[Dict[str, str]] = []
    seen = set()
    for edge in graph_data.get("edges", []):
        src = alias.get(edge.get("source_node_uuid"))
        dst = alias.get(edge.get("target_node_uuid"))
        rel = edge.get("name") or edge.get("fact_type")
        if not src or not dst or src == dst or not rel:
            continue
        sig = (src, rel, dst)
        if sig in seen:
            continue
        seen.add(sig)
        links.append({"source": src, "type": rel, "target": dst, "fact": edge.get("fact", "")})

    by_type: Dict[str, List[str]] = defaultdict(list)
    for uuid, ent in entities.items():
        by_type[ent["type"]].append(uuid)

    out_links: Dict[str, List[Dict[str, str]]] = defaultdict(list)
    in_links: Dict[str, List[Dict[str, str]]] = defaultdict(list)
    for link in links:
        out_links[link["source"]].append(link)
        in_links[link["target"]].append(link)

    # The Internet zone (if the documents named one).
    internet = None
    for uuid in by_type.get("TrustBoundary", []):
        ent = entities[uuid]
        if "internet" in merge_key(ent["name"]) or str(ent["attributes"].get("zone_kind", "")).lower() == "internet":
            internet = uuid
            break

    # Entry points: what an outside attacker can reach directly.
    entry = set()
    if internet:
        for link in out_links[internet]:
            if link["type"] == "CONNECTS_TO":
                entry.add(link["target"])
        for link in in_links[internet]:
            if link["type"] in ("LOCATED_IN", "CONNECTS_TO"):
                entry.add(link["source"])
    for uuid, ent in entities.items():
        if ent["type"] in ("Asset", "Service") and str(ent["attributes"].get("exposure", "")).lower() in ("internet", "public"):
            entry.add(uuid)
    entry = {u for u in entry if entities[u]["type"] in ("Asset", "Service", "Account", "DataStore")}

    weaknesses_of: Dict[str, List[str]] = defaultdict(list)
    controls_of: Dict[str, List[str]] = defaultdict(list)
    detections_of: Dict[str, List[str]] = defaultdict(list)
    watchers_of: Dict[str, List[str]] = defaultdict(list)
    access_of: Dict[str, List[str]] = defaultdict(list)
    targets_of: Dict[str, List[str]] = defaultdict(list)
    for link in links:
        s, t, rel = link["source"], link["target"], link["type"]
        stype, ttype = entities[s]["type"], entities[t]["type"]
        if rel == "HAS_WEAKNESS":
            weaknesses_of[s].append(t)
        elif rel == "PROTECTED_BY":
            controls_of[s].append(t)
        elif rel == "MONITORED_BY":
            if ttype == "Detection":
                detections_of[s].append(t)
            elif stype == "Detection" and ttype in ("Person", "Organization"):
                watchers_of[s].append(t)
        elif rel in ACCESS_LINKS:
            access_of[s].append(t)
        elif rel == "TARGETS":
            targets_of[s].append(t)

    def _jewel_rank(uuid: str) -> int:
        attrs = entities[uuid]["attributes"]
        return SENSITIVITY_RANK.get(str(attrs.get("sensitivity", "")).lower(), 2)

    crown_jewels = sorted(by_type.get("DataStore", []), key=lambda u: (-_jewel_rank(u), entities[u]["name"]))

    all_text = " ".join(_text_of(e) for e in entities.values())
    off_hours_gap = bool(re.search(r"night|weekend|after hours|24/7", " ".join(
        _text_of(entities[u]) for u in by_type.get("Weakness", []))))

    return {
        "graph_id": graph_data.get("graph_id"),
        "entities": entities,
        "links": links,
        "by_type": dict(by_type),
        "internet": internet,
        "entry_points": sorted(entry, key=lambda u: entities[u]["name"]),
        "crown_jewels": crown_jewels,
        "weaknesses_of": dict(weaknesses_of),
        "controls_of": dict(controls_of),
        "detections_of": dict(detections_of),
        "watchers_of": dict(watchers_of),
        "access_of": dict(access_of),
        "targets_of": dict(targets_of),
        "off_hours_gap": off_hours_gap,
        "has_mfa_gaps": "no mfa" in all_text or "'mfa': 'no'" in all_text,
        "stats": {
            "entities": len(entities),
            "links": len(links),
            "merged_duplicates": sum(len(e["aliases"]) for e in entities.values()),
            "types": {k: len(v) for k, v in sorted(by_type.items())},
        },
    }


def names(world: Dict[str, Any], uuids: List[str]) -> List[str]:
    return [world["entities"][u]["name"] for u in uuids if u in world["entities"]]


def find_by_name(world: Dict[str, Any], name: str) -> Optional[str]:
    """uuid of the entity with this name or alias (case-insensitive, merge-key match)."""
    key = merge_key(name)
    for uuid, ent in world["entities"].items():
        if merge_key(ent["name"]) == key or any(merge_key(a) == key for a in ent["aliases"]):
            return uuid
    return None


def neighbourhood_facts(world: Dict[str, Any], uuid: str, limit: int = 25) -> List[str]:
    """Short 'A LINK B' lines around one entity, for LLM context."""
    ents = world["entities"]
    lines = []
    for link in world["links"]:
        if link["source"] == uuid or link["target"] == uuid:
            lines.append(f'{ents[link["source"]]["name"]} {link["type"]} {ents[link["target"]]["name"]}')
            if len(lines) >= limit:
                break
    return lines
