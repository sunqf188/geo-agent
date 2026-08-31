"""向量库封装：默认 Chroma（本地文件，零依赖即可运行），可切换 Milvus（B5）。

真实模式（vector_store=milvus）：使用 pymilvus MilvusClient（支持本地 lite 或远程服务）。
导入/连接失败自动回退 Chroma，保证检索主流程不中断（Mock/降级原则）。
"""
from __future__ import annotations

import uuid
from typing import List

from ..config import settings
from ..llm.factory import get_embed_llm


class VectorStore:
    def __init__(self, collection: str = "geo_kb", merchant_id: int = 0, module_key: str | None = None):
        self.merchant_id = merchant_id
        # N9：按商家维度隔离向量空间（collection 命名空间）
        self.name = f"{collection}_m{merchant_id}" if merchant_id else collection
        # P9-E：向量化使用 embedding 角色小模型（无独立画像则回落轻量默认编码器，绝不误用大模型）
        self._llm = get_embed_llm(module_key)
        self._kind = "chroma"
        self._client = None
        self._collection = None
        if settings.vector_store.value == "milvus":
            self._init_milvus()
        if self._kind == "chroma":
            self._init_chroma()

    # ---------------- Chroma（默认/回退） ----------------
    def _init_chroma(self):
        import chromadb

        self._kind = "chroma"
        self._client = chromadb.PersistentClient(path=settings.chroma_path)
        self._collection = self._client.get_or_create_collection(self.name)

    # ---------------- Milvus（B5） ----------------
    def _init_milvus(self):
        try:
            from pymilvus import MilvusClient

            uri = settings.milvus_uri or "./milvus.db"
            self._mc = MilvusClient(uri=uri)
            self._kind = "milvus"
        except Exception:
            # 缺依赖/连接失败 -> 回退 Chroma
            self._init_chroma()

    def _ensure_milvus_collection(self, dim: int):
        if self._mc.has_collection(self.name):
            return
        self._mc.create_collection(
            self.name, dim,
            # 简单一致性：用 metric_type 余弦
            metric_type="COSINE",
        )

    def add_documents(self, docs: list[dict]) -> int:
        if not docs:
            return 0
        texts = [d["text"] for d in docs]
        metas = []
        for d in docs:
            m = dict(d.get("metadata", {}))
            m["merchant_id"] = self.merchant_id
            metas.append(m)
        embeddings = self._llm.embed(texts)

        if self._kind == "milvus":
            dim = len(embeddings[0])
            self._ensure_milvus_collection(dim)
            ids = [str(uuid.uuid4()) for _ in texts]
            self._mc.insert(self.name, [{"id": i, "vector": e, "text": t, "merchant_id": m.get("merchant_id")}
                                        for i, e, t, m in zip(ids, embeddings, texts, metas)])
            return len(ids)

        ids = [str(uuid.uuid4()) for _ in texts]
        self._collection.add(ids=ids, documents=texts, embeddings=embeddings, metadatas=metas)
        return len(ids)

    def search(self, query: str, top_k: int = 4) -> list[dict]:
        q_emb = self._llm.embed([query])[0]
        if self._kind == "milvus":
            res = self._mc.search(self.name, [q_emb], limit=top_k,
                                  filter=f"merchant_id == {self.merchant_id}" if self.merchant_id else "")
            out = []
            for hit in res[0]:
                out.append({"text": hit["entity"].get("text", ""),
                            "metadata": {"merchant_id": hit["entity"].get("merchant_id")},
                            "distance": hit["distance"]})
            return out

        where = {"merchant_id": self.merchant_id} if self.merchant_id else None
        res = self._collection.query(query_embeddings=[q_emb], n_results=top_k, where=where)
        out = []
        for doc, meta, dist in zip(
            res["documents"][0], res["metadatas"][0], res["distances"][0]
        ):
            out.append({"text": doc, "metadata": meta, "distance": dist})
        return out

    def count(self) -> int:
        if self._kind == "milvus":
            return self._mc.get_collection_stats(self.name).get("row_count", 0) \
                if self._mc.has_collection(self.name) else 0
        return self._collection.count()
