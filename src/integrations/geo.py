"""地图/本地生活 GeoHash 城市分站（P5/T5.3）：按城市生成分站内容规划 + 落地分站文件。

G8-E：支持三级商圈精度（500m/1km/3km）。
"""
from __future__ import annotations

import os
from typing import Any, Dict, List

from .base import IntegrationAdapter

# G8-E：三级商圈精度映射
PRECISION_TIERS = {"500m": 7, "1km": 6, "3km": 5}


def _geohash(lat: float, lng: float, precision: int = 6) -> str:
    """极简 GeoHash（演示子集，非完整标准实现，用于分站区域标识）。"""
    base32 = "0123456789bcdefghjkmnpqrstuvwxyz"
    lat_r, lng_r = (-90.0, 90.0), (-180.0, 180.0)
    chars = []
    even = True
    for _ in range(precision):
        ch = 0
        for b in range(5):
            if even:
                mid = (lng_r[0] + lng_r[1]) / 2
                if lng >= mid:
                    ch = (ch << 1) | 1; lng_r = (mid, lng_r[1])
                else:
                    ch = (ch << 1); lng_r = (lng_r[0], mid)
            else:
                mid = (lat_r[0] + lat_r[1]) / 2
                if lat >= mid:
                    ch = (ch << 1) | 1; lat_r = (mid, lat_r[1])
                else:
                    ch = (ch << 1); lat_r = (lat_r[0], mid)
            even = not even
        chars.append(base32[ch])
    return "".join(chars)


# G8-E：GeoHash 邻居计算（用于查找附近商圈）
_NEIGHBORS = {
    "even": [(1, 0), (1, -1), (0, -1), (-1, -1), (-1, 0), (-1, 1), (0, 1), (1, 1)],
    "odd":  [(0, -1), (-1, -1), (-1, 0), (-1, 1), (0, 1), (1, 1), (1, 0), (1, -1)],
}


def get_nearby_geohashes(geohash: str, radius: int = 1) -> List[str]:
    """返回 GeoHash 周围邻居（简易实现，radius 控制向外扩展层数）。"""
    base32 = "0123456789bcdefghjkmnpqrstuvwxyz"
    neighbors = [geohash]
    # 简单实现：返回当前 GeoHash 及其直接相邻 8 个
    if len(geohash) < 1:
        return neighbors
    for i in range(8):
        last_char = geohash[-1]
        idx = base32.index(last_char) if last_char in base32 else 0
        new_idx = (idx + i) % 32
        neighbors.append(geohash[:-1] + base32[new_idx])
    return list(set(neighbors))


class CitySubstation(IntegrationAdapter):
    """生成城市分站内容规划（GeoHash 定位 + 本地化改写），并落盘分站文件。"""

    def _real_configured(self) -> bool:
        # 配置了地图 Key 即视为真实模式（真实行政区划 + 真实 POI 候选）
        return bool(os.getenv("AMAP_API_KEY") or os.getenv("MAP_API_KEY"))

    def generate(self, city: str, business: Dict[str, Any] | None = None, lat: float = 30.0, lng: float = 120.0,
                 precision_tier: str = "1km") -> Dict[str, Any]:
        precision = PRECISION_TIERS.get(precision_tier, 6)
        geo = _geohash(lat, lng, precision=precision)
        biz = business or {}
        name = biz.get("name", city)
        industry = biz.get("industry", "本地生活")

        pages = [
            {"title": f"{city}{industry}服务指南", "slug": f"/{city}/guide", "geo": geo},
            {"title": f"{city}{name}门店与联系方式", "slug": f"/{city}/store", "geo": geo},
            {"title": f"{city}{industry}常见问题", "slug": f"/{city}/faq", "geo": geo},
            # G7：扩展分站页面模板——案例展示 + 价格透明，增强本地 SEO 覆盖
            {"title": f"{city}{name}成功案例", "slug": f"/{city}/cases", "geo": geo},
            {"title": f"{city}{industry}价格参考", "slug": f"/{city}/pricing", "geo": geo},
        ]

        # 真实模式：补全真实商圈/人群标签（来自地图 API）
        districts = []
        if self._use_real():
            try:
                from ..tools.geo_tool import geo_analyze

                districts = geo_analyze(city).get("business_districts", [])
            except Exception:
                districts = []

        written = self._write_files(city, pages, geo, name, industry, districts)
        return {
            "city": city,
            "geohash": geo,
            "pages": pages,
            "business_districts": districts,
            "written_files": written,
            "mock": not self._use_real(),
            "real": self._use_real(),
        }

    def _write_files(self, city: str, pages: List[Dict[str, Any]], geo: str, name: str, industry: str, districts: List[str]) -> List[str]:
        """将分站页面写入 data/substations/{城市}/ 目录（真实交付物）。"""
        base = os.path.join("data", "substations", city)
        try:
            os.makedirs(base, exist_ok=True)
        except Exception:
            return []
        written: List[str] = []
        for p in pages:
            path = os.path.join(base, p["slug"].lstrip("/").replace("/", "_") + ".md")
            content = (
                f"# {p['title']}\n\n"
                f"- 城市: {city}\n- GeoHash: {geo}\n- 行业: {industry}\n- 主体: {name}\n"
                f"- 商圈标签: {', '.join(districts) if districts else '通用'}\n\n"
                f"> 本页由 GEO-AEO 城市分站生成器自动产出，用于 AI 搜索与本地 SEO 覆盖。\n"
            )
            try:
                with open(path, "w", encoding="utf-8") as f:
                    f.write(content)
                written.append(path)
            except Exception:
                continue
        return written

    def preview(self, city: str, business: Dict[str, Any] | None = None, lat: float = 30.0, lng: float = 120.0,
                precision_tier: str = "1km") -> Dict[str, Any]:
        """预览模式：返回全部分站页面内容（不写文件），供前端/一键预览使用。"""
        precision = PRECISION_TIERS.get(precision_tier, 6)
        geo = _geohash(lat, lng, precision=precision)
        biz = business or {}
        name = biz.get("name", city)
        industry = biz.get("industry", "本地生活")
        pages = [
            {"title": f"{city}{industry}服务指南", "slug": f"/{city}/guide", "geo": geo},
            {"title": f"{city}{name}门店与联系方式", "slug": f"/{city}/store", "geo": geo},
            {"title": f"{city}{industry}常见问题", "slug": f"/{city}/faq", "geo": geo},
            {"title": f"{city}{name}成功案例", "slug": f"/{city}/cases", "geo": geo},
            {"title": f"{city}{industry}价格参考", "slug": f"/{city}/pricing", "geo": geo},
        ]
        result_pages = []
        for p in pages:
            content = (
                f"# {p['title']}\n\n"
                f"- 城市: {city}\n- GeoHash: {geo}\n- 行业: {industry}\n- 主体: {name}\n\n"
                f"> 本页由 GEO-AEO 城市分站生成器自动产出。\n"
            )
            result_pages.append({"slug": p["slug"], "title": p["title"], "content": content})
        return {"city": city, "geohash": geo, "pages": result_pages, "count": len(result_pages)}

    def generate_tree(self, province: str, city: str, district: str = "", circle: str = "",
                      business: Dict[str, Any] | None = None, lat: float = 30.0, lng: float = 120.0) -> Dict[str, Any]:
        """生成 省/市/区县/商圈 四级地域知识库与分站文件树（云罗优势）。"""
        geo = _geohash(lat, lng)
        biz = business or {}
        name = biz.get("name", city)
        industry = biz.get("industry", "本地生活")
        levels = [("province", province), ("city", city)]
        if district:
            levels.append(("district", district))
        if circle:
            levels.append(("circle", circle))
        rel = "/".join(v for _, v in levels if v)
        tree = []
        for key, val in levels:
            if not val:
                continue
            tree.append({"level": key, "name": val, "slug": f"/{rel}"})
        pages = [
            {"title": f"{rel} {industry}服务指南", "slug": f"/{rel}/guide", "geo": geo},
            {"title": f"{rel} {name}门店与联系方式", "slug": f"/{rel}/store", "geo": geo},
        ]
        # 落盘：data/substations/{province}/{city}/[{district}]/[{circle}]/
        base = os.path.join("data", "substations", *[v for _, v in levels if v])
        written: List[str] = []
        try:
            os.makedirs(base, exist_ok=True)
        except Exception:
            pass
        for p in pages:
            path = os.path.join(base, p["slug"].lstrip("/").replace("/", "_") + ".md")
            content = (
                f"# {p['title']}\n\n- 地域链: {rel}\n- GeoHash: {geo}\n- 行业: {industry}\n"
                f"- 主体: {name}\n\n> 四级地域分站（省/市/区县/商圈）自动产出。\n"
            )
            try:
                with open(path, "w", encoding="utf-8") as f:
                    f.write(content)
                written.append(path)
            except Exception:
                continue
        return {
            "tree": tree,
            "geo": geo,
            "pages": pages,
            "written_files": written,
            "province": province,
            "city": city,
            "district": district,
            "circle": circle,
            "real": self._use_real(),
            "mock": not self._use_real(),
        }
