"""指令调度中枢。

职责：
- 接收用户指令 -> 落库 InstructionTask -> 按优先级进入对应模块队列
- 高优车道（用户指令）优先于低优车道（自动任务）被消费
- 驱动模块子 Agent 执行指令，回写结果与状态
"""
from __future__ import annotations

import logging
import threading
from typing import Any, Dict, List, Optional

from .db.engine import SessionLocal
from .db.models import AuditLog, InstructionTask
from .taskqueue import AgentTaskQueue

logger = logging.getLogger(__name__)


def _serialize(t: InstructionTask) -> Dict[str, Any]:
    return {
        "id": t.id,
        "module": t.module,
        "action": t.action,
        "payload": t.payload,
        "priority": t.priority,
        "status": t.status,
        "result": t.result,
        "error": t.error,
        "created_by": t.created_by,
        "created_at": t.created_at.isoformat() if t.created_at else None,
    }


class InstructionHub:
    def __init__(self) -> None:
        self._modules: Dict[str, Any] = {}
        self._queues: Dict[str, AgentTaskQueue] = {}
        self._lock = threading.Lock()

    # ---- 注册 ----
    def register_module(self, agent) -> None:
        self._modules[agent.module_key] = agent
        self._queues[agent.module_key] = AgentTaskQueue()

    # ---- 审计 ----
    @staticmethod
    def _audit(action: str, detail: str, actor: str = "") -> None:
        try:
            with SessionLocal() as s:
                s.add(AuditLog(action=action, detail=detail, user_id=None))
                s.commit()
        except Exception as e:  # 审计失败不应影响主流程
            logger.warning("审计写入失败: %s", e)

    @property
    def modules(self) -> Dict[str, Any]:
        return self._modules

    def module_templates(self) -> List[Dict[str, Any]]:
        out = []
        for k, a in self._modules.items():
            out.append({
                "key": k,
                "display_name": getattr(a, "display_name", k),
                "description": getattr(a, "description", ""),
                "actions": list(getattr(a, "action_map", {}).keys()),
            })
        return out

    # ---- 提交 ----
    def submit(self, module: str, action: str = "", payload: Optional[dict] = None,
               user: str = "", priority: int = 1) -> Dict[str, Any]:
        if module not in self._modules:
            raise ValueError(f"未知模块: {module}")
        with SessionLocal() as s:
            t = InstructionTask(
                module=module, action=action, payload=payload or {},
                priority=int(priority), status="pending", created_by=user,
            )
            s.add(t)
            s.commit()
            s.refresh(t)
            tid = t.id
        with self._lock:
            q = self._queues[module]
            if int(priority) >= 1:
                q.enqueue_priority(tid)
            else:
                q.enqueue_auto(tid)
        self._audit("instruction.submit", f"module={module} action={action} priority={priority} by={user}", user)
        return {"task_id": tid, "module": module, "status": "pending"}

    # ---- 读取 ----
    def get_task(self, tid: int) -> Optional[Dict[str, Any]]:
        with SessionLocal() as s:
            t = s.get(InstructionTask, tid)
            return _serialize(t) if t else None

    # ---- 执行单条 ----
    def process_task(self, tid: int) -> Dict[str, Any]:
        agent = None
        with SessionLocal() as s:
            t = s.get(InstructionTask, tid)
            if not t:
                return {"error": "任务不存在"}
            if t.status == "done":
                return _serialize(t)
            agent = self._modules.get(t.module)
        if not agent:
            return {"error": f"模块缺失: {t.module}"}
        return self._execute(t.module, tid)

    # ---- 按模块消费队列（高优优先）----
    def process_next(self, module: Optional[str] = None, limit: int = 50) -> Dict[str, Any]:
        modules = [module] if module else list(self._queues.keys())
        processed = 0
        for m in modules:
            q = self._queues.get(m)
            if not q:
                continue
            while processed < limit:
                with self._lock:
                    item, _ = q.pop()
                if item is None:
                    break
                self._execute(m, item)
                processed += 1
        return {"processed": processed}

    # ---- 立即执行（供 Orchestrator/控制台调用，不走队列）----
    def run_module(self, name: str, instruction: Dict[str, Any]) -> Dict[str, Any]:
        agent = self._modules.get(name)
        if not agent:
            raise ValueError(f"未知模块: {name}")
        return agent.run_instruction(instruction)

    # ---- 自动任务（低优车道）----
    def run_auto_all(self) -> Dict[str, Any]:
        out = {}
        for name, agent in self._modules.items():
            if not self._auto_run_enabled(name):
                out[name] = {"skipped": "auto_run disabled"}
                continue
            try:
                out[name] = agent.run_auto()
            except Exception as e:
                out[name] = {"error": str(e)}
        return out

    # ---- auto_run 开关（按模块模型画像）----
    def _auto_run_enabled(self, module_key: str) -> bool:
        try:
            from .db.engine import SessionLocal
            from .db.models import ModelProfile as MP

            with SessionLocal() as s:
                prof = s.query(MP).filter_by(module=module_key).first()
                if prof is not None:
                    return bool(prof.auto_run)
        except Exception:
            pass
        return True  # 无画像默认允许自动运行

    # ---- 单模块一轮：高优（用户指令）优先，无则按 auto_run 跑一次自动 ----
    def run_module_cycle(self, module_key: str) -> Dict[str, Any]:
        q = self._queues.get(module_key)
        if q is not None:
            with self._lock:
                item, is_priority = q.pop()
            if item is not None:
                self._execute(module_key, item)
                return {"module": module_key, "ran": "instruction" if is_priority else "auto"}
        if self._auto_run_enabled(module_key):
            try:
                agent = self._modules.get(module_key)
                if agent is not None:
                    agent.run_auto()
                    return {"module": module_key, "ran": "auto"}
            except Exception as e:
                logger.warning("模块 %s 自动任务失败: %s", module_key, e)
                return {"module": module_key, "ran": "auto_error", "error": str(e)}
        return {"module": module_key, "ran": "idle"}

    # ---- 内部执行 ----
    def _execute(self, module: str, tid: int) -> Dict[str, Any]:
        agent = None
        with SessionLocal() as s:
            t = s.get(InstructionTask, tid)
            if not t:
                return {"error": "任务不存在"}
            if t.status in ("running", "done"):
                return _serialize(t)
            agent = self._modules.get(t.module)
        if not agent:
            return {"error": f"模块缺失: {t.module}"}
        with SessionLocal() as s:
            t = s.get(InstructionTask, tid)
            if not t:
                return {"error": "任务不存在"}
            if t.status in ("running", "done"):
                return _serialize(t)
            t.status = "running"
            s.commit()
            try:
                instruction = {"action": t.action, "payload": t.payload or {}}
                result = agent.run_instruction(instruction)
                t.result = result
                t.status = "done"
                s.commit()
                self._audit("instruction.process", f"task={tid} module={module} status=done", t.created_by)
                return _serialize(t)
            except Exception as e:
                t.status = "failed"
                t.error = str(e)
                s.commit()
                self._audit("instruction.process", f"task={tid} module={module} status=failed error={e}", t.created_by)
                logger.exception("指令任务 %s 执行失败", tid)
                return {"task_id": tid, "status": "failed", "error": str(e)}


_hub: Optional[InstructionHub] = None


def get_hub() -> InstructionHub:
    global _hub
    if _hub is None:
        _hub = InstructionHub()
        register_all_modules(_hub)
    return _hub


def register_all_modules(hub: InstructionHub) -> None:
    from ..agents.modules.knowledge_asset import KnowledgeAssetModule
    from ..agents.modules.insight_strategy import InsightStrategyModule
    from ..agents.modules.content_production import ContentProductionModule
    from ..agents.modules.distribution import DistributionModule
    from ..agents.modules.monitoring import MonitoringModule
    from ..agents.modules.optimization import OptimizationModule
    from ..agents.modules.compliance import ComplianceModule
    from ..agents.modules.system_admin import SystemAdminModule
    from ..agents.modules.crm import CrmModule
    from ..agents.modules.location_marketing import LocationMarketingModule
    from ..agents.modules.business_conversion import BusinessConversionModule

    for cls in (
        KnowledgeAssetModule, InsightStrategyModule, ContentProductionModule,
        DistributionModule, MonitoringModule, OptimizationModule,
        ComplianceModule, SystemAdminModule, CrmModule, LocationMarketingModule,
        BusinessConversionModule,
    ):
        hub.register_module(cls())


class DispatchWorker:
    """后台 worker：持续消费各模块高优（用户指令）队列，确保「指令优先于自动任务」；

    仅当某模块无待执行指令且 auto_run 开启时，才周期性跑一次自动任务。
    """

    def __init__(self, hub: "InstructionHub", interval: int = 3, auto_every: int = 20) -> None:
        self._hub = hub
        self._interval = interval
        self._auto_every = auto_every
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self._lock = threading.Lock()
        self._tick = 0

    def _loop(self) -> None:
        while not self._stop.wait(self._interval):
            self._tick += 1
            do_auto = self._tick % self._auto_every == 0
            for module in list(self._hub._queues.keys()):
                try:
                    if do_auto:
                        self._hub.run_module_cycle(module)
                    else:
                        # 非自动轮次：仅 draining 高优（用户指令）队列
                        q = self._hub._queues.get(module)
                        if q is not None:
                            with self._hub._lock:
                                item, _ = q.pop()
                            if item is not None:
                                self._hub._execute(module, item)
                except Exception as e:  # 单模块异常不影响整体
                    logger.warning("worker cycle error %s: %s", module, e)

    def start(self) -> None:
        with self._lock:
            if self._thread and self._thread.is_alive():
                return
            self._stop.clear()
            self._thread = threading.Thread(target=self._loop, daemon=True)
            self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        t = self._thread
        if t and t.is_alive():
            t.join(timeout=5)
        self._thread = None


_worker: Optional["DispatchWorker"] = None


def get_worker() -> "DispatchWorker":
    global _worker
    if _worker is None:
        _worker = DispatchWorker(get_hub())
    return _worker
    def _execute(self, module: str, tid: int) -> Dict[str, Any]:
        agent = self._modules.get(module)
        if not agent:
            return {"error": f"模块缺失: {module}"}
        with SessionLocal() as s:
            t = s.get(InstructionTask, tid)
            if not t:
                return {"error": "任务不存在"}
            if t.status in ("running", "done"):
                return _serialize(t)
            t.status = "running"
            s.commit()
            try:
                instruction = {"action": t.action, "payload": t.payload or {}}
                result = agent.run_instruction(instruction)
                t.result = result
                t.status = "done"
                s.commit()
                self._audit("instruction.process", f"task={tid} module={module} status=done", t.created_by)
                return _serialize(t)
            except Exception as e:
                t.status = "failed"
                t.error = str(e)
                s.commit()
                self._audit("instruction.process", f"task={tid} module={module} status=failed error={e}", t.created_by)
                logger.exception("指令任务 %s 执行失败", tid)
                return {"task_id": tid, "status": "failed", "error": str(e)}


_hub: Optional[InstructionHub] = None


def get_hub() -> InstructionHub:
    global _hub
    if _hub is None:
        _hub = InstructionHub()
        register_all_modules(_hub)
    return _hub


def register_all_modules(hub: InstructionHub) -> None:
    from ..agents.modules.knowledge_asset import KnowledgeAssetModule
    from ..agents.modules.insight_strategy import InsightStrategyModule
    from ..agents.modules.content_production import ContentProductionModule
    from ..agents.modules.distribution import DistributionModule
    from ..agents.modules.monitoring import MonitoringModule
    from ..agents.modules.optimization import OptimizationModule
    from ..agents.modules.compliance import ComplianceModule
    from ..agents.modules.system_admin import SystemAdminModule
    from ..agents.modules.crm import CrmModule
    from ..agents.modules.location_marketing import LocationMarketingModule
    from ..agents.modules.business_conversion import BusinessConversionModule

    for cls in (
        KnowledgeAssetModule, InsightStrategyModule, ContentProductionModule,
        DistributionModule, MonitoringModule, OptimizationModule,
        ComplianceModule, SystemAdminModule, CrmModule, LocationMarketingModule,
        BusinessConversionModule,
    ):
        hub.register_module(cls())
