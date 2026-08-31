"""Agent 运行接口：支持全流程流水线 / 单 Agent 调度。"""
from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, HTTPException

from ...core.graph.state import GeoState
from ...core.graph.supervisor import Orchestrator
from ...memory.store import get_business, get_last_state, set_last_state
from ..schemas import RunRequest, RunResponse
from .deps import require

router = APIRouter(prefix="/api/v1/agents", tags=["智能体"])
_orchestrator = Orchestrator()


@router.post("/run", response_model=RunResponse, summary="运行 Agent 编排（流水线 / 单Agent / 全业务闭环）")
def run(req: RunRequest, user: dict = require("campaign:run")):
    state: GeoState = {
        "task_id": str(uuid.uuid4())[:8],
        "business": get_business(),
        "messages": [],
    }
    if req.user_query:
        state["messages"].append({"role": "user", "content": req.user_query})

    try:
        if req.mode == "single":
            if not req.agent:
                raise HTTPException(status_code=400, detail="single 模式下必须指定 agent 参数")
            state = _orchestrator.run_single(req.agent, state)
        elif req.mode == "full_loop":
            state = _orchestrator.run_full_loop(state)
        elif req.mode == "pipeline":
            state = _orchestrator.run_pipeline(state)
        else:
            raise HTTPException(status_code=400, detail=f"未知的 mode：{req.mode}")
    except Exception as e:  # 编排层未捕获的异常（如未知 agent）转为 500 可观测
        raise HTTPException(status_code=500, detail=f"运行失败：{e}") from e

    set_last_state(dict(state))
    # 节点级故障（已在 state.errors 记录）仍返回 200，但在响应体暴露
    errors = state.get("errors")
    error = state.get("error")
    return RunResponse(
        task_id=state.get("task_id", ""),
        current_agent=state.get("current_agent", ""),
        keywords=state.get("keywords", []),
        contents=state.get("contents", []),
        media=state.get("media", []),
        delivery_plan=state.get("delivery_plan"),
        leads=state.get("leads", []),
        report=state.get("report"),
        geo_report=state.get("geo_report"),
        aeo_report=state.get("aeo_report"),
        aio_profile=state.get("aio_profile"),
        geo_marketing=state.get("geo_marketing"),
        distribution=state.get("distribution"),
        attribution=state.get("attribution"),
        agency_material=state.get("agency_material"),
        quality_gate=state.get("quality_gate"),
        errors=errors,
        error=error,
        messages=state.get("messages", []),
    )


@router.get("/list", summary="列出全部智能体")
def list_agents():
    return {"agents": _orchestrator.list_agents()}


@router.get("/last", summary="获取上一次运行状态")
def last_state():
    return get_last_state() or {}


@router.get("/center", summary="Agent 智能管理中心数据（模块 + 绑定模型 + 最近运行）")
def agent_center(user: dict = require("dashboard:view")):
    """聚合 10 个模块子 Agent：展示绑定模型（大/小、API/MCP）、auto_run、最近一次运行。"""
    from ...core.db.engine import SessionLocal
    from ...core.db.models import InstructionTask, ModelProfile as MP
    from ...core.dispatch import get_hub

    hub = get_hub()
    templates = {m["key"]: m for m in hub.module_templates()}
    out = []
    try:
        with SessionLocal() as s:
            profs = {p.module: p for p in s.query(MP).all()}
            last = {}
            for t in s.query(InstructionTask).order_by(InstructionTask.id.desc()).limit(300):
                last.setdefault(t.module, {
                    "status": t.status, "action": t.action,
                    "created_at": t.created_at.isoformat() if t.created_at else None,
                })
    except Exception:
        profs, last = {}, {}
    for key, tmpl in templates.items():
        prof = profs.get(key)
        out.append({
            "key": key,
            "display_name": tmpl.get("display_name"),
            "description": tmpl.get("description"),
            "actions": tmpl.get("actions", []),
            "model": {
                "provider": prof.provider, "model": prof.model, "tier": prof.tier,
                "deploy_mode": prof.deploy_mode, "auto_run": prof.auto_run,
                "is_default": prof.is_default,
            } if prof else None,
            "last_run": last.get(key),
        })
    return {"agents": out}
