# 数据集撮合库 · dataset-match

本地优先的**双向撮合型 CRM**：维护数据集/标注业务的合作方库（既是供应商也可作为需求方），收到需求时由 agent 完成"需求理解 -> 合作方匹配 -> 分发话术 -> 沉淀记录"闭环。数据全本地 markdown，Git 管版本，Obsidian 可选可视化。

> ⚠️ 库内 15 家合作方与需求均为**虚构示例数据**（wechat 等为 demo 占位，非真实联系方式）；归档示例录自己的：`python .claude/skills/dataset-match/scripts/init.py --archive-examples`。

## 这是一个自包含的 Claude skill

工作流定义在 `.claude/skills/dataset-match/SKILL.md`（唯一事实源），脚本/模板/示例随 skill 一起打包，**数据（partners/demands/deals/taxonomy.md/_views）在仓库根**。两种用法：

- **项目级（推荐）**：clone 本仓库 -> 在仓库根目录启动 agent -> 直接说话触发。库已自带示例，开箱即用。
- **个人级**：把 `.claude/skills/dataset-match/` 拷到 `~/.claude/skills/dataset-match/` -> 跑 `python ~/.claude/skills/dataset-match/scripts/init.py --init --seed-examples --lib <库路径>` 建库 -> 设 `DATASET_MATCH_LIB=<库路径>` -> 任意项目可用。

## 目录结构

```
数据集撮合库/
├── AGENTS.md                   # workbuddy/codex 入口（指向 skill）
├── .cursorrules / .clinerules  # Cursor / Cline 入口
├── DEPLOY.md                   # 部署与测试指南
├── README.md
├── taxonomy.md                 # 能力标签体系（统一术语，活数据）
├── partners/  demands/  deals/ # 数据库（合作方/需求/撮合，活数据）
├── _views/                     # 可选：Obsidian Dataview 看板页
├── _docs/                      # 生成的看板 HTML 等
└── .claude/skills/dataset-match/   # 自包含 skill（唯一事实源）
    ├── SKILL.md                # 工作流定义
    ├── scripts/                # 工具链（零依赖）：粗筛/校验/导入/统计/进度/初始化/看板
    ├── templates/              # 模板 + taxonomy 种子 + views 看板
    ├── examples/               # 示例数据（15家+需求，供 init 灌入）
    └── 运行示例.md              # 匹配输出范本
```

## 快速开始（项目级）

> 核心只需：**一个 agent 工具**（claude code / workbuddy / Cursor / Cline 任选）。Obsidian 是可选可视化增强。

### 1. 启动 agent
在 `数据集撮合库/` 仓库根目录启动 agent，直接说话触发：
- "收到一个需求：金融行业，要5万张身份证OCR标注，两周交付，预算3万" -> 自动结构化、粗筛、精排、给话术
- "录入新合作方：XX科技，做医疗影像标注，200人，评级4" -> 建档案
- "查一下做点云标注的供应商" / "当前需求进度" -> 跑脚本回答

agent 自动加载 skill（Claude Code 原生发现 `.claude/skills/`；workbuddy/Cursor/Cline 读入口文件指向 SKILL.md），按 SKILL.md 执行。

### 2.（可选）看板
- **实时看板（推荐，免装 Obsidian）**：`python .claude/skills/dataset-match/scripts/build_dashboard.py --serve`，浏览器自动打开，md 变更后自动刷新。
- **Obsidian + Dataview**：把 `数据集撮合库/` 作为 Vault 打开，装 [Dataview](https://blacksmithgu.github.io/obsidian-dataview/) 插件，`_views/` 自动渲染（可点链接跳转档案）。
- **命令行**：让 agent 跑 progress.py（需求进度）/ stats.py（库总览）。

### 3. 录自己的数据
看完示例后归档：让 agent 跑 `init.py --archive-examples`，或直接对 agent 说"录入合作方：XX科技…"。

## 两层匹配（核心机制）

1. **粗筛**：`filter_partners.py --domain 自动驾驶 --capability 3D框 --json`，按硬条件（领域/数据类型/能力/资质/状态）过滤，零依赖不耗 LLM。
2. **精排**：agent 读候选正文，按案例匹配度/评级/产能/报价/关系/撞单排序，输出主推+备选+话术。

上百条规模也不会爆上下文：粗筛把候选收到 10-20 家，精排只读这些。

## 手动跑脚本

脚本在 `.claude/skills/dataset-match/scripts/`。**手动执行须在仓库根目录**（数据在仓库根，脚本靠 cwd 定位库），用完整路径：

| 操作 | 命令（在仓库根执行） |
|---|---|
| 列所有活跃合作方 | `python .claude/skills/dataset-match/scripts/filter_partners.py` |
| 按领域+能力筛 | `python .claude/skills/dataset-match/scripts/filter_partners.py --domain 金融 --capability OCR标注` |
| 关键词搜 | `python .claude/skills/dataset-match/scripts/filter_partners.py --keyword 医疗` |
| JSON 输出 | 加 `--json` |
| 含非活跃 | `--status all` |
| 库总览统计 | `python .claude/skills/dataset-match/scripts/stats.py` |
| 需求进度看板 | `python .claude/skills/dataset-match/scripts/progress.py` |
| 实时看板服务 | `python .claude/skills/dataset-match/scripts/build_dashboard.py --serve` |
| 静态 HTML 看板 | `python .claude/skills/dataset-match/scripts/build_dashboard.py` |
| 校验全库 | `python .claude/skills/dataset-match/scripts/validate.py` |
| 数据量 | `python .claude/skills/dataset-match/scripts/init.py --status` |
| 首次建库（个人级） | `python .claude/skills/dataset-match/scripts/init.py --init --seed-examples --lib <路径>` |

> 交给 agent 时，SKILL.md 里写的是 `python scripts/xxx.py`，agent 会自动解析到 skill 目录；库根由 `DATASET_MATCH_LIB` 环境变量或 cwd 决定。

## 版本管理

```
cd 数据集撮合库
git init && git add -A && git commit -m "init"
```
（可选）Obsidian 的 `obsidian-git` 插件做自动定时提交。**语义级变更**（改了什么、为什么）由 agent 写进各档案 `## 变更日志`，比 Git diff 更可读。跨设备同步推到私有 Git 仓库即可。

## Windows 编码提示

Python 在 Windows 默认 GBK，命令行管道可能因 UTF-8 中文被错误解码报 `JSONDecodeError`。解决：设 `PYTHONUTF8=1`。**agent 直接捕获 stdout 不走 shell 管道，不受此影响。**

## 设计要点

- **单一数据源**：信息只在 `partners/*.md`，看板是实时聚合视图，不另建表。
- **变更留痕**：agent 每次改档案必追加 `## 变更日志` 一行。
- **撞单规避**：互竞合作方用 `competitive_with` 互相标记，匹配时只推一家。
- **自包含 skill**：脚本/模板/示例随 skill 打包；数据与代码分离（数据在库根，代码在 skill 目录）。库根由 `DATASET_MATCH_LIB` 或 cwd 定位，换库只改环境变量。
- **工具无关**：工作流只在 skill 一处定义；workbuddy/cursor/cline 各自入口文件指向它。
- **建议与事实分离**：agent 给匹配建议；`distributed_to`/状态只记用户报告的实际发出。

## 分发与部署

- **clone 仓库**（项目级）：他人 clone 后在仓库根启动 agent 即用，库自带示例。
- **打包 zip**：整个 `数据集撮合库/` 打包（不含 `.git`），解压后同上。
- **个人级 skill**：拷 `.claude/skills/dataset-match/` 到 `~/.claude/skills/`，用 `init.py --init --seed-examples --lib <路径>` 建库并设 `DATASET_MATCH_LIB`。
- **插件化（进阶）**：在 skill 文件夹加 `.claude-plugin/plugin.json` 可作为插件分发。

支持多种 agent：claude code（原生 skill）/ workbuddy·codex（AGENTS.md）/ Cursor（.cursorrules）/ Cline（.clinerules），均指向唯一事实源 SKILL.md。

> 改工作流只改 `.claude/skills/dataset-match/SKILL.md`，其余入口自动指向它。

## 许可

MIT，详见 [LICENSE](LICENSE)。
