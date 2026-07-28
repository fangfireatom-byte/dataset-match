#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
import.py - 从 CSV 批量导入合作方（零依赖）

把 Excel 另存为 CSV 后用本脚本一次性生成 partners/*.md。ID 自动分配（跳过已用），
列表字段按 、,，; | 任一分隔符拆分。

CSV 首行列名（顺序无关，缺省可留空）：
  company,contact,wechat,phone,roles,domains,data_types,capabilities,
  qualifications,capacity,quality_rating,price_level,relationship,status,
  competitive_with,last_contact,last_deal,overview,cases,advantages,weaknesses

用法:
  python scripts/import.py 合作方.csv            # 导入
  python scripts/import.py 合作方.csv --dry-run  # 预演不写盘

库根定位：环境变量 DATASET_MATCH_LIB > 当前 cwd。
"""
import argparse
import csv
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

LIST_FIELDS = ["roles", "domains", "data_types", "capabilities", "qualifications", "competitive_with"]
SCALAR_FIELDS = ["company", "contact", "wechat", "phone", "capacity", "price_level",
                 "relationship", "status", "last_contact", "last_deal"]


def split_list(v):
    if not v:
        return []
    return [p.strip() for p in re.split(r"[、,，;|]", v) if p.strip()]


def clean_filename(s):
    return re.sub(r'[\\/:*?"<>|]', "_", s)


def next_id(existing_ids):
    nums = [int(m.group(1)) for m in (re.match(r"P(\d+)", x) for x in existing_ids) if m]
    return f"P{(max(nums) + 1) if nums else 1:03d}"


def build_md(pid, row):
    lines = ["---"]
    lines.append(f"id: {pid}")
    for f in ["company", "contact", "wechat", "phone"]:
        lines.append(f"{f}: {(row.get(f) or '').strip()}")
    for f in LIST_FIELDS:
        vals = split_list(row.get(f) or "")
        lines.append(f"{f}: [{', '.join(vals)}]")
    for f in SCALAR_FIELDS[4:]:
        lines.append(f"{f}: {(row.get(f) or '').strip()}")
    qr = (row.get("quality_rating") or "0").strip() or "0"
    lines.append(f"quality_rating: {qr}")
    lines.append(f"last_updated: {(row.get('last_contact') or '').strip()}")
    lines.append("---")
    lines.append("")
    company = (row.get("company") or "").strip() or pid
    lines.append(f"# {company}")
    lines.append("")
    for h, k in [("## 公司概览", "overview"), ("## 典型案例", "cases"),
                 ("## 优势", "advantages"), ("## 短板 / 注意点", "weaknesses")]:
        lines.append(h)
        lines.append((row.get(k) or "（待补充）").strip())
        lines.append("")
    lines.append("## 历史报价参考")
    lines.append("| 日期 | 项目类型 | 报价 | 备注 |")
    lines.append("|---|---|---|---|")
    lines.append("|  |  |  |  |")
    lines.append("")
    lines.append("## 合作记录")
    lines.append("- ")
    lines.append("")
    lines.append("## 变更日志")
    lines.append(f"- {row.get('last_contact') or 'YYYY-MM-DD'} 批量导入建档")
    lines.append("")
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser(description="从 CSV 批量导入合作方")
    ap.add_argument("csv_path")
    ap.add_argument("--dry-run", action="store_true", help="预演，不写盘")
    args = ap.parse_args()

    if not os.path.isfile(args.csv_path):
        print(f"找不到文件: {args.csv_path}")
        sys.exit(1)

    existing = [f for f in os.listdir(PARTNERS_DIR) if re.match(r"P\d+", f)] if os.path.isdir(PARTNERS_DIR) else []
    existing_ids = {m.group(1) for f in existing if (m := re.match(r"(P\d+)", f))}

    # utf-8-sig 兼容 Excel 导出的 BOM
    with open(args.csv_path, encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))

    if not rows:
        print("CSV 无数据行")
        sys.exit(1)

    created = 0
    for row in rows:
        company = (row.get("company") or "").strip()
        if not company:
            print("[skip] company 为空，跳过该行")
            continue
        pid = (row.get("id") or "").strip()
        if pid:
            if pid in existing_ids:
                print(f"[skip] {pid} {company}: ID 已存在")
                continue
        else:
            pid = next_id(existing_ids)
        existing_ids.add(pid)

        fname = clean_filename(f"{pid}-{company}.md")
        if args.dry_run:
            print(f"[dry-run] 将创建 {fname}  (id={pid})")
        else:
            with open(os.path.join(PARTNERS_DIR, fname), "w", encoding="utf-8", newline="\n") as f:
                f.write(build_md(pid, row))
            print(f"[ok] {pid} {company} -> {fname}")
            created += 1

    print(f"\n完成：{'预演' if args.dry_run else '已创建'} "
         f"{len(rows) if args.dry_run else created} 条。导入后建议运行 `python scripts/validate.py` 校验。")


if __name__ == "__main__":
    main()
