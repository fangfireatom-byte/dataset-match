#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
validate.py - 合作方库一致性校验（零依赖）

检查 front matter 完整性、术语合规、competitive_with 双向一致、ID 唯一等。
分 ERROR（必须修）和 WARN（建议修）两级。退出码：有 ERROR 返回 1，否则 0。

用法:
  python scripts/validate.py                  # 校验全部
  python scripts/validate.py --strict         # WARN 也算失败
  python scripts/validate.py partners/P001-云标注科技.md   # 校验单条

库根定位：环境变量 DATASET_MATCH_LIB > 当前 cwd。
"""
import argparse
import os
import re
import sys

import lib

if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass

PARTNERS_DIR = lib.partners_dir()
TAXONOMY = lib.taxonomy_file()

# 硬枚举（与 taxonomy.md 对齐）
ENUM = {
    "roles": {"supply", "demand", "both"},
    "relationship": {"核心", "常合作", "新接触", "待激活", "休眠", ""},
    "status": {"active", "inactive", "blacklist", ""},
    "price_level": {"低", "中", "高", ""},
}
REQUIRED = ["id", "company", "roles", "status"]
LIST_FIELDS = ["roles", "domains", "data_types", "capabilities", "qualifications", "competitive_with"]
DATE_FIELDS = ["last_contact", "last_deal", "last_updated"]


def parse_frontmatter(text):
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
        key, _, val = line.partition(":")
        key = key.strip()
        val = val.strip()
        cur = key
        if val.startswith("[") and val.endswith("]"):
            inner = val[1:-1].strip()
            data[key] = [x.strip().strip('"').strip("'") for x in inner.split(",")] if inner else []
        else:
            data[key] = val.strip('"').strip("'")
    return data, body


def load_taxonomy_values():
    """从 taxonomy.md 提取 domains/data_types/capabilities/qualifications 合法值。宽松解析，仅用于 WARN。"""
    vals = {"domains": set(), "data_types": set(), "capabilities": set(), "qualifications": set()}
    if not os.path.isfile(TAXONOMY):
        return vals
    with open(TAXONOMY, encoding="utf-8") as f:
        text = f.read()
    for sec in re.split(r"\n##\s+", text):
        m = re.match(r"([a-z_]+)", sec, re.IGNORECASE)
        if not m:
            continue
        name = m.group(1).lower()
        key = None
        for k in vals:
            if k in name:
                key = k
                break
        if not key:
            continue
        body = re.sub(r"\*\*[^*]*\*\*", " ", sec)
        body = re.sub(r"`[^`]*`", " ", body)
        for t in re.split(r"[、，,\n|/]", body):
            t = t.strip().strip("：:()（）-").strip()
            if t and 1 <= len(t) <= 20 and "=" not in t and "可多选" not in t and "单选" not in t and not t.startswith("（"):
                vals[key].add(t)
    return vals


def as_list(v):
    if v is None or v == "":
        return []
    return v if isinstance(v, list) else [v]


def main():
    ap = argparse.ArgumentParser(description="合作方库校验")
    ap.add_argument("target", nargs="?", default=None, help="可选：单个文件路径")
    ap.add_argument("--strict", action="store_true", help="WARN 也算失败")
    args = ap.parse_args()

    tax = load_taxonomy_values()

    if args.target:
        files = [args.target]
    else:
        files = [os.path.join(PARTNERS_DIR, f) for f in sorted(os.listdir(PARTNERS_DIR))
                 if f.endswith(".md") and not f.startswith("_template")] if os.path.isdir(PARTNERS_DIR) else []

    errors, warnings = [], []
    all_ids = {}  # id -> file
    single = args.target is not None

    # 先收集所有 id
    records = []
    for path in files:
        try:
            with open(path, encoding="utf-8") as f:
                text = f.read()
        except Exception as e:
            errors.append(f"{os.path.basename(path)}: 读取失败 {e}")
            continue
        fm, body = parse_frontmatter(text)
        records.append((path, fm, body))
        pid = fm.get("id")
        if pid:
            if pid in all_ids:
                errors.append(f"{pid}: ID 重复（{all_ids[pid]} 与 {os.path.basename(path)}）")
            else:
                all_ids[pid] = os.path.basename(path)

    id_set = set(all_ids.keys())

    for path, fm, body in records:
        fn = os.path.basename(path)
        pid = fm.get("id", "?")

        # 必填
        for field in REQUIRED:
            if not fm.get(field):
                errors.append(f"{pid} ({fn}): 缺少必填字段 {field}")

        # 文件名与 id 一致
        if pid and pid != "?" and not fn.startswith(pid + "-"):
            errors.append(f"{pid} ({fn}): 文件名未以 {pid}- 开头")

        # 枚举
        for field, allowed in ENUM.items():
            v = fm.get(field)
            if isinstance(v, list):
                for item in v:
                    if item and item not in allowed:
                        errors.append(f"{pid}: {field} 值 '{item}' 不在合法枚举 {sorted(allowed - {''})}")
            elif v and v not in allowed:
                errors.append(f"{pid}: {field} 值 '{v}' 不在合法枚举 {sorted(allowed - {''})}")

        # quality_rating 0-5
        qr = fm.get("quality_rating")
        if qr not in (None, ""):
            try:
                if not (0 <= int(qr) <= 5):
                    errors.append(f"{pid}: quality_rating={qr} 不在 0-5")
            except ValueError:
                errors.append(f"{pid}: quality_rating='{qr}' 非整数")

        # 术语 WARN
        for field in ["domains", "data_types", "capabilities", "qualifications"]:
            for item in as_list(fm.get(field)):
                if tax.get(field) and item not in tax[field]:
                    warnings.append(f"{pid}: {field} 值 '{item}' 不在 taxonomy（可能是新词，确认后回填 taxonomy.md）")

        # competitive_with 引用存在 + 双向
        comp = as_list(fm.get("competitive_with"))
        for other in comp:
            if other not in id_set:
                if single:
                    warnings.append(f"{pid}: competitive_with 引用 {other}（单条校验，未验证对方是否存在）")
                else:
                    errors.append(f"{pid}: competitive_with 引用了不存在的 {other}")
        # 双向检查
        for other in comp:
            other_rec = next((r for r in records if r[1].get("id") == other), None)
            if other_rec:
                other_comp = as_list(other_rec[1].get("competitive_with"))
                if pid not in other_comp:
                    warnings.append(f"{pid}: competitive_with 标记了 {other}，但 {other} 未反向标记（建议互相标记）")

        # 日期格式
        for field in DATE_FIELDS:
            v = fm.get(field)
            if v and not re.match(r"^\d{4}-\d{2}-\d{2}$", v):
                warnings.append(f"{pid}: {field}='{v}' 不是 YYYY-MM-DD")

        # last_updated
        if not fm.get("last_updated"):
            warnings.append(f"{pid}: last_updated 为空（agent 更新时应刷新）")

        # 变更日志存在
        if "## 变更日志" not in body:
            warnings.append(f"{pid}: 正文缺少 '## 变更日志' 段落")

    # 报告
    print("=" * 60)
    print(f"校验 {len(records)} 条合作方档案")
    print("=" * 60)
    if errors:
        print(f"\n❌ ERROR ({len(errors)}):")
        for e in errors:
            print(f"  - {e}")
    if warnings:
        print(f"\n⚠️  WARN ({len(warnings)}):")
        for w in warnings:
            print(f"  - {w}")
    if not errors and not warnings:
        print("\n✅ 全部通过，无问题。")

    failed = bool(errors) or (args.strict and bool(warnings))
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
