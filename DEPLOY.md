# 部署与测试指南（给测试人员）

> 拿到这个包后，按本文档三步开始，跑完测试用例，反馈结果。

## 这是什么

数据集撮合库--本地优先的"双向撮合型 CRM"。维护数据集/标注业务的供应商与需求方库，收到需求时，agent 自动匹配供应商、生成分发话术、沉淀记录。数据全本地 markdown，Obsidian 可视化，Git 管版本。

## 你需要装

**必需**：
- **一个 agent 工具**（任选其一）：claude code / workbuddy(codex) / Cursor / Cline（已配规则文件）
- 一个 md 编辑器（可选，手动改文件用）：VS Code / Typora 均可，agent 本身也能改

**可选**（想不启动 agent、点开看聚合看板时）：
- **Obsidian**：https://obsidian.md
- **Dataview 插件**：Obsidian 设置 -> 第三方插件 -> 关闭安全模式 -> 浏览 -> 搜 `Dataview` -> 安装启用

> 不用 Obsidian 也能看：`python .claude/skills/dataset-match/scripts/progress.py`（需求进度）/ `stats.py`（库总览）/ `filter_partners.py`（供应商列表），须在仓库根执行。

## 三步开始

### 第 1 步：打开库
- **Obsidian**：`Open folder as vault` -> 选这个 `数据集撮合库/` 目录
- **agent 工具**：**在这个目录里启动**（`cd` 进 `数据集撮合库/` 再启动 claude / workbuddy），这样才会加载工作流

### 第 2 步：跑示例（先看效果）
库里自带 15 家示例供应商和几个示例需求。对 agent 说：
> 查一下做点云标注的供应商

或
> 收到一个需求：某自动驾驶公司要 10 万帧 3D 框标注，1 个月交付，要合规资质，预算中等

看 agent 走完"需求结构化 -> 粗筛 -> 精排 -> 主推+话术"流程。完整输出范本见 `_docs/运行示例.md`。

### 第 3 步：录自己的数据
看完示例，归档掉，开始录自己的：
```
python .claude/skills/dataset-match/scripts/init.py --archive-examples
```
然后对 agent 说 `录入合作方：XX科技，做医疗影像标注，40人，评级5...`，或用 `.claude/skills/dataset-match/scripts/import_template.csv` 批量导入（几十家一次进）。

## 测试用例（照着测，反馈结果）

| # | 你对 agent 说 / 做 | 预期结果 |
|---|---|---|
| 1 | `录入合作方：XX科技，做医疗影像标注，40人含医生，评级5，核心关系` | agent 建 `partners/P0xx.md`，填好字段，追加变更日志 |
| 2 | `收到一个需求：金融行业 5 万张身份证 OCR 标注，2 周交付，预算 3 万` | agent 结构化需求 -> 粗筛 -> 精排 -> 给主推+备选+话术 |
| 3 | `查做语音标注的供应商` | agent 跑脚本列候选 |
| 4 | `校验一下全库` | agent 跑 validate.py，报 ERROR/WARN |
| 5 | Obsidian 打开 `_views/供应商总表` | 看板自动渲染表格 |
| 6 | Obsidian 打开 `_views/需求与撮合看板` | 需求按状态分组显示 |
| 7 | 给 agent 一个真实需求文档路径（.docx） | agent 读取 -> 结构化 -> 匹配 |

## 重点验证

- **匹配准不准**：主推的供应商是否真的对口
- **撞单提示**：互竞的供应商是否只推一家（看 P001↔P003、P011↔P012）
- **缺口提示**：库里没有的能力，agent 是否如实提示缺口而非硬推
- **话术好不好用**：能否直接复制发微信
- **状态流转**：demand 的 status 是否随流程推进（待补信息->待分发->已分发->...）

## 反馈什么

- 哪个操作不顺 / 报错（截图或贴报错）
- 匹配结果准不准、话术好不好用
- 还缺什么功能
- **你用的哪个 agent 工具**（claude code / workbuddy / Cursor / Cline），不同工具可能有差异

## 分发方式

整个 `数据集撮合库/` 目录打包成 zip 发出去即可（**不含 `.git`**）。接收人解压后按上面三步开始。也可放 git 仓库让人 clone。还可只分发 skill：拷 `.claude/skills/dataset-match/` 到 `~/.claude/skills/`，跑 `init.py --init --seed-examples --lib <路径>` 建库并设 `DATASET_MATCH_LIB`。

## 常见问题

- **Windows 命令行管道报 JSON 错**：设环境变量 `PYTHONUTF8=1`（见 README）。agent 工具内不受影响。
- **`.doc` 读不了**：用 WPS/Word 另存为 `.docx` 再读。
- **看板不显示**：确认装了并启用了 Dataview 插件。
