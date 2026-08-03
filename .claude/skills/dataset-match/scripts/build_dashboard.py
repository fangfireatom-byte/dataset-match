#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
build_dashboard.py - 看板：生成静态 HTML 或启动本地实时看板服务（零依赖）

两种模式：
  静态快照：python scripts/build_dashboard.py                     -> 生成 _docs/dashboard.html
  实时服务：python scripts/build_dashboard.py --serve [--port 8765] [--no-open]
            启动本地 HTTP 看板，md 变更后浏览器自动刷新（无需 Obsidian/Dataview）。

库根定位：环境变量 DATASET_MATCH_LIB > 当前 cwd。
"""
import argparse
import html
import os
import re
import sys
import threading
import time
import webbrowser
from collections import Counter, OrderedDict
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import lib

if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

PARTNERS = lib.partners_dir()
DEMANDS = lib.demands_dir()
DEALS = lib.deals_dir()
OUT = lib.lib_path("_docs", "dashboard.html")

STATUS_ORDER = ["待补信息", "待分发", "已分发", "报价中", "已撮合", "已成交", "已流标", "已关闭"]


def parse_fm(text):
    m = re.match(r"^---\s*\n(.*?)\n---\s*", text, re.DOTALL)
    if not m:
        return {}
    data = {}
    cur = None
    for line in m.group(1).splitlines():
        s = line.strip()
        if not s or s.startswith("#"):
            continue
        if s.startswith("- ") and cur is not None:
            item = s[2:].strip().strip('"').strip("'")
            if isinstance(data.get(cur), list):
                data[cur].append(item)
            elif data.get(cur) in (None, ""):
                data[cur] = [item]
            else:
                data[cur] = [data[cur], item]
            continue
        if ":" not in line:
            cur = None
            continue
        k, _, v = line.partition(":")
        k, v = k.strip(), v.strip()
        cur = k
        if v.startswith("[") and v.endswith("]"):
            inner = v[1:-1].strip()
            data[k] = [x.strip().strip('"').strip("'") for x in inner.split(",")] if inner else []
        else:
            data[k] = v.strip('"').strip("'")
    return data


def as_list(v):
    if not v:
        return []
    return v if isinstance(v, list) else [v]


def esc(s):
    return html.escape(str(s)) if s else ""


P_STATUS_COLOR = {"active": "#16a34a", "inactive": "#9ca3af", "blacklist": "#dc2626"}
REL_COLOR = {"核心": "#15803d", "常合作": "#16a34a", "新接触": "#2563eb", "待激活": "#ea580c", "休眠": "#9ca3af"}
D_STATUS_COLOR = {"待补信息": "#ea580c", "待分发": "#2563eb", "已分发": "#0891b2", "报价中": "#7c3aed",
                  "已撮合": "#0d9488", "已成交": "#16a34a", "已流标": "#dc2626", "已关闭": "#9ca3af"}


def rating_badge(r):
    try:
        n = int(r)
    except (TypeError, ValueError):
        return '<span class="badge gray">-</span>'
    color = {5: "#15803d", 4: "#16a34a", 3: "#ca8a04", 2: "#ea580c", 1: "#dc2626", 0: "#9ca3af"}.get(n, "#9ca3af")
    return f'<span class="badge" style="background:{color}">{n}</span>'


def tag(text, color="#6b7280"):
    return f'<span class="tag" style="background:{color}1a;color:{color};border-color:{color}40">{esc(text)}</span>'


def load_dir(d):
    recs = []
    if not os.path.isdir(d):
        return recs
    for fn in sorted(os.listdir(d)):
        if not fn.endswith(".md") or fn.startswith("_template"):
            continue
        with open(os.path.join(d, fn), encoding="utf-8") as f:
            fm = parse_fm(f.read())
        if fm.get("id"):
            recs.append(fm)
    return recs


def render_html(live=False):
    """渲染看板 HTML。live=True 时注入自动刷新脚本。"""
    partners = load_dir(PARTNERS)
    demands = load_dir(DEMANDS)
    deals = load_dir(DEALS)

    active = [p for p in partners if p.get("status") == "active"]
    p_counts = Counter(p.get("status", "") for p in partners)
    d_counts = Counter(d.get("status", "") for d in demands)

    rows = []
    for p in sorted(partners, key=lambda x: -int(x.get("quality_rating") or 0)):
        st = p.get("status", "")
        st_color = P_STATUS_COLOR.get(st, "#9ca3af")
        rel = p.get("relationship", "")
        rel_color = REL_COLOR.get(rel, "#6b7280")
        comp = as_list(p.get("competitive_with"))
        comp_html = (tag("互竞:" + ",".join(comp), "#dc2626") + " ") if comp else ""
        domains = " ".join(tag(d, "#2563eb") for d in as_list(p.get("domains")))
        caps = " ".join(tag(c, "#7c3aed") for c in as_list(p.get("capabilities"))[:5])
        roles = "/".join(as_list(p.get("roles")))
        rows.append(f"""
        <tr class="{'dim' if st in ('inactive','blacklist') else ''}">
          <td><b>{esc(p.get('id'))}</b></td>
          <td>{esc(p.get('company'))}</td>
          <td>{esc(roles)}</td>
          <td class="tags">{domains}</td>
          <td class="tags">{caps}</td>
          <td>{rating_badge(p.get('quality_rating'))}</td>
          <td><span class="badge" style="background:{rel_color}">{esc(rel)}</span></td>
          <td><span class="badge" style="background:{st_color}">{esc(st)}</span></td>
          <td class="tags">{comp_html}</td>
        </tr>""")

    by_status = OrderedDict((s, []) for s in STATUS_ORDER)
    for d in demands:
        by_status.setdefault(d.get("status", ""), []).append(d)
    demand_cards = []
    for s in STATUS_ORDER:
        items = by_status.get(s, [])
        if not items:
            continue
        color = D_STATUS_COLOR.get(s, "#6b7280")
        cards = []
        for d in items:
            dist = ",".join(as_list(d.get("distributed_to")))
            final = d.get("final_partner", "")
            extra = f" -> 成交 {esc(final)}" if final else (f" 已发 {esc(dist)}" if dist else "")
            cards.append(f'<div class="card"><b>{esc(d.get("id"))}</b> {esc(d.get("title"))}<span class="muted">{esc(d.get("demand_from",""))}{extra}</span></div>')
        demand_cards.append(f'<div class="col"><h3 style="color:{color}">{esc(s)} <span class="count">{len(items)}</span></h3>{"".join(cards)}</div>')

    deal_rows = "".join(
        f"<tr><td>{esc(d.get('id'))}</td><td>{esc(d.get('demand_id'))}</td><td>{esc(d.get('partner_id'))}</td>"
        f"<td><span class='badge' style='background:{D_STATUS_COLOR.get(d.get('status',''),'#6b7280')}'>{esc(d.get('status'))}</span></td>"
        f"<td>{esc(d.get('amount',''))}</td></tr>"
        for d in deals)

    dom_counts = Counter()
    for p in active:
        for d in as_list(p.get("domains")):
            dom_counts[d] += 1
    dom_bars = "".join(
        f"<div class='bar-row'><span class='bar-label'>{esc(d)}</span><div class='bar'><div class='bar-fill' style='width:{n/max(dom_counts.values())*100:.0f}%'></div></div><span class='bar-n'>{n}</span></div>"
        for d, n in dom_counts.most_common())

    total = len(partners)
    live_badge = '<span class="live">● 实时刷新中</span>' if live else '<span class="muted-note">静态快照（运行 build_dashboard.py --serve 启动实时看板）</span>'
    live_script = """
<script>
const es = new EventSource('/events');
es.onmessage = e => { if (e.data === 'reload') location.reload(); };
es.onerror = () => { es.close(); setTimeout(() => location.reload(), 3000); };
</script>""" if live else ""

    return f"""<!DOCTYPE html><html lang="zh"><head><meta charset="utf-8"><title>数据集撮合库看板</title>
<style>
body{{font-family:-apple-system,"Microsoft YaHei",sans-serif;background:#f8fafc;color:#1e293b;margin:0;padding:24px;max-width:1200px;margin:0 auto}}
h1{{font-size:24px}}h2{{font-size:18px;margin-top:32px;border-bottom:2px solid #e2e8f0;padding-bottom:6px}}
.stats{{display:flex;gap:12px;flex-wrap:wrap;margin:16px 0}}
.stat{{background:#fff;border:1px solid #e2e8f0;border-radius:8px;padding:12px 16px;min-width:120px}}
.stat .n{{font-size:24px;font-weight:700}}.stat .l{{font-size:12px;color:#64748b}}
table{{border-collapse:collapse;width:100%;background:#fff;border-radius:8px;overflow:hidden;box-shadow:0 1px 3px rgba(0,0,0,.06);font-size:13px}}
th,td{{padding:8px 10px;text-align:left;border-bottom:1px solid #f1f5f9}}
th{{background:#f1f5f9;font-weight:600;font-size:12px;text-transform:uppercase;color:#64748b}}
tr.dim{{opacity:.5}}
td.tags{{max-width:260px}}.tags{{line-height:2}}
.badge{{display:inline-block;padding:2px 8px;border-radius:10px;color:#fff;font-size:11px;font-weight:600}}
.badge.gray{{background:#9ca3af}}
.tag{{display:inline-block;padding:1px 7px;border-radius:4px;font-size:11px;border:1px solid;margin:1px}}
.cols{{display:flex;gap:12px;flex-wrap:wrap}}.col{{flex:1;min-width:220px;background:#fff;border:1px solid #e2e8f0;border-radius:8px;padding:12px}}
.col h3{{font-size:13px;margin:0 0 8px}}.count{{background:#f1f5f9;border-radius:8px;padding:0 6px;font-size:11px}}
.card{{padding:6px 8px;border-left:3px solid #e2e8f0;margin:4px 0;font-size:12px}}.muted{{display:block;color:#94a3b8;font-size:11px}}
.bar-row{{display:flex;align-items:center;gap:8px;margin:3px 0;font-size:12px}}.bar-label{{width:80px;text-align:right;color:#475569}}
.bar{{flex:1;background:#e2e8f0;border-radius:4px;height:14px}}.bar-fill{{background:#2563eb;height:14px;border-radius:4px}}.bar-n{{width:24px;color:#64748b}}
.muted-note{{color:#94a3b8;font-size:12px;margin-top:4px}}
.live{{display:inline-block;margin-left:12px;padding:2px 8px;border-radius:10px;background:#dcfce7;color:#16a34a;font-size:12px;font-weight:600;animation:pulse 2s infinite}}
@keyframes pulse{{0%,100%{{opacity:1}}50%{{opacity:.6}}}}
</style></head><body>
<h1>数据集撮合库 · 可视化看板{live_badge}</h1>
<div class="muted-note">由 build_dashboard.py 生成。Obsidian + Dataview 的效果类似，但实时随 md 更新、可点链接跳转档案。</div>
<div class="stats">
  <div class="stat"><div class="n">{total}</div><div class="l">合作方总数</div></div>
  <div class="stat"><div class="n" style="color:#16a34a">{p_counts.get('active',0)}</div><div class="l">活跃</div></div>
  <div class="stat"><div class="n" style="color:#9ca3af">{p_counts.get('inactive',0)}</div><div class="l">休眠</div></div>
  <div class="stat"><div class="n" style="color:#dc2626">{p_counts.get('blacklist',0)}</div><div class="l">黑名单</div></div>
  <div class="stat"><div class="n">{len(demands)}</div><div class="l">需求数</div></div>
  <div class="stat"><div class="n">{d_counts.get('已成交',0)}</div><div class="l">已成交</div></div>
</div>

<h2>活跃合作方领域分布</h2>
{dom_bars if dom_bars else '<div class="muted-note">无</div>'}

<h2>供应商总表</h2>
<table><thead><tr><th>编号</th><th>公司</th><th>角色</th><th>领域</th><th>能力</th><th>评级</th><th>关系</th><th>状态</th><th>互竞</th></tr></thead>
<tbody>{"".join(rows)}</tbody></table>

<h2>需求进度看板（按状态分组）</h2>
<div class="cols">{"".join(demand_cards) if demand_cards else '<div class="muted-note">无需求</div>'}</div>

<h2>撮合记录</h2>
<table><thead><tr><th>编号</th><th>需求</th><th>合作方</th><th>状态</th><th>金额</th></tr></thead><tbody>{deal_rows if deal_rows else '<tr><td colspan=5 class=muted-note>无</td></tr>'}</tbody></table>

</body></html>{live_script}"""


def build():
    """静态模式：生成 HTML 文件。"""
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w", encoding="utf-8") as f:
        f.write(render_html(live=False))
    print(f"已生成: {OUT}")
    print("浏览器打开即可看可视化效果。实时看板用：python scripts/build_dashboard.py --serve")


# ---------------- 实时服务模式 ----------------
_clients = []          # SSE 客户端队列列表
_clients_lock = threading.Lock()


def _data_signature():
    """所有数据文件的廉价签名（文件名+mtime+大小），用于检测变更。"""
    parts = []
    for d in (PARTNERS, DEMANDS, DEALS):
        if not os.path.isdir(d):
            continue
        for fn in sorted(os.listdir(d)):
            if not fn.endswith(".md") or fn.startswith("_template"):
                continue
            p = os.path.join(d, fn)
            try:
                st = os.stat(p)
            except OSError:
                continue
            parts.append(f"{fn}:{int(st.st_mtime)}:{st.st_size}")
    return "|".join(parts)


def _watcher(interval=1.5):
    """后台轮询数据文件，变更则通知所有 SSE 客户端刷新。"""
    sig = _data_signature()
    while True:
        time.sleep(interval)
        new = _data_signature()
        if new != sig:
            sig = new
            with _clients_lock:
                for q in _clients:
                    q.put("reload")


class _Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_GET(self):
        if self.path == "/" or self.path.startswith("/?"):
            body = render_html(live=True).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        elif self.path == "/events":
            import queue as qmod
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.send_header("Cache-Control", "no-cache")
            self.send_header("Connection", "keep-alive")
            self.end_headers()
            q = qmod.Queue()
            with _clients_lock:
                _clients.append(q)
            try:
                self.wfile.write(b": connected\n\n")
                self.wfile.flush()
                while True:
                    try:
                        msg = q.get(timeout=15)
                        self.wfile.write(f"data: {msg}\n\n".encode("utf-8"))
                        self.wfile.flush()
                    except qmod.Empty:
                        self.wfile.write(b": ping\n\n")
                        self.wfile.flush()
            except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
                pass
            finally:
                with _clients_lock:
                    if q in _clients:
                        _clients.remove(q)
        else:
            self.send_response(404)
            self.end_headers()


def serve(port, open_browser=True):
    threading.Thread(target=_watcher, daemon=True).start()
    try:
        srv = ThreadingHTTPServer(("127.0.0.1", port), _Handler)
    except OSError as e:
        print(f"启动失败（端口 {port} 可能被占用）：{e}")
        print("换个端口：python scripts/build_dashboard.py --serve --port <其它端口>")
        sys.exit(1)
    url = f"http://127.0.0.1:{port}"
    print(f"实时看板已启动：{url}")
    print("md 变更后浏览器自动刷新；Ctrl+C 停止。")
    if open_browser:
        try:
            webbrowser.open(url)
        except Exception:
            pass
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        print("\n已停止。")


def main():
    ap = argparse.ArgumentParser(description="看板：生成静态 HTML 或启动实时服务")
    ap.add_argument("--serve", action="store_true", help="启动本地实时看板服务（md 变更自动刷新）")
    ap.add_argument("--port", type=int, default=8765, help="服务端口（默认 8765）")
    ap.add_argument("--no-open", action="store_true", help="不自动打开浏览器")
    args = ap.parse_args()
    if args.serve:
        serve(args.port, open_browser=not args.no_open)
    else:
        build()


if __name__ == "__main__":
    main()
