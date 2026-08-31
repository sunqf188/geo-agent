"""知识图谱（P0/T0.1）：聚合实体与关系，输出可供 RAG/llms.txt 复用的上下文。"""
from __future__ import annotations

import json
import os
from typing import Any, Dict, List, Tuple

from .extractor import EntityExtractor


class KnowledgeGraph:
    def __init__(self) -> None:
        self._docs: Dict[str, List[Dict[str, Any]]] = {}
        self._entities: Dict[str, Dict[str, Any]] = {}
        self._relations: List[Tuple[str, str, str]] = []
        self._extractor = EntityExtractor()

    def add_document(self, doc_id: str, text: str) -> List[Dict[str, Any]]:
        ents = self._extractor.extract(text)
        self._docs[doc_id] = ents
        for e in ents:
            self._entities.setdefault(e["entity"], e)
        self._infer_relations(doc_id, ents)
        return ents

    def _infer_relations(self, doc_id: str, ents: List[Dict[str, Any]]) -> None:
        brands = [e for e in ents if e["type"] in ("brand", "organization")]
        products = [e for e in ents if e["type"] == "product"]
        locations = [e for e in ents if e["type"] == "location"]
        for b in brands:
            for p in products:
                self._relations.append((b["entity"], "提供", p["entity"]))
            for l in locations:
                self._relations.append((b["entity"], "位于", l["entity"]))

    def entities(self) -> List[Dict[str, Any]]:
        return list(self._entities.values())

    def relations(self) -> List[Dict[str, str]]:
        return [{"subject": s, "predicate": p, "object": o} for s, p, o in self._relations]

    def merge(self, other: "KnowledgeGraph") -> None:
        for doc_id, ents in other._docs.items():
            self.add_document(doc_id, _rebuild_text(ents))

    def to_context(self) -> str:
        lines = []
        for e in self._entities.values():
            lines.append(f"- {e['type']}: {e['entity']}")
        for s, p, o in self._relations:
            lines.append(f"- {s} {p} {o}")
        return "\n".join(lines)

    def save(self, path: str) -> None:
        payload = {
            "entities": self._entities,
            "relations": [list(r) for r in self._relations],
        }
        with open(path, "w", encoding="utf-8") as f:
            json.dump(payload, f, ensure_ascii=False, indent=2)

    @classmethod
    def load(cls, path: str) -> "KnowledgeGraph":
        kg = cls()
        if not os.path.exists(path):
            return kg
        with open(path, "r", encoding="utf-8") as f:
            payload = json.load(f)
        for e in payload.get("entities", {}).values():
            kg._entities[e["entity"]] = e
        for r in payload.get("relations", []):
            kg._relations.append(tuple(r))
        return kg


def _rebuild_text(ents: List[Dict[str, Any]]) -> str:
    return " ".join(e["entity"] for e in ents)
