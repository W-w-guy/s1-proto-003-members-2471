# -*- coding: utf-8 -*-
"""Markdown 渲染：字段说明表的正文（供 MD ↔ CSV 一致性核对）。"""
import engine as E
from kitlib import tables as T


def md_head():
    L = ["# WB-MEM-LIST 会员列表原型 · 元素清单与字段说明（全部虚构）", "",
         "> 本文件是原型的数据对照表，供买家核对页面上的统计值、筛选项与表格列；",
         "> 可点击原型见 `index.html`，交互与状态帧见 `INTERACTION.md`，",
         "> 截图见 `docs/shots/`（9 帧，真实浏览器渲染）。", "",
         "## 一、顶部统计条（4 项，名称与工单逐字一致）", ""]
    L += T.grid(["统计项", "取值", "口径"],
                [[s["label"], s["value"], d] for s, d in zip(
                    E.stats(),
                    ["全部样例会员家数",
                     "contract_start 落在基准日所在月（%s）的家数" % E.BASE_DAY.strftime("%Y-%m"),
                     "contract_end 距基准日 0~90 天的家数（基准日 %s）" % E.BASE_DAY.isoformat(),
                     "近 30 天互动次数为 0 的家数"])])
    L += ["", "> 4 个值全部由 25 家样例派生，不写死；基准日固定为 %s，不读系统时间。"
          % E.BASE_DAY.isoformat(), "",
          "## 二、筛选区（7 项，名称与工单逐字一致）", ""]
    L += T.grid(["序号", "筛选项", "可选值", "是否多选"], [
        [1, "行业", " / ".join(E.inds()), "否"],
        [2, "会员等级", " / ".join(E.LEVELS), "否"],
        [3, "入驻状态", " / ".join(E.STATUSES), "否"],
        [4, "合同到期月份", " / ".join(E.due_months()), "否"],
        [5, "负责员工", " / ".join(E.owners()), "否"],
        [6, "标签", " / ".join(E.TAGS), "**是**"],
        [7, "最近互动时间", " / ".join(E.RECENT_BUCKETS), "否"],
    ])
    L += ["", "## 三、表格列（8 列，名称与工单逐字一致）", ""]
    L += T.grid(["列序", "列名", "取值来源", "说明"], [
        [1, "企业名称", "company", "点击跳转会员 360 占位画板"],
        [2, "行业", "industry", "五类：" + " / ".join(E.inds())],
        [3, "等级", "level", "基础 / 成长 / 核心"],
        [4, "负责员工", "owner", "业务员 A~D（虚构代号）"],
        [5, "合同到期日", "contract_end", "可点列头按到期日排序"],
        [6, "近 30 天互动次数", "interactions30", "可点列头按互动次数排序"],
        [7, "标签", "tags", "多值以 / 连接；无标签显示 —"],
        [8, "操作", "—", "详情 / 编辑两个按钮（原型占位）"],
    ])
    L += ["", "## 四、排序与分页", "",
          "- 排序键两个：**按到期日**、**按互动次数**；点击列头切换升 / 降序。",
          "- 每页 **%d** 条；25 家样例 → 共 **%d** 页。" % (E.PAGE_SIZE, E.total_pages(E.RECORDS)),
          "", "## 五、分群", "",
          "- 当前筛选条件可「保存为分群」，命名后出现在左侧分群列表；",
          "- 分群支持重命名与删除；名称重复或为空时拒绝保存。", "",
          "## 六、25 家虚构企业逐条", ""]
    return L


def md_section(c):
    L = ["### %s（%s）" % (c["company"], c["member_id"]), "",
         "| 项 | 值 |", "| --- | --- |",
         "| 行业 | %s |" % c["industry"],
         "| 等级 | %s |" % c["level"],
         "| 入驻状态 | %s |" % c["status"],
         "| 负责员工 | %s |" % c["owner"],
         "| 合同有效期 | %s ~ %s |" % (c["contract_start"], c["contract_end"]),
         "| 近 30 天互动次数 | %d |" % c["interactions30"],
         "| 标签 | %s |" % (" / ".join(c["tags"]) if c["tags"] else "—"), "",
         "结果：企业 **%s** / 行业 **%s** / 等级 **%s** / 到期 **%s** / 互动 **%d 次**"
         % (c["company"], c["industry"], c["level"], c["contract_end"], c["interactions30"]), ""]
    return L
