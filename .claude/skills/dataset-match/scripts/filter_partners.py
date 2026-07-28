#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
filter_partners.py - 合作方粗筛脚本（零依赖）

扫描库根 partners/*.md，解析 YAML front matter，按硬条件过滤出候选集。
供 dataset-match skill 的"粗筛"步骤调用，也供人工快速查询。

用法:
  python scripts/filter_partners.py                              # 列出所有 active 合作方
  python scripts/filter_partners.py --domain 金融 --data-type 图像
  python scripts/filter_partners.py --capability 拉框 --role supply
  python scripts/filter_partners.py --keyword 医疗 --json        # JSON 输出供 agent 消费
  python scripts/filter_partners.py --status all                 # 含 inactive（仍排除 blacklist）
  python scripts/filter_partners.py --include-blacklist          # 连黑名单一起看

库根定位：环境变量 DATASET_MATCH_LIB > 当前 cwd。
注意:
  - blacklist 默认永远排除，除非显式 --include-blacklist。
  - 文件读写统一 utf-8，适配 Windows 中文路径。
"""
import argparse
import json
import os
import re
import sys

import lib

# Windows 控制台默认 cp936，强制 stdout 用 utf-8，避免中文乱码
if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass

PARTNERS_DIR = lib.partners_dir()


def parse_frontmatter(text):
    """从 markdown 文本解析 front matter。零依赖，处理常见 YAML 子集。

    支持:
      key: value
      key: [a, b, c]        # inline list，可带引号
      key: ["a", "b"]
      key:                  # 空值
      key:                  # block list（换行 - item）
        - a
        - b
    """
    m = re.match(r"^---\s*\n(.*?)\n---\s*(.*)$", text, re.DOTALL)
    if not m:
        return {}, text
    fm_text, body = m.group(1), m.group(2)
    data = {}
    cur = None  # 当前块式列表所属字段
    for line in fm_text.splitlines():
        s = line.strip()
        if not s or s.startswith("#"):
            continue
        if s.startswith("- ") and cur is not None:
            item = s[2:].strip().strip('"').strip("'")
            if item and isinstance(data.get(cur), list):
                data[cur].append(item)
            elif item and data.get(cur) in (None, ""):
                data[cur] = [item]
            elif item:
                data[cur] = [data[cur], item]
            continue
        if ":" not in line:
            cur = None
            continue
        key, _, val = line.partition(":")
        key = key.strip()
        val = val.strip()
        cur = key
        if val.startswith("[") and val.endswith("]"):
            inner = val[1:-1].strip()
            if not inner:
                data[key] = []
            else:
                items = [x.strip().strip('"').strip("'") for x in inner.split(",")]
                data[key] = [x for x in items if x]
        else:
            data[key] = val.strip('"').strip("'")
    return data, body


def load_partners():
    partners = []
    if not os.path.isdir(PARTNERS_DIR):
        return partners
    for fn in sorted(os.listdir(PARTNERS_DIR)):
        if not fn.endswith(".md") or fn.startswith("_template"):
            continue
        path = os.path.join(PARTNERS_DIR, fn)
        try:
            with open(path, encoding="utf-8") as f:
                text = f.read()
        except Exception as e:
            print(f"[warn] 读取失败 {fn}: {e}", file=sys.stderr)
            continue
        fm, body = parse_frontmatter(text)
        if not fm.get("id"):
            continue
        fm["_file"] = fn
        fm["_path"] = path
        fm["_body"] = body
        partners.append(fm)
    return partners


def as_list(v):
    if v is None or v == "":
        return []
    if isinstance(v, list):
        return v
    return [v]


def main():
    ap = argparse.ArgumentParser(description="合作方粗筛")
    ap.add_argument("--role", help="角色过滤: supply / demand")
    ap.add_argument("--domain", help="行业领域（见 taxonomy.md）")
    ap.add_argument("--data-type", help="数据类型")
    ap.add_argument("--capability", help="能力")
    ap.add_argument("--qualification", help="资质")
    ap.add_argument("--status", default="active",
                    help="状态过滤，默认 active；all=除黑名单外全部")
    ap.add_argument("--include-blacklist", action="store_true", help="包含黑名单")
    ap.add_argument("--keyword", help="关键词，搜 company 与正文")
    ap.add_argument("--json", action="store_true", help="输出 JSON（供 agent 消费）")
    args = ap.parse_args()

    partners = load_partners()

    def keep(p):
        if p.get("status") == "blacklist" and not args.include_blacklist:
            return False
        if args.status != "all":
            if p.get("status", "active") != "active":
                return False
        if args.role and args.role not in as_list(p.get("roles")):
            return False
        if args.domain and args.domain not in as_list(p.get("domains")):
            return False
        if args.data_type and args.data_type not in as_list(p.get("data_types")):
            return False
        if args.capability and args.capability not in as_list(p.get("capabilities")):
            return False
        if args.qualification and args.qualification not in as_list(p.get("qualifications")):
            return False
        if args.keyword:
            kw = args.keyword.lower()
            if kw not in (p.get("company") or "").lower() and kw not in (p.get("_body") or "").lower():
                return False
        return True

    result = [p for p in partners if keep(p)]

    rel_order = {"核心": 0, "常合作": 1, "新接触": 2, "待激活": 3, "休眠": 4}
    result.sort(key=lambda p: (
        -int(p.get("quality_rating") or 0),
        rel_order.get(p.get("relationship", ""), 9),
    ))

    if args.json:
        out = []
        for p in result:
            d = {k: v for k, v in p.items() if not k.startswith("_")}
            d["_file"] = p["_file"]
            d["_path"] = p["_path"]
            out.append(d)
        print(json.dumps(out, ensure_ascii=False, indent=2))
    else:
        if not result:
            print("（无匹配合作方）")
            return
        print(f"共 {len(result)} 家候选（按质量评级/关系排序）:\n")
        for p in result:
            roles = "/".join(as_list(p.get("roles"))) or "-"
            domains = ",".join(as_list(p.get("domains"))) or "-"
            dtypes = ",".join(as_list(p.get("data_types"))) or "-"
            caps = ",".join(as_list(p.get("capabilities"))) or "-"
            print(f"[{p.get('id')}] {p.get('company','')}  | 角色:{roles} | 评级:{p.get('quality_rating','-')} | 关系:{p.get('relationship','')} | 状态:{p.get('status','')}")
            print(f"    领域:{domains} | 数据:{dtypes} | 能力:{caps}")
            print(f"    文件: {p['_file']}")
            print()


if __name__ == "__main__":
    main()
