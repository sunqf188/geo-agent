"""M1 中台：套餐与多级分账计费接口。"""
from __future__ import annotations

from fastapi import APIRouter
from pydantic import BaseModel, Field

from ...core.config import settings
from ...services import billing as svc
from .deps import require

router = APIRouter(prefix="/api/v1/billing", tags=["计费/套餐"])


class PackageIn(BaseModel):
    name: str = Field(..., description="套餐名称")
    price: float = Field(..., description="价格")
    features: dict = Field({}, description="功能特性")


class OrderIn(BaseModel):
    merchant_id: int = Field(..., description="商户ID")
    package_id: int = Field(..., description="套餐ID")
    custom_price: float | None = Field(None, description="自定义价格")


# P9-A4：提现 / 发票
class WithdrawIn(BaseModel):
    tenant_id: int | None = Field(None, description="租户ID")
    merchant_id: int | None = Field(None, description="商户ID")
    amount: float = Field(0.0, description="提现金额")


class WithdrawApproveIn(BaseModel):
    approver: str = ""
    ok: bool = True
    note: str = ""


class InvoiceIn(BaseModel):
    tenant_id: int | None = Field(None, description="租户ID")
    merchant_id: int | None = Field(None, description="商户ID")
    title: str = ""
    tax_no: str = ""
    amount: float = 0.0


@router.post("/package", summary="创建套餐")
def create_package(p: PackageIn, _: str = require("billing:manage")):
    return {"package_id": svc.create_package(p.name, p.price, p.features)}


@router.post("/order", summary="创建订单")
def create_order(o: OrderIn, _: str = require("billing:manage")):
    return svc.create_order(o.merchant_id, o.package_id, o.custom_price)


@router.get("/quota", summary="查询配额")
def quota(merchant_id: int | None = None, tenant_id: int | None = None, user: dict = require("billing:manage")):
    # 鉴权开启时以令牌租户为准，防止越权查询
    eff_tenant = user.get("tenant_id") if settings.require_auth else tenant_id
    return svc.get_quota(merchant_id=merchant_id, tenant_id=eff_tenant)


@router.get("/orders", summary="列出订单")
def orders(tenant_id: int | None = None, user: dict = require("billing:manage")):
    eff_tenant = user.get("tenant_id") if settings.require_auth else tenant_id
    return svc.list_orders(tenant_id=eff_tenant)


@router.post("/withdraw", summary="提交佣金提现单据")
def withdraw(w: WithdrawIn, user: dict = require("billing:manage")):
    eff_tenant = user.get("tenant_id") if settings.require_auth else w.tenant_id
    return svc.create_withdraw(tenant_id=eff_tenant, merchant_id=w.merchant_id, amount=w.amount)


@router.get("/withdraws", summary="列出提现单据")
def withdraws(tenant_id: int | None = None, user: dict = require("billing:manage")):
    eff_tenant = user.get("tenant_id") if settings.require_auth else tenant_id
    return {"withdraws": svc.list_withdraws(tenant_id=eff_tenant)}


@router.post("/withdraw/{withdraw_id}/approve", summary="审核提现（通过/驳回）")
def approve_withdraw(withdraw_id: int, body: WithdrawApproveIn, user: dict = require("billing:manage")):
    from ...services.audit import record_audit

    record_audit(user.get("tenant_id"), "withdraw_approve",
                 f"withdraw_id={withdraw_id} approver={user.get('username','')} ok={body.ok}")
    return svc.approve_withdraw(withdraw_id, approver=user.get("username", ""), ok=body.ok, note=body.note)


@router.post("/invoice", summary="开具发票（抬头/税号）")
def invoice(i: InvoiceIn, user: dict = require("billing:manage")):
    eff_tenant = user.get("tenant_id") if settings.require_auth else i.tenant_id
    return svc.create_invoice(tenant_id=eff_tenant, merchant_id=i.merchant_id,
                              title=i.title, tax_no=i.tax_no, amount=i.amount)


@router.get("/invoices", summary="列出发票")
def invoices(tenant_id: int | None = None, user: dict = require("billing:manage")):
    eff_tenant = user.get("tenant_id") if settings.require_auth else tenant_id
    return {"invoices": svc.list_invoices(tenant_id=eff_tenant)}


# G9-A/B：配额状态 + 套餐层级查询
@router.get("/quota-status", summary="配额实时状态（G9-A）")
def quota_status(merchant_id: int = 0):
    from ...services.quota_enforcement import check_quota
    return check_quota(merchant_id)


@router.get("/tier", summary="商家套餐层级与门控状态（G9-B）")
def tier_status(merchant_id: int = 0):
    from ...services.tier_gating import gate_all
    return gate_all(merchant_id)


@router.post("/quota-consume", summary="手动扣减配额（G9-A）")
def quota_consume(merchant_id: int = 0, cost: int = 1, action: str = ""):
    from ...services.quota_enforcement import check_and_consume
    return check_and_consume(merchant_id, cost, action)


@router.post("/quota-reset", summary="重置月度配额（G9-C）")
def quota_reset(merchant_id: int = 0, monthly_limit: int = 10000):
    from ...services.quota_enforcement import reset_monthly
    return reset_monthly(merchant_id, monthly_limit)
