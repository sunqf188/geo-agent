"""G10-B：知识图谱实体 CRUD 服务。

白皮书要求「用户可手动编辑知识图谱实体，修正企业信息，从根源降低AI幻觉」。
当前 KG 仅支持批量构建，不支持用户手动增删改查。
本模块提供实体与关系的 CRUD 操作，供用户在 Web 界面编辑图谱。
"""
from __future__ import annotations

import json
import os
from typing import Any, Dict, List, Tuple

# KG 持久化路径
_KG_PATH = os.path.join("data", "knowledge_graph.json")


def _load_kg() -> Dict[str, Any]:
    if os.path.exists(_KG_PATH):
        try:
            with open(_KG_PATH, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return {"entities": {}, "relations": []}


def _save_kg(data: Dict[str, Any]) -> None:
    os.makedirs(os.path.dirname(_KG_PATH), exist_ok=True)
    with open(_KG_PATH, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def list_entities(merchant_id: int = 0) -> List[Dict[str, Any]]:
    """列出所有实体。"""
    kg = _load_kg()
    entities = kg.get("entities", {})
    return [{"entity": k, **v} for k, v in entities.items()]


def add_entity(entity: str, etype: str = "brand", attributes: Dict[str, Any] = None,
               merchant_id: int = 0) -> Dict[str, Any]:
    """添加实体。"""
    kg = _load_kg()
    entities = kg.get("entities", {})
    if entity in entities:
        return {"ok": False, "error": f"实体 '{entity}' 已存在"}
    entities[entity] = {"type": etype, "attributes": attributes or {}, "merchant_id": merchant_id}
    kg["entities"] = entities
    _save_kg(kg)
    return {"ok": True, "entity": entity, "type": etype}


def update_entity(entity: str, etype: str = None, attributes: Dict[str, Any] = None) -> Dict[str, Any]:
    """更新实体类型或属性。"""
    kg = _load_kg()
    entities = kg.get("entities", {})
    if entity not in entities:
        return {"ok": False, "error": f"实体 '{entity}' 不存在"}
    if etype:
        entities[entity]["type"] = etype
    if attributes:
        entities[entity].setdefault("attributes", {}).update(attributes)
    _save_kg(kg)
    return {"ok": True, "entity": entity}


def delete_entity(entity: str) -> Dict[str, Any]:
    """删除实体及其关联关系。"""
    kg = _load_kg()
    entities = kg.get("entities", {})
    if entity not in entities:
        return {"ok": False, "error": f"实体 '{entity}' 不存在"}
    del entities[entity]
    # 同时删除关联关系
    relations = [r for r in kg.get("relations", []) if r[0] != entity and r[2] != entity]
    kg["entities"] = entities
    kg["relations"] = relations
    _save_kg(kg)
    return {"ok": True}


def list_relations() -> List[Dict[str, str]]:
    """列出所有关系。"""
    kg = _load_kg()
    return [{"subject": r[0], "predicate": r[1], "object": r[2]} for r in kg.get("relations", [])]


def add_relation(subject: str, predicate: str, obj: str) -> Dict[str, Any]:
    """添加实体关系。"""
    kg = _load_kg()
    relations = kg.get("relations", [])
    # 去重
    for r in relations:
        if r[0] == subject and r[1] == predicate and r[2] == obj:
            return {"ok": False, "error": "关系已存在"}
    relations.append([subject, predicate, obj])
    kg["relations"] = relations
    _save_kg(kg)
    return {"ok": True, "subject": subject, "predicate": predicate, "object": obj}


def delete_relation(subject: str, predicate: str, obj: str) -> Dict[str, Any]:
    """删除实体关系。"""
    kg = _load_kg()
    relations = kg.get("relations", [])
    before = len(relations)
    relations = [r for r in relations if not (r[0] == subject and r[1] == predicate and r[2] == obj)]
    if len(relations) == before:
        return {"ok": False, "error": "关系不存在"}
    kg["relations"] = relations
    _save_kg(kg)
    return {"ok": True}


def get_entity_neighbors(entity: str) -> Dict[str, Any]:
    """获取实体的邻居节点（关系链路）。"""
    kg = _load_kg()
    neighbors = []
    for r in kg.get("relations", []):
        if r[0] == entity:
            neighbors.append({"direction": "out", "predicate": r[1], "target": r[2]})
        elif r[2] == entity:
            neighbors.append({"direction": "in", "predicate": r[1], "source": r[0]})
    entity_info = kg.get("entities", {}).get(entity, {})
    return {"entity": entity, "info": entity_info, "neighbors": neighbors, "neighbor_count": len(neighbors)}
