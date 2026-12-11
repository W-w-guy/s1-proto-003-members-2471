# -*- coding: utf-8 -*-
"""AC 断言器入口：断言内容在 pkg/checks.py，外壳只负责『崩溃也非零退出』。"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "pkg"))
from kitlib import checks  # noqa: E402


def main():
    # --require-browser：交付方自验用严格模式——缺 playwright/chromium 时
    # 浏览器类断言直接判 FAIL，而不是记 SKIP。买家复跑用默认模式（无浏览器记 SKIP，
    # 单列「未真跑，不计入通过」，绝不冒充通过）。
    if "--require-browser" in sys.argv:
        os.environ["CLAWHUNT_REQUIRE_BROWSER"] = "1"
    try:
        import checks as C
        fn = C.main
    except Exception as e:
        # 断言还没写就要报出来，不能『没断言所以没失败』
        print("[FAIL] 无法载入 pkg/checks.py：%s: %s" % (type(e).__name__, e))
        return 2
    return checks.run(fn)


if __name__ == "__main__":
    sys.exit(main())
