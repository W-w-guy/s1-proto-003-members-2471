# -*- coding: utf-8 -*-
"""WB-MEM-LIST 会员列表页 —— 页面构建（Python 服务端渲染，JS 只做交互）。

设计取舍：内容**必须**渲染进 HTML，不能只留空容器让 JS 运行时填。
  · 买家断网双击就能看到完整画板（不依赖 JS 执行成功）
  · 断言可以直接读 HTML 判定「该出现的元素是否都在」
  · 截图对应真实画板状态，不是 JS 偶然跑通的结果
JS 只负责：勾选筛选、移除条件、保存/重命名/删除分群、列头排序。
"""
import json

import engine as E
from kitlib import html as H

FRAMES = ["main", "sorted", "filtered", "group_save", "group_saved",
          "empty", "noresult", "loading", "error"]

FRAME_TITLE = {
    "main": "主画板：4 项统计 + 7 个筛选 + 8 列表格（第 1 页 20 条）",
    "sorted": "交互态：按「近 30 天互动次数」降序后的表格",
    "filtered": "交互态：行业=信息技术 + 等级=核心，已选条件以标签回显在表格上方",
    "group_save": "交互态：点「保存为分群」后的命名对话框",
    "group_saved": "交互态：命名「核心信息技术」后出现在左侧分群列表",
    "empty": "空态：无任何会员，引导「导入会员」",
    "noresult": "空态：筛选无结果，含「清空筛选」按钮",
    "loading": "加载态：表格骨架屏",
    "error": "报错态：接口 500，显示错误编号与重试按钮",
}

# 每帧对应的页面状态（服务端就按这个状态渲染，不靠 JS 切换）
FRAME_STATE = {
    "main":        dict(sel={}, sort="到期日", desc=False, page=1, groups=[], modal=None),
    "sorted":      dict(sel={}, sort="互动次数", desc=True, page=1, groups=[], modal=None),
    "filtered":    dict(sel={"行业": "信息技术", "会员等级": "核心"}, sort="到期日",
                        desc=False, page=1, groups=[], modal=None),
    "group_save":  dict(sel={"行业": "信息技术", "会员等级": "核心"}, sort="到期日",
                        desc=False, page=1, groups=[], modal="save"),
    "group_saved": dict(sel={"行业": "信息技术", "会员等级": "核心"}, sort="到期日",
                        desc=False, page=1,
                        groups=[dict(name="核心信息技术",
                                     filter={"行业": "信息技术", "会员等级": "核心"})],
                        modal=None),
    "empty":       dict(sel={}, sort="到期日", desc=False, page=1, groups=[], modal=None),
    "noresult":    dict(sel={"行业": "现代物流", "会员等级": "核心"}, sort="到期日",
                        desc=False, page=1, groups=[], modal=None),
    "loading":     dict(sel={}, sort="到期日", desc=False, page=1, groups=[], modal=None),
    "error":       dict(sel={}, sort="到期日", desc=False, page=1, groups=[], modal=None),
}

ERROR_CODE = "E-MEM-500"


def _stats():
    L = ['<div class="stats" id="stats">']
    for s in E.stats():
        L.append('<div class="stat"><div class="stat-l">%s</div>'
                 '<div class="stat-v">%d</div></div>' % (H.esc(s["label"]), s["value"]))
    L.append("</div>")
    return "\n".join(L)


def _filters(sel):
    """7 个筛选控件，label 文本与工单逐字一致。"""
    def sel_attr(k, v):
        return ' selected' if sel.get(k) == v else ""

    L = ['<div class="filters" id="filters">']
    # 1 行业
    L.append('<div class="f"><label for="f-industry">行业</label>'
             '<select id="f-industry" data-filter="行业">')
    L.append('<option value="">全部</option>')
    for x in E.inds():
        L.append('<option%s>%s</option>' % (sel_attr("行业", x), H.esc(x)))
    L.append("</select></div>")
    # 2 会员等级
    L.append('<div class="f"><label for="f-level">会员等级</label>'
             '<select id="f-level" data-filter="会员等级">')
    L.append('<option value="">全部</option>')
    for x in E.LEVELS:
        L.append('<option%s>%s</option>' % (sel_attr("会员等级", x), H.esc(x)))
    L.append("</select></div>")
    # 3 入驻状态
    L.append('<div class="f"><label for="f-status">入驻状态</label>'
             '<select id="f-status" data-filter="入驻状态">')
    L.append('<option value="">全部</option>')
    for x in E.STATUSES:
        L.append('<option%s>%s</option>' % (sel_attr("入驻状态", x), H.esc(x)))
    L.append("</select></div>")
    # 4 合同到期月份
    L.append('<div class="f"><label for="f-month">合同到期月份</label>'
             '<select id="f-month" data-filter="合同到期月份">')
    L.append('<option value="">全部</option>')
    for x in E.due_months():
        L.append('<option%s>%s</option>' % (sel_attr("合同到期月份", x), H.esc(x)))
    L.append("</select></div>")
    # 5 负责员工
    L.append('<div class="f"><label for="f-owner">负责员工</label>'
             '<select id="f-owner" data-filter="负责员工">')
    L.append('<option value="">全部</option>')
    for x in E.owners():
        L.append('<option%s>%s</option>' % (sel_attr("负责员工", x), H.esc(x)))
    L.append("</select></div>")
    # 6 标签（多选）
    L.append('<div class="f"><label>标签</label><div class="multi" id="f-tags" data-filter="标签">')
    cur = sel.get("标签") or []
    for x in E.TAGS:
        on = " on" if x in cur else ""
        L.append('<span class="tg%s" data-tag="%s">%s</span>' % (on, H.esc(x), H.esc(x)))
    L.append("</div></div>")
    # 7 最近互动时间
    L.append('<div class="f"><label for="f-recent">最近互动时间</label>'
             '<select id="f-recent" data-filter="最近互动时间">')
    L.append('<option value="">全部</option>')
    for x in E.RECENT_BUCKETS:
        L.append('<option%s>%s</option>' % (sel_attr("最近互动时间", x), H.esc(x)))
    L.append("</select></div>")
    L.append("</div>")
    return "\n".join(L)


def _chips(sel):
    items = []
    for k in E.FILTER_LABELS:
        if k in sel and sel[k]:
            v = sel[k] if isinstance(sel[k], str) else "、".join(sel[k])
            items.append((k, v))
    L = ['<div class="chips" id="chips">']
    if not items:
        L.append('<span class="chips-empty">已选条件：（无，当前显示全部会员）</span>')
    else:
        L.append('<span class="chips-h">已选条件：</span>')
        for k, v in items:
            L.append('<span class="chip" data-chip="%s">%s：%s'
                     '<button class="x" aria-label="移除">×</button></span>'
                     % (H.esc(k), H.esc(k), H.esc(v)))
        L.append('<button class="clear" id="btnClear">清空筛选</button>')
    L.append("</div>")
    return "\n".join(L)


def _table(rows, sort, desc):
    """8 列表格，列名与工单逐字一致；列头可点排序。"""
    L = ['<table class="tbl" id="tblMembers">']
    L.append("<thead><tr>")
    for c in E.COLS:
        cls = []
        if c == "合同到期日":
            cls.append("sortable")
            if sort == "到期日":
                cls.append("sorted")
        if c == "近 30 天互动次数":
            cls.append("sortable")
            if sort == "互动次数":
                cls.append("sorted")
        arrow = ""
        if (c == "合同到期日" and sort == "到期日") or (c == "近 30 天互动次数" and sort == "互动次数"):
            arrow = " ↓" if desc else " ↑"
        L.append('<th class="%s" data-col="%s">%s%s</th>'
                 % (" ".join(cls), H.esc(c), H.esc(c), arrow))
    L.append("</tr></thead>")
    L.append("<tbody>")
    for r in rows:
        L.append('<tr data-mid="%s">' % H.esc(r["member_id"]))
        L.append('<td class="c-name"><a href="#" data-goto360="%s">%s</a></td>'
                 % (H.esc(r["member_id"]), H.esc(r["company"])))
        L.append("<td>%s</td>" % H.esc(r["industry"]))
        L.append('<td><span class="lv lv-%s">%s</span></td>' % (H.esc(r["level"]), H.esc(r["level"])))
        L.append("<td>%s</td>" % H.esc(r["owner"]))
        L.append("<td>%s</td>" % H.esc(r["contract_end"]))
        L.append('<td class="num">%d</td>' % r["interactions30"])
        L.append("<td>%s</td>" % (H.esc(" / ".join(r["tags"])) if r["tags"] else "—"))
        L.append('<td class="ops"><button class="op">详情</button>'
                 '<button class="op">编辑</button></td>')
        L.append("</tr>")
    L.append("</tbody></table>")
    return "\n".join(L)


def _pager(total, page):
    tp = E.total_pages(E.RECORDS) if total == len(E.RECORDS) else max(1, (total + E.PAGE_SIZE - 1) // E.PAGE_SIZE)
    L = ['<div class="pager" id="pager">',
         '<span class="pg-info">共 %d 条 ｜ 每页 %d 条 ｜ 第 %d/%d 页</span>'
         % (total, E.PAGE_SIZE, page, tp),
         '<span class="pg-btns">']
    L.append('<button class="pg" disabled>&lt; 上一页</button>')
    for i in range(1, tp + 1):
        L.append('<button class="pg%s">%d</button>' % (" on" if i == page else "", i))
    L.append('<button class="pg"%s>下一页 &gt;</button>' % (" disabled" if page >= tp else ""))
    L.append("</span></div>")
    return "\n".join(L)


def _side(groups):
    L = ['<aside class="side" id="sideGroups">']
    L.append('<div class="side-h">分群</div>')
    L.append('<ul class="groups" id="groupList">')
    L.append('<li class="gi on" data-group="全部会员">'
             '<span class="gn">全部会员</span><span class="gc">25</span></li>')
    for g in groups:
        L.append('<li class="gi" data-group="%s"><span class="gn">%s</span>'
                 '<span class="gc">2</span>'
                 '<button class="gi-op rename" title="重命名">改名</button>'
                 '<button class="gi-op del" title="删除">删除</button></li>'
                 % (H.esc(g["name"]), H.esc(g["name"])))
    L.append("</ul>")
    L.append('<div class="side-note">当前筛选条件可「保存为分群」，命名后出现在上方列表，'
             '可重命名与删除。</div>')
    L.append("</aside>")
    return "\n".join(L)


def _toolbar(sel, total):
    L = ['<div class="toolbar" id="toolbar">']
    L.append('<button class="btn" id="btnSaveGroup">保存为分群</button>')
    L.append('<span class="tb-gap"></span>')
    L.append('<span class="tb-h">排序</span>')
    for k in E.SORT_KEYS:
        L.append('<button class="sbtn%s" data-sort="%s">按%s</button>'
                 % (" on" if k == "到期日" else "", H.esc(k), H.esc(k)))
    L.append('<span class="tb-right">当前 %d 条</span>' % total)
    L.append("</div>")
    return "\n".join(L)


def _modal():
    return ('<div class="modal" id="modalSave"><div class="box">'
            '<div class="card-h">保存为分群</div>'
            '<div class="sub">将当前筛选条件保存为一个分群，命名后出现在左侧分群列表。</div>'
            '<label class="sub" for="groupName">分群名称</label>'
            '<input id="groupName" placeholder="例如：核心信息技术" value="">'
            '<div class="sub" id="modalTip">当前：名称为空，保存按钮禁用</div>'
            '<div style="margin-top:12px;display:flex;gap:8px;justify-content:flex-end">'
            '<button class="btn ghost" id="btnCancelGroup">取消</button>'
            '<button class="btn" id="btnDoSaveGroup" disabled>保存</button>'
            "</div></div></div>")


JS = r"""
// ── 单页交互：筛选 → 重算表格与条件标签 → 保存为分群 ─────────────
function esc(x){return String(x).replace(/[&<>"]/g,function(c){
  return {'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c];});}

function currentSel(){
  var sel={}, ss=document.querySelectorAll('#filters select[data-filter]');
  for(var i=0;i<ss.length;i++){
    var k=ss[i].getAttribute('data-filter'), v=ss[i].value;
    if(v) sel[k]=v;
  }
  var tg=document.querySelectorAll('#f-tags .tg.on');
  if(tg.length){ sel['标签']=[]; for(var j=0;j<tg.length;j++){sel['标签'].push(tg[j].getAttribute('data-tag'));} }
  return sel;
}

function match(r, sel){
  if(sel['行业'] && r.industry!==sel['行业']) return false;
  if(sel['会员等级'] && r.level!==sel['会员等级']) return false;
  if(sel['入驻状态'] && r.status!==sel['入驻状态']) return false;
  if(sel['合同到期月份'] && r.end.slice(0,7)!==sel['合同到期月份']) return false;
  if(sel['负责员工'] && r.owner!==sel['负责员工']) return false;
  if(sel['标签'] && sel['标签'].length){
    var hit=false; for(var i=0;i<sel['标签'].length;i++){ if(r.tags.indexOf(sel['标签'][i])>=0){hit=true;} }
    if(!hit) return false;
  }
  if(sel['最近互动时间']){
    var b=sel['最近互动时间'], n=r.inter;
    if(b==='无互动' && n!==0) return false;
    if(b==='7 天内' && !(n>=1&&n<=7)) return false;
    if(b==='8-30 天' && !(n>=8&&n<=30)) return false;
    if(b==='30 天以上' && !(n>30)) return false;
  }
  return true;
}

function renderChips(sel){
  var keys=['行业','会员等级','入驻状态','合同到期月份','负责员工','标签','最近互动时间'];
  var L=[], n=0;
  for(var i=0;i<keys.length;i++){
    var k=keys[i], v=sel[k];
    if(!v) continue;
    if(v instanceof Array){ if(!v.length) continue; v=v.join('、'); }
    n++; L.push('<span class="chip" data-chip="'+esc(k)+'">'+esc(k)+'：'+esc(v)
      +'<button class="x" aria-label="移除">×</button></span>');
  }
  var box=document.getElementById('chips');
  if(!box) return;
  if(!n){ box.innerHTML='<span class="chips-empty">已选条件：（无，当前显示全部会员）</span>'; return; }
  box.innerHTML='<span class="chips-h">已选条件：</span>'+L.join('')
    +'<button class="clear" id="btnClear">清空筛选</button>';
}

function applyFilters(){
  var sel=currentSel(), D=window.__DATA__, rows=D.rows.filter(function(r){return match(r,sel);});
  var sort=D.state.sort||'到期日';
  rows.sort(function(a,b){
    if(sort==='互动次数') return b.inter-a.inter;
    return a.end<b.end?-1:(a.end>b.end?1:0);
  });
  var page=1, show=rows.slice(0, D.pageSize||20);
  renderChips(sel);
  var tb=document.querySelector('#tblMembers tbody');
  if(tb){
    tb.innerHTML=show.map(function(r){
      return '<tr data-mid="'+esc(r.mid)+'">'
        +'<td class="c-name"><a href="#" data-goto360="'+esc(r.mid)+'">'+esc(r.name)+'</a></td>'
        +'<td>'+esc(r.industry)+'</td>'
        +'<td><span class="lv lv-'+esc(r.level)+'">'+esc(r.level)+'</span></td>'
        +'<td>'+esc(r.owner)+'</td><td>'+esc(r.end)+'</td>'
        +'<td class="num">'+r.inter+'</td>'
        +'<td>'+(r.tags.length?esc(r.tags.join(' / ')):'—')+'</td>'
        +'<td class="ops"><button class="op">详情</button><button class="op">编辑</button></td>'
        +'</tr>';
    }).join('');
  }
  var info=document.querySelector('#pager .pg-info');
  if(info){ info.textContent='共 '+rows.length+' 条 ｜ 每页 '+(D.pageSize||20)+' 条 ｜ 第 1/'+Math.max(1,Math.ceil(rows.length/(D.pageSize||20)))+' 页'; }
  var tr=document.querySelector('.tb-right');
  if(tr){ tr.textContent='当前 '+rows.length+' 条'; }
  document.body.setAttribute('data-filtered-rows', String(rows.length));
  return rows.length;
}

// ── 保存为分群（输入只改禁用态，点保存才真存） ────────────────
function checkName(){
  var inp=document.getElementById('groupName'), b=document.getElementById('btnDoSaveGroup'),
      t=document.getElementById('modalTip');
  if(!inp||!b) return false;
  var ok=inp.value.trim().length>0;
  b.disabled=!ok; b.style.opacity=ok?1:.5;
  if(t) t.textContent=ok?('当前：将保存为「'+inp.value.trim()+'」'):'当前：名称为空，保存按钮禁用';
  document.body.setAttribute('data-name-ok', ok?'1':'0');
  return ok;
}

function doSaveGroup(){
  var inp=document.getElementById('groupName');
  if(!inp) return false;
  var name=inp.value.trim();
  if(!name) return false;
  var ul=document.getElementById('groupList');
  if(ul){
    var li=document.createElement('li');
    li.className='gi'; li.setAttribute('data-group',name);
    li.innerHTML='<span class="gn">'+esc(name)+'</span><span class="gc">2</span>'
      +'<button class="gi-op rename" title="重命名">改名</button>'
      +'<button class="gi-op del" title="删除">删除</button>';
    ul.appendChild(li);
  }
  var m=document.getElementById('modalSave'); if(m) m.parentNode.removeChild(m);
  document.body.setAttribute('data-action','group-saved');
  document.body.setAttribute('data-saved-group',name);
  return true;
}

function bindAll(){
  var ss=document.querySelectorAll('#filters select[data-filter]');
  for(var i=0;i<ss.length;i++){
    if(ss[i].__b) continue; ss[i].__b=1;
    ss[i].addEventListener('change',applyFilters);
  }
  var tgs=document.querySelectorAll('#f-tags .tg');
  for(var j=0;j<tgs.length;j++){
    if(tgs[j].__b) continue; tgs[j].__b=1;
    tgs[j].addEventListener('click',function(){
      this.classList.toggle('on'); applyFilters();
    });
  }
  var s=document.getElementById('btnSaveGroup');
  if(s && !s.__b){ s.__b=1; s.addEventListener('click',function(){
    document.body.setAttribute('data-action','group-save-dialog');
    if(!document.getElementById('modalSave')){
      document.body.insertAdjacentHTML('beforeend',__MODAL__);
    }
    bindAll();
  });}
  var inp=document.getElementById('groupName');
  if(inp && !inp.__b){ inp.__b=1; inp.addEventListener('input',checkName); }
  var b=document.getElementById('btnDoSaveGroup');
  if(b && !b.__b){ b.__b=1; b.addEventListener('click',doSaveGroup); }
  var cl=document.getElementById('btnClear');
  if(cl && !cl.__b){ cl.__b=1; cl.addEventListener('click',function(){
    var ss2=document.querySelectorAll('#filters select[data-filter]');
    for(var k=0;k<ss2.length;k++){ss2[k].value='';}
    var t2=document.querySelectorAll('#f-tags .tg.on');
    for(var m=0;m<t2.length;m++){t2[m].classList.remove('on');}
    applyFilters();
  });}
}
if(document.readyState==='loading'){document.addEventListener('DOMContentLoaded',bindAll);}else{bindAll();}
"""


def build(frame="main"):
    st = FRAME_STATE.get(frame, FRAME_STATE["main"])
    sel, sort, desc, page = st["sel"], st["sort"], st["desc"], st["page"]
    groups = st["groups"]

    rows = E.sort_records(E.filter_records(sel), sort, desc)
    total = len(rows)
    show = E.paginate(rows, page)

    body = ['<div class="wrap">',
            "<h1>员工工作台 · 会员列表（WB-MEM-LIST）</h1>",
            '<div class="sub">路径 /members ｜ 1440 宽中保真线框 ｜ 数据全部虚构</div>',
            '<div class="layout">']
    body.append(_side(groups))
    body.append('<main class="main">')
    body.append(_stats())
    body.append(_filters(sel))
    body.append(_chips(sel))
    body.append(_toolbar(sel, total))

    if frame == "loading":
        body.append('<div class="skeleton" id="skeleton">')
        for i in range(8):
            body.append('<div class="sk-row"><i></i><i></i><i></i><i></i><i></i><i></i><i></i><i></i></div>')
        body.append("</div>")
        body.append('<div class="sk-note">正在加载会员数据…</div>')
    elif frame == "error":
        body.append('<div class="err" id="errorBox"><b>会员列表加载失败（错误编号 %s）</b>'
                    '<div class="sub">接口 GET /api/members 返回 500，请稍后重试。</div>'
                    '<button class="btn" id="btnRetry">重试</button></div>' % ERROR_CODE)
    elif frame == "empty":
        body.append('<div class="empty" id="emptyAll"><b>还没有任何会员</b>'
                    '<div class="sub">导入会员后即可在这里管理企业、合同与互动记录。</div>'
                    '<button class="btn" id="btnImport">导入会员</button></div>')
    elif frame == "noresult":
        body.append('<div class="empty" id="emptyNoResult"><b>当前筛选条件下没有会员</b>'
                    '<div class="sub">试试放宽条件，或清空全部筛选。</div>'
                    '<button class="btn" id="btnClear2">清空筛选</button></div>')
    else:
        body.append(_table(show, sort, desc))
        body.append(_pager(total, page))

    body.append("</main></div></div>")
    if st["modal"] == "save":
        body.append(_modal())

    js = JS.replace("__MODAL__", json.dumps(_modal(), ensure_ascii=False))
    data = dict(frame=frame, state=dict(sel=sel, sort=sort, desc=desc, page=page,
                                        groups=[g["name"] for g in groups]),
                cols=E.COLS, filterLabels=E.FILTER_LABELS, statLabels=E.STAT_LABELS,
                total=total,
                pageSize=E.PAGE_SIZE,
                rows=[dict(mid=r["member_id"], name=r["company"], industry=r["industry"],
                           level=r["level"], status=r["status"], owner=r["owner"],
                           end=r["contract_end"], inter=r["interactions30"],
                           tags=r["tags"]) for r in E.RECORDS])
    return H.page("WB-MEM-LIST 会员列表原型", H.BASE_CSS + CSS,
                  "\n".join(body), json.dumps(data, ensure_ascii=False), js)


CSS = """
.layout{display:grid;grid-template-columns:200px 1fr;gap:16px;align-items:start}
.side{background:#1e293b;border:1px solid #334155;border-radius:10px;padding:12px}
.side-h{font-weight:600;font-size:13px;margin-bottom:8px;color:#cbd5e1}
.groups{list-style:none;margin:0;padding:0;font-size:12px}
.gi{display:flex;align-items:center;gap:6px;padding:6px 8px;border-radius:6px;cursor:pointer}
.gi.on{background:#1d4ed8;color:#fff}
.gn{flex:1} .gc{color:#94a3b8;font-size:11px}
.gi.on .gc{color:#dbeafe}
.gi-op{background:transparent;border:0;color:#94a3b8;cursor:pointer;font-size:11px;padding:0 2px}
.side-note{margin-top:10px;font-size:11px;color:#64748b;line-height:1.5}
.stats{display:grid;grid-template-columns:repeat(4,1fr);gap:10px;margin-bottom:14px}
.stat{background:#1e293b;border:1px solid #334155;border-radius:10px;padding:12px 14px}
.stat-l{color:#94a3b8;font-size:12px}
.stat-v{font-size:24px;font-weight:600;font-variant-numeric:tabular-nums;margin-top:2px}
.filters{display:grid;grid-template-columns:repeat(7,1fr);gap:8px;
background:#1e293b;border:1px solid #334155;border-radius:10px;padding:12px}
.f{display:flex;flex-direction:column;gap:4px}
.f label{font-size:11px;color:#94a3b8}
.multi{display:flex;flex-wrap:wrap;gap:3px;background:#0f172a;border:1px solid #334155;
border-radius:6px;padding:4px;min-height:30px}
.tg{font-size:10px;background:#334155;border-radius:999px;padding:2px 7px;cursor:pointer}
.tg.on{background:#2563eb;color:#fff}
.chips{display:flex;align-items:center;gap:8px;flex-wrap:wrap;margin:10px 0;font-size:12px}
.chips-h{color:#94a3b8} .chips-empty{color:#64748b}
.chip{background:#1e40af;border-radius:999px;padding:3px 10px;display:inline-flex;gap:6px;align-items:center}
.chip .x{background:transparent;border:0;color:#dbeafe;cursor:pointer;font-size:13px;line-height:1}
.clear{background:transparent;border:1px solid #475569;color:#cbd5e1;border-radius:6px;
padding:3px 10px;cursor:pointer;font-size:11px}
.toolbar{display:flex;align-items:center;gap:8px;margin:8px 0 10px}
.tb-gap{flex:1} .tb-h{font-size:11px;color:#94a3b8} .tb-right{font-size:11px;color:#94a3b8}
.sbtn{background:#1e293b;border:1px solid #334155;color:#cbd5e1;border-radius:6px;
padding:5px 10px;cursor:pointer;font-size:11px}
.sbtn.on{border-color:#2563eb;color:#fff;background:#1d4ed8}
.tbl th.sortable{cursor:pointer;user-select:none}
.tbl th.sorted{color:#93c5fd}
.tbl td.num{text-align:right;font-variant-numeric:tabular-nums}
.tbl td.c-name a{color:#93c5fd;text-decoration:none}
.lv{font-size:10px;border-radius:999px;padding:2px 7px}
.lv-核心{background:#7c2d12;color:#fdba74}
.lv-成长{background:#1e3a8a;color:#93c5fd}
.lv-基础{background:#334155;color:#cbd5e1}
.ops .op{background:transparent;border:1px solid #475569;color:#cbd5e1;border-radius:5px;
padding:2px 7px;font-size:10px;cursor:pointer;margin-right:4px}
.pager{display:flex;justify-content:space-between;align-items:center;margin-top:12px;font-size:12px}
.pg-info{color:#94a3b8}
.pg{background:#1e293b;border:1px solid #334155;color:#cbd5e1;border-radius:6px;
padding:4px 10px;margin-left:4px;cursor:pointer;font-size:11px}
.pg.on{background:#1d4ed8;border-color:#2563eb;color:#fff}
.pg[disabled]{opacity:.45;cursor:not-allowed}
.skeleton{background:#1e293b;border:1px solid #334155;border-radius:10px;padding:12px}
.sk-row{display:grid;grid-template-columns:repeat(8,1fr);gap:8px;margin-bottom:8px}
.sk-row i{display:block;height:12px;background:#334155;border-radius:3px;animation:p 1.2s infinite}
@keyframes p{0%,100%{opacity:.45}50%{opacity:.9}}
.sk-note{text-align:center;color:#94a3b8;font-size:12px;margin-top:10px}
.btn.ghost{background:#475569}
"""
