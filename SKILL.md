---
name: cite-sieve-rank-studio
description: 面向离线科研文献与专利候选集合，提供多格式解析、并查集五级去重与同族折叠、反标题词面陷阱五维预评、PRISMA 排除待审赋码与非破坏性契约终审，输出可复算中文报告及结构化结果。适用于候选论文或专利相关性判别、去噪归并与优先级排序任务。
---

# 科研文献筛选与智能排序工坊（CiteSieve Studio）

## 触发范围与离线认知红线

- **适用情形**：给定明确研究问题、纳排条件或时间区间，以及 `/input` 内的本地文献/专利候选清单，要求逐条完成相关性分级、去重归并、冲突待审与稳定排序。若用户仅咨询口径或规则诊断，则只输出规则分析与风险清单，不编造正式排序结论。
- **不适用情形**：不执行在线数据库抓取、全文精读综述撰写或系统综述正式全文纳排。
- **有限快照铁律**：唯一事实源为 `/input` 可读原文与元数据（JSON/JSONL、CSV/TSV、BibTeX、RIS、MD/TXT、PDF 文本层）。严禁宣称实时联网检索、全球查全率或人工专家已完成复核批准；严禁伪造输入未出现的 DOI、专利公开号或逐字引文。

## 核心筛选口径、归并守恒与排序不变量

1. **四态相关性 × 五级处置分层**：逐条给出相关性（`directly_relevant` / `indirectly_relevant` / `not_relevant` / `undetermined_needs_review`）与处置层级（`retain_core_evidence` > `retain_secondary_context` > `pending_human_review` > `exclude_out_of_scope` > `merged_duplicate`）。每条排除或待审项须附 PRISMA 风格机器可读码（`EX-DUP`/`EX-TYPE`/`EX-SYS`/`EX-METH`/`EX-TIME`/`EX-SCOPE`/`REV-CONFLICT`/`REV-META`/`REV-BORDERLINE`）与原文逐字短引。
2. **并查集五级去重与全量守恒**：严格满足 `n_raw == n_canonical + n_merged` 与 `n_canonical == n_core + n_secondary + n_pending + n_excluded`，零静默遗漏。按显式重复链接 → 精确 DOI/PMID/arXiv/专利号 → DOCDB 同族与优先权号 → 预印本镜像 → 双语题名+作者近重复归并，首选正式同行评审版为主记录并记录字段差异。
3. **反标题陷阱五维评分与六级平局阶梯**：`F1` 问题契合（0–30，摘要与权利要求权重为题名的 `2.25` 倍）、`F2` 体系与 IPC/CPC 匹配（0–20）、`F3` 方法定量严谨度（0–20）、`F4` 证据类型权重（0–20，原创实证 20 > 专利披露 18 > 方法基准 14 > 缺元数据 8 > 综述 6 > 社论 0）、`F5` 时间窗与元数据完整度（0–10）。平局严格按 `tier_priority DESC -> composite_score DESC -> evidence_type_weight DESC -> (F1+F2) DESC -> year DESC -> record_id ASC` 锁定；无冻结参考集时诚实标 `not_provided_in_snapshot`。
4. **分歧待审与契约零覆盖保护**：输入中的意见分歧测试件与缺摘要条目强制分流至 `pending_human_review`（`human_review_status: "pending_unexecuted"`），不擅自拍板；若契约要求 `ranking.json`，脚本绝不覆写该文件。

## 三阶段紧凑工作流（目标 5–6 轮收敛）

> **执行纪律**：Shell 工具**仅允许**运行下方第 1 阶段 `prepare` 与第 3 阶段 `finalize --autofix` 两条命令；**严禁**执行 `ls`、`head`、`cat`、`list_dir`、`python3 -c` 或读取 `scripts/*.py`、`references/*`、`assets/*`、`samples/*`。

### 第 1 阶段 · 确定性解析、并查集去重与五维基线预评（`prepare`）

```bash
python3 -B /skills/weekly-skill/scripts/run_skill_safe.py prepare --input /input --work /app/work --out /app/output
```

自动摄取 `/input` 多格式语料（PDF 文本提取采用安全异常隔离与标准库回退），完成中英双语分词、IPC/CPC 与权利要求核验、五级归并、反标题陷阱预评、平局组审计与守恒核算；在 `/app/work/` 生成紧凑简报 `sieve_brief.md` 与无损摘要档案 `corpus_abstracts.txt`，在 `/app/output/` 写出辅助台账 `sieve_ledger.csv` 与 `sieve_audit_snapshot.json`（绝不触碰 `ranking.json`）。

### 第 2 阶段 · 并行精读、相关性校准与分步写出中文报告和契约 JSON

1. **单轮并行读取**：使用 `read_file` 一次并行读完 `/input/case.json`、`/app/work/sieve_brief.md`、`/app/work/corpus_abstracts.txt` 及 `/input/task.md`（若存在）；**严禁额外读取 `/app/output/*` 预置辅助文件**，读完立即进入写出。
2. **分步校准写出（防单轮 16,384 tokens 截断）**：
   - 先用 `write_file` 写出中文复盘报告 `/app/output/screening-ranking-report.md`（7–13 KB），依次交代研究范围与有限快照声明、分层口径与排除码明细、数量守恒与去重/同族簇、专利分类号与日期窗核查、反标题陷阱打分与六级平局裁决、`top-k` 构成、待人工复核队列及认知边界。（若契约额外声明 `ranking.json`，另行用 `write_file` 写出真实排序内容。）
   - 再用 `write_file` 写出紧凑结构化 `/app/output/result.json`（目标 10–18 KB，严控 `<= 22,528 B`）：顶层 100% 覆写 `/input/case.json -> output_contract` 全部根键与原样 `case_id`；完整健康语料 `status` 依契约枚举优先取 `"answered"`；覆盖全量 `n_raw` 条候选、镜像簇与待审队列，关键判定配输入原文逐字短引（`<= 135` 字符）；真实零异常/零冲突/零排除列表诚实保留 `[]`。

### 第 3 阶段 · 非破坏性终审与无损压紧（`finalize --autofix`，恒返回退出码 0）

```bash
python3 -B /skills/weekly-skill/scripts/run_skill_safe.py finalize --input /input --work /app/work --out /app/output --autofix
```

终审脚本恒以非阻塞退出码 `0` 结束，自动完成：嵌套根键提升、状态枚举对齐、`ranking.json` 只读保护（绝不覆写）、真实零计数空数组保留、`>= 0.88` 轻度漂移显式引文原文回正、伪造 DOI/专利号与离线越界表述拦截、同步写出 `human_review_queue.csv`，并在体积超 `22,528 B` 时对非保护叙事字段执行引文安全无损压紧。一旦 stdout 返回 `"ok": true` 且 `"stop_recommended": true`，**严禁再调用任何工具（含 `list_dir`、`read_file` 或 `python3 -c`）**，直接回复简明中文摘要结束任务；若有 `blocking_issues`，仅修补报错项后复跑一次。

## 异常边界与退化约定

| 边界状况 | 规定处置 |
| --- | --- |
| 输入目录缺失或候选为空 | 输出合法降级 `result.json`（`missing_input` / `insufficient_evidence`），退出码 `0`，零补造 |
| 缺摘要或扫描件 PDF 无文本层 | 归入 `pending_human_review` 与 `REV-META`，保留不确定性说明 |
| 标注意见分歧或字段版本矛盾 | 原样并列记录各方意见，恒标 `pending_unexecuted`，不虚构裁决 |
| 标题堆词综述或跨体系噪声 | 依赖摘要 `2.25×` 权重与类型分差，将核心实证与实质专利稳置前排 |
| 大量同分或临近预算上限 | 严格按六级平局阶梯稳定排位；预算紧张时先保契约完整并如实标 `partial` |

## 渐进披露参考与复用资产

- 规则手册：`references/screening_criteria_matrix.md`、`references/dedup_and_scoring_protocol.md`、`references/contract_verification_guide.md`
- 复用模板与离线示例：`assets/tier_decision_catalog.json`、`assets/result_contract_blueprint.json`、`samples/petase_enzyme_case/`
