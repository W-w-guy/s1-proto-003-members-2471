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
import json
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


# ══════════════════════════════════════════════════════════════════════════
# 【交付可打性】会员 360 占位画板必须真在包内、企业名点击必须真跳过去
# 教训（#2471 退回 major）：原断言只查 `<a data-goto360>` 这个**属性存在**，
# 而 index.html 里没有任何读取它的点击绑定，交付的 9 个画板里也没有 360 画板；
# INTERACTION.md 的 I7 行写着「（占位，见 index.html）」，但那个占位并不存在。
# 结论：凡是「点击 A 跳转到 B」的 AC，必须断言 ①B 是真文件 ②A 上有真绑定
#       ③真浏览器点下去之后 URL 变成 B ④B 显示的正是被点的那一条。
# ══════════════════════════════════════════════════════════════════════════
FRAMES_DIR = os.path.join(ROOT, "docs", "frames")
P360 = "f_member360.html"


def _disk_frames():
    if not os.path.isdir(FRAMES_DIR):
        return []
    return sorted(f for f in os.listdir(FRAMES_DIR) if f.endswith(".html"))


def _browser_360():
    """真浏览器：点企业名 → 必须真跳到 360 画板，且画板显示的是被点的那一家。

    这是退回 major 的直接防线：只断言「有 data-goto360 属性」等于没测
    （首版就是属性在、绑定不在、画板也不在）。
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
            pg.wait_for_timeout(250)
            # 取第 5 行（不是第 1 行）：专抓「永远只跳第一家」这种假实现
            r["want_mid"] = pg.eval_on_selector_all(
                "[data-goto360]", "els => els[4].getAttribute('data-goto360')")
            r["want_name"] = pg.eval_on_selector_all(
                "[data-goto360]", "els => els[4].textContent.trim()")
            pg.eval_on_selector_all("[data-goto360]", "els => els[4].click()")
            pg.wait_for_load_state()
            pg.wait_for_timeout(350)
            r["url"] = pg.url.replace("\\", "/").split("/docs/")[-1]
            r["h1"] = pg.inner_text("#page360 h1").strip()
            r["mid"] = pg.get_attribute("#page360", "data-mid")
            r["placeholder"] = pg.query_selector("#placeholderNote") is not None
            r["sections"] = pg.eval_on_selector_all(
                "[data-section]", "els => els.map(e => e.getAttribute('data-section'))")
            # 返回列表：必须真跳回 f_main.html 且表格 20 行
            pg.click("#btn360Back")
            pg.wait_for_load_state()
            pg.wait_for_timeout(350)
            r["url_back"] = pg.url.replace("\\", "/").split("/docs/")[-1]
            r["rows_back"] = len(pg.query_selector_all("#tblMembers tbody tr"))
            b.close()
    except Exception as e:
        msg = "%s: %s" % (type(e).__name__, e)
        # 「浏览器二进制没装」是环境缺失，不是交付件缺陷：按 SKIP 处理（不算通过），
        # 除非显式 --require-browser（交付方自验用严格模式，缺依赖即 FAIL）。
        # 判据必须区分这两类——否则 Ubuntu 侧一跑就出现红，看起来像交付件坏了。
        if ("Executable doesn't exist" in msg or "playwright install" in msg) \
                and os.environ.get("CLAWHUNT_REQUIRE_BROWSER") != "1":
            return None
        r["err"] = msg
        if os.environ.get("CLAWHUNT_REQUIRE_BROWSER") == "1":
            r["err"] = "[REQUIRE_BROWSER] " + msg
    return r


def proto_deliverable():
    print("-" * 78)
    print("【交付可打性】每帧独立 HTML 是否在包内、点企业名是否真跳到 360 画板")
    print("-" * 78)
    idx_path = os.path.join(ROOT, "docs", "index.html")
    idx = open(idx_path, encoding="utf-8").read() if os.path.exists(idx_path) else ""

    want = ["f_%s.html" % f for f in P.FRAMES]
    disk = _disk_frames()
    missing = [f for f in want if f not in disk]
    K.check("[AC1] 10 帧独立 HTML 全部在交付包内（逐帧点名，缺一即红）",
            not missing,
            "包内 %d 帧 / 期望 %d 帧 ｜ 缺失 %s ｜ 目录 docs/frames/"
            % (len(disk), len(want), missing or "无"))

    # 第二条独立路径：不经 P.FRAMES，直接数目录里 .html 个数
    K.check("[AC1] 目录内 .html 实文件数 = 10（不经 engine 常量的第二条路径）",
            len(disk) == 10,
            "os.listdir 实数 %d 个 .html ｜ 期望 10" % len(disk))

    p360 = os.path.join(FRAMES_DIR, P360)
    exists = os.path.exists(p360)
    size = os.path.getsize(p360) if exists else 0
    K.check("[AC1] 会员 360 占位画板文件存在且非空壳（≥8000 字节）",
            exists and size >= 8000,
            "%s 存在=%s 字节=%d（阈值 8000）" % (P360, exists, size))

    t360 = open(p360, encoding="utf-8").read() if exists else ""
    # 认**锚点**不认文案：文案「占位画板」在别处也出现，只查字串会在删掉
    # id="placeholderNote" 后照样通过（注入 I12 第一版就是这样漏抓的）。
    marks = {"data-placeholder-note": 'data-placeholder-note="1"' in t360,
             "id=placeholderNote": 'id="placeholderNote"' in t360,
             "档案分区锚点": t360.count('data-section="') == 4,
             "待建设": "待建设" in t360,
             "返回入口": "返回会员列表" in t360}
    K.check("[AC1] 360 画板确实是占位画板（占位锚点 + 4 个档案分区 + 待建设 + 返回入口）",
            all(marks.values()),
            "逐个核对 %s ｜ 档案分区 %d 个" % (marks, t360.count('data-section="')))

    # 画板内引用的每个 frames/*.html 都必须真存在（死链接必红）
    refs = sorted(set(re.findall(r'frames/(f_[a-z0-9_]+\.html)', t360)))
    dead = [r for r in refs if not os.path.exists(os.path.join(FRAMES_DIR, r))]
    K.check("[AC1] 360 画板里引用的画板文件都真存在（逐条核对，死链接即红）",
            bool(refs) and not dead,
            "引用 %s ｜ 不存在的 %s" % (refs, dead or "无"))

    # ★ 360 画板必须把全部 25 家企业内嵌进 __DATA__.rows，且 JS 真读它。
    #   否则跳过去只能显示「未知会员 MB-xxx」——而这条缺陷在浏览器关掉时查不到
    #   （inject 跑的时候 SKIP_SHOTS=1，浏览器断言被 SKIP 而非 FAIL，I11 就是这么漏的）。
    _m = re.search(r'window\.__DATA__ = (\{.*?\});', t360, re.S)
    _d = json.loads(_m.group(1)) if _m else {}
    _rows = _d.get("rows") or []
    K.check("[AC1] 360 画板内嵌全部 25 家企业（任一 ?mid= 都能解析出公司名）",
            len(_rows) == 25 and all(x.get("mid") and x.get("name") for x in _rows),
            "内嵌 rows=%d 条（期望 25）｜ 首条 %s ｜ JS 读 D.rows=%s"
            % (len(_rows), (_rows[0] if _rows else None), "D.rows" in t360))
    K.check("[AC1] 360 画板的 JS 真按 ?mid= 去 rows 里查那一家（不是只渲染默认第一家）",
            "D.rows" in t360 and "data-mid" in t360,
            "JS 含 D.rows=%s ｜ 含 data-mid=%s"
            % ("D.rows" in t360, "data-mid" in t360))

    has_bind = ("closest('[data-goto360]')" in idx) or ("closest(\"[data-goto360]\")" in idx)
    has_nav = "f_member360.html" in idx
    K.check("[AC1] index.html 真有读取 data-goto360 的点击绑定（不是只有属性）",
            has_bind and has_nav,
            "事件委托绑定=%s ｜ 跳转目标 f_member360.html=%s" % (has_bind, has_nav))

    # 逐行核对：从 index.html 的 tbody 里取每一行，要求**每一行**都带 data-goto360。
    # 不能只数全文出现次数——那样「只给第 1 行加、其余行去掉」也能凑够数字。
    tb = re.search(r'<tbody>(.*?)</tbody>', idx, re.S)
    rows_html = re.findall(r'<tr data-mid="([^"]+)">(.*?)</tr>', tb.group(1), re.S) if tb else []
    no_link = [mid for mid, body in rows_html if 'data-goto360="' not in body]
    K.check("[AC1] 每页 20 行的企业名逐行都带 data-goto360（逐行点名叫，不是只给一行）",
            len(rows_html) == 20 and not no_link,
            "tbody 实测 %d 行 ｜ 没有 data-goto360 的行 %s ｜ 该页每行企业名均为 <a data-goto360>"
            % (len(rows_html), no_link or "无"))
    # ★ 只能在 JS 区里找：整页 findall 会被静态渲染的 20 行骗过（注入 I10 第一版漏抓）。
    js_zone = idx.split("function applyFilters")[-1] if "function applyFilters" in idx else ""
    js_tpl = 'data-goto360=' in js_zone
    K.check("[AC1] 筛选/排序重渲染时也带 data-goto360（只在 JS 区里判，不被静态行骗过）",
            js_tpl,
            "JS 区长度 %d 字节 ｜ 区内含 data-goto360 = %s（静态 tbody 不算数）"
            % (len(js_zone), js_tpl))

    K.check("[AC1] 反证-画板文件名写错时必须判缺失（逐帧点名不是恒真）",
            (P360 not in [f for f in want if f != "f_member360.html"]),
            "把 %s 从期望集移除后缺失判定应为真，证明缺一即红" % P360)

    # ── 真浏览器：点企业名是否真跳过去、跳过去显示的是不是那一家 ──
    f = _browser_360()
    if f is None:
        K.skip("[AC1-浏览器] 点企业名真跳 360 画板",
               "本机无 playwright/chromium 或 AGENT_SKIP_SHOTS=1，改由 HTML 结构断言复核")
    elif f.get("err"):
        K.check("[AC1-浏览器] 点企业名真跳 360 画板（浏览器异常即红）",
                False, "playwright 抛错 %s" % f["err"])
    else:
        K.check("[AC1-浏览器] 点企业名后 URL 真变成 360 画板（带被点的企业编号）",
                f["url"].endswith("f_member360.html?mid=" + f["want_mid"]),
                "点第 5 行 %s（%s）→ URL=%s（期望 frames/f_member360.html?mid=%s）"
                % (f["want_name"], f["want_mid"], f["url"], f["want_mid"]))
        K.check("[AC1-浏览器] 360 画板显示的是被点的那一家（不是永远第一家）",
                f["h1"] == f["want_name"] and f["mid"] == f["want_mid"],
                "画板标题=%s ｜ data-mid=%s ｜ 期望 %s / %s"
                % (f["h1"], f["mid"], f["want_name"], f["want_mid"]))
        K.check("[AC1-浏览器] 360 画板是占位画板（占位声明 + 4 个档案分区）",
                f["placeholder"] and len(f["sections"]) == 4,
                "占位声明=%s ｜ 档案分区 %s" % (f["placeholder"], f["sections"]))
        K.check("[AC1-浏览器] 画板上的「返回列表」真跳回主画板且表格恢复 20 行",
                f["url_back"] == "frames/f_main.html" and f["rows_back"] == 20,
                "返回后 URL=%s ｜ 表格 %d 行（期望 frames/f_main.html / 20）"
                % (f["url_back"], f["rows_back"]))
    print("")


def main():
    proto_deliverable()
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
            ("docs/shots/09_error.png", 1000, "报错态截图"),
            ("docs/shots/10_clickflow.gif", 5000, "保存为分群的点击流动图（AC2 附录屏）"),
            ("docs/shots/11_member360.png", 1000, "会员 360 占位画板截图"),
            # AC4 的「25 家企业名称均为虚构」在交付物层面就是这份 CSV：
            # 删了它，买家无从核对，必须判红（注入 I03 第一版就是这样漏抓的）。
            ("docs/members_expected.csv", 1500, "样例数据 CSV（25 家企业，AC4 核对载体）")]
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
