#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
progress.py - 需求进度看板（命令行版，零依赖）

替代 Obsidian Dataview 的"需求与撮合看板"。不用 Obsidian 也能看进度。

用法:
  python scripts/progress.py            # 进行中的需求（不含已成交/已关闭）
  python scripts/progress.py --all      # 全部需求含已成交/已关闭

库根定位：环境变量 DATASET_MATCH_LIB > 当前 cwd。
"""
import argparse
import os
import re
import sys
from collections import Counter, OrderedDict

import lib

if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

DEMANDS = lib.demands_dir()
DEALS = lib.deals_dir()
STATUS_ORDER = ["待补信息", "待分发", "已分发", "报价中", "已撮合", "已成交", "已流标", "已关闭"]
DONE = {"已成交", "已流标", "已关闭"}


def parse_fm(text):
    m = re.match(r"^---\s*\n(.*?)\n---\s*", text, re.DOTALL)
    if not m:
        return {}
    data = {}
    cur = None  # 当前块式列表所属字段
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


def main():
    ap = argparse.ArgumentParser(description="需求进度看板")
    ap.add_argument("--all", action="store_true", help="含已成交/已流标/已关闭")
    args = ap.parse_args()

    recs = []
    if os.path.isdir(DEMANDS):
        for fn in sorted(os.listdir(DEMANDS)):
            if not fn.endswith(".md") or fn.startswith("_template"):
                continue
            with open(os.path.join(DEMANDS, fn), encoding="utf-8") as f:
                fm = parse_fm(f.read())
            if fm.get("id"):
                recs.append(fm)

    if not recs:
        print("（无需求记录）")
        return

    print("=" * 64)
    print(f"需求进度看板：共 {len(recs)} 条")
    print("=" * 64)
    counts = Counter(r.get("status", "") for r in recs)
    print("状态分布：" + " · ".join(f"{s} {counts.get(s, 0)}" for s in STATUS_ORDER if counts.get(s, 0)))
    print()

    by_status = OrderedDict((s, []) for s in STATUS_ORDER)
    for r in recs:
        by_status.setdefault(r.get("status", ""), []).append(r)

    for s in STATUS_ORDER:
        items = by_status.get(s, [])
        if not items:
            continue
        if s in DONE and not args.all:
            continue
        print(f"【{s}】({len(items)})")
        for r in items:
            line = f"  [{r.get('id')}] {r.get('title', '')}"
            if r.get("demand_from"):
                line += f"  | 需求方:{r['demand_from']}"
            if as_list(r.get("distributed_to")):
                line += f"  | 已发:{','.join(as_list(r['distributed_to']))}"
            if r.get("final_partner"):
                line += f"  | 成交:{r['final_partner']}"
            if r.get("created"):
                line += f"  | 建:{r['created']}"
            print(line)
        print()

    active = [r for r in recs if r.get("status", "") not in DONE]
    print(f"【进行中 {len(active)} 条，需关注】")
    for r in active:
        print(f"  [{r.get('id')}] {r.get('status')} - {r.get('title', '')}")
    if not active:
        print("  （无）")

    # 撮合记录
    deals = []
    if os.path.isdir(DEALS):
        for fn in sorted(os.listdir(DEALS)):
            if not fn.endswith(".md") or fn.startswith("_template"):
                continue
            with open(os.path.join(DEALS, fn), encoding="utf-8") as f:
                fm = parse_fm(f.read())
            if fm.get("id"):
                deals.append(fm)
    if deals:
        print(f"\n【撮合记录 {len(deals)} 条】")
        for d in deals:
            print(f"  [{d.get('id')}] 需求{d.get('demand_id')} -> {d.get('partner_id')} | {d.get('status')} | {d.get('amount','')}")


if __name__ == "__main__":
    main()
