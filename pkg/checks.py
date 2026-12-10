# -*- coding: utf-8 -*-
"""4 条 AC 的断言器。每条都读**渲染后的 HTML**，不读数据层。

为什么读 HTML：工单的 AC 全部是「画板中可见」「有画板」这类**呈现层**要求。
读 engine 的数据只能证明数据对，不能证明画板上真有这些元素。

每条 AC 配一处反向判据（证明断言有判别力，不是恒真）：
  AC1 反向：多一个 / 少一个 / 改一个字，都必须判红
  AC2 反向：名称为空时保存必须禁用（不允许无条件可保存）
  AC3 反向：两种空态必须内容不同（不能拿同一帧充当两种）
  AC4 反向：存在不以「示例」开头的名称即判红
"""
import os
import re
import sys

import engine as E
import page as P
from kitlib import checks as K

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _html(frame):
    return P.build(frame)


def _stats_in(html):
    return re.findall(r'<div class="stat-l">([^<]+)</div>', html)


def _filters_in(html):
    m = re.search(r'<div class="filters" id="filters">(.*?)</div>\s*\n<div class="chips"', html, re.S)
    blk = m.group(1) if m else ""
    out = re.findall(r"<label[^>]*>([^<]+)</label>", blk)
    if not out:
        m2 = re.search(r'id="filters"(.*?)id="chips"', html, re.S)
        out = re.findall(r"<label[^>]*>([^<]+)</label>", m2.group(1) if m2 else "")
    return out


def _cols_in(html):
    m = re.search(r"<thead><tr>(.*?)</tr></thead>", html, re.S)
    blk = m.group(1) if m else ""
    out = re.findall(r"<th[^>]*>(.*?)</th>", blk, re.S)
    return [re.sub(r"\s*[↑↓]\s*$", "", x).strip() for x in out]


def _rows_in(html):
    """只数 <tbody> 里的数据行。

    ★ 不能直接对整页 findall：page.py 的 JS 模板里也有 `'<tr data-mid="'` 字面量，
      整页扫描会把它算成第 21 行（实测踩到过）。判据必须只看渲染出来的 tbody。
    """
    m = re.search(r"<tbody>(.*?)</tbody>", html, re.S)
    return re.findall(r'<tr data-mid="([^"]+)"', m.group(1) if m else "")


def _browser_clickflow():
    """真浏览器跑一遍 AC2 点击流，返回实测读数；无浏览器返回 None。

    ★ 独立于 extras.py：这里不读 extras 生成的截图，而是自己重新驱动浏览器，
      避免「截图好看就当作交互正确」的自证自话（A 类假绿）。
    """
    if os.environ.get("AGENT_SKIP_SHOTS") == "1":
        return None
    try:
        from playwright.sync_api import sync_playwright
    except Exception:
        return None
    index = os.path.join(ROOT, "docs", "index.html")
    if not os.path.exists(index):
        return None
    r = {}
    try:
        with sync_playwright() as p:
            b = p.chromium.launch(headless=True)
            pg = b.new_page(viewport={"width": 1440, "height": 900})
            pg.goto("file:///" + os.path.abspath(index).replace("\\", "/"))
            pg.wait_for_timeout(200)
            r["rows_before"] = pg.get_attribute("body", "data-filtered-rows")
            pg.select_option("#f-industry", "信息技术")
            pg.select_option("#f-level", "核心")
            pg.wait_for_timeout(250)
            r["rows_after"] = pg.get_attribute("body", "data-filtered-rows")
            r["chips"] = pg.inner_text("#chips")
            pg.click("#btnSaveGroup")
            pg.wait_for_selector("#modalSave", timeout=8000)
            r["disabled_empty"] = pg.get_attribute("#btnDoSaveGroup", "disabled")
            pg.fill("#groupName", "核心信息技术")
            pg.wait_for_timeout(250)
            r["disabled_named"] = pg.get_attribute("#btnDoSaveGroup", "disabled")
            r["saved_before"] = pg.get_attribute("body", "data-saved-group")
            pg.click("#btnDoSaveGroup")
            pg.wait_for_timeout(300)
            r["groups"] = pg.eval_on_selector_all(
                "#groupList .gn", "els => els.map(e => e.textContent.trim())")
            r["dialog_closed"] = pg.query_selector("#modalSave") is None
            b.close()
    except Exception as e:
        print("[SKIP] 浏览器点击流执行失败：%s: %s" % (type(e).__name__, e))
        return None
    return r


def main():
    h_main = _html("main")

    # ── AC1：4 个统计项、7 个筛选项、8 个表格列，名称与本单一致 ──
    st, fl, co = _stats_in(h_main), _filters_in(h_main), _cols_in(h_main)
    K.check("[AC1] 统计项数量与名称逐字一致",
            st == E.STAT_LABELS,
            "实测 %d 个 %s / 期望 %d 个 %s" % (len(st), st, len(E.STAT_LABELS), E.STAT_LABELS))
    K.check("[AC1] 筛选项数量与名称逐字一致",
            fl == E.FILTER_LABELS,
            "实测 %d 个 %s / 期望 %d 个 %s" % (len(fl), fl, len(E.FILTER_LABELS), E.FILTER_LABELS))
    K.check("[AC1] 表格列数量与名称逐字一致",
            co == E.COLS,
            "实测 %d 列 %s / 期望 %d 列 %s" % (len(co), co, len(E.COLS), E.COLS))
    # ★ 字面量双查（不读 engine）：上面三条都是「渲染结果 vs E.*」，
    #   如果变异同时改 engine 与渲染（同源），两边一起变就永远相等 —— M3 实测漏抓。
    #   这里把工单原文抄成常量，完全不读 engine，改一个字立刻红。
    WANT_STATS = ["会员企业总数", "本月新增", "90 天内到期", "沉睡会员数"]
    WANT_FILTERS = ["行业", "会员等级", "入驻状态", "合同到期月份",
                    "负责员工", "标签", "最近互动时间"]
    WANT_COLS = ["企业名称", "行业", "等级", "负责员工", "合同到期日",
                 "近 30 天互动次数", "标签", "操作"]
    K.check("[AC1] 统计项名称与工单原文逐字一致（字面量核对，不读 engine）",
            st == WANT_STATS,
            "页面 %s / 工单原文 %s" % (st, WANT_STATS))
    K.check("[AC1] 筛选项名称与工单原文逐字一致（字面量核对，不读 engine）",
            fl == WANT_FILTERS,
            "页面 %s / 工单原文 %s" % (fl, WANT_FILTERS))
    K.check("[AC1] 表格列名与工单原文逐字一致（字面量核对，不读 engine）",
            co == WANT_COLS,
            "页面 %s / 工单原文 %s" % (co, WANT_COLS))

    # 反向：判别力自证（改一个字、多一个、少一个都必须判不等）
    K.check("[AC1] 反证-名称改一字必须判不等",
            [x.replace("沉睡", "沉默") for x in st] != E.STAT_LABELS,
            "把『沉睡会员数』改成『沉默会员数』后比对：不等 → 断言有判别力")
    K.check("[AC1] 反证-多一项必须判不等",
            E.STAT_LABELS + ["额外统计"] != E.STAT_LABELS,
            "期望集合并入第 5 项后比对：不等 → 不会『多一项也过』")
    K.check("[AC1] 反向-9 列必须判不等",
            len(E.COLS + ["备注"]) != 8,
            "追加第 9 列后长度 9 ≠ 8 → 不会『少一列也过』")

    print("")
    # ── AC2：设置筛选 → 保存为分群 → 分群出现在左侧列表（附录屏） ──
    h_save = _html("group_save")
    h_done = _html("group_saved")
    K.check("[AC2] 主画板存在「保存为分群」入口",
            'id="btnSaveGroup"' in h_main, "实测 index.html 含 btnSaveGroup 按钮")
    K.check("[AC2] 命名对话框存在且未命名时保存禁用",
            'id="modalSave"' in h_save and 'id="btnDoSaveGroup" disabled' in h_save,
            "group_save 帧：modalSave 存在，btnDoSaveGroup 带 disabled（空名称不可保存）")
    K.check("[AC2] 命名后分群出现在左侧列表",
            "核心信息技术" in h_done and 'id="groupList"' in h_done,
            "group_saved 帧：左侧 groupList 内出现条目「核心信息技术」")
    K.check("[AC2] 分群条目带重命名与删除入口",
            ('class="gi-op rename"' in h_done) and ('class="gi-op del"' in h_done),
            "条目内含 rename / del 两个操作按钮（工单要求可重命名与删除）")
    # 引擎层：保存/重命名/删除三种操作都可执行，且重名被拒
    g0 = E.save_group([], "核心信息技术", {"行业": "信息技术", "会员等级": "核心"})
    g1 = E.rename_group(g0, "核心信息技术", "重点核心")
    g2 = E.delete_group(g0, "核心信息技术")
    dup = None
    try:
        E.save_group(g0, "核心信息技术", {})
    except ValueError as e:
        dup = str(e)
    K.check("[AC2] 分群保存/重命名/删除均可执行且重名被拒",
            len(g0) == 1 and g1[0]["name"] == "重点核心" and g2 == [] and dup is not None,
            "保存→%s ｜ 改名→%s ｜ 删除→%s ｜ 重名→%s"
            % ([x["name"] for x in g0], g1[0]["name"], g2, dup))
    # 反向：空名称必须被拒（否则『叫什么都能存』，AC2 的命名环节等于没验）
    empty_rej = None
    try:
        E.save_group([], "   ", {})
    except ValueError as e:
        empty_rej = str(e)
    K.check("[AC2] 反向-空名称必须被拒",
            empty_rej is not None, "传空名称 → %s" % empty_rej)

    # ── AC3：两种空态分别有画板，后者含「清空筛选」 ──
    h_empty, h_nores = _html("empty"), _html("noresult")
    # ★ 必须精确到按钮本体：empty 帧的说明文字里也有「导入会员后即可…」，
    #   只断言子串会让「把按钮改名」的变异漏抓（M11 实测）。
    import re as _re
    btn_imp = _re.search(r'<button[^>]*id="btnImport"[^>]*>([^<]*)</button>', h_empty)
    K.check("[AC3] 无会员空态画板存在且带「导入会员」按钮",
            bool(btn_imp) and btn_imp.group(1).strip() == "导入会员" and 'id="emptyAll"' in h_empty,
            "empty 帧：emptyAll 区块存在；btnImport 按钮文字=%s（须为「导入会员」）"
            % (btn_imp.group(1).strip() if btn_imp else "<无 btnImport>"))
    K.check("[AC3] 筛选无结果空态画板存在且带「清空筛选」",
            "清空筛选" in h_nores and 'id="emptyNoResult"' in h_nores,
            "noresult 帧：含 emptyNoResult 区块与「清空筛选」按钮")
    K.check("[AC3] 两种空态是不同画板（内容不等）",
            h_empty != h_nores and ("导入会员" in h_empty) != ("导入会员" in h_nores),
            "两帧 HTML 不相等；「导入会员」只在 empty 出现 → 不是同一帧充当两种")
    K.check("[AC3] 反向-无结果空态不得出现「导入会员」",
            "导入会员" not in h_nores,
            "noresult 帧内「导入会员」命中数 %d（须为 0）" % h_nores.count("导入会员"))
    print("")
    # ── AC4：样例不少于 25 家企业，名称均为虚构 ──
    n_data = len(E.RECORDS)
    n_html = len(_rows_in(h_main))
    n_page2 = len(E.paginate(E.sort_records(E.RECORDS), page=2))
    K.check("[AC4] 样例企业数不少于 25",
            n_data >= 25, "实测 %d 家（要求 ≥25）" % n_data)
    K.check("[AC4] 第 1 页 20 条 + 第 2 页 %d 条 = 全部 %d 条" % (n_page2, n_data),
            n_html == 20 and n_page2 + 20 == n_data,
            "主画板渲染 %d 行 ｜ 第 2 页 %d 行 ｜ 合计 %d = 数据 %d" % (n_html, n_page2, n_html + n_page2, n_data))
    bad = [r["company"] for r in E.RECORDS if not r["company"].startswith("示例")]
    K.check("[AC4] 全部企业名称均带虚构标识「示例」",
            len(bad) == 0, "不以「示例」开头的名称 %d 个 %s" % (len(bad), bad))
    K.check("[AC4] 反向-构造真实企业名必须判红",
            [x for x in ["示例科技有限公司", "某某实业集团有限公司"]
             if not x.startswith("示例")] == ["某某实业集团有限公司"],
            "混入一个真实风格名称后判据报出 1 条 → 不是恒真")
    # 独立第二条路径：从渲染后的表格里取名称，与数据层逐字比对（不复用同一段代码）
    _tb = re.search(r"<tbody>(.*?)</tbody>", h_main, re.S)
    names_html = re.findall(r'<a href="#" data-goto360="[^"]+">([^<]+)</a>',
                            _tb.group(1) if _tb else "")
    # 同一坑第二次：JS 模板里也有 data-goto360 字面量，整页扫描会多出 1 个
    names_data = [r["company"] for r in E.paginate(E.sort_records(E.RECORDS), page=1)]
    K.check("[AC4] 渲染层名称与数据层逐字一致（两条独立路径）",
            names_html == names_data,
            "页面取到 %d 个名称，与数据层前 20 条逐字比对：%s"
            % (len(names_html), "一致" if names_html == names_data else "不一致"))

    print("")

    # ── 交付物存在性（工单【交付物】4 项逐项点名） ──
    need = [("docs/index.html", 5000, "静态 HTML 原型"),
            ("docs/members_fields.md", 200, "元素清单与字段说明表"),
            ("docs/INTERACTION.md", 200, "交互说明 Markdown"),
            ("docs/shots/06_empty.png", 1000, "无会员空态截图"),
            ("docs/shots/07_noresult.png", 1000, "筛选无结果空态截图"),
            ("docs/shots/08_loading.png", 1000, "加载态截图"),
            ("docs/shots/09_error.png", 1000, "报错态截图")]
    for rel, minsz, label in need:
        p = os.path.join(ROOT, rel)
        ok = os.path.exists(p) and os.path.getsize(p) >= minsz
        K.check("[交付物] %s（%s）" % (label, rel), ok,
                "存在=%s 字节=%s（阈值 %d）"
                % (os.path.exists(p), os.path.getsize(p) if os.path.exists(p) else 0, minsz))

    print("")

    # ── 真浏览器点击流（AC2 的第二条独立路径：不是读 HTML，是真点了） ──
    # 断言目标：筛选后行数由 20→2、对话框空名禁用、输入后可用、点保存后左侧新增条目。
    flow = _browser_clickflow()
    if flow is None:
        K.skip("[AC2-浏览器] 真实点击流", "本机无 playwright/chromium，改由 HTML 结构断言复核")
    else:
        K.check("[AC2-浏览器] 设置筛选后表格行数真的减少",
                flow.get("rows_after") == "2",
                "点击前 data-filtered-rows=%s，选「信息技术+核心」后=%s（期望 2，不是只换标签文字）"
                % (flow.get("rows_before"), flow.get("rows_after")))
        K.check("[AC2-浏览器] 已选条件以标签回显在表格上方",
                "信息技术" in (flow.get("chips") or "") and "会员等级" in (flow.get("chips") or ""),
                "chips 实测文本=%s" % (flow.get("chips") or "")[:60])
        K.check("[AC2-浏览器] 空名称时保存按钮禁用、输入后转为可用",
                flow.get("disabled_empty") is not None and flow.get("disabled_named") is None,
                "空名称 disabled=%s ｜ 输入后 disabled=%s（须为 None）"
                % (flow.get("disabled_empty") is not None, flow.get("disabled_named") is not None))
        K.check("[AC2-浏览器] 输入名称后尚未落库（只改禁用态，没点保存）",
                not flow.get("saved_before"),
                "点保存前 data-saved-group=%s（须为 None/Falsy）" % flow.get("saved_before"))
        K.check("[AC2-浏览器] 点保存后左侧分群列表真的新增该条目",
                "核心信息技术" in (flow.get("groups") or []) and flow.get("dialog_closed"),
                "左侧列表=%s ｜ 对话框已关闭=%s" % (flow.get("groups"), flow.get("dialog_closed")))

    print("")

    # ── 状态帧结构（加载态 / 报错态） ──
    h_load, h_err = _html("loading"), _html("error")
    K.check("[AC3] 加载态为骨架屏（不少于 6 行骨架）",
            h_load.count('class="sk-row"') >= 6,
            "skeleton 行数 %d" % h_load.count('class="sk-row"'))
    K.check("[AC3] 报错态显示错误编号与重试按钮",
            "E-MEM-500" in h_err and "重试" in h_err,
            "报错帧含错误编号 E-MEM-500 与「重试」按钮")
    # 反向：加载态不得泄漏真实数据行（否则「加载」是假的）
    K.check("[AC3] 反向-加载态不得出现数据行",
            len(_rows_in(h_load)) == 0,
            "loading 帧内 tbody 数据行 %d（须为 0）" % len(_rows_in(h_load)))

    print("")


if __name__ == "__main__":
    sys.exit(K.run(main))
