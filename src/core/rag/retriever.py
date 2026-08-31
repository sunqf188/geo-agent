"""检索器：在向量库之上提供带引用来源的上下文拼接，供内容/客服 Agent 使用。

G10-D：KG ↔ RAG 双向联动——将知识图谱上下文注入 RAG 检索结果。
"""
from __future__ import annotations

from .vectorstore import VectorStore


def retrieve(query: str, top_k: int = 4) -> list[dict]:
    try:
        return VectorStore().search(query, top_k=top_k)
    except Exception:  # 知识库为空或不可用时不阻断主流程
        return []


def _kg_context(query: str) -> str:
    """G10-D：从知识图谱中检索与 query 相关的实体/关系上下文。"""
    try:
        from ..kg.graph import KnowledgeGraph
        kg = KnowledgeGraph.load("data/knowledge_graph.json")
        ctx = kg.to_context()
        if not ctx:
            return ""
        # 简单关键词匹配：从 query 中提取关键词，匹配实体名
        keywords = [w for w in query.split() if len(w) >= 2]
        matched_lines = []
        for line in ctx.split("\n"):
            for kw in keywords:
                if kw in line:
                    matched_lines.append(line)
                    break
        if matched_lines:
            return "\n".join(matched_lines[:5])
    except Exception:
        pass
    return ""


def build_context(query: str, top_k: int = 4) -> str:
    hits = retrieve(query, top_k=top_k)
    parts = []
    # G10-D：先注入知识图谱上下文
    kg_ctx = _kg_context(query)
    if kg_ctx:
        parts.append(f"[知识图谱]\n{kg_ctx}")
    # 再拼接 RAG 向量库检索结果
    if hits:
        for i, h in enumerate(hits, 1):
            src = h["metadata"].get("source", "未知来源")
            parts.append(f"[引用{i}|{src}] {h['text']}")
    if not parts:
        return "（暂无私有知识库内容，使用通用行业知识生成）"
    return "\n".join(parts)
