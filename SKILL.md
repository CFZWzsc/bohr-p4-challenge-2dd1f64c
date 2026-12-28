---
name: search-evidence-workflow
description: 离线文献与专利候选筛选排序
---

# 离线文献与专利候选筛选排序

## 任务定位与边界

本技能面向**离线本地文献/专利候选筛选**：把 `/input` 下真实存在的多格式导出（JSON、JSONL、CSV、TSV、BibTeX、RIS、Markdown、TXT、含文本层 PDF）解析为统一记录集，完成中英概念桥接、五维打分、以发表版本优先的多级去重与专利同族折叠，再输出中文筛选排序报告与结构化 `result.json`。

唯一事实来源是 `/input` 的实际文件内容。不声称进行实时在线库检索，不给出全局/世界级查全率，不声称已完成人工专家评审或批准；不编造 DOI、专利公开号或任何在 `/input` 中不存在的引文片段。

## 环境与分工

输入侧：`/input/case.json`（含 `output_contract`）、`/input/task.md`（含 `cutoff_k`），以及候选文献/专利导出文件。工作侧：`/app/work`。交付侧：`/app/output`。

- Python `analyze` 负责解析输入并产出摘要、`screening_brief.md`、`candidate_dossier.txt`、`screening_ledger.csv`、`dedup_and_ranking_audit.json`。
- Python `audit --autofix` 负责归一化契约结构、层级、重复指针、根键、状态、守恒计数、引文与体积。
- 智能体负责读取运行时文件与已生成的 brief/dossier，撰写中文报告与 `result.json`，提供中文 `reason_zh` 与证据引文。
- 智能体不阅读 `scripts/*.py`，不读取预设的 `assets/`、模板、样本等参考物，也不把 `/app/output` 下预生成的辅助表当作分析替代品。
- 文件读写只用 `read_file` 与 `write_file`；shell 仅用于下述两条规定命令，不做 `ls`/`dir`/`head`/`tail`/`cat`/管道/重定向/`python3 -c`/临时脚本。

## 阶段一：预分析

在 `/input` 上执行 analyze，随后打印 JSON 摘要与守恒计数，确认 brief、dossier、台账与审计 JSON 均已生成：

```bash
python3 -B /skills/weekly-skill/scripts/run_skill__m9723a2.py analyze --input /input --work /app/work --out /app/output
```

## 阶段二：并行精读

一次性并行读取运行时文件：`/input/case.json`、`/input/task.md`，以及生成的 `/app/work/screening_brief.md`、`/app/work/candidate_dossier.txt`。单轮完成，缺失文件跳过，不做目录探查。`cutoff_k` 取 `task.md` 的设定，其次取 `case.json` 的 `top_k`。

## 阶段三：撰写中文报告

写出 `/app/output/screening-ranking-report.md`（建议 7–14 KB），覆盖六个必备章节：研究问题与评分口径、多级去重与同族折叠、五维打分与排序、标题陷阱与排除编码、待人工复核队列、覆盖度与守恒核对。文中引用必须逐字取自对应的 `/input` 文件，并明确写出 `pending_unexecuted` 与 `global_recall=null`。

## 阶段四：撰写 result.json

写出 `/app/output/result.json`，补齐 `output_contract` 的全部根键，按 `candidates`/`screening`/`ranking`/`coverage` 组织（或采用 `ranked_candidates` 变体），保持紧凑 JSON：建议小于 19,000 字节，绝对不得超过 22528 UTF-8 字节。

```json
{
  "case_id": "DEMO-X1",
  "status": "answered",
  "sources": ["/input/case.json", "/input/task.md"],
  "change_records": ["……中文变更记录，3–6 条……"],
  "relevance_rubric_and_tiebreak": {
    "research_question": "……",
    "weights": { "F1": 0.3, "F2": 0.25, "F3": 0.2, "F4": 0.15, "F5": 0.1 },
    "tie_break_ladder": ["……", "……"],
    "conservation": { "n_raw": 0, "n_canonical": 0, "n_merged": 0 }
  },
  "ranked_candidates": [
    {
      "rank": 1, "record_id": "ITEM-A1", "cluster_id": "C-01", "title": "……",
      "year": 2021, "identifier": "……", "relevance_level": "directly_relevant",
      "screening_tier": "retain_core_evidence", "evidence_type": "abstract",
      "scores": { "F1": 5, "F2": 4, "F3": 4, "F4": 3, "F5": 5 },
      "composite_score": 4.35, "decision_codes": [], "title_trap_flag": false,
      "source_file": "……", "reason_zh": "……40–120 汉字……"
    }
  ],
  "dedup_and_preprint_clusters": [
    {
      "cluster_id": "C-01", "canonical_record_id": "ITEM-A1", "canonical_identifier": "……",
      "source_dbs": ["……"],
      "mirrors": [
        { "mirror_record_id": "ITEM-B2", "merge_tier": 2, "is_preprint": true,
          "merge_evidence": "……", "field_conflicts": [] }
      ]
    }
  ],
  "title_trap_and_exclusion_audit": [
    { "record_id": "ITEM-B2", "screening_tier": "exclude_out_of_scope",
      "title_trap_flag": true, "decision_codes": ["EX-SYS"], "reason_zh": "……" }
  ],
  "human_review_queue": [],
  "evidence": [ { "record_id": "ITEM-A1", "source": "/input/…", "quote": "……" } ],
  "uncertainties": [],
  "report": "screening-ranking-report.md"
}
```

候选变体契约可使用 `dedup_and_family_clusters` 与 `screening_rubric_and_tiebreak` 作为对应键名；`candidates`/`screening` 变体则保留 `record_id`、`decision`、`abstract_evidence`、`reason_zh` 等字段，`coverage` 中固定 `screened_all_raw=true`、`silent_drops=0`、`global_recall=null`。

## 阶段五：契约审计

执行审计并自动修复，随后同步层级、重复指针、根键、状态与守恒计数，保留 `reason_zh` 原文：

```bash
python3 -B /skills/weekly-skill/scripts/run_skill__m9723a2.py audit --input /input --work /app/work --out /app/output --autofix
```

审计返回体示例（`ok` 与 `stop_recommended` 均为布尔字面量）：

```json
{
  "ok": true,
  "stop_recommended": true,
  "blocking_issues": [],
  "metrics": {
    "case_id": "DEMO-X1",
    "status": "answered",
    "records_accounted": 2,
    "records_total": 2,
    "result_json_bytes": 11840
  }
}
```

## 阶段六：停止或定向修复

一旦返回 `ok=true` 且 `stop_recommended=true`、`blocking_issues` 为空，立即停止：不再读取、不再改写、不再重跑。若出现阻塞项（`"ok": false`），只修复一次并重跑审计一次，审计总次数上限为 2。全流程目标 5–7 轮工具调用。

## 阈值、枚举与守恒

- `relevance_level`：`directly_relevant` | `indirectly_relevant` | `not_relevant` | `undetermined_needs_review` | `not_applicable_duplicate`。
- `screening_tier` 优先级：`retain_core_evidence`=4 > `retain_secondary_context`=3 > `pending_human_review`=2 > `exclude_out_of_scope`=1 > `merged_duplicate`=0；次级背景低于任何核心证据但高于待复核与排除。
- `decision`：`include` | `keep` | `pending` | `exclude`。
- 排除/合并编码：`EX-DUP`、`EX-TYPE`、`EX-SYS`、`EX-METH`、`EX-TIME`、`EX-SCOPE`；待复核编码：`REV-CONFLICT`、`REV-META`、`REV-BORDERLINE`。
- `human_review_status` 固定为 `"pending_unexecuted"`；`global_recall` 恒为 `null`。
- 守恒：`N_raw = N_canonical + N_merged`，`N_canonical = N_core + N_secondary + N_pending + N_excluded`；原始 `N_raw` 全部有归属，零静默丢弃。
- 规范化记录为发表版本优先、摘要最完整者，`duplicate_of` 留空或省略；镜像必须指向真实存在的规范化 `record_id`。预印本、重复 DOI/PMID/公开号导出、DOCDB 同族一律折叠。
- `ranking.ordered` 排除 `merged_duplicate` 镜像，从 1 连续编号；`in_top_k` 即 `rank <= cutoff_k`。
- 每一条排除或待复核都必须同时给出匹配编码与中文理由；`reason_zh` 40–120 汉字；`evidence` 6–8 条；`change_records` 3–6 条。

## 判读要点与陷阱处理

中英问题桥接时，把中文需求映射到英文体系/方法/法拉第效率/电导率等指标；出现诸如 `>80%` 的显式效率阈值时，可优先保留原创实证核心证据。

标题陷阱需比对句式结构，如 rather than / instead of 所标示的对照关系，命中即标 `EX-SYS` 并置 `title_trap_flag=true`。目标为电催化还原而文本落在非电催化的焊接、蠕变、航天力学且无相关指标时，判 `EX-SCOPE`。

冲突样本与空摘要记录一律路由至 `pending_human_review`：冲突属于测试夹具而非真值，绝不替人工定论。

若任务未要求候选处理而只需规则诊断，则按规则诊断模式作答，不伪造正式排序。

## 交付与收尾

交付物固定为 `/app/output/screening-ranking-report.md` 与 `/app/output/result.json`，其中 `report` 字段指向 `"screening-ranking-report.md"`。当审计返回 `ok=true`、`stop_recommended=true` 且 `blocking_issues` 为空时停止全部工具调用，并输出简短中文总结：报告已生成、原始/规范化/合并计数、核心/次级/待复核/排除计数、进入 top-k 的推荐记录，以及本次结论仅基于离线有限快照的边界说明。
