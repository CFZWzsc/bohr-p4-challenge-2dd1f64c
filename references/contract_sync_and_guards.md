# 动态契约同步、智能体判断采纳与离线诚实终审协议

> 对应实现模块：`scripts/litscreen_core/delivery_gate.py` 与入口脚本 `scripts/run_skill_safe.py`。

## 1. 动态 `output_contract` 适配与双键族兼容

终审引擎以 `/input/case.json -> output_contract` 为唯一权威键表，完整覆盖全部声明根键及原样 `case_id`：
- **键族 A**：`candidates`、`screening`、`ranking`（含仅收录非镜像独立簇的 `ordered`）、`coverage`、`queries`、`omissions`、`evidence`、`uncertainties`、`change_records`、`report`。
- **键族 B（13 键族）**：`case_id`、`status`、`screening_rubric_and_tiebreak`、`conservation_audit`、`ranked_candidates`、`dedup_and_family_clusters`、`patent_and_datewindow_audit`、`human_review_queue`、`evidence_anchors`、`processing_errors`、`sources`、`uncertainties_and_limits`、`report_file`（同时兼容 `relevance_rubric_and_tiebreak`、`dedup_and_preprint_clusters`、`title_trap_and_exclusion_audit` 等变体键名）。
- **动态配置兼容**：同时兼容 `case.json` 与 `input.json`、`output_contract` 字典或键名列表、字典/数组/竖线分隔 `status` 枚举以及任意 `{"type":"path","value":...}` 路径型交付声明。
- **状态对齐纪律**：正常有解且无阻塞错误的快照优先取契约允许的正向枚举（`"answered"` / `"success"` / `"complete"`），绝不默认降格为 `"partial"`；仅当输入路径缺失、空快照无候选记录或存在未解除阻塞错误时，才诚实返回 `"missing_input"`、`"insufficient_evidence"` 或 `"partial"`。

## 2. 智能体判断无损采纳与非破坏性修复

通过 `audit --autofix` 或 `--agent-json <path>` 采纳智能体输出时遵循四项保护原则：
1. **保留实质推理**：完整保留智能体撰写的中文 `reason_zh`、`rationale_zh`、分析叙述与变更说明，并将其同步映射回统一导出状态，绝不用空壳模板覆盖。
2. **三层递归根键提升与 Byte-0 置顶**：若必填契约键被误放入 `analysis`、`results`、`deliverable`、`payload` 或任意三层以内嵌套对象，自动安全提升至顶层并重排顶层键序，确保 `case_id`、`status` 与全部 `output_contract` 键稳居 `result.json` 的 Byte-0 起始区，并记录 `autofix_actions`。
3. **零空白与零镜像泄露**：自动补全缺失记录、空白 `reason_zh` 或漏填的 `decision_codes`，剔除混入 `ranking.ordered` 的已归并镜像并重排 `rank` 与 `in_top_k`。
4. **统一单次原子导出**：同一份终审后的最终状态原子写入 `result.json`、`screening_ledger.csv`、`human_review_queue.csv` 与 `dedup_and_ranking_audit.json`，彻底消除主结果与辅助文件计数或理由不一致。

## 3. 逐字引文核验、零伪造标识与否定感知红线

- **显式引文吸附**：仅对 `quote`、`verbatim_quote`、`evidence_quote`、`source_quote`、`excerpt`、`abstract_evidence` 执行 `/input/*` 原文子串校验，不对分析性说明字段误报；轻度空白或标点漂移（相似度 `>= 0.85`）自动吸附回原文精确子串。
- **零外部伪造标识符**：扫描 `result.json` 与中文报告中出现的全部 DOI 与标准专利公开号，凡未在 `/input/*` 原文出现者一律报阻塞错误。
- **否定感知离线边界检查**：拦截未加否定限定的“实时联网检索”“全球召回率”“人工专家已完成审批”越界宣称；对带有“不主张”“未执行”“仅基于本地有限快照”“待人工复核”“`pending_unexecuted`”等明确否定限定的合规声明零误杀。

## 4. `<= 20,500 B` 引文安全无损压紧

优先采用紧凑 JSON 序列化；若仍超出 `20,500 B` 目标上限（硬上限 `22,528 B`），仅渐进裁剪冗长散文字段，**100% 保护** `case_id`、`status`、`record_id`、`quote`、`source`、`locator`、`doi`、`publication_number`、`screening_tier`、`decision_codes`、`composite_score` 与 `report_file` 完整无损，且所有显式逐字引文字段严守词边界纯净子串（零 `"..."`/`"…"` 截断省略号）。
