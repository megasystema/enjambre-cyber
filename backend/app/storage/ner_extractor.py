"""
NER/RE Extractor — entity and relation extraction via local LLM

Replaces Zep Cloud's built-in NER/RE pipeline.
Uses LLMClient.chat_json() with a structured prompt to extract
entities and relations from text chunks, guided by the graph's ontology.
"""

import logging
from typing import Dict, Any, List, Optional

from ..utils.llm_client import LLMClient

logger = logging.getLogger('mirofish.ner_extractor')

# System prompt template for NER/RE extraction
_SYSTEM_PROMPT = """You are a Named Entity Recognition and Relation Extraction system.
Given a text and an ontology (entity types + relation types), extract all entities and relations.

ONTOLOGY:
{ontology_description}

RULES:
1. Only extract entity types and relation types defined in the ontology.
2. Normalize entity names: strip whitespace, use canonical form (e.g., "Jack Ma" not "ma jack").
3. Each entity must have: name, type (from ontology), and optional attributes.
4. Each relation must have: source entity name, target entity name, type (from ontology), and a fact sentence describing the relationship.
5. If no entities or relations are found, return empty lists.
6. Be precise — only extract what is explicitly stated or strongly implied in the text.{strict_rules}

Return ONLY valid JSON in this exact format:
{{
  "entities": [
    {{"name": "...", "type": "...", "attributes": {{"key": "value"}}}}
  ],
  "relations": [
    {{{relation_format}}}
  ]
}}"""

_RELATION_FORMAT = '"source": "...", "target": "...", "type": "...", "fact": "..."'
# Strict ontologies: each relation also states its endpoint types, and only the listed
# source -> target type pairs of each relation type are accepted.
_STRICT_RELATION_FORMAT = ('"source": "...", "source_type": "...", "target": "...", '
                           '"target_type": "...", "type": "...", "fact": "..."')
_STRICT_RULES = """
7. Every relation's source and target must also appear in "entities" with the same name and type.
8. Each relation type only connects the entity type pairs listed for it (source -> target).
   Use the direction shown; if no listed pair fits, leave the relation out."""

_FOCUS_PROMPT = """

FOCUS FOR THIS PASS: {focus}
Still return the entities at both ends of every relation you give."""

_USER_PROMPT = """Extract entities and relations from the following text:

{text}"""

_KNOWN_ENTITIES_PROMPT = """

Entities already in the graph from earlier parts of the document. When the text refers to one of
them, use exactly this name and type (you may still include it in "entities"):
{known}"""

# Most known entities listed in the prompt
_MAX_KNOWN_IN_PROMPT = 300


class NERExtractor:
    """Extract entities and relations from text using local LLM."""

    def __init__(self, llm_client: Optional[LLMClient] = None, max_retries: int = 2):
        self.llm = llm_client or LLMClient()
        self.max_retries = max_retries

    def extract(
        self,
        text: str,
        ontology: Dict[str, Any],
        known_entities: Optional[Dict[str, Dict[str, str]]] = None,
    ) -> Dict[str, Any]:
        """
        Extract entities and relations from text, guided by ontology.

        Args:
            text: Input text chunk
            ontology: Dict with 'entity_types' and 'relation_types' from graph
            known_entities: name_lower -> {name, type} already in the graph. Listed in the
                prompt, and used by strict ontologies to type relation endpoints.

        Returns:
            Dict with 'entities' and 'relations' lists:
            {
                "entities": [{"name": str, "type": str, "attributes": dict}],
                "relations": [{"source": str, "target": str, "type": str, "fact": str}]
            }
        """
        if not text or not text.strip():
            return {"entities": [], "relations": []}

        # One general pass, then any focused passes the ontology asks for (cyber mode uses
        # them so weaknesses and threats are not skipped). Results are merged.
        passes = [None] + list(ontology.get("focus_passes") or [])
        entities: List[Dict[str, Any]] = []
        relations: List[Dict[str, Any]] = []
        index: Dict[str, int] = {}
        for focus in passes:
            part = self._extract_once(text, ontology, known_entities, focus)
            for e in part["entities"]:
                key = e["name"].lower()
                if key not in index:
                    index[key] = len(entities)
                    entities.append(e)
                else:
                    old = entities[index[key]]
                    if old["type"] == "Entity" and e["type"] != "Entity":
                        old["type"] = e["type"]
                    if not old.get("attributes") and e.get("attributes"):
                        old["attributes"] = e["attributes"]
            relations.extend(part["relations"])

        cleaned = {"entities": entities, "relations": relations}
        if ontology.get("strict"):
            cleaned = self._apply_strict(cleaned, ontology, known_entities or {})
        return cleaned

    def _extract_once(
        self,
        text: str,
        ontology: Dict[str, Any],
        known_entities: Optional[Dict[str, Dict[str, str]]],
        focus: Optional[str],
    ) -> Dict[str, Any]:
        """One LLM extraction call (with retries), validated but not yet strict-filtered."""
        strict = bool(ontology.get("strict"))
        ontology_desc = self._format_ontology(ontology)
        system_msg = _SYSTEM_PROMPT.format(
            ontology_description=ontology_desc,
            strict_rules=_STRICT_RULES if strict else "",
            relation_format=_STRICT_RELATION_FORMAT if strict else _RELATION_FORMAT,
        )
        user_msg = _USER_PROMPT.format(text=text.strip())
        if known_entities:
            listed = list(known_entities.values())[:_MAX_KNOWN_IN_PROMPT]
            user_msg += _KNOWN_ENTITIES_PROMPT.format(
                known="\n".join(f"- {k['name']} ({k['type']})" for k in listed))
        if focus:
            user_msg += _FOCUS_PROMPT.format(focus=focus)

        messages = [
            {"role": "system", "content": system_msg},
            {"role": "user", "content": user_msg},
        ]

        last_error = None
        for attempt in range(self.max_retries + 1):
            try:
                result = self.llm.chat_json(
                    messages=messages,
                    temperature=0.1,  # Low temp for extraction precision
                    max_tokens=4096,
                )
                return self._validate_and_clean(result, ontology)

            except ValueError as e:
                last_error = e
                logger.warning(
                    f"NER extraction failed (attempt {attempt + 1}): invalid JSON — {e}"
                )
            except Exception as e:
                last_error = e
                logger.error(f"NER extraction error: {e}")
                if attempt >= self.max_retries:
                    break

        logger.error(
            f"NER extraction failed after {self.max_retries + 1} attempts: {last_error}"
        )
        return {"entities": [], "relations": []}

    def _format_ontology(self, ontology: Dict[str, Any]) -> str:
        """Format ontology dict into readable text for the LLM prompt."""
        parts = []

        entity_types = ontology.get("entity_types", [])
        if entity_types:
            parts.append("Entity Types:")
            for et in entity_types:
                if isinstance(et, dict):
                    name = et.get("name", str(et))
                    desc = et.get("description", "")
                    attrs = et.get("attributes", [])
                    line = f"  - {name}"
                    if desc:
                        line += f": {desc}"
                    if attrs:
                        attr_names = [a.get("name", str(a)) if isinstance(a, dict) else str(a) for a in attrs]
                        line += f" (attributes: {', '.join(attr_names)})"
                    parts.append(line)
                else:
                    parts.append(f"  - {et}")

        relation_types = ontology.get("relation_types", ontology.get("edge_types", []))
        if relation_types:
            parts.append("\nRelation Types:")
            for rt in relation_types:
                if isinstance(rt, dict):
                    name = rt.get("name", str(rt))
                    desc = rt.get("description", "")
                    source_targets = rt.get("source_targets", [])
                    line = f"  - {name}"
                    if desc:
                        line += f": {desc}"
                    if source_targets:
                        st_strs = [f"{st.get('source', '?')} → {st.get('target', '?')}" for st in source_targets]
                        line += f" ({', '.join(st_strs)})"
                    parts.append(line)
                else:
                    parts.append(f"  - {rt}")

        if not parts:
            parts.append("No specific ontology defined. Extract all entities and relations you find.")

        # Optional mode-specific guidance (cyber mode's security ontology carries some)
        hints = ontology.get("extraction_hints") or []
        if hints:
            parts.append("\nExtraction guidance:")
            parts.extend(f"  - {h}" for h in hints)

        return "\n".join(parts)

    def _validate_and_clean(
        self, result: Dict[str, Any], ontology: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Validate and normalize LLM output."""
        entities = result.get("entities", [])
        relations = result.get("relations", [])

        # Get valid type names from ontology
        valid_entity_types = set()
        for et in ontology.get("entity_types", []):
            if isinstance(et, dict):
                valid_entity_types.add(et.get("name", "").strip())
            else:
                valid_entity_types.add(str(et).strip())

        valid_relation_types = set()
        for rt in ontology.get("relation_types", ontology.get("edge_types", [])):
            if isinstance(rt, dict):
                valid_relation_types.add(rt.get("name", "").strip())
            else:
                valid_relation_types.add(str(rt).strip())

        # Clean entities
        cleaned_entities = []
        seen_names = set()
        for entity in entities:
            if not isinstance(entity, dict):
                continue
            name = str(entity.get("name", "")).strip()
            etype = str(entity.get("type", "Entity")).strip()
            if not name:
                continue

            # Deduplicate by normalized name
            name_lower = name.lower()
            if name_lower in seen_names:
                continue
            seen_names.add(name_lower)

            # If ontology has types, warn but keep entities with unknown types
            if valid_entity_types and etype not in valid_entity_types:
                logger.debug(f"Entity '{name}' has type '{etype}' not in ontology, keeping anyway")

            cleaned_entities.append({
                "name": name,
                "type": etype,
                "attributes": entity.get("attributes", {}),
            })

        # Clean relations
        cleaned_relations = []
        entity_names_lower = {e["name"].lower() for e in cleaned_entities}
        for relation in relations:
            if not isinstance(relation, dict):
                continue
            source = str(relation.get("source", "")).strip()
            target = str(relation.get("target", "")).strip()
            rtype = str(relation.get("type", "RELATED_TO")).strip()
            fact = str(relation.get("fact", "")).strip()

            if not source or not target:
                continue

            # Ensure source and target entities exist
            # (they might not if LLM hallucinated a relation without the entity)
            # (strict ontologies ask for source_type/target_type, used here when valid)
            for end, declared in ((source, relation.get("source_type")),
                                  (target, relation.get("target_type"))):
                if end.lower() not in entity_names_lower:
                    declared = str(declared or "").strip()
                    cleaned_entities.append({
                        "name": end,
                        "type": declared if declared in valid_entity_types else "Entity",
                        "attributes": {},
                    })
                    entity_names_lower.add(end.lower())

            cleaned_relations.append({
                "source": source,
                "target": target,
                "type": rtype,
                "fact": fact or f"{source} {rtype} {target}",
            })

        return {
            "entities": cleaned_entities,
            "relations": cleaned_relations,
        }

    @staticmethod
    def _apply_strict(
        extraction: Dict[str, Any],
        ontology: Dict[str, Any],
        known_entities: Dict[str, Dict[str, str]],
    ) -> Dict[str, Any]:
        """
        For ontologies marked "strict" (cyber mode):
        - drop entities whose type is not in the ontology;
        - keep a relation only if its type exists and its endpoints have types the ontology allows
          for it; a relation that is only backwards is turned around;
        - endpoints may be entities from earlier chunks (known_entities); they are added to the
          entity list so the storage can link them, with empty attributes (which keep the old ones);
        - drop duplicate relations.
        """
        valid_types = {et.get("name") for et in ontology.get("entity_types", []) if isinstance(et, dict)}
        allowed: Dict[str, set] = {}
        for rt in ontology.get("relation_types", ontology.get("edge_types", [])):
            if isinstance(rt, dict):
                allowed[rt.get("name")] = {
                    (st.get("source"), st.get("target")) for st in rt.get("source_targets", [])
                }

        # Tidy names so near-duplicates merge: "A disgruntled former employee" and
        # "Weakness: RDP open to internet" become "Disgruntled former employee" and "RDP open to internet"
        def tidy(name: str) -> str:
            name = name.strip()
            for t in valid_types:
                if name.lower().startswith(t.lower() + ":"):
                    name = name[len(t) + 1:].strip()
            for article in ("a ", "an ", "the "):
                if name.lower().startswith(article) and len(name) > len(article) + 2:
                    name = name[len(article)].upper() + name[len(article) + 1:]
                    break
            return name

        for e in extraction["entities"]:
            e["name"] = tidy(e["name"])
        for r in extraction["relations"]:
            r["source"], r["target"] = tidy(r["source"]), tidy(r["target"])
        # The same entity may now appear twice: keep the first
        unique: Dict[str, Dict[str, Any]] = {}
        for e in extraction["entities"]:
            unique.setdefault(e["name"].lower(), e)
        extraction = {"entities": list(unique.values()), "relations": extraction["relations"]}

        entities = [e for e in extraction["entities"] if e["type"] in valid_types]
        # A name already in the graph keeps its first type (a node must not gain a second type)
        for e in entities:
            known = known_entities.get(e["name"].lower())
            if known and known["type"] in valid_types:
                e["type"] = known["type"]
        types = {k: v["type"] for k, v in known_entities.items()}
        types.update({e["name"].lower(): e["type"] for e in entities})
        in_chunk = {e["name"].lower() for e in entities}
        untyped = {e["name"].lower(): e for e in extraction["entities"] if e["type"] not in valid_types}

        relations, seen = [], set()
        dropped = 0
        for r in extraction["relations"]:
            rtype = r["type"]
            src, tgt = r["source"], r["target"]
            st, tt = types.get(src.lower()), types.get(tgt.lower())
            pairs = allowed.get(rtype)
            if pairs is None:
                dropped += 1
                continue
            # An end without a type gets one when the relation allows only one type there
            # (e.g. the target of HAS_WEAKNESS can only be a Weakness).
            if st is None and tt is not None:
                options = {s for s, t in pairs if t == tt}
                if len(options) == 1:
                    st = options.pop()
            elif tt is None and st is not None:
                options = {t for s, t in pairs if s == st}
                if len(options) == 1:
                    tt = options.pop()
            if st is None or tt is None:
                dropped += 1
                continue
            for name, inferred in ((src, st), (tgt, tt)):
                key = name.lower()
                if key not in types:
                    types[key] = inferred
                    base = untyped.get(key, {"name": name, "attributes": {}})
                    entities.append({"name": base["name"], "type": inferred,
                                     "attributes": base.get("attributes", {})})
                    in_chunk.add(key)
            if (st, tt) not in pairs:
                if (tt, st) in pairs:
                    src, tgt = tgt, src
                else:
                    dropped += 1
                    continue
            key = (src.lower(), rtype, tgt.lower())
            if key in seen:
                continue
            seen.add(key)
            for name in (src, tgt):
                if name.lower() not in in_chunk:
                    known = known_entities[name.lower()]
                    entities.append({"name": known["name"], "type": known["type"], "attributes": {}})
                    in_chunk.add(name.lower())
            relations.append({**r, "source": src, "target": tgt})

        if dropped:
            logger.info(f"Strict ontology: dropped {dropped} relation(s) with unknown or disallowed types")
        return {"entities": entities, "relations": relations}
