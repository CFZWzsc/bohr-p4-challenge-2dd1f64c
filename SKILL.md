---
name: scholar-sieve-ranker
description: 针对离线科研论文与专利候选集合，执行多格式语料净化摄取、正式版优先五级去重归并、中英概念桥接反标题陷阱评分、次级综述上限约束、分歧与缺项人工待审分流及契约一致性终审，生成中文筛选复盘报告与紧凑结构化 JSON。适用于科研初筛、噪声剔除、同族与预印本折叠及可复算优先级排序。
---

# ScholarSieveRanker 科研文献筛选与排序引擎

## 适用场景与离线红线

- **何时调用**：给定科研问题（含时间窗、纳排条款或阈值）与本地候选清单（支持 JSON/JSONL、CSV/TSV、BibTeX、RIS、Markdown/TXT、PDF），需要逐条定级、去重归并、排除赋码并输出可复核优先序。若用户仅咨询口径或规则设计，仅给出口径诊断，不出具正式榜单。
- **离线事实边界**：一切结论仅依托 `/input` 真实文件。禁止宣称实时联网检索、全球查全率（`global_recall` 恒置 `null`）或专家人工复核已完结；禁止杜撰输入之外的 DOI、专利公开号及逐字引文。

## 核心判定准则、次级上限与不变量

1. **五档相关性与五层处置优先级**：相关性取 `directly_relevant`（直接相关）、`indirectly_relevant`（间接相关）、`not_relevant`（不相关）、`undetermined_needs_review`（信息不足或分歧）、`not_applicable_duplicate`（已归并镜像）。处置分层按优先级降序：`retain_core_evidence`(4) > `retain_secondary_context`(3) > `pending_human_review`(2) > `exclude_out_of_scope`(1) > `merged_duplicate`(0)。
2. **次级文献硬上限与反标题词面陷阱**：五维总分（`F1` 问题契合 30 + `F2` 体系与 IPC/CPC 匹配 20 + `F3` 实证方法严谨度 20 + `F4` 文献类型权重 20 + `F5` 时间窗与元数据 10）中，摘要与独立权利要求权重为标题的 `2.2` 倍，并启用中英科学术语桥接与定量阈值加权。综述/评述（`F4=6`）触发**次级上限**：最高仅入 `retain_secondary_context` 且总分封顶 `<= 70.0` 并严格低于核心实证最低分，杜绝综述越级排在原创实证（`F4=20`）或实质专利（`F4=18`）之前；独立未审预印本封顶 `<= 76.0`。摘要出现对照排除（如 `rather than` / `instead of` / `而非` 指向非目标体系）或工况错配时置 `title_trap_flag=true` 并予排除。
3. **机器可读排因码与零空白约束**：每条排除、归并或待审必须附代码与中文理由（台账零空白格）：`EX-DUP`（重复/预印本/DOCDB同族归并）、`EX-TYPE`（社论/评述/勘误）、`EX-SYS`（研究对象或材料体系错配）、`EX-METH`（方法设计不符）、`EX-TIME`（超出日期窗）、`EX-SCOPE`（工况或主题偏离）；`REV-CONFLICT`（输入分歧意见夹具）、`REV-META`（缺摘要或无 PDF 文本层）、`REV-BORDERLINE`（边界存疑）。
4. **五级去重与数量闭合**：按 `显式关联(D1) → 精确DOI/PMID/arXiv/公开号(D2) → DOCDB同族/优先权(D3) → 预印本-正式版镜像(D4) → 归一化题名+首作者/年份(D5)` 归并，正式同行评审且摘要完整者为主记录，严禁合并互异非预印本 DOI。严格满足 `N_raw = N_canonical + N_merged` 与 `N_canonical = N_core + N_secondary + N_pending + N_excluded`（`silent_drops = 0`）。独立排序 `ranking.ordered` 仅含非镜像簇，平局严格按 `tier_priority↓ → composite_score↓ → F4↓ → (F1+F2)↓ → year↓ → record_id↑` 六级阶梯裁决并报告 `tie_groups` 与 `top_k` 构成。
5. **分歧与缺项诚实分流**：输入夹具中的审稿意见分歧与空摘要/无文本层 PDF 统一进入 `pending_human_review`，固定标 `human_review_status: "pending_unexecuted"`，完整保留多方原话，不代为裁决。RIS 导出经标签清洗，杜绝 `TY  -` / `ER  -` 残余泄漏。

## 四步闭环操作规程（5–7 轮收敛）

> **工具边界**：Shell 仅执行下方第 1 步与第 4 步命令，不拼接管道、`cat`、`python3 -c` 或查阅 `scripts/*.py` 源码；运行时不读取 `references/`、`assets/`、`examples/` 示例目录以免混入无关数据。

### 第 1 步 · 离线净化解析与基线计算（`analyze`）

```bash
python3 -B /skills/weekly-skill/scripts/run_skill_safe.py analyze --input /input --work /app/work --out /app/output
```

该步完成多格式解析（含 RIS 净化、字典/字符串时间窗与 IPC/CPC 权利要求拆解、全连通分量防跨 DOI 误并五级去重、五维基线评分与守恒校验），stdout 仅打印 `<= 2 KB` 紧凑指标 JSON，并在 `/app/work/` 生成 `screening_brief.md`（含原样 `output_contract`、去重簇、专利核验与精确五维得分）与 `candidate_dossier.txt`（不预写 `/app/output/result.json`）。

### 第 2 步 · 单轮并行读取输入与预分析简报（`read_file`）

在同一轮并行读取 `/input/case.json`、`/input/task.md`（若存在）、`/app/work/screening_brief.md` 与 `/app/work/candidate_dossier.txt`，随即进入撰写阶段。

### 第 3 步 · 直接用 `write_file` 分两轮写出中文报告与契约 JSON

> **直出铁律**：**必须直接使用 `write_file` 依次写出 `/app/output/screening-ranking-report.md` 与 `/app/output/result.json`——严禁编写临时 `.py` 脚本或使用 `python3 -c` heredoc 拼装 `result.json`。**

1. **先写 `/app/output/screening-ranking-report.md`**（建议 7–13 KB 自然中文）：分节阐明研究问题与离线快照边界、全量数量守恒与全部研究簇（含归并簇与单条簇）明细、反标题陷阱与次级上限排序剖析（触发封顶时交代 `raw_score_sum` 与封顶后分值）、排除项与待人工复核清单（`pending_unexecuted`）及 `top_k` 构成，每条关键判断引用具体定量/方法学线索与 `/input` 原文逐字短引。
2. **再写 `/app/output/result.json`**（目标 `<= 20,500 B`，硬上限 `22,528 B`）：顶层完整覆盖 `/input/case.json -> output_contract` 全部根键与原样 `case_id`，每条候选均须给出引用具体实测数据/方法的差异化中文 `reason_zh`；正常有解快照 `status` 按契约取 `"answered"`（或允许的正向枚举，绝不误标 `"partial"`），真实零错误列表保留 `[]`。两类常见契约键族对应字段结构如下：

| 契约键族 | 核心根键与必填子字段约定 |
| --- | --- |
| 键族 A（分表型） | `candidates`（全量 `N_raw` 含 `duplicate_of`）、`screening`（含 `decision`/`screening_tier`/`relevance_level`/`codes`/`abstract_evidence`/`reason_zh`）、`ranking`（`ordered` 仅含非镜像独立簇 + `cutoff_k`/`tie_groups`/`top_k_composition`）、`coverage`（守恒等式与 `global_recall: null`）、`queries`、`omissions`、`evidence`、`uncertainties`、`change_records`、`report` |
| 键族 B（13 键型） | `case_id`、`status`、`screening_rubric_and_tiebreak`（或 `screening_rubric`）、`conservation_audit`、`ranked_candidates`（全量 `N_raw` 含 `independent_rank`/`facet_scores`/`decision_codes`/`abstract_evidence`/`reason_zh` 及封顶标注 `raw_score_sum`）、`dedup_and_family_clusters`（全量研究簇，含单条簇）、`patent_and_datewindow_audit`、`human_review_queue`（`pending_unexecuted`）、`evidence_anchors`、`processing_errors`、`sources`、`uncertainties_and_limits`、`report_file` |

### 第 4 步 · 非破坏性终审、无损压紧与原子同步（`audit --autofix`）

```bash
python3 -B /skills/weekly-skill/scripts/run_skill_safe.py audit --input /input --work /app/work --out /app/output --autofix
```

终审器保留智能体中文推理 `reason_zh`，自动提升嵌套错位根键、对齐 `status`、同步守恒计数与独立簇排序、将轻度漂移显式引文吸附至原文逐字子串、拦截快照外伪造 DOI/专利号与离线越界宣称、无损压紧至 `<= 20,500 B`，并基于同一最终状态原子重出 `result.json`、`screening_ledger.csv`、`human_review_queue.csv` 与 `dedup_and_ranking_audit.json`。当 stdout 返回 `"ok": true` 且 `"stop_recommended": true` 时立刻收束并简明总结；若有 `blocking_issues`，仅修补报错项复审一次。

## 异常边界与退化约定

| 边界或异常情形 | 规范处置方式 |
| --- | --- |
| 输入目录缺失或空壳快照 | 退出码 `0`，输出合法 `result.json` 并诚实标注 `missing_input` 或 `insufficient_evidence`，零臆造 |
| 摘要为空或 PDF 无文本层 | 路由至 `pending_human_review` + `REV-META`（`pending_unexecuted`），登记 `metadata_gaps` |
| 评审分歧意见或版本冲突 | 并列保留全部原始意见与差异字段，绝不代替人工专家签字裁决 |
| 预算逼近上限（64 轮 / 900s） | 优先落盘 `result.json` 与中文报告，按实际进度诚实登记未覆盖范围 |

## 离线复用参考、最小示例与自检

- 参考手册：`references/criteria_and_coding_guide.md`、`references/merging_and_scoring_protocol.md`、`references/contract_sync_and_guards.md`。
- 模板与合成演示：`assets/decision_rubric.json`、`assets/contract_blueprint.json`、`examples/demo-case/`（虚构合成微数据，仅作接口演示，非正式评测集）。
- 独立单测与自检命令：
  ```bash
  python3 -B /skills/weekly-skill/scripts/run_skill_safe.py --selftest
  python3 -B /skills/weekly-skill/scripts/run_skill_safe.py --case examples/demo-case/case.json --output /tmp/demo_result.json
  ```
