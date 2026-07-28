#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
init.py - 库初始化与示例管理（零依赖，dataset-match skill 的"安装脚本"）

用法:
  python scripts/init.py --init [--lib <路径>] [--seed-examples]
                                # 首次建库：建 partners/demands/deals/_views，
                                # 从 templates/ 拷 _template.md 和 taxonomy 种子，
                                # 可选从 examples/ 灌示例数据。
  python scripts/init.py --status                  # 看当前库数据量
  python scripts/init.py --archive-examples        # 把现有数据移到 _examples/，主库只留模板
  python scripts/init.py --reset                   # 清空所有数据（只留 _template），不可恢复

库根定位：--lib 参数 > 环境变量 DATASET_MATCH_LIB > 当前 cwd。
"""
import argparse
import os
import shutil
import sys

import lib

if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

DATA_DIRS = ["partners", "demands", "deals"]
TEMPLATE_FOR = {"partners": "partner.md", "demands": "demand.md", "deals": "deal.md"}


def _resolve_lib(args):
    """确定本次操作的库根：--lib > env DATASET_MATCH_LIB > cwd。"""
    if args.lib:
        return os.path.abspath(args.lib)
    return lib.lib_root()


def count_data(root):
    counts = {}
    for d in DATA_DIRS:
        dirp = os.path.join(root, d)
        counts[d] = len([f for f in os.listdir(dirp)
                         if f.endswith(".md") and not f.startswith("_template")]) if os.path.isdir(dirp) else 0
    return counts


def init_library(root, seed_examples=False):
    """首次建库：建目录、拷模板和 taxonomy 种子、可选灌示例。"""
    created = []
    for d in DATA_DIRS:
        os.makedirs(os.path.join(root, d), exist_ok=True)
        src = lib.template_path(TEMPLATE_FOR[d])
        dst = os.path.join(root, d, "_template.md")
        if not os.path.isfile(dst) and os.path.isfile(src):
            shutil.copyfile(src, dst)
            created.append(f"{d}/_template.md")
    # taxonomy 种子
    tax_src = lib.template_path("taxonomy.md")
    tax_dst = os.path.join(root, "taxonomy.md")
    if not os.path.isfile(tax_dst) and os.path.isfile(tax_src):
        shutil.copyfile(tax_src, tax_dst)
        created.append("taxonomy.md")
    # _views 看板
    views_src = os.path.join(lib.TEMPLATES_DIR, "views")
    views_dst = os.path.join(root, "_views")
    if os.path.isdir(views_src) and not os.path.isdir(views_dst):
        shutil.copytree(views_src, views_dst)
        created.append("_views/")
    # 示例数据
    seeded = 0
    if seed_examples:
        ex = lib.examples_dir()
        for d in DATA_DIRS:
            exd = os.path.join(ex, d)
            if not os.path.isdir(exd):
                continue
            dstd = os.path.join(root, d)
            os.makedirs(dstd, exist_ok=True)
            for f in os.listdir(exd):
                if f.endswith(".md") and not f.startswith("_template"):
                    shutil.copyfile(os.path.join(exd, f), os.path.join(dstd, f))
                    seeded += 1
    print(f"库已初始化于：{root}")
    print(f"  建立模板/种子：{', '.join(created) if created else '（已存在，跳过）'}")
    if seed_examples:
        print(f"  灌入示例数据：{seeded} 个")
    else:
        print("  未灌示例（如需：--seed-examples）")
    print("现在可以录入自己的数据：对 agent 说\"录入合作方:...\"，或用 import.py 批量导入。")


def archive_examples(root):
    ex = os.path.join(root, "_examples")
    moved = 0
    for d in DATA_DIRS:
        src = os.path.join(root, d)
        if not os.path.isdir(src):
            continue
        dst = os.path.join(ex, d)
        os.makedirs(dst, exist_ok=True)
        for f in os.listdir(src):
            if f.endswith(".md") and not f.startswith("_template"):
                shutil.move(os.path.join(src, f), os.path.join(dst, f))
                moved += 1
    print(f"已归档 {moved} 个示例文件到 _examples/。主库现在只剩模板。")


def reset(root):
    deleted = 0
    for d in DATA_DIRS:
        src = os.path.join(root, d)
        if not os.path.isdir(src):
            continue
        for f in os.listdir(src):
            if f.endswith(".md") and not f.startswith("_template"):
                os.remove(os.path.join(src, f))
                deleted += 1
    print(f"已清空 {deleted} 个数据文件（保留模板）。此操作不可恢复。")


def main():
    ap = argparse.ArgumentParser(description="库初始化与示例管理")
    ap.add_argument("--init", action="store_true", help="首次建库（建目录+拷模板+taxonomy 种子）")
    ap.add_argument("--lib", default=None, help="库根路径（默认：DATASET_MATCH_LIB 或 cwd）")
    ap.add_argument("--seed-examples", action="store_true", help="--init 时一并灌入示例数据")
    ap.add_argument("--status", action="store_true", help="查看当前库数据量")
    ap.add_argument("--archive-examples", action="store_true", help="把现有数据移到 _examples/")
    ap.add_argument("--reset", action="store_true", help="清空所有数据（只留模板）")
    args = ap.parse_args()

    root = _resolve_lib(args)

    if args.init:
        init_library(root, seed_examples=args.seed_examples)
    elif args.status:
        c = count_data(root)
        print(f"库根：{root}")
        print(f"当前数据：合作方 {c['partners']} · 需求 {c['demands']} · 撮合 {c['deals']}")
    elif args.archive_examples:
        archive_examples(root)
    elif args.reset:
        reset(root)
    else:
        ap.print_help()


if __name__ == "__main__":
    main()
