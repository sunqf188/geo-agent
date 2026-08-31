"""测试隔离：每个测试进程使用独立临时数据库，避免跨运行数据污染。"""
import os
import tempfile

_DB = os.path.join(tempfile.gettempdir(), "geo_test.db")
if os.path.exists(_DB):
    try:
        os.remove(_DB)
    except OSError:
        pass
os.environ["GEO_DB"] = _DB
# 测试期间关闭调度器后台线程，避免干扰
os.environ["SCHEDULER_ENABLED"] = "false"
# 测试期间关闭限流，避免整套用例被 429 打断；限流逻辑单独用例内启用验证
os.environ["RATE_LIMIT_ENABLED"] = "false"
