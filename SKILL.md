---
name: scholar-sieve-ranker
description: 面向离线科研论文与技术专利候选集合，执行多格式净化摄取、正式版优先五级去重归并、中英概念桥接反标题陷阱五维评分、次级综述硬封顶、分歧与缺项人工待审分流及动态契约原子终审，输出中文筛选复盘报告与紧凑结构化 JSON。适用于文献相关性判定、噪声剔除、预印本与同族折叠及可复算排序场景。
---

# ScholarSieveRanker 科研文献与专利筛选排序引擎

## 适用边界与离线事实红线

- **触发条件**：输入给出明确研究问题（可含时间窗、纳排条款、定量阈值或截断数）与本地候选文献/专利文件，要求逐条定级、去重归并、赋排因码并输出可复算优先级榜单。
- **纯诊断模式**：若仅询问筛选口径或排序规则缺陷，只基于快照证据输出规则审计与风险清单，不出具正式榜单。
- **不适用范围**：不执行在线文献库实时检索、系统综述全文荟萃合并或虚构外部查全统计。
- **离线约束**：所有结论严格受限于 `/input` 可读内容；禁止主张实时联网查库、全球召回率（`global_recall` 恒置 `null`）或专家已完成人工审批，禁止杜撰快照外 DOI、专利号及逐字引文。

## 多格式语料净化与 Schema 别名映射

离线解析 JSON、JSONL/NDJSON、CSV/TSV（含专利表与分歧表）、BibTeX、RIS（`.ris`/`.enw`/`.nbib` 及内嵌 `TY  - ... ER  -`）、Markdown/TXT/RST 与 PDF（`fitz`/`pypdf` 以 `try/except ImportError` 隔离，无文本层扫描件记 `no_pdf_text_layer` 转待审）。全字段经 RIS 净化器剥离 `TY  -`/`TI  -`/`AB  -`/`AU  -`/`PY  -`/`DO  -`/`ER  -` 残余；布尔解析器防 CSV `"false"`/`"0"` 误判为真；纯文本辅助文件（`rubric`/`criteria`/`notes`/`queries`）自动跳过。

| 输入类别 | 兼容键名与结构别名 | 标准化解析约定 |
| --- | --- | --- |
| 任务配置 | `case.json`/`input.json`；问题键 `research_question`/`question`/`query`/`task`/`task_instruction`/`topic`/`prompt` | 提取定量阈值线索（如 `>1.5 mS cm-1`），无问题键时回退读取 `task.md` |
| 时间与截断 | `timeframe`/`date_window`/`year_range`/`year_window`（字符串、双元素数组或 `start_year`/`end_year`/`from`/`to` 字典）；`top_k`/`cutoff_k` | 支持闭区间与单侧窗（`>=YYYY`/`<=YYYY`）；专利优先采用有效优先权年 |
| 检索词与口径 | `keywords`/`target_terms`/`query_terms`/`search_terms`/`inclusion_terms`；`inclusion_criteria`/`include_rules`/`criteria`；`exclusion_criteria`/`exclude_rules` | 启用中英科学术语桥接，动态提取领域排他词组与纯计算方法排他规则 |
| 契约与状态 | `output_contract`（对象字典或键名列表）；`status` 字典 `enum`、列表或竖线串（`"answered\|partial"`）；路径 `{type:"path",value:...}` | 唯一输出权威；正常可解快照优先取 `"answered"`，绝不默认标 `"partial"` |
| 候选与分歧 | 候选容器 `candidates`/`records`/`papers`/`articles`/`documents`/`patents`/`items`/`entries`/`exports`/`hits`/`results`/`duplicate_exports`；分歧容器 `conflicting_opinions`/`reviewer_opinions`/`reviewer_conflicts`/`reviewer_disagreements`/`opinion_fixtures`/`adjudication_fixtures` 及 CSV 分歧表 | 兼容单对象根节点；分歧夹具作为待裁定输入，绝不视为预设标准答案 |
| 单条字段 | ID `record_id`/`paper_id`/`doc_id`/`candidate_id`/`id`；题名 `title`/`article_title`/`paper_title`；作者字符串或 CSL-JSON 字典列表；摘要 `abstract`/`summary`/`excerpt`/`snippet`/`text`；专利 `publication_number`/`patent_number`、`family_id`/`docdb_family`、`priority_number`、`ipc_cpc`/`classification`、`independent_claim`/`claim_1`；参考标签 `gold_label`/`gold_relevance`/`gold_tier`/`expected_tier`/`reference_label` | 缺显式分类列时从题名/摘要回退提取 IPC/CPC；权利要求按分号/`comprising`/`wherein`/`其特征在于` 拆解 |

## 相关性分级、五层队列、次级封顶与排因码

### 1. 五档相关性与五层行动优先级

- **五档相关性**：`directly_relevant`（直接相关）、`indirectly_relevant`（间接相关）、`not_relevant`（不相关）、`undetermined_needs_review`（待定_信息不足或分歧）、`not_applicable_duplicate`（不适用_已归并镜像）。
- **五层队列**：`retain_core_evidence`(4) > `retain_secondary_context`(3) > `pending_human_review`(2) > `exclude_out_of_scope`(1) > `merged_duplicate`(0)。

### 2. 反标题词面陷阱五维模型（0–100）与次级硬封顶

- **`F1` 问题契合（0–30）**：中英术语桥接下，摘要/权利要求权重为标题的 **`2.2` 倍**，达定量阈值加分。
- **`F2` 体系与分类（0–20）**：核验核心体系与合法 IPC/CPC；命中排除体系、动态领域排他词或摘要对照排除（`rather than`/`instead of`/`而非` 否定目标，如 `"rather than perovskite"`）时压低至 `<= 3.0` 并置 `title_trap_flag=true`；基线对照白名单保护 `"rather than PEDOT:PSS"` 不被误删。
- **`F3` 实证严谨度（0–20）**：评估样本量 `n=`、统计检验 `p<`/`±`、长期老化/循环、对照设计与权利要求要素数。
- **`F4` 文献类型（0–20）**：原创实证 `20` > 实质专利 `18` > 方法基准 `14` > 未审预印本 `10` > 缺元数据 `8` > 综述 `6` > 社论 `0`。
- **`F5` 时间窗与元数据（0–10）**：窗内 `6` 分（缺年 `2`、超窗 `0`）+ 五项元数据完整度 `4` 分。
- **次级硬封顶**：综述/评述最高仅入 `retain_secondary_context`，综合分封顶 `<= 70.0` 且严格低于核心最低分至少 `4.0` 分；独立未审预印本封顶 `<= 76.0`。触发封顶时须同报 `raw_score_sum`、`composite_score`、`ceiling_applied: true` 与 `ceiling_note`。

### 3. 九项结构化排因/待审码（台账零空白格）

- **排除/归并码**：`EX-DUP`（重复/预印本/DOCDB同族归并）、`EX-TYPE`（社论/新闻/勘误）、`EX-SYS`（体系/对象错配或对照排除）、`EX-METH`（方法不符，如仅纯计算模拟）、`EX-TIME`（超有效时间窗）、`EX-SCOPE`（工况或主题偏离）。
- **人工待审码**：`REV-CONFLICT`（输入分歧夹具）、`REV-META`（缺摘要或无 PDF 文本层）、`REV-BORDERLINE`（边界存疑），固定标 `human_review_status: "pending_unexecuted"`。

## 五级去重归并、专利核验、平局阶梯与数量守恒

- **数量守恒闭合**：严格满足 `N_raw = N_canonical + N_merged` 与 `N_canonical = N_core + N_secondary + N_pending + N_excluded`（`silent_drops = 0`），全量条目零静默遗漏。
- **并查集五级去重与防中心塌缩**：按 `D1_EXPLICIT_LINK` → `D2_EXACT_IDENTIFIER`（DOI/PMID/PMCID/arXiv/公开号）→ `D3_PATENT_FAMILY`（DOCDB 同族或优先权号）→ `D4_PREPRINT_PUBLISHED_MIRROR`（单最优匹配正式版，Dice `>= 0.78`、年份差 `<= 3`，异作者需 `>= 0.90`）→ `D5_FUZZY_TITLE_AUTHOR_YEAR`（Dice `>= 0.86` 且首作者或年份一致）归并。分量护栏严禁合并互异非预印本 DOI 或非同族专利号；主记录按非合成重复 > 正式发表 > 证据类型 > 国家专利优于 PCT `WO` > 正文完整度 > 年份 > `record_id` 确定并记录字段分歧。
- **专利核验**：按 `^[A-HY]\d{2}[A-Z](?:\d+/\d+)?$` 校验 IPC/CPC 并分离非法码；核查申请人、独立权利要求要素与有效日期窗。
- **六级平局与 `top-k` 审计**：独立榜单 `ranking.ordered` 仅含非镜像簇，按 `tier_priority↓ → composite_score↓ → F4↓ → (F1+F2)↓ → year↓ → record_id↑` 排序，输出 `tie_groups` 与 `top_k_composition`（`core_share_in_top_k`、`reviews_above_core_count`、`pending_zone_ratio`）；有参考真值时计算 `Precision@k`/`Recall@k`/`NDCG@k`，否则标 `not_provided_in_snapshot`。

## 四步闭环执行规程与防探针纪律（5–7 轮）

> **命令纪律**：Shell 仅运行第 1 步 `analyze` 与第 4 步 `audit --autofix`；严禁管道符、`cat`、`grep`、`python3 -c`、临时 `.py` 拼装脚本或读取 `scripts/*.py`；运行时不读 `references/`、`assets/`、`examples/` 以免混入演示数据。

### 第 1 步 · 离线净化摄取与基线评估（`analyze`）

```bash
python3 -B /skills/weekly-skill/scripts/run_skill_safe.py analyze --input /input --work /app/work --out /app/output
```

stdout 仅输出 `<= 2 KB` 紧凑 JSON；在 `/app/work/` 生成 `screening_brief.md`（含原样 `output_contract`、精确 `composite/raw (F1..F5)` 表、归并簇与词边界短引）与 `candidate_dossier.txt`（无损摘要与分歧原文）。正常非空快照只预写辅助台账而不预写 `result.json`；缺失或空快照直接写出合法退化 `result.json`。

### 第 2 步 · 单轮并行精读任务与简报（`read_file`）

同轮并行读取 `/input/case.json`（或 `/input/input.json`）、`/input/task.md`（若存在）、`/app/work/screening_brief.md` 与 `/app/work/candidate_dossier.txt`，随即进入第 3 步。

### 第 3 步 · 分两轮直出中文报告与契约 JSON（`write_file`）

> **直出铁律**：必须使用 `write_file` 分两轮依次落盘，防单轮 `16,384` tokens 截断；严禁脚本拼装 JSON。

1. **第 3a 轮 · `/app/output/screening-ranking-report.md`**（目标 `7–14 KB` 中文复盘报告）：
   - 交代研究问题、时间窗、纳排条款与离线有限快照范围；
   - 阐明五档相关性、五层队列、九项结构化代码及全量守恒与全部研究簇（含归并镜像与字段差异）；
   - 核验专利 IPC/CPC、申请人、权利要求要素与日期窗（若含专利）；
   - 剖析反标题陷阱五维得分、次级封顶算术、六级平局组与 `top_k` 构成；
   - 列出待人工复核队列（保留分歧原话与缺摘要项，`pending_unexecuted`）及认知局限。
2. **第 3b 轮 · `/app/output/result.json`**（目标 `<= 20,500 B`，硬限 `22,528 B`）：
   - **Byte-0 契约置顶**：最先放置 `case_id`、`status` 与 `output_contract` 全部根键；原样照抄简报精确 `composite_score`、`raw_score_sum`、`F1..F5`、`title_trap_flag`、`ceiling_applied`（禁止四舍五入或自造 `cap_applied`）。
   - **差异化理由与纯净短引**：逐条写出引用具体实测数据/方法的中文 `reason_zh`；显式引文字段（`quote`/`abstract_evidence`）严守词边界 `/input` 原文子串（`<= 135` 字符，严禁 `"..."`/`"…"` 截断省略号）。
   - **状态与空表**：有解快照按契约取 `"answered"`（或正向枚举），真实零异常数组保留 `[]`，路径键指向 `/app/output/` 实存文件名。

| 契约键族 | 顶层核心根键与子字段约定 |
| --- | --- |
| 键族 A（分表型） | `case_id`、`status`、`queries`、`candidates`（全量 `N_raw` 含 `duplicate_of`）、`screening`（`decision`/`screening_tier`/`relevance_level`/`codes`/`reason_zh`）、`ranking`（非镜像 `ordered` + `cutoff_k`/`tie_groups`/`top_k_composition`）、`coverage`（守恒等式与 `global_recall: null`）、`omissions`、`evidence`、`uncertainties`、`sources`、`change_records`、`report` |
| 键族 B（十三键型） | `case_id`、`status`、`screening_rubric_and_tiebreak`（兼容 `screening_rubric`/`relevance_rubric_and_tiebreak`）、`conservation_audit`、`ranked_candidates`（全量 `N_raw` 含 `independent_rank`/`facet_scores`/`decision_codes`/`reason_zh` 及封顶 `raw_score_sum`）、`dedup_and_family_clusters`（含单条簇）、`patent_and_datewindow_audit`、`human_review_queue`（`pending_unexecuted`）、`evidence_anchors`、`processing_errors`、`sources`、`uncertainties_and_limits`、`report_file` |

### 第 4 步 · 非破坏性终审、无损压紧与原子同步（`audit --autofix`）

```bash
python3 -B /skills/weekly-skill/scripts/run_skill_safe.py audit --input /input --work /app/work --out /app/output --autofix
```

终审器保留智能体中文 `reason_zh`，执行三层递归根键提升与 Byte-0 置顶、状态对齐、分值与守恒零漂移核对、显式引文回正（`>= 0.85`）、外部伪造 DOI/专利号拦截（放行通配前缀说明如 `10.5555/demo.*`）、否定感知离线红线核查及四级引文安全压紧（`<= 20,500 B`，引文零省略号），并由同一状态原子写出 `result.json`、`screening_ledger.csv`、`human_review_queue.csv` 与 `dedup_and_ranking_audit.json`。返回 `"ok": true` 且 `"stop_recommended": true` 时**立即停止工具调用**并输出中文总结；有 `blocking_issues` 时仅修补报错项复审一次。

## 异常与退化处置矩阵

| 异常或边界场景 | 规定处置与输出约定 |
| --- | --- |
| 输入目录缺失或空壳快照 | 退出码 `0`，输出合法 `result.json` 与退化说明，标 `missing_input`/`insufficient_evidence`，零编造 |
| 摘要缺失或 PDF 无文本层 | 路由至 `pending_human_review` + `REV-META`（`pending_unexecuted`），登记 `metadata_gaps` |
| 评审分歧意见或版本冲突 | 并列保留全部原始观点与字段差异，固定 `pending_unexecuted`，不代替专家裁决 |
| 高词面综述、对照排除或纯模拟 | `2.2×` 摘要权重 + 次级硬封顶 + `EX-SYS`/`EX-METH`，守住核心实证前列 |
| 60+ 记录大规模快照与同分组 | 并查集防中心塌缩 + 六级平局审计 + 四级压紧至 `<= 20,500 B` 且保留 100% `N_raw` |
| 预算保护（64 轮 / 900s / 16K） | 优先落盘 `result.json` 与中文报告，按实际进度诚实登记未覆盖范围 |

## 离线参考文档、资产模板与自检

- 参考手册：`references/criteria_and_coding_guide.md`、`references/merging_and_scoring_protocol.md`、`references/contract_sync_and_guards.md`。
- 资产与合成演示：`assets/decision_rubric.json`、`assets/contract_blueprint.json`、`examples/demo-case/`（虚构固态钠电微数据，非正式评测集）。
- 离线自检与演示命令：
  ```bash
  python3 -B /skills/weekly-skill/scripts/run_skill_safe.py --selftest
  python3 -B /skills/weekly-skill/scripts/run_skill_safe.py --case examples/demo-case/case.json --output /tmp/demo_result.json
  ```
