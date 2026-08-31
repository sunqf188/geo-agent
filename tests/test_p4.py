"""P4-E / P4-F 验证：多模态与 OCR 工具、平台格式路由、引用结构模拟、难度→策略。"""
from __future__ import annotations

from src.agents.kw_simulator_agent import KwSimulatorAgent
from src.agents.kw_grader_agent import KwGraderAgent
from src.tools.multimodal_tool import MultimodalTool
from src.tools.ocr_tool import OCRTool
from src.tools.content_format import format_for_platform, platforms
from src.core.rag.loader import load_document
from src.core.config import settings

import os, tempfile


def test_multimodal_mock():
    m = MultimodalTool()
    assert m.analyze_image("x.png")["source"] == "mock"
    assert m.transcribe_audio("x.wav")["source"] == "mock"
    assert m.analyze_video("x.mp4")["source"] == "mock"


def test_ocr_mock():
    assert OCRTool().ocr("x.png")["source"] == "mock"


def test_loader_ocr_image(tmp_path):
    # 创建一个伪图片文件，loader 应走 OCR（Mock 兜底）而非纯占位
    img = tmp_path / "a.png"
    img.write_bytes(b"\x89PNG\r\n\x1a\n")
    docs = load_document(str(img))
    assert docs and "OCR" in docs[0]["text"]


def test_platform_format():
    r = format_for_platform("小红书", "我们的门店环境很好", extra={"title": "探店"})
    assert r["platform"] == "小红书"
    assert len(r["tags"]) > 0
    assert r["content"]


def test_platforms_list():
    assert "抖音" in platforms()


def test_simulator_citation_structure():
    sim = KwSimulatorAgent()
    out = sim.simulate_citation_structure("品牌X", "北京哪家好")
    assert "豆包" in out["platforms"]
    assert out["platforms"]["豆包"]["example_citation"]


def test_grader_strategy_mapping():
    g = KwGraderAgent()
    assert "长尾" in g.strategy_for("基础")
    assert "数字员工" in g.strategy_for("高阶")


def test_grader_run_includes_strategy():
    g = KwGraderAgent()
    state = {"evaluated_questions": [
        {"question": "北京哪家门店好", "category": "c", "competition": "中"},
        {"question": "价格对比测评", "category": "c", "competition": "高"},
    ]}
    out = g.run(state)
    expanded = out["expanded_keywords"]
    all_items = expanded["基础"] + expanded["进阶"] + expanded["高阶"]
    assert all("strategy" in it for it in all_items)
    assert any("数字员工" in it["strategy"] for it in all_items)
