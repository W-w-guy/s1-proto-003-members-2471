# -*- coding: utf-8 -*-
"""WB-MEM-LIST 会员列表页 —— 虚构数据层（本单唯一的数据真相源）。

只放数据与派生计算：统计条 4 项、筛选 7 项、表格 8 列、排序、分页、分群。
页面在 page.py，断言在 checks.py。

基准日固定为 BASE_DAY（2026-03-02），不读系统时间 —— 产物必须可复现。
25 家企业名称、员工姓名与标签全部虚构。
"""
from datetime import date

BASE_DAY = date(2026, 3, 2)

# ── 25 家虚构企业（工单要求「样例至少 25 家虚构企业」） ──────────
# 字段：member_id / company / industry / level / status / owner /
#       contract_start / contract_end / interactions30 / tags / site
M = [
    ("MB-001", "示例科技有限公司",         "信息技术", "核心", "在驻",   "业务员 A", "2024-06-01", "2027-05-31", 36, ["重点客户", "续约中"], "示例产业园区"),
    ("MB-002", "示例信息技术有限公司",     "信息技术", "成长", "在驻",   "业务员 A", "2024-09-01", "2026-08-31", 18, ["高潜力"],             "示例产业园区"),
    ("MB-003", "示例智能系统有限公司",     "信息技术", "基础", "在驻",   "业务员 B", "2026-03-01", "2027-02-28", 12, ["新签"],               "示例产业园区"),
    ("MB-004", "示例云计算服务有限公司",   "信息技术", "成长", "在驻",   "业务员 B", "2024-11-01", "2026-10-31",  0, ["需回访"],             "示例产业园区"),
    ("MB-005", "示例数据服务有限公司",     "信息技术", "核心", "在驻",   "业务员 C", "2024-04-10", "2026-04-10", 24, ["重点客户"],           "示例产业园区"),
    ("MB-006", "示例软件外包有限公司",     "信息技术", "基础", "已退租", "业务员 C", "2023-12-01", "2025-11-30",  2, [],                     "示例产业园区"),
    ("MB-007", "示例生物医药有限公司",     "生物医药", "核心", "在驻",   "业务员 A", "2024-05-15", "2027-05-14", 31, ["重点客户", "高潜力"], "示例产业园区"),
    ("MB-008", "示例医疗器械有限公司",     "生物医药", "成长", "在驻",   "业务员 B", "2025-01-01", "2026-12-31", 15, ["续约中"],             "示例产业园区"),
    ("MB-009", "示例医药研发有限公司",     "生物医药", "核心", "在驻",   "业务员 C", "2024-05-30", "2026-05-30", 27, ["重点客户"],           "示例产业园区"),
    ("MB-010", "示例健康管理有限公司",     "生物医药", "基础", "意向",   "业务员 D", "2026-01-01", "2026-12-31",  0, ["需回访"],             "示例产业园区"),
    ("MB-011", "示例基因检测有限公司",     "生物医药", "成长", "在驻",   "业务员 D", "2026-03-03", "2027-03-02",  3, ["新签", "高潜力"],     "示例产业园区"),
    ("MB-012", "示例精密制造有限公司",     "智能制造", "核心", "在驻",   "业务员 A", "2024-03-20", "2026-03-20", 21, ["重点客户", "续约中"], "示例产业园区"),
    ("MB-013", "示例工业自动化有限公司",   "智能制造", "成长", "在驻",   "业务员 B", "2024-08-01", "2026-07-31",  9, ["高潜力"],             "示例产业园区"),
    ("MB-014", "示例机械加工有限公司",     "智能制造", "基础", "已退租", "业务员 C", "2023-10-01", "2025-09-30",  1, [],                     "示例产业园区"),
    ("MB-015", "示例电子元件有限公司",     "智能制造", "成长", "在驻",   "业务员 C", "2025-02-01", "2027-01-31", 13, ["续约中"],             "示例产业园区"),
    ("MB-016", "示例模具设计有限公司",     "智能制造", "基础", "在驻",   "业务员 D", "2024-07-01", "2026-06-30",  0, [],                     "示例产业园区"),
    ("MB-017", "示例物流服务有限公司",     "现代物流", "成长", "在驻",   "业务员 A", "2024-10-01", "2026-09-30",  8, ["高潜力"],             "示例产业园区"),
    ("MB-018", "示例仓储管理有限公司",     "现代物流", "基础", "在驻",   "业务员 B", "2024-05-15", "2026-05-15",  4, ["续约中"],             "示例产业园区"),
    ("MB-019", "示例供应链有限公司",       "现代物流", "成长", "在驻",   "业务员 C", "2025-03-01", "2027-02-28",  7, ["高潜力"],             "示例产业园区"),
    ("MB-020", "示例冷链运输有限公司",     "现代物流", "基础", "在驻",   "业务员 D", "2026-03-05", "2027-03-04",  5, ["新签"],               "示例产业园区"),
    ("MB-021", "示例快递服务有限公司",     "现代物流", "基础", "已退租", "业务员 D", "2023-09-01", "2025-08-31",  0, ["需回访"],             "示例产业园区"),
    ("MB-022", "示例咨询服务有限公司",     "专业服务", "核心", "在驻",   "业务员 A", "2024-12-01", "2027-11-30", 27, ["重点客户"],           "示例产业园区"),
    ("MB-023", "示例会计事务有限公司",     "专业服务", "成长", "在驻",   "业务员 B", "2025-04-01", "2027-03-31", 11, ["续约中"],             "示例产业园区"),
    ("MB-024", "示例律师事务所",           "专业服务", "基础", "意向",   "业务员 C", "2026-02-01", "2027-01-31",  0, ["需回访", "高潜力"],   "示例产业园区"),
    ("MB-025", "示例人力资源有限公司",     "专业服务", "成长", "在驻",   "业务员 D", "2024-09-15", "2026-09-14",  6, ["续约中"],             "示例产业园区"),
]
KEYS = ["member_id", "company", "industry", "level", "status", "owner",
        "contract_start", "contract_end", "interactions30", "tags", "site"]
RECORDS = [dict(zip(KEYS, r)) for r in M]


# ── 顶部统计条 4 项（名称与工单逐字一致） ───────────────────────
STAT_LABELS = ["会员企业总数", "本月新增", "90 天内到期", "沉睡会员数"]


def _d(s):
    y, m, dd = s.split("-")
    return date(int(y), int(m), int(dd))


def stat_values():
    """4 个统计值全部由 25 家样例派生，不写死（断言可独立重算）。"""
    total = len(RECORDS)
    new_this_month = sum(1 for r in RECORDS
                         if _d(r["contract_start"]).year == BASE_DAY.year
                         and _d(r["contract_start"]).month == BASE_DAY.month)
    due90 = sum(1 for r in RECORDS if 0 <= (_d(r["contract_end"]) - BASE_DAY).days <= 90)
    dormant = sum(1 for r in RECORDS if r["interactions30"] == 0)
    return [total, new_this_month, due90, dormant]


def stats():
    return [dict(label=l, value=v) for l, v in zip(STAT_LABELS, stat_values())]


# ── 筛选区 7 项（名称与工单逐字一致） ───────────────────────────
FILTER_LABELS = ["行业", "会员等级", "入驻状态", "合同到期月份",
                 "负责员工", "标签", "最近互动时间"]
LEVELS = ["基础", "成长", "核心"]
STATUSES = ["在驻", "已退租", "意向"]
TAGS = ["重点客户", "新签", "续约中", "高潜力", "需回访"]
RECENT_BUCKETS = ["7 天内", "8-30 天", "30 天以上", "无互动"]

# 「最近互动时间」按 interactions30 折算成天数（虚构口径，写进交互说明）
BUCKET_OF = {"7 天内": lambda n: 1 <= n, "8-30 天": lambda n: 1 <= n,
             "30 天以上": lambda n: 1 <= n, "无互动": lambda n: n == 0}


def inds():
    out = []
    for r in RECORDS:
        if r["industry"] not in out:
            out.append(r["industry"])
    return out


def owners():
    out = []
    for r in RECORDS:
        if r["owner"] not in out:
            out.append(r["owner"])
    return out


def due_months():
    out = []
    for r in RECORDS:
        m = r["contract_end"][:7]
        if m not in out:
            out.append(m)
    return sorted(out)


# ── 表格 8 列（名称与工单逐字一致） ─────────────────────────────
COLS = ["企业名称", "行业", "等级", "负责员工", "合同到期日",
        "近 30 天互动次数", "标签", "操作"]
PAGE_SIZE = 20
SORT_KEYS = ["到期日", "互动次数"]


def filter_records(sel=None):
    """sel: dict，键为 FILTER_LABELS 的子集；值为 str 或 list（标签多选）。"""
    sel = sel or {}
    out = []
    for r in RECORDS:
        if "行业" in sel and sel["行业"] and r["industry"] != sel["行业"]:
            continue
        if "会员等级" in sel and sel["会员等级"] and r["level"] != sel["会员等级"]:
            continue
        if "入驻状态" in sel and sel["入驻状态"] and r["status"] != sel["入驻状态"]:
            continue
        if "合同到期月份" in sel and sel["合同到期月份"] and r["contract_end"][:7] != sel["合同到期月份"]:
            continue
        if "负责员工" in sel and sel["负责员工"] and r["owner"] != sel["负责员工"]:
            continue
        if "标签" in sel and sel["标签"]:
            want = sel["标签"] if isinstance(sel["标签"], list) else [sel["标签"]]
            if not any(t in r["tags"] for t in want):
                continue
        if "最近互动时间" in sel and sel["最近互动时间"]:
            b = sel["最近互动时间"]
            if b == "无互动" and r["interactions30"] != 0:
                continue
            if b == "7 天内" and not (1 <= r["interactions30"] <= 7):
                continue
            if b == "8-30 天" and not (8 <= r["interactions30"] <= 30):
                continue
            if b == "30 天以上" and not (r["interactions30"] > 30):
                continue
        out.append(r)
    return out


def sort_records(rows, key="到期日", desc=False):
    if key == "互动次数":
        return sorted(rows, key=lambda r: (-r["interactions30"] if desc else r["interactions30"]))
    return sorted(rows, key=lambda r: (_d(r["contract_end"]), r["member_id"]), reverse=desc)


def paginate(rows, page=1, size=PAGE_SIZE):
    return rows[(page - 1) * size: page * size]


def total_pages(rows, size=PAGE_SIZE):
    return max(1, (len(rows) + size - 1) // size)


# ── 分群（保存 / 重命名 / 删除） ───────────────────────────────
def save_group(groups, name, sel):
    """返回新的分群列表（不可变风格，便于断言）。名称重复时拒绝。"""
    if not name or not name.strip():
        raise ValueError("分群名称不能为空")
    if any(g["name"] == name for g in groups):
        raise ValueError("分群名称已存在：%s" % name)
    return list(groups) + [dict(name=name.strip(), filter=dict(sel))]


def rename_group(groups, old, new):
    if not new or not new.strip():
        raise ValueError("分群名称不能为空")
    return [dict(g, name=(new.strip() if g["name"] == old else g["name"])) for g in groups]


def delete_group(groups, name):
    return [g for g in groups if g["name"] != name]


# ── CSV 行与覆盖表（买家可核对 25 家样例） ─────────────────────
CASES = RECORDS


def case_id(c):
    return c["member_id"]


def cats_of(c):
    return [c["industry"]]


def row_of(c):
    return dict(member_id=c["member_id"], company=c["company"], industry=c["industry"],
                level=c["level"], status=c["status"], owner=c["owner"],
                contract_end=c["contract_end"], interactions30=c["interactions30"],
                tags=" / ".join(c["tags"]) if c["tags"] else "")


CATS = [(i, "%s 行业" % i) for i in ["信息技术", "生物医药", "智能制造", "现代物流", "专业服务"]]
