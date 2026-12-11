# -*- coding: utf-8 -*-
"""附加交付物：index.html（主原型）+ 每帧独立 HTML（docs/frames/）+ 画板截图 + 点击流动画 + INTERACTION.md。

截图与点击流全部由**真实浏览器**（Playwright / Chromium）渲染，不是绘图。
无浏览器时明确报 UNAVAILABLE，绝不画假图冒充证据。
"""
import os

import engine as E
import page as P
from kitlib import shot as S
from kitlib import tables as T

JOBS = [
    ("main",        "01_main.png",        1440, 1400),
    ("sorted",      "02_sorted.png",      1440, 1400),
    ("filtered",    "03_filtered.png",    1440, 1400),
    ("group_save",  "04_group_save.png",  1440, 900),
    ("group_saved", "05_group_saved.png", 1440, 1400),
    ("empty",       "06_empty.png",       1440, 600),
    ("noresult",    "07_noresult.png",    1440, 700),
    ("loading",     "08_loading.png",     1440, 700),
    ("error",       "09_error.png",       1440, 600),
    ("member360",   "11_member360.png",   1440, 800),
]

CLICK_STEPS = [
    ("s1_set_filter", "第 1 步：设置筛选（行业=信息技术、会员等级=核心）", 1440, 1400),
    ("s2_open_dialog", "第 2 步：点「保存为分群」，弹出命名对话框", 1440, 900),
    ("s3_type_name", "第 3 步：输入分群名称「核心信息技术」", 1440, 900),
    ("s4_saved", "第 4 步：点「保存」，分群出现在左侧列表", 1440, 1400),
]


def _clickflow(html_path, outdir):
    """用真实浏览器走完 AC2 的点击流，逐步截图并逐步断言。返回 [(name, ok, note)]。"""
    try:
        from playwright.sync_api import sync_playwright
    except Exception as e:
        return [(n, False, "UNAVAILABLE: 无 playwright（%s）" % e) for n, _, _, _ in CLICK_STEPS]

    out = []
    try:
        with sync_playwright() as p:
            b = p.chromium.launch(headless=True)
            pg = b.new_page(viewport={"width": 1440, "height": 900})
            pg.goto("file:///" + os.path.abspath(html_path).replace("\\", "/"))
            pg.wait_for_timeout(200)
            n0 = pg.get_attribute("body", "data-filtered-rows")

            # 第 1 步：真操作两个下拉，看表格行数与条件标签是否真的变了
            pg.select_option("#f-industry", "信息技术")
            pg.select_option("#f-level", "核心")
            pg.wait_for_timeout(250)
            n1 = pg.get_attribute("body", "data-filtered-rows")
            chips = pg.inner_text("#chips")
            pg.screenshot(path=os.path.join(outdir, CLICK_STEPS[0][0] + ".png"), full_page=True)
            out.append((CLICK_STEPS[0][0], n1 == "2" and "信息技术" in chips,
                        "筛选后行数 %s（期望 2）｜已选条件：%s"
                        % (n1, chips.replace("\n", " ")[:48])))

            # 第 2 步：点「保存为分群」，出现命名对话框且空名称时保存禁用
            pg.click("#btnSaveGroup")
            pg.wait_for_selector("#modalSave", timeout=8000)
            dis = pg.get_attribute("#btnDoSaveGroup", "disabled")
            act = pg.get_attribute("body", "data-action")
            pg.screenshot(path=os.path.join(outdir, CLICK_STEPS[1][0] + ".png"), full_page=True)
            out.append((CLICK_STEPS[1][0], dis is not None and act == "group-save-dialog",
                        "对话框已弹出，data-action=%s，空名称时保存按钮 disabled=%s"
                        % (act, dis is not None)))

            # 第 3 步：输入名称 → 保存按钮转为可用（只改禁用态，不落库）
            pg.fill("#groupName", "核心信息技术")
            pg.wait_for_timeout(250)
            ok_name = pg.get_attribute("body", "data-name-ok")
            dis2 = pg.get_attribute("#btnDoSaveGroup", "disabled")
            saved_before = pg.get_attribute("body", "data-saved-group")
            pg.screenshot(path=os.path.join(outdir, CLICK_STEPS[2][0] + ".png"), full_page=True)
            out.append((CLICK_STEPS[2][0], ok_name == "1" and dis2 is None and not saved_before,
                        "输入后 data-name-ok=%s、保存禁用=%s、此时尚未落库(data-saved-group=%s)"
                        % (ok_name, dis2 is not None, saved_before)))

            # 第 4 步：点保存 → 左侧分群列表真的出现该条目
            pg.click("#btnDoSaveGroup")
            pg.wait_for_timeout(300)
            names = pg.eval_on_selector_all(
                "#groupList .gn", "els => els.map(e => e.textContent.trim())")
            dlg = pg.query_selector("#modalSave")
            got = pg.get_attribute("body", "data-saved-group")
            pg.screenshot(path=os.path.join(outdir, CLICK_STEPS[3][0] + ".png"), full_page=True)
            out.append((CLICK_STEPS[3][0],
                        "核心信息技术" in names and dlg is None and got == "核心信息技术",
                        "左侧分群列表=%s ｜ 对话框已关闭=%s ｜ data-saved-group=%s"
                        % (names, dlg is None, got)))
            b.close()
    except Exception as e:
        return out + [(n, False, "ERROR: %s: %s" % (type(e).__name__, e))
                      for n, _, _, _ in CLICK_STEPS[len(out):]]
    return out


def _gif(pngs, dest, dur=1200):
    """把点击流 4 帧合成 GIF（逐帧动画就是这四步的点击流记录）。"""
    try:
        from PIL import Image
    except Exception as e:
        return False, "UNAVAILABLE: 无 PIL（%s）" % e
    try:
        ims = [Image.open(p).convert("P", palette=Image.ADAPTIVE) for p in pngs if os.path.exists(p)]
        if len(ims) < 2:
            return False, "NOFRAMES"
        w = min(i.width for i in ims)
        ims = [i.crop((0, 0, w, min(i.height, 1400))) for i in ims]
        ims[0].save(dest, save_all=True, append_images=ims[1:], duration=dur, loop=0)
        return True, "%d frames %d bytes" % (len(ims), os.path.getsize(dest))
    except Exception as e:
        return False, "ERROR: %s" % e


def write_extras(docs):
    # 1) 主原型：单文件 HTML（断网双击可用）
    index = os.path.join(docs, "index.html")
    with open(index, "w", encoding="utf-8", newline="\n") as f:
        f.write(P.build("main"))

    shotdir = os.path.join(docs, "shots")
    os.makedirs(shotdir, exist_ok=True)

    # 2) 画板截图（真浏览器）+ 每帧独立 HTML（进包）
    tmpdir = os.path.join(docs, "frames")   # ★ 进交付包：每帧独立 HTML，断网双击可开
    os.makedirs(tmpdir, exist_ok=True)
    jobs = []
    for frame, png, w, h in JOBS:
        fp = os.path.join(tmpdir, "f_%s.html" % frame)
        with open(fp, "w", encoding="utf-8", newline="\n") as f:
            f.write(P.build(frame))
        jobs.append((fp, png, w, h))
    if os.environ.get("AGENT_SKIP_SHOTS") == "1":
        results = []
    else:
        results = S.shoot_many(jobs, shotdir)
    if results:
        ok_n = sum(1 for _, ok, _ in results if ok)
        print("SHOTS %d/%d 成功" % (ok_n, len(results)))
        for name, ok, note in results:
            if not ok:
                print("  !!! %s %s" % (name, note))

    # 3) AC2 点击流：真实浏览器逐步操作 + 截图 + GIF
    flowdir = os.path.join(docs, "shots", "clickflow")
    os.makedirs(flowdir, exist_ok=True)
    if os.environ.get("AGENT_SKIP_SHOTS") == "1":
        flow, gif_ok, gif_note = [], False, "SKIP"
    else:
        flow = _clickflow(index, flowdir)
        ok_n = sum(1 for _, ok, _ in flow if ok)
        print("CLICKFLOW %d/%d 步成功" % (ok_n, len(flow)))
        for name, ok, note in flow:
            print("  [%s] %-16s %s" % (" OK " if ok else "FAIL", name, note))
        pngs = [os.path.join(flowdir, n + ".png") for n, _, _, _ in CLICK_STEPS]
        gif_ok, gif_note = _gif(pngs, os.path.join(docs, "shots", "10_clickflow.gif"))
        print("[%s] clickflow gif %s" % (" OK " if gif_ok else "FAIL", gif_note))

    # 4) INTERACTION.md
    L = ["# WB-MEM-LIST 会员列表原型 · 交互说明", "",
         "> 原型为单文件静态 HTML：`index.html`，断网双击即可打开，无任何外部依赖。",
         "> 画板切换用查询参数 `?frame=xxx`（共 10 个画板），清单见文末；每帧另有独立 HTML 在 `docs/frames/`。", "",
         "## 一、页面定位", "",
         "页面编号 **WB-MEM-LIST**，路径 **/members**，1440 宽中保真线框，",
         "属于「员工工作台」的会员管理入口：招商与运营人员在这里按行业、等级、",
         "入驻状态等条件筛选会员企业，并把常用筛选保存成分群。", "",
         "## 二、交互点清单", ""]
    L += T.grid(["编号", "触发", "效果", "画板"], [
        ["I1", "勾选任一筛选项", "表格按条件重算；已选条件以标签回显在表格上方", "03_filtered.png"],
        ["I2", "点击条件标签上的 ×", "移除该条件并重算表格", "03_filtered.png"],
        ["I3", "点「保存为分群」并输入名称", "左侧分群列表新增该分群，名称即输入值", "04_group_save.png → 05_group_saved.png"],
        ["I4", "点分群条目的「改名」/「删除」", "就地改名或从列表移除", "05_group_saved.png"],
        ["I5", "点击「近 30 天互动次数」列头", "按互动次数降序排列", "02_sorted.png"],
        ["I6", "点击「合同到期日」列头", "按到期日升序排列", "01_main.png"],
        ["I7", "点击企业名称", "跳转会员 360 占位画板（真跳转：frames/f_member360.html?mid=<企业编号>，画板按 mid 显示该企业）", "11_member360.png"],
        ["I8", "筛选结果为空", "显示筛选无结果空态，含「清空筛选」按钮", "07_noresult.png"],
    ])
    L += ["", "## 三、状态帧（4 帧）", "",
          "| 状态 | 触发条件 | 画板 | 关键元素 |", "| --- | --- | --- | --- |",
          "| 无会员空态 | 库里一个会员都没有 | `06_empty.png` | 文案「还没有任何会员」+ **导入会员** 按钮 |",
          "| 筛选无结果空态 | 条件组合命中 0 条 | `07_noresult.png` | 文案「当前筛选条件下没有会员」+ **清空筛选** 按钮 |",
          "| 加载骨架 | 数据请求未返回 | `08_loading.png` | 8 行 × 8 列骨架条 |",
          "| 接口报错 | 接口返回 500 | `09_error.png` | 错误编号 **%s** + **重试** 按钮 |" % "E-MEM-500",
          "", "> 两种空态是**两张不同画板**：无会员空态引导「导入会员」，",
          "> 无结果空态引导「清空筛选」。前者不出现「清空筛选」，后者不出现「导入会员」。", "",
          "## 四、保存为分群的点击流（AC2 的逐帧记录）", "",
          "点击流由真实浏览器（Chromium）逐步操作产生，4 帧截图在 `docs/shots/clickflow/`，",
          "合成动画为 `docs/shots/10_clickflow.gif`：", ""]
    for i, (name, desc, _, _) in enumerate(CLICK_STEPS, 1):
        L.append("%d. %s → `shots/clickflow/%s.png`" % (i, desc, name))
    L += ["", "复跑命令（同一台机器上可重放这四步并重新截帧）：", "",
          "```", "python tools/gen.py     # 生成 docs/index.html 与全部截图/点击流", "```", "",
          "## 五、排序与分页", "",
          "- 排序键两个：**按到期日**、**按互动次数**，点击列头切换升 / 降序；",
          "- 每页 **%d** 条，25 家样例 → 共 **%d** 页。" % (E.PAGE_SIZE, E.total_pages(E.RECORDS)),
          "", "## 六、画板清单（10 帧）", "",
          "| 序号 | 文件 | 内容 |", "| --- | --- | --- |"]
    L += ["| %d | `shots/%s` | %s |" % (i + 1, png, P.FRAME_TITLE[fr])
          for i, (fr, png, _, _) in enumerate(JOBS)]
    L += ["", "## 七、会员 360 占位画板的跳转链路（交互 I7）", "",
          "- 列表里每个企业名都是 `<a href=\"#\" data-goto360=\"MB-xxx\">`，由事件委托统一接管点击；",
          "- 点击后真跳转到 `docs/frames/f_member360.html?mid=MB-xxx`，画板按 `mid` 显示**被点的那一家**（不是永远第 1 家）；",
          "- 画板内有「← 返回会员列表」与「返回列表」两处入口，均真跳回 `frames/f_main.html`；",
          "- 画板是占位：4 个档案分区各写「待建设」，顶部明示「本页为占位画板」，编辑按钮 disabled。",
          "", "## 八、截图生成方式（可复核）", "",
          "10 张画板截图由 Edge / Chromium 无头渲染生成：", "", "```",
          "msedge --headless --screenshot=shots/01_main.png --window-size=1440,1400 file:///.../docs/frames/f_main.html",
          "```", "",
          "点击流 4 帧由 Playwright 驱动 Chromium 真点击后逐步截取，不是绘制的示意图。", ""]
    p3 = T.write_text(os.path.join(docs, "INTERACTION.md"), L)
    return [index, p3]
