#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
stats.py - 合作方库总览统计（零依赖）

输出家数、状态/领域/角色分布、互竞组数、平均评级、活跃合作方 Top。

用法: python scripts/stats.py
库根定位：环境变量 DATASET_MATCH_LIB > 当前 cwd。
"""
import os
import re
import sys
from collections import Counter

import lib

if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

PARTNERS_DIR = lib.partners_dir()


def parse_frontmatter(text):
    m = re.match(r"^---\s*\n(.*?)\n---\s*(.*)$", text, re.DOTALL)
    if not m:
        return {}
    data = {}
    for line in m.group(1).splitlines():
        line = line.strip()
        if not line or line.startswith("#") or ":" not in line:
            continue
        key, _, val = line.partition(":")
        key, val = key.strip(), val.strip()
        if val.startswith("[") and val.endswith("]"):
            inner = val[1:-1].strip()
            data[key] = [x.strip().strip('"').strip("'") for x in inner.split(",")] if inner else []
        else:
            data[key] = val.strip('"').strip("'")
    return data


def as_list(v):
    if not v:
        return []
    return v if isinstance(v, list) else [v]


def main():
    records = []
    if os.path.isdir(PARTNERS_DIR):
        for fn in sorted(os.listdir(PARTNERS_DIR)):
            if not fn.endswith(".md") or fn.startswith("_template"):
                continue
            with open(os.path.join(PARTNERS_DIR, fn), encoding="utf-8") as f:
                fm = parse_frontmatter(f.read())
            if fm.get("id"):
                records.append(fm)

    if not records:
        print("（库为空）")
        return

    active = [r for r in records if r.get("status") == "active"]
    inactive = [r for r in records if r.get("status") == "inactive"]
    blacklist = [r for r in records if r.get("status") == "blacklist"]

    print("=" * 50)
    print(f"合作方库总览：共 {len(records)} 家")
    print("=" * 50)
    print(f"状态：active {len(active)} · inactive {len(inactive)} · blacklist {len(blacklist)}")

    both = [r for r in records if "demand" in as_list(r.get("roles"))]
    print(f"角色：可作需求方(both/demand) {len(both)} 家")

    dom = Counter()
    for r in active:
        for d in as_list(r.get("domains")):
            dom[d] += 1
    print(f"\n领域分布（active）:")
    for d, n in dom.most_common():
        print(f"  {d}: {n}")

    cap = Counter()
    for r in active:
        for c in as_list(r.get("capabilities")):
            cap[c] += 1
    print(f"\n能力 Top 10（active）:")
    for c, n in cap.most_common(10):
        print(f"  {c}: {n}")

    # 互竞组
    pairs = set()
    for r in records:
        pid = r.get("id")
        for other in as_list(r.get("competitive_with")):
            pairs.add(frozenset((pid, other)))
    print(f"\n互竞关系组：{len(pairs)} 组")
    for p in pairs:
        a, b = list(p)
        print(f"  {a} ↔ {b}")

    # 评级
    rates = [int(r.get("quality_rating") or 0) for r in active if r.get("quality_rating")]
    if rates:
        print(f"\n活跃合作方平均评级：{sum(rates)/len(rates):.2f}（{len(rates)} 家有评级）")

    # 活跃 Top
    rel_order = {"核心": 0, "常合作": 1, "新接触": 2, "待激活": 3, "休眠": 4}
    top = sorted(active, key=lambda r: (-int(r.get("quality_rating") or 0), rel_order.get(r.get("relationship", ""), 9)))
    print(f"\n活跃合作方 Top 5:")
    for r in top[:5]:
        print(f"  [{r.get('id')}] {r.get('company')} 评级{r.get('quality_rating')} {r.get('relationship')} {','.join(as_list(r.get('domains')))}")


if __name__ == "__main__":
    main()
