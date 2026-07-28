#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
lib.py - dataset-match skill 共享路径解析（零依赖）

被各脚本 import，统一两件事：
1. 数据库根目录（partners/demands/deals/taxonomy.md/_views 所在）：
   优先环境变量 DATASET_MATCH_LIB，否则用当前工作目录 cwd。
   - 项目级用法（clone 仓库后在仓库根启动）：cwd 就是库根，无需设环境变量。
   - 个人级用法（skill 装到 ~/.claude/skills/）：把库建在某处，设 DATASET_MATCH_LIB 指向它。
2. 打包资源根目录（templates/examples 等，随 skill 一起分发）：
   即本文件所在的 skill 目录（lib.py 位于 <skill>/scripts/lib.py）。
"""
import os

# skill 目录 = lib.py 的上两级（<skill>/scripts/lib.py -> <skill>）
SKILL_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TEMPLATES_DIR = os.path.join(SKILL_DIR, "templates")
EXAMPLES_DIR = os.path.join(SKILL_DIR, "examples")


def lib_root():
    """数据库根目录：DATASET_MATCH_LIB 优先，否则 cwd。"""
    env = os.environ.get("DATASET_MATCH_LIB")
    if env:
        return os.path.abspath(env)
    return os.getcwd()


def lib_path(*parts):
    """数据库下的子路径。"""
    return os.path.join(lib_root(), *parts)


def partners_dir():
    return lib_path("partners")


def demands_dir():
    return lib_path("demands")


def deals_dir():
    return lib_path("deals")


def taxonomy_file():
    return lib_path("taxonomy.md")


def views_dir():
    return lib_path("_views")


def docs_dir():
    return lib_path("_docs")


def template_path(name):
    """打包模板路径（templates/ 下）。"""
    return os.path.join(TEMPLATES_DIR, name)


def examples_dir():
    return EXAMPLES_DIR


def has_library():
    """当前库根是否像一个已初始化的库（有 partners/ 或 taxonomy.md）。"""
    return os.path.isdir(partners_dir()) or os.path.isfile(taxonomy_file())
