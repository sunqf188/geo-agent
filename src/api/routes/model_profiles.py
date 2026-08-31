"""模型画像 CRUD + 模块绑定（P2/T2.4）。

API Key 仅入参接收、落库后对外一律脱敏（返回 ***），契合密钥不落地展示的安全约定。
"""
from __future__ import annotations

from typing import Any, Dict, List

from fastapi import APIRouter, Body, HTTPException
from pydantic import BaseModel

from ...core.db.engine import SessionLocal, init_db
from ...core.db.models import ModelProfile as MP
from ...core.llm.factory import ModelProvider, _build_provider_llm
from ...core.llm.profile import ModelProfile
from .deps import require

router = APIRouter(prefix="/api/v1/model-profiles", tags=["模型画像"])


def _mask(key: str) -> str:
    return "***" if key else ""


def _serialize(mp: MP) -> Dict[str, Any]:
    return {
        "id": mp.id,
        "name": mp.name,
        "module": mp.module,
        "role": mp.role,
        "provider": mp.provider,
        "model": mp.model,
        "tier": mp.tier,
        "status": mp.status,
        "deploy_mode": mp.deploy_mode,
        "edge": mp.edge,
        "quantization": mp.quantization,
        "base_url": mp.base_url,
        "api_key": _mask(mp.api_key),
        "token_budget": mp.token_budget,
        "auto_run": mp.auto_run,
        "is_default": mp.is_default,
        "created_at": mp.created_at.isoformat() if mp.created_at else None,
    }


class ProfileIn(BaseModel):
    name: str = ""
    module: str = ""
    role: str = "reasoning"          # P9-E 任务角色：reasoning/embedding/classification/cleaning/validation
    provider: str = "mock"
    model: str = ""
    tier: str = "large"              # large=大模型 / small=小模型
    status: str = "active"          # active=启用 / disabled=停用
    deploy_mode: str = "api"         # api=直连API / mcp=MCP接入
    edge: str = ""                   # 边缘部署位置（如 localhost:8080），仅小模型/边缘生效
    quantization: str = ""           # 量化规格（如 int8/q4），仅小模型生效
    base_url: str = ""
    api_key: str = ""
    token_budget: int = 0
    auto_run: bool = True
    is_default: bool = False


@router.get("/stats", summary="模型调用用量（成本/配额统计）")
def usage(_: Dict[str, Any] = require("dashboard:view")) -> List[Dict[str, Any]]:
    from ...core.llm.usage import totals

    return totals()


@router.get("/registry", summary="按任务角色分组的可用模型注册表（前端双模型下拉）")
def registry(_: Dict[str, Any] = require("dashboard:view")) -> Dict[str, Any]:
    """P9-E G5：返回 active 画像，按 role 分组，供前端「大模型/小模型」双下拉选择。"""
    init_db()
    with SessionLocal() as s:
        rows = s.query(MP).filter_by(status="active").all()
        grouped: Dict[str, List[Dict[str, Any]]] = {}
        for r in rows:
            grouped.setdefault(r.role or "reasoning", []).append(_serialize(r))
        return {"roles": list(grouped.keys()), "by_role": grouped}


@router.get("/module/{module}/llm", summary="预览某模块生效的 LLM 画像")
def module_llm(module: str, _: Dict[str, Any] = require("dashboard:view")) -> Dict[str, Any]:
    from ...core.llm.factory import get_llm_for_module

    llm = get_llm_for_module(module)
    return {"module": module, "llm_type": type(llm).__name__}


@router.get("", summary="列出全部模型画像")
def list_profiles(_: Dict[str, Any] = require("dashboard:view")) -> List[Dict[str, Any]]:
    init_db()
    with SessionLocal() as s:
        rows = s.query(MP).all()
        return [_serialize(r) for r in rows]


@router.post("", summary="创建模型画像")
def create_profile(req: ProfileIn, _: Dict[str, Any] = require("dashboard:view")) -> Dict[str, Any]:
    init_db()
    with SessionLocal() as s:
        if req.is_default:
            for r in s.query(MP).filter_by(is_default=True):
                r.is_default = False
        mp = MP(
            name=req.name, module=req.module, role=req.role, provider=req.provider, model=req.model,
            tier=req.tier, status=req.status, deploy_mode=req.deploy_mode, edge=req.edge,
            quantization=req.quantization, base_url=req.base_url,
            api_key=req.api_key, token_budget=req.token_budget, auto_run=req.auto_run,
            is_default=req.is_default,
        )
        s.add(mp)
        s.commit()
        s.refresh(mp)
        return _serialize(mp)


@router.get("/{profile_id}", summary="获取单个模型画像")
def get_profile(profile_id: int, _: Dict[str, Any] = require("dashboard:view")) -> Dict[str, Any]:
    init_db()
    with SessionLocal() as s:
        mp = s.get(MP, profile_id)
        if not mp:
            raise HTTPException(status_code=404, detail="画像不存在")
        return _serialize(mp)


@router.put("/{profile_id}", summary="更新模型画像")
def update_profile(profile_id: int, req: ProfileIn, _: Dict[str, Any] = require("dashboard:view")) -> Dict[str, Any]:
    init_db()
    with SessionLocal() as s:
        mp = s.get(MP, profile_id)
        if not mp:
            raise HTTPException(status_code=404, detail="画像不存在")
        if req.is_default:
            for r in s.query(MP).filter_by(is_default=True):
                r.is_default = False
        for f in ("name", "module", "role", "provider", "model", "tier", "status",
                  "deploy_mode", "edge", "quantization", "base_url", "token_budget",
                  "auto_run", "is_default"):
            setattr(mp, f, getattr(req, f))
        if req.api_key:
            mp.api_key = req.api_key
        s.commit()
        return _serialize(mp)


@router.delete("/{profile_id}", summary="删除模型画像")
def delete_profile(profile_id: int, _: Dict[str, Any] = require("dashboard:view")):
    init_db()
    with SessionLocal() as s:
        mp = s.get(MP, profile_id)
        if not mp:
            raise HTTPException(status_code=404, detail="画像不存在")
        s.delete(mp)
        s.commit()
        return {"deleted": profile_id}


@router.post("/{profile_id}/bind", summary="绑定画像到模块（可指定任务角色）")
def bind_module(profile_id: int, body: Dict[str, str] = Body(default={}), _: Dict[str, Any] = require("dashboard:view")):
    init_db()
    module = body.get("module", "")
    role = body.get("role", "reasoning")
    with SessionLocal() as s:
        mp = s.get(MP, profile_id)
        if not mp:
            raise HTTPException(status_code=404, detail="画像不存在")
        mp.module = module
        mp.role = role
        s.commit()
        return _serialize(mp)


@router.post("/bind", summary="一键绑定（按 模块+角色 新建或更新画像）")
def upsert_bind(body: Dict[str, Any] = Body(default={}), _: Dict[str, Any] = require("dashboard:view")):
    """P9-E：按 (module, role) 幂等绑定。已存在则更新，否则新建。"""
    init_db()
    module = body.get("module", "")
    role = body.get("role", "reasoning")
    name = body.get("name") or f"{module or 'global'}/{role}"
    with SessionLocal() as s:
        mp = s.query(MP).filter_by(module=module, role=role).first()
        if not mp:
            mp = MP(module=module, role=role, name=name)
            s.add(mp)
        # copy_from：直接复用某画像的接入参数（前端「双模型绑定」一键复制小/大模型配置）
        src = None
        if body.get("copy_from"):
            src = s.get(MP, int(body["copy_from"]))
        if src:
            for f in ("provider", "model", "tier", "status", "deploy_mode",
                      "edge", "quantization", "base_url", "token_budget", "auto_run"):
                setattr(mp, f, getattr(src, f))
            if not body.get("api_key"):
                mp.api_key = src.api_key
        for f in ("name", "provider", "model", "tier", "status", "deploy_mode",
                  "edge", "quantization", "base_url", "token_budget", "auto_run"):
            if f in body:
                setattr(mp, f, body[f])
        if body.get("api_key"):
            mp.api_key = body["api_key"]
        s.commit()
        return _serialize(mp)


@router.post("/{profile_id}/test", summary="连通性与推理自测（P9-E 小模型/大模型/边缘）")
def test_profile(profile_id: int, _: Dict[str, Any] = require("dashboard:view")) -> Dict[str, Any]:
    """使用画像参数构造 LLM 并跑一次极小推理，返回连通性与耗时。"""
    init_db()
    with SessionLocal() as s:
        mp = s.get(MP, profile_id)
        if not mp:
            raise HTTPException(status_code=404, detail="画像不存在")
    from ...core.llm.mock import MockLLM

    try:
        llm = _build_provider_llm(
            ModelProvider(mp.provider),
            model=mp.model, base_url=mp.base_url, api_key=mp.api_key,
            deploy_mode=mp.deploy_mode, token_budget=mp.token_budget,
        )
    except Exception as e:
        return {"ok": False, "error": f"构造失败: {e}"}
    import time

    t0 = time.time()
    try:
        out = llm.chat("用一句话回复：连通正常。", task="profile_test")
        ok = bool(out) and not isinstance(llm, MockLLM)
        return {"ok": ok, "mock": isinstance(llm, MockLLM), "latency_ms": int((time.time() - t0) * 1000),
                "reply": (out or "")[:200]}
    except Exception as e:
        return {"ok": False, "mock": isinstance(llm, MockLLM), "latency_ms": int((time.time() - t0) * 1000),
                "error": str(e)[:200]}


@router.patch("/{profile_id}/status", summary="启用/停用画像（P9-E）")
def set_status(profile_id: int, body: Dict[str, str] = Body(default={}), _: Dict[str, Any] = require("dashboard:view")):
    init_db()
    status = body.get("status", "active")
    if status not in ("active", "disabled"):
        raise HTTPException(status_code=400, detail="status 仅支持 active/disabled")
    with SessionLocal() as s:
        mp = s.get(MP, profile_id)
        if not mp:
            raise HTTPException(status_code=404, detail="画像不存在")
        mp.status = status
        s.commit()
        return _serialize(mp)


@router.get("/module/{module}/llm", summary="预览某模块生效的 LLM 画像")
def module_llm(module: str, _: Dict[str, Any] = require("dashboard:view")) -> Dict[str, Any]:
    from ...core.llm.factory import get_llm_for_module

    llm = get_llm_for_module(module)
    return {"module": module, "llm_type": type(llm).__name__}
