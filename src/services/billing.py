"""计费与多级分账服务：套餐、订单、佣金自动拆分、AI 配额管控。"""
from __future__ import annotations

from typing import List

from src.core.db.engine import SessionLocal
from src.core.db.models import Merchant, Order, Package, Quota, Tenant, WithdrawRecord, Invoice


def create_package(name: str, price: float, features: dict | None = None) -> int:
    with SessionLocal() as s:
        p = Package(name=name, price=price, features=features or {})
        s.add(p)
        s.commit()
        return p.id


def create_order(merchant_id: int, package_id: int, custom_price: float | None = None) -> dict:
    """下单并按租户佣金比例自动拆分佣金。"""
    with SessionLocal() as s:
        m = s.get(Merchant, merchant_id)
        if not m:
            raise ValueError("商家不存在")
        pkg = s.get(Package, package_id)
        if not pkg:
            raise ValueError("套餐不存在")
        amount = custom_price if custom_price is not None else pkg.price
        tenant = s.get(Tenant, m.tenant_id) if m.tenant_id else None
        rate = tenant.commission_rate if tenant else 0.3
        commission = round(amount * rate, 2)
        o = Order(
            merchant_id=merchant_id,
            tenant_id=m.tenant_id,
            package_id=package_id,
            amount=amount,
            commission_rate=rate,
            commission_amount=commission,
            status="paid",
        )
        s.add(o)
        s.commit()
        return {
            "order_id": o.id,
            "amount": amount,
            "commission_rate": rate,
            "commission_amount": commission,
            "merchant_settle": round(amount - commission, 2),
        }


def get_quota(merchant_id: int | None = None, tenant_id: int | None = None) -> dict:
    if not merchant_id and not tenant_id:
        raise ValueError("必须指定 merchant_id 或 tenant_id 之一，避免跨租户共享配额行")
    with SessionLocal() as s:
        q = s.query(Quota).filter(
            (Quota.merchant_id == merchant_id) if merchant_id else (Quota.tenant_id == tenant_id)
        ).first()
        if not q:
            q = Quota(merchant_id=merchant_id, tenant_id=tenant_id, used=0, limit=10000)
            s.add(q)
            s.commit()
        return {"used": q.used, "limit": q.limit, "remaining": q.limit - q.used}


def consume_quota(amount: int = 1, merchant_id: int | None = None, tenant_id: int | None = None) -> dict:
    if not merchant_id and not tenant_id:
        raise ValueError("必须指定 merchant_id 或 tenant_id 之一，避免跨租户共享配额行")
    with SessionLocal() as s:
        q = s.query(Quota).filter(
            (Quota.merchant_id == merchant_id) if merchant_id else (Quota.tenant_id == tenant_id)
        ).first()
        if not q:
            q = Quota(merchant_id=merchant_id, tenant_id=tenant_id, used=0, limit=10000)
            s.add(q)
            s.commit()
        if q.used + amount > q.limit:
            return {"ok": False, "reason": "配额不足", "used": q.used, "limit": q.limit}
        q.used += amount
        s.commit()
        return {"ok": True, "used": q.used, "limit": q.limit}


def list_orders(tenant_id: int | None = None) -> List[dict]:
    with SessionLocal() as s:
        q = s.query(Order)
        if tenant_id:
            q = q.filter(Order.tenant_id == tenant_id)
        return [
            {"order_id": o.id, "amount": o.amount, "commission": o.commission_amount, "status": o.status}
            for o in q.all()
        ]


# P6/N10：月额度重置 + 计费失败不扣费
def reset_monthly_quota(merchant_id: int, monthly_limit: int) -> dict:
    """按自然月重置商家 AI 额度（无论租户是否共享，必须绑定 merchant 避免串租户）。"""
    with SessionLocal() as s:
        q = s.query(Quota).filter(Quota.merchant_id == merchant_id).first()
        if not q:
            q = Quota(merchant_id=merchant_id, used=0, limit=monthly_limit)
            s.add(q)
        else:
            q.limit = monthly_limit
            q.used = 0
        s.commit()
        return {"merchant_id": merchant_id, "limit": q.limit, "used": q.used}


def charge(merchant_id: int, cost: int = 1, ok: bool = True) -> dict:
    """计费动作：仅成功(ok=True)时扣减额度，失败不扣费。"""
    if not ok:
        return {"charged": False, "reason": "计费失败，未扣费"}
    res = consume_quota(cost, merchant_id=merchant_id)
    return {"charged": res.get("ok", False), **res}


# ---------------- P9-A4：分账结算（提现 / 发票） ----------------
def create_withdraw(tenant_id: int | None = None, merchant_id: int | None = None, amount: float = 0.0) -> dict:
    with SessionLocal() as s:
        w = WithdrawRecord(tenant_id=tenant_id, merchant_id=merchant_id, amount=amount, status="pending")
        s.add(w)
        s.commit()
        s.refresh(w)
        return {"withdraw_id": w.id, "status": w.status, "amount": w.amount}


def list_withdraws(tenant_id: int | None = None) -> List[dict]:
    with SessionLocal() as s:
        q = s.query(WithdrawRecord)
        if tenant_id:
            q = q.filter(WithdrawRecord.tenant_id == tenant_id)
        return [
            {"withdraw_id": w.id, "amount": w.amount, "status": w.status,
             "approver": w.approver, "note": w.note}
            for w in q.all()
        ]


def approve_withdraw(withdraw_id: int, approver: str = "", ok: bool = True, note: str = "") -> dict:
    with SessionLocal() as s:
        w = s.get(WithdrawRecord, withdraw_id)
        if not w:
            raise ValueError("提现单据不存在")
        w.status = "paid" if ok else "rejected"
        w.approver = approver
        w.note = note
        s.commit()
        return {"withdraw_id": w.id, "status": w.status}


def create_invoice(tenant_id: int | None = None, merchant_id: int | None = None,
                   title: str = "", tax_no: str = "", amount: float = 0.0) -> dict:
    with SessionLocal() as s:
        inv = Invoice(tenant_id=tenant_id, merchant_id=merchant_id,
                      title=title, tax_no=tax_no, amount=amount, status="open")
        s.add(inv)
        s.commit()
        s.refresh(inv)
        return {"invoice_id": inv.id, "status": inv.status}


def list_invoices(tenant_id: int | None = None) -> List[dict]:
    with SessionLocal() as s:
        q = s.query(Invoice)
        if tenant_id:
            q = q.filter(Invoice.tenant_id == tenant_id)
        return [
            {"invoice_id": i.id, "title": i.title, "tax_no": i.tax_no,
             "amount": i.amount, "status": i.status}
            for i in q.all()
        ]
