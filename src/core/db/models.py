"""ORM 模型：覆盖多租户中台、计费、RAG元数据、监控、分发、看板等持久化需求。"""
from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, Float, String, Text, JSON, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .engine import Base


def _now() -> datetime:
    return datetime.now(timezone.utc)


class Tenant(Base):
    """城市代理商 / 租户（OEM 贴牌信息挂于此）。"""
    __tablename__ = "tenants"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(120))
    slug: Mapped[str] = mapped_column(String(120), unique=True)
    branding: Mapped[dict] = mapped_column(JSON, default=dict)  # logo/域名/品牌名/合同模板
    commission_rate: Mapped[float] = mapped_column(Float, default=0.3)
    region_city: Mapped[str] = mapped_column(String(80), default="")  # 区域保护城市
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_now)


class UserAccount(Base):
    """四级角色账号：超级管理员/平台运营/代理商/商家。"""
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(primary_key=True)
    tenant_id: Mapped[int | None] = mapped_column(ForeignKey("tenants.id"), nullable=True)
    merchant_id: Mapped[int | None] = mapped_column(ForeignKey("merchants.id"), nullable=True)
    role: Mapped[str] = mapped_column(String(40), default="merchant")
    username: Mapped[str] = mapped_column(String(120), unique=True)
    password: Mapped[str] = mapped_column(String(120), default="")  # 演示用明文
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)   # 禁用开关
    must_change_pwd: Mapped[bool] = mapped_column(Boolean, default=False)  # 首次登录强制改密
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_now)


class Merchant(Base):
    """终端商家（业务画像 + RAG 知识库归属）。"""
    __tablename__ = "merchants"
    id: Mapped[int] = mapped_column(primary_key=True)
    tenant_id: Mapped[int | None] = mapped_column(ForeignKey("tenants.id"), nullable=True)
    name: Mapped[str] = mapped_column(String(160), unique=True)
    industry: Mapped[str] = mapped_column(String(80), default="")
    city: Mapped[str] = mapped_column(String(80), default="")
    geo_scope: Mapped[str] = mapped_column(String(120), default="")
    description: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_now)


class Package(Base):
    __tablename__ = "packages"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(80))
    price: Mapped[float] = mapped_column(Float, default=0.0)
    features: Mapped[dict] = mapped_column(JSON, default=dict)


class Order(Base):
    """商家付费订单 + 总部-代理商分账。"""
    __tablename__ = "orders"
    id: Mapped[int] = mapped_column(primary_key=True)
    merchant_id: Mapped[int] = mapped_column(ForeignKey("merchants.id"))
    tenant_id: Mapped[int | None] = mapped_column(ForeignKey("tenants.id"), nullable=True)
    package_id: Mapped[int] = mapped_column(ForeignKey("packages.id"))
    amount: Mapped[float] = mapped_column(Float)
    commission_rate: Mapped[float] = mapped_column(Float, default=0.3)
    commission_amount: Mapped[float] = mapped_column(Float, default=0.0)
    status: Mapped[str] = mapped_column(String(20), default="paid")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_now)


class Quota(Base):
    """AI 调用配额管控。"""
    __tablename__ = "quotas"
    id: Mapped[int] = mapped_column(primary_key=True)
    tenant_id: Mapped[int | None] = mapped_column(ForeignKey("tenants.id"), nullable=True)
    merchant_id: Mapped[int | None] = mapped_column(ForeignKey("merchants.id"), nullable=True)
    used: Mapped[int] = mapped_column(Integer, default=0)
    limit: Mapped[int] = mapped_column(Integer, default=10000)


# ---------------- P9-A4：分账结算（提现 / 发票） ----------------
class WithdrawRecord(Base):
    """代理商/商家佣金提现单据（多级分账结算闭环）。"""
    __tablename__ = "withdraw_records"
    id: Mapped[int] = mapped_column(primary_key=True)
    tenant_id: Mapped[int | None] = mapped_column(ForeignKey("tenants.id"), nullable=True)
    merchant_id: Mapped[int | None] = mapped_column(ForeignKey("merchants.id"), nullable=True)
    amount: Mapped[float] = mapped_column(Float, default=0.0)
    status: Mapped[str] = mapped_column(String(20), default="pending")  # pending/approved/paid/rejected
    approver: Mapped[str] = mapped_column(String(120), default="")
    note: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_now)


class Invoice(Base):
    """发票（抬头/税号/金额），对接佣金结算开票。"""
    __tablename__ = "invoices"
    id: Mapped[int] = mapped_column(primary_key=True)
    tenant_id: Mapped[int | None] = mapped_column(ForeignKey("tenants.id"), nullable=True)
    merchant_id: Mapped[int | None] = mapped_column(ForeignKey("merchants.id"), nullable=True)
    title: Mapped[str] = mapped_column(String(160), default="")  # 发票抬头
    tax_no: Mapped[str] = mapped_column(String(60), default="")  # 税号
    amount: Mapped[float] = mapped_column(Float, default=0.0)
    status: Mapped[str] = mapped_column(String(20), default="open")  # open/issued
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_now)


class Notification(Base):
    __tablename__ = "notifications"
    id: Mapped[int] = mapped_column(primary_key=True)
    recipient: Mapped[str] = mapped_column(String(160))
    channel: Mapped[str] = mapped_column(String(20), default="site")  # site/sms/wecom
    content: Mapped[str] = mapped_column(Text)
    read: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_now)


class CaseStudy(Base):
    """成功案例库（脱敏）。"""
    __tablename__ = "cases"
    id: Mapped[int] = mapped_column(primary_key=True)
    industry: Mapped[str] = mapped_column(String(80))
    title: Mapped[str] = mapped_column(String(200))
    data: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_now)


class Course(Base):
    """培训学习中心。"""
    __tablename__ = "courses"
    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(200))
    ctype: Mapped[str] = mapped_column(String(20), default="video")  # video/doc/live
    url: Mapped[str] = mapped_column(String(300), default="")
    content: Mapped[str] = mapped_column(Text, default="")


class DashboardMetric(Base):
    """全链路时序指标（看板/归因/告警数据源）。"""
    __tablename__ = "metrics"
    id: Mapped[int] = mapped_column(primary_key=True)
    merchant_id: Mapped[int] = mapped_column(ForeignKey("merchants.id"))
    tenant_id: Mapped[int | None] = mapped_column(ForeignKey("tenants.id"), nullable=True)
    period: Mapped[str] = mapped_column(String(20), default="day")
    metric: Mapped[str] = mapped_column(String(40))  # exposure/click/consult/convert
    value: Mapped[int] = mapped_column(Integer, default=0)
    day: Mapped[str] = mapped_column(String(10), default="")  # YYYY-MM-DD，用于幂等 upsert
    ts: Mapped[datetime] = mapped_column(DateTime, default=_now)

    __table_args__ = (
        # 同一商家/指标/周期/日 仅一行，避免聚合重复（L8）
        UniqueConstraint("merchant_id", "metric", "period", "day", name="uq_metric_day"),
    )


class AuditLog(Base):
    __tablename__ = "audit_logs"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    action: Mapped[str] = mapped_column(String(120))
    detail: Mapped[str] = mapped_column(Text, default="")
    ts: Mapped[datetime] = mapped_column(DateTime, default=_now)


class QASample(Base):
    """AEO 问答样本库。"""
    __tablename__ = "qa_samples"
    id: Mapped[int] = mapped_column(primary_key=True)
    merchant_id: Mapped[int] = mapped_column(ForeignKey("merchants.id"))
    tenant_id: Mapped[str | None] = mapped_column(String(40), nullable=True)
    question: Mapped[str] = mapped_column(Text)
    answer: Mapped[str] = mapped_column(Text)


class BrandMention(Base):
    """GEO/AEO 各 AI 平台品牌提及率与排名监测（带引擎/问题维度，支撑趋势）。"""
    __tablename__ = "brand_mentions"
    id: Mapped[int] = mapped_column(primary_key=True)
    merchant_id: Mapped[int] = mapped_column(ForeignKey("merchants.id"))
    tenant_id: Mapped[str | None] = mapped_column(String(40), nullable=True)
    platform: Mapped[str] = mapped_column(String(40))
    engine: Mapped[str] = mapped_column(String(40), default="")
    question: Mapped[str] = mapped_column(Text, default="")
    mention_rate: Mapped[float] = mapped_column(Float, default=0.0)
    rank: Mapped[int] = mapped_column(Integer, default=0)
    ts: Mapped[datetime] = mapped_column(DateTime, default=_now)


class DistributionTask(Base):
    """全渠道分发任务。"""
    __tablename__ = "distribution_tasks"
    id: Mapped[int] = mapped_column(primary_key=True)
    merchant_id: Mapped[int] = mapped_column(ForeignKey("merchants.id"))
    platform: Mapped[str] = mapped_column(String(40))
    content: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(20), default="queued")
    scheduled_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    error: Mapped[str] = mapped_column(Text, default="")  # 发布失败原因
class InstructionTask(Base):
	"""用户指令任务（高优车道）+ 自动任务（低优车道），由调度中枢驱动模块子 Agent 执行。"""
	__tablename__ = "instruction_tasks"

	id: Mapped[int] = mapped_column(primary_key=True)
	module: Mapped[str] = mapped_column(String(60), index=True)            # 模块 key
	action: Mapped[str] = mapped_column(String(80), default="")            # 指令动作
	payload: Mapped[dict] = mapped_column(JSON, default=dict)
	priority: Mapped[int] = mapped_column(Integer, default=1)              # 1=用户指令(高优) 0=自动任务(低优)
	status: Mapped[str] = mapped_column(String(20), default="pending")     # pending/running/done/failed
	result: Mapped[dict] = mapped_column(JSON, nullable=True)
	error: Mapped[str] = mapped_column(Text, default="")
	created_by: Mapped[str] = mapped_column(String(120), default="")
	created_at: Mapped[datetime] = mapped_column(DateTime, default=_now)
class ModelProfile(Base):
	"""模型画像：绑定到模块的大/小模型、部署方式、预算与自动执行开关。

	P9-E（大小模型协同）：新增 role 区分「同一模块内不同任务角色」
	（reasoning 推理/生成用大模型；embedding/classification/cleaning/validation 用低成本小模型），
	以及 status（active/testing/disabled 部署状态）、edge/quantization（端侧/INT8 轻量部署）。
	"""
	__tablename__ = "model_profiles"

	id: Mapped[int] = mapped_column(primary_key=True)
	name: Mapped[str] = mapped_column(String(60), default="")
	module: Mapped[str] = mapped_column(String(60), default="", index=True)
	role: Mapped[str] = mapped_column(String(20), default="reasoning", index=True)  # reasoning/embedding/classification/cleaning/validation
	provider: Mapped[str] = mapped_column(String(40), default="mock")
	model: Mapped[str] = mapped_column(String(80), default="")
	tier: Mapped[str] = mapped_column(String(20), default="large")  # large/small（角色隐含，但保留以便筛选）
	deploy_mode: Mapped[str] = mapped_column(String(20), default="api")  # api/mcp/local/edge
	base_url: Mapped[str] = mapped_column(String(255), default="")
	api_key: Mapped[str] = mapped_column(String(255), default="")
	token_budget: Mapped[int] = mapped_column(Integer, default=0)
	auto_run: Mapped[bool] = mapped_column(Boolean, default=True)
	is_default: Mapped[bool] = mapped_column(Boolean, default=False)
	status: Mapped[str] = mapped_column(String(20), default="active")  # active/testing/disabled
	edge: Mapped[str] = mapped_column(String(255), default="")  # 边缘部署地址（如 localhost:8080），仅端侧/小模型生效
	quantization: Mapped[str] = mapped_column(String(20), default="none")  # none/int8/q4 等量化规格
	created_at: Mapped[datetime] = mapped_column(DateTime, default=_now)


class ModelUsage(Base):
    """模型调用用量（成本/配额统计源）。"""
    __tablename__ = "model_usage"
    id: Mapped[int] = mapped_column(primary_key=True)
    provider: Mapped[str] = mapped_column(String(40), default="")
    model: Mapped[str] = mapped_column(String(80), default="")
    tokens: Mapped[int] = mapped_column(Integer, default=0)
    ts: Mapped[datetime] = mapped_column(DateTime, default=_now)


class ContentTrace(Base):
    """GEO-Trace 内容数字身份证：每篇内容唯一指纹，全链路可追踪（P1/T4）。"""
    __tablename__ = "content_traces"
    id: Mapped[int] = mapped_column(primary_key=True)
    content_id: Mapped[str] = mapped_column(String(64), unique=True)
    fingerprint: Mapped[str] = mapped_column(String(64), index=True)
    title: Mapped[str] = mapped_column(String(255), default="")
    platform: Mapped[str] = mapped_column(String(40), default="")
    published_url: Mapped[str] = mapped_column(String(300), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_now)


class ArticleVersion(Base):
    """G7 内容审稿版本管理：草稿→审核→发布，每篇内容按版本号递增（可回溯历史版本）。"""
    __tablename__ = "article_versions"
    id: Mapped[int] = mapped_column(primary_key=True)
    article_id: Mapped[str] = mapped_column(String(64), index=True)  # 同一文章的所有版本共享 article_id
    version: Mapped[int] = mapped_column(Integer, default=1)
    title: Mapped[str] = mapped_column(String(255), default="")
    content: Mapped[str] = mapped_column(Text, default="")
    status: Mapped[str] = mapped_column(String(20), default="draft")  # draft/in_review/approved/published/rejected
    merchant_id: Mapped[int] = mapped_column(Integer, default=0)
    created_by: Mapped[str] = mapped_column(String(64), default="")
    reviewer: Mapped[str] = mapped_column(String(64), default="")
    review_notes: Mapped[str] = mapped_column(Text, default="")
    platform: Mapped[str] = mapped_column(String(40), default="")
    published_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=_now, onupdate=_now)


class ComplianceLog(Base):
    """合规审计日志：每次合规检查的完整记录（P5/模块四/G9）。"""
    __tablename__ = "compliance_logs"
    id: Mapped[int] = mapped_column(primary_key=True)
    merchant_id: Mapped[int] = mapped_column(Integer, default=0)
    stage: Mapped[str] = mapped_column(String(20), default="publish")  # generate/review/publish
    text_hash: Mapped[str] = mapped_column(String(64), default="")
    hits: Mapped[dict] = mapped_column(JSON, default=dict)  # 命中的规则/词
    passed: Mapped[bool] = mapped_column(Boolean, default=True)
    detail: Mapped[str] = mapped_column(Text, default="")
    ts: Mapped[datetime] = mapped_column(DateTime, default=_now)


# ---------------- P9-C2：租户级合规规则（可热更新，分级处置） ----------------
class ComplianceRule(Base):
    """租户/商家自定义合规规则：敏感词/正则 + 风险等级 + 处置动作（警告/拦截）。"""
    __tablename__ = "compliance_rules"
    id: Mapped[int] = mapped_column(primary_key=True)
    tenant_id: Mapped[int | None] = mapped_column(ForeignKey("tenants.id"), nullable=True)
    merchant_id: Mapped[int] = mapped_column(Integer, default=0)
    name: Mapped[str] = mapped_column(String(120), default="")
    rtype: Mapped[str] = mapped_column(String(20), default="word")  # word/regex
    pattern: Mapped[str] = mapped_column(String(255), default="")
    level: Mapped[str] = mapped_column(String(20), default="mid")  # low/mid/high
    action: Mapped[str] = mapped_column(String(20), default="warn")  # warn/block
    enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    is_system: Mapped[bool] = mapped_column(Boolean, default=False)  # 平台内置默认规则
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_now)


class RankSnapshot(Base):
    """AI 推荐排位时序快照（P5/模块一/G2）。"""
    __tablename__ = "rank_snapshots"
    id: Mapped[int] = mapped_column(primary_key=True)
    merchant_id: Mapped[int] = mapped_column(Integer, default=0)
    platform: Mapped[str] = mapped_column(String(40), default="")
    question: Mapped[str] = mapped_column(Text, default="")
    rank: Mapped[int] = mapped_column(Integer, default=0)
    mention_rate: Mapped[float] = mapped_column(Float, default=0.0)
    event: Mapped[str] = mapped_column(String(120), default="")  # 关联内容发布事件
    ts: Mapped[datetime] = mapped_column(DateTime, default=_now)


class CitationMatch(Base):
    """语义指纹溯源记录（P1-A / 白皮书 1.2）：AI 答案对品牌资产的隐性引用判定。"""
    __tablename__ = "citation_matches"
    id: Mapped[int] = mapped_column(primary_key=True)
    question: Mapped[str] = mapped_column(Text, default="")
    platform: Mapped[str] = mapped_column(String(40), default="")
    brand: Mapped[str] = mapped_column(String(120), default="")
    matched_asset: Mapped[str] = mapped_column(Text, default="")
    score: Mapped[float] = mapped_column(Float, default=0.0)
    implicit: Mapped[bool] = mapped_column(Boolean, default=False)
    threshold: Mapped[float] = mapped_column(Float, default=0.6)
    ts: Mapped[datetime] = mapped_column(DateTime, default=_now)


class KnowledgeVersion(Base):
    """知识库快照版本（P5/模块二/G4）。"""
    __tablename__ = "knowledge_versions"
    id: Mapped[int] = mapped_column(primary_key=True)
    merchant_id: Mapped[int] = mapped_column(Integer, default=0)
    version: Mapped[int] = mapped_column(Integer, default=1)
    snapshot: Mapped[dict] = mapped_column(JSON, default=dict)  # 实体/关系/FAQ 等
    note: Mapped[str] = mapped_column(String(255), default="")
    ts: Mapped[datetime] = mapped_column(DateTime, default=_now)


class ConversionEvent(Base):
    """转化链路埋点事件：曝光/点击/咨询/留资（P5/模块六/G12）。"""
    __tablename__ = "conversion_events"
    id: Mapped[int] = mapped_column(primary_key=True)
    merchant_id: Mapped[int] = mapped_column(Integer, default=0)
    channel: Mapped[str] = mapped_column(String(40), default="")
    stage: Mapped[str] = mapped_column(String(20), default="exposure")  # exposure/click/consult/lead
    source: Mapped[str] = mapped_column(String(40), default="")  # 来源 AI 平台
    utm: Mapped[str] = mapped_column(String(120), default="")
    ts: Mapped[datetime] = mapped_column(DateTime, default=_now)


class Lead(Base):
    """线索 CRM（P6/N1）：多平台线索归集、意向分级、分配跟进。"""
    __tablename__ = "leads"
    id: Mapped[int] = mapped_column(primary_key=True)
    merchant_id: Mapped[int] = mapped_column(Integer, default=0)
    source: Mapped[str] = mapped_column(String(40), default="")  # 来源平台
    contact: Mapped[str] = mapped_column(String(120), default="")  # 联系方式（AES 加密存储）
    intent_level: Mapped[str] = mapped_column(String(20), default="low")  # high/mid/low
    owner: Mapped[str] = mapped_column(String(120), default="")  # 跟进人
    status: Mapped[str] = mapped_column(String(20), default="new")  # new/assigned/following/won/lost
    follow_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)  # 到期跟进提醒
    notes: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_now)


class PublishAccount(Base):
    """平台账号 OAuth 绑定（P6/N2）：各分发平台授权账号。"""
    __tablename__ = "publish_accounts"
    id: Mapped[int] = mapped_column(primary_key=True)
    merchant_id: Mapped[int] = mapped_column(Integer, default=0)
    platform: Mapped[str] = mapped_column(String(40))
    account: Mapped[str] = mapped_column(String(120), default="")
    status: Mapped[str] = mapped_column(String(20), default="bound")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_now)


class FaqItem(Base):
    """商家标准问答库（P6/N3）：批量导入 + AI 引用统计。"""
    __tablename__ = "faq_items"
    id: Mapped[int] = mapped_column(primary_key=True)
    merchant_id: Mapped[int] = mapped_column(Integer, default=0)
    question: Mapped[str] = mapped_column(Text)
    answer: Mapped[str] = mapped_column(Text, default="")
    category: Mapped[str] = mapped_column(String(60), default="")  # 产品咨询/价格/服务流程/售后/品牌
    cite_count: Mapped[int] = mapped_column(Integer, default=0)  # AI 引用次数统计


class MerchantUser(Base):
    """商家子账号（P6/N8）：商家内部员工，按岗位受限配额。"""
    __tablename__ = "merchant_users"
    id: Mapped[int] = mapped_column(primary_key=True)
    merchant_id: Mapped[int] = mapped_column(Integer, default=0)
    username: Mapped[str] = mapped_column(String(120), unique=True)
    password: Mapped[str] = mapped_column(String(120), default="")
    role: Mapped[str] = mapped_column(String(40), default="merchant_sub")
    phone: Mapped[str] = mapped_column(String(40), default="")  # AES 加密存储
    quota_limit: Mapped[int] = mapped_column(Integer, default=1000)  # 子账号 AI 配额上限
    status: Mapped[str] = mapped_column(String(20), default="active")  # active/disabled
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_now)


# ---------------- P7 新增模型 ----------------


class CampaignRegion(Base):
    """地域投放管理（P7-C/4.5.2）：商圈/区域 → 定制内容、预算配额、平台、优先级。"""
    __tablename__ = "campaign_regions"
    id: Mapped[int] = mapped_column(primary_key=True)
    merchant_id: Mapped[int] = mapped_column(Integer, default=0)
    name: Mapped[str] = mapped_column(String(120))  # 商圈/区域名
    city: Mapped[str] = mapped_column(String(80), default="")
    content_theme: Mapped[str] = mapped_column(Text, default="")  # 含地域词定制内容
    budget_quota: Mapped[int] = mapped_column(Integer, default=0)  # 该区域内容生成配额
    platforms: Mapped[str] = mapped_column(String(200), default="")  # 逗号分隔平台
    priority: Mapped[str] = mapped_column(String(20), default="mid")  # high/mid/low
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_now)


class FollowRecord(Base):
    """客户跟进记录（P7-E/4.6.2）：方式/内容/下次跟进时间/阶段变更。"""
    __tablename__ = "follow_records"
    id: Mapped[int] = mapped_column(primary_key=True)
    lead_id: Mapped[int] = mapped_column(Integer, default=0)
    merchant_id: Mapped[int] = mapped_column(Integer, default=0)
    method: Mapped[str] = mapped_column(String(20), default="wechat")  # phone/wechat/visit/other
    content: Mapped[str] = mapped_column(Text, default="")
    next_follow_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    stage: Mapped[str] = mapped_column(String(20), default="")  # 阶段流转值
    feedback: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_now)


class PrivateDomainStat(Base):
    """私域引流效果统计（P7-E/4.6.3）：点击/添加/转化。"""
    __tablename__ = "private_domain_stats"
    id: Mapped[int] = mapped_column(primary_key=True)
    merchant_id: Mapped[int] = mapped_column(Integer, default=0)
    source: Mapped[str] = mapped_column(String(40), default="")  # 触发平台
    clicks: Mapped[int] = mapped_column(Integer, default=0)
    adds: Mapped[int] = mapped_column(Integer, default=0)
    conversions: Mapped[int] = mapped_column(Integer, default=0)
    ts: Mapped[datetime] = mapped_column(DateTime, default=_now)


class KnowledgeChunk(Base):
    """知识库分片（P7-D/4.8.1）：可预览/编辑的文档切分片段。"""
    __tablename__ = "knowledge_chunks"
    id: Mapped[int] = mapped_column(primary_key=True)
    merchant_id: Mapped[int] = mapped_column(Integer, default=0)
    doc_name: Mapped[str] = mapped_column(String(200), default="")
    folder: Mapped[str] = mapped_column(String(120), default="default")  # 文件夹分类
    chunk_index: Mapped[int] = mapped_column(Integer, default=0)
    text: Mapped[str] = mapped_column(Text, default="")
    edited: Mapped[int] = mapped_column(Integer, default=0)  # 是否被人工编辑


class KnowledgeFolder(Base):
    """知识库文件夹分类（P7-D/4.8.1）。"""
    __tablename__ = "knowledge_folders"
    id: Mapped[int] = mapped_column(primary_key=True)
    merchant_id: Mapped[int] = mapped_column(Integer, default=0)
    name: Mapped[str] = mapped_column(String(120))


class SentimentAlert(Base):
    """G7 负面舆情预警：品牌在 AI 平台的负面提及预警记录。"""
    __tablename__ = "sentiment_alerts"
    id: Mapped[int] = mapped_column(primary_key=True)
    merchant_id: Mapped[int] = mapped_column(Integer, default=0)
    brand: Mapped[str] = mapped_column(String(100), default="")
    platform: Mapped[str] = mapped_column(String(40), default="")
    keyword: Mapped[str] = mapped_column(String(100), default="")
    sentiment: Mapped[str] = mapped_column(String(20), default="neutral")  # negative/neutral/positive
    severity: Mapped[str] = mapped_column(String(20), default="info")  # info/warning/critical
    text_snippet: Mapped[str] = mapped_column(Text, default="")
    mention_rate: Mapped[float] = mapped_column(Float, default=0.0)
    resolved: Mapped[bool] = mapped_column(Boolean, default=False)
    ts: Mapped[datetime] = mapped_column(DateTime, default=_now)


class SemanticScore(Base):
    """G8-A 语义正向性评分：AI 平台回答中品牌被提及的正/负/中性倾向。"""
    __tablename__ = "semantic_scores"
    id: Mapped[int] = mapped_column(primary_key=True)
    merchant_id: Mapped[int] = mapped_column(Integer, default=0)
    brand: Mapped[str] = mapped_column(String(100), default="")
    platform: Mapped[str] = mapped_column(String(40), default="")
    score: Mapped[float] = mapped_column(Float, default=0.5)
    sentiment_label: Mapped[str] = mapped_column(String(20), default="neutral")
    key_phrases: Mapped[str] = mapped_column(Text, default="")
    analyzed_at: Mapped[datetime] = mapped_column(DateTime, default=_now)


class WebhookSubscription(Base):
    """G7 企业 Webhook 订阅：订单/线索/合规事件触发回调。"""
    __tablename__ = "webhook_subscriptions"
    id: Mapped[int] = mapped_column(primary_key=True)
    merchant_id: Mapped[int] = mapped_column(Integer, default=0)
    url: Mapped[str] = mapped_column(String(500), default="")
    events: Mapped[str] = mapped_column(String(500), default="")  # 逗号分隔：order,lead,compliance
    secret: Mapped[str] = mapped_column(String(128), default="")
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_now)


class MaterialLibrary(Base):
    """G10-A 全域内容素材库：统一管理问答/文章/脚本等 GEO 素材，支持标签/优先级/AI引用统计。"""
    __tablename__ = "material_library"
    id: Mapped[int] = mapped_column(primary_key=True)
    merchant_id: Mapped[int] = mapped_column(Integer, default=0)
    title: Mapped[str] = mapped_column(String(255), default="")
    content: Mapped[str] = mapped_column(Text, default="")
    mtype: Mapped[str] = mapped_column(String(40), default="article")  # article/qa/script/news/video_script
    tags: Mapped[str] = mapped_column(String(300), default="")  # 逗号分隔标签
    priority: Mapped[int] = mapped_column(Integer, default=0)  # 优先级越高越优先投喂
    ai_cite_count: Mapped[int] = mapped_column(Integer, default=0)  # AI 引用次数
    platform: Mapped[str] = mapped_column(String(40), default="")  # 目标平台
    version: Mapped[int] = mapped_column(Integer, default=1)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=_now, onupdate=_now)
