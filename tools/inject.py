# -*- coding: utf-8 -*-
"""故障注入器 —— 反向判据：证明「正向判据真的有判别力」。

verify 全绿只说明「我的断言都过了」，不说明「这些断言能抓到错」。
一个恒真的断言永远 PASS，也永远抓不到任何缺陷。所以本工具往交付件里
**刻意注入缺陷**，每一处都必须让 verify 变红。

三条铁律（都踩过）：
  1) 注入后必须先断言「文件内容真的变了」—— 锚点没命中要报 INVALID，
     不能当成「抓到了」，也不能当成「没抓到」；
  2) 注入只在临时副本里做，交付树只读；跑完比对交付树 sha256 前后一致；
  3) 任一注入只要让 verify 非零退出即算「抓到」，并打印变红的那一行作为证据。

★ 2026-12-10 修（#2471 返工）：原版 import matrix as MX，而包里没有 pkg/matrix.py，
  于是这个工具一次都没成功跑过（原交付 report/ 里没有 inject_win.log）。
  现改为自包含清单，与 #2465 同构。
"""
import argparse
import hashlib
import os
import shutil
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "pkg"))

ENV = dict(os.environ, PYTHONIOENCODING="utf-8", AGENT_SKIP_SHOTS="1",
           CLAWHUNT_SKIP_BROWSER="1")
ENV.pop("CLAWHUNT_REQUIRE_BROWSER", None)

IGNORE = shutil.ignore_patterns("__pycache__", "*.zip", "report", ".pytest_cache", ".git")

BTN = "  var a = ev.target && ev.target.closest ? ev.target.closest('[data-goto360]') : null;"
JSROW = "        +'<td class=\"c-name\"><a href=\"#\" data-goto360=\"'+esc(r.mid)+'\">'+esc(r.name)+'</a></td>"
SEC = '    for sec in ("基础档案", "合同与回款", "互动记录", "标签与分群"):'
NOTE = "         '<div class=\"p360-note\" id=\"placeholderNote\" data-placeholder-note=\"1\">'"
ROWS = 'level=r["level"]) for r in E.RECORDS])'
BACK = "         '<a href=\"frames/f_main.html\" id=\"linkBack360\" data-back-to=\"main\">← 返回会员列表</a>'"
BACKX = "         '<a href=\"frames/f_mainx.html\" id=\"linkBack360\" data-back-to=\"main\">← 返回会员列表</a>'"

# (编号, AC, 说明, 相对路径, 锚点, 替换成, 类型, 是否重跑 gen)
#   d=删除  z=截断到 N 字节  t=文本替换
INJECTIONS = [
    ("I01", "AC1", "删除主原型 index.html", "docs/index.html", "", "", "d", False),
    ("I02", "AC1", "删除交互说明 INTERACTION.md", "docs/INTERACTION.md", "", "", "d", False),
    ("I03", "AC4", "删除样例数据 CSV", "docs/members_expected.csv", "", "", "d", False),
    ("I04", "AC3", "删除无会员空态截图", "docs/shots/06_empty.png", "", "", "d", False),
    ("I05", "AC2", "删除点击流 GIF", "docs/shots/10_clickflow.gif", "", "", "d", False),
    ("I06", "AC3", "把加载态截图截成 10 字节（空壳产物）",
     "docs/shots/08_loading.png", "", "10", "z", False),
    # ── 以下对应 #2471 退回 major：「点企业名不跳转、360 画板不存在」 ──
    ("I07", "AC1", "删除会员 360 占位画板", "docs/frames/f_member360.html", "", "", "d", False),
    ("I08", "AC1", "把 360 画板截成 200 字节（名字在但打不开）",
     "docs/frames/f_member360.html", "", "200", "z", False),
    ("I09", "AC1", "删掉 data-goto360 点击绑定（只留属性＝退回项原样复现）",
     "docs/index.html", BTN, "  var a = null;  // 注入：属性还在但没有绑定，点了不跳", "t", False),
    ("I10", "AC1", "筛选/排序重渲染时不再带 data-goto360（只有首页 20 行能点）",
     "pkg/page.py", JSROW, "        +'<td class=\"c-name\">'+esc(r.name)+'</td>'", "t", True),
    ("I11", "AC1", "360 画板的 __DATA__ 去掉 rows（跳过去只显示「未知会员」）",
     "pkg/page.py", ROWS, 'level=r["level"]) for r in []])', "t", True),
    ("I12", "AC1", "360 画板去掉占位声明（变成空壳档案页）",
     "pkg/page.py", NOTE, "         '<div class=\"p360-note-x\">'", "t", True),
    ("I13", "AC1", "360 画板只剩 3 个档案分区",
     "pkg/page.py", SEC, '    for sec in ("基础档案", "合同与回款", "互动记录"):', "t", True),
    ("I14", "AC1", "返回链接指向不存在的画板（死链接）",
     "pkg/page.py", BACK, BACKX, "t", True),
]


def tree_hash(root):
    h = {}
    for dp, dns, fns in os.walk(root):
        dns[:] = [d for d in dns if d not in ("__pycache__", ".pytest_cache", "report", ".git")]
        for fn in fns:
            fp = os.path.join(dp, fn)
            rel = os.path.relpath(fp, root).replace(os.sep, "/")
            h[rel] = hashlib.sha256(open(fp, "rb").read()).hexdigest()
    return h


def run_verify(root, regen):
    """先重跑 gen（仅改引擎的注入需要），再跑 verify。

    为什么只有改 pkg/ 的要 regen：docs/ 下多份产物由 gen 从引擎生成，
    只改引擎不重生成，断言读到旧产物、注入安静通过（板上 #2597 教训）。
    反过来注入目标就是 docs/ 产物的（I01~I09），绝不能 regen —— 会被覆盖掉。
    """
    if regen:
        subprocess.run([sys.executable, os.path.join("tools", "gen.py")], cwd=root, env=ENV,
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    r = subprocess.run([sys.executable, os.path.join("tools", "verify.py")], cwd=root, env=ENV,
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    lines = (r.stdout or "").strip().splitlines()
    fails = [l for l in lines if l.startswith("[FAIL]")]
    return r.returncode, (lines[-1] if lines else ""), fails[:1]


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", default=None)
    a = ap.parse_args(argv)

    before = tree_hash(ROOT)
    tmp = tempfile.mkdtemp(prefix="inj_")
    base = os.path.join(tmp, "base")
    shutil.copytree(ROOT, base, ignore=IGNORE)
    rc, tail0, _ = run_verify(base, False)
    print("[%s] 原件必须全绿 rc=%d %s" % (" OK " if rc == 0 else "FAIL", rc, tail0))
    if rc != 0:
        print("INJECT FAIL：原件本身不绿，反向判据无从建立")
        return 1

    todo = [x for x in INJECTIONS if not a.only or x[1] == a.only]
    caught = missed = invalid = 0
    for iid, ac, desc, rel, old, new, how, regen in todo:
        d2 = tempfile.mkdtemp(prefix="inj1_")
        cand = os.path.join(d2, "c")
        shutil.copytree(ROOT, cand, ignore=IGNORE)
        fp = os.path.join(cand, rel.replace("/", os.sep))
        changed = False
        if not os.path.exists(fp):
            print("[INVALID] %s [%s] %s -> 目标文件不存在" % (iid, ac, desc))
            invalid += 1
            continue
        if how == "d":
            os.remove(fp)
            changed = True
        elif how == "z":
            raw = open(fp, "rb").read()[:int(new)]
            open(fp, "wb").write(raw)
            changed = len(raw) == int(new)
        elif how == "t":
            src = open(fp, encoding="utf-8").read()
            if old in src:
                patched = src.replace(old, new, 1)
                if patched != src:
                    open(fp, "w", encoding="utf-8", newline="\n").write(patched)
                    changed = True
        if not changed:
            print("[INVALID] %s [%s] %s -> 锚点没命中或替换后未变，注入本身失效（不是判据失效）"
                  % (iid, ac, desc))
            invalid += 1
            continue
        rc2, tail2, fails = run_verify(cand, regen)
        if rc2 == 0:
            print("[MISSED] %s [%s] %s -> verify 仍然全绿，该判据对这类缺陷无判别力"
                  % (iid, ac, desc))
            missed += 1
        else:
            print("[CAUGHT] %s [%s] %s -> 测试正确地变红了 %s"
                  % (iid, ac, desc, (fails[0][:110] if fails else tail2)))
            caught += 1

    after = tree_hash(ROOT)
    drift = sorted(k for k in set(before) | set(after) if before.get(k) != after.get(k))
    print("交付树只读校验：%s" % ("OK 未改动" if not drift else "FAIL 被改动 %s" % drift[:5]))
    ok = (missed == 0 and invalid == 0 and not drift)
    print("INJECT %s（抓到 %d/%d，未抓 %d，注入失效 %d）"
          % ("PASS" if ok else "FAIL", caught, len(todo), missed, invalid))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
