# 数据集撮合库 - workbuddy / codex 入口

本项目是一个**自包含的项目级 Claude skill**，工作流定义在 `.claude/skills/dataset-match/SKILL.md`（唯一事实源）。

## 触发后必做

当用户提到 收到需求 / 匹配供应商 / 找供应商 / 撮合 / 录入合作方 / 更新合作方 / 查合作方 / 需求进度 等触发词时：

1. **第一步必须 Read `.claude/skills/dataset-match/SKILL.md`**，按其指示执行，不得跳过。
2. SKILL.md 里的 `python scripts/xxx.py` 指本 skill 目录 `.claude/skills/dataset-match/scripts/` 下的脚本。
3. 数据库（`partners/` `demands/` `deals/` `taxonomy.md` `_views/`）在**仓库根目录**（当前 cwd），不在 skill 目录里。
4. 库不存在时，先跑 `python scripts/init.py --init --seed-examples` 建库。

## 库定位

- **项目级用法**（本仓库）：cwd 即库根，直接用。
- **个人级用法**（skill 拷到 `~/.claude/skills/`）：`python scripts/init.py --init --seed-examples --lib <路径>` 建库，设 `DATASET_MATCH_LIB=<路径>` 后任意目录可用。
