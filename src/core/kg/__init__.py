"""品牌知识图谱（P0/T0.1）：实体抽取、一致性校验、图谱构建。

默认规则化实现（零外部依赖，Mock 模式即可跑）；后续可替换为 LLM/NER 抽取器，
对外接口保持不变。
"""
from __future__ import annotations

from .consistency import ConsistencyCheck
from .extractor import EntityExtractor
from .graph import KnowledgeGraph

__all__ = ["EntityExtractor", "ConsistencyCheck", "KnowledgeGraph"]
