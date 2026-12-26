# 动态契约护栏、引文溯源与离线诚实边界规范

## 一、运行时 `output_contract` 唯一权威与 `ranking.json` 保护

1. 最终 `/app/output/result.json` 必须顶层覆写 `/input/case.json -> output_contract` 全部根键及原样 `case_id`。
2. **非破坏性根键提升**：第 3 步 `finalize --autofix` 若发现必填根键被误放入嵌套子字典，自动提升至顶层并记录 `autofix_actions`，绝不覆盖智能体已有判断。
3. **`ranking.json` 零覆盖保护**：若运行时契约要求 `/app/output/ranking.json`（或其他自定义路径文件），第 1 步预分析与第 3 步终审均**绝不覆写**该文件，仅执行只读健康检查。
4. **状态枚举对齐**：根据 `output_contract.status` 允许集合动态映射——完整健康语料优先 `"answered"`；目录缺失标 `"missing_input"`；零可解析记录标 `"insufficient_evidence"`；存在未解阻塞项标 `"partial"`。
5. **真实零计数空数组**：若快照确实不存在异常、冲突、重复或排除条目，对应数组键（如 `processing_errors`、`conflicts` 等）须诚实保留 `[]`。

## 二、显式逐字引文校验范围

- 终审器仅对显式引文字段（`quote`、`verbatim_quote`、`evidence_quote`、`source_quote`、`excerpt`、`text_quote`、`snippet_quote`）执行 `/input/*` 原文子串比对，不对中文理由字段（`rationale_zh`、`summary`、`reason_zh`）误报。
- 若因空白或标点形态出现轻微偏移且相似度 `>= 0.88`，`--autofix` 自动回正为输入原文逐字子串；凭空杜撰的引文将记入 `blocking_issues`。

## 三、零伪造标识符与否定感知离线红线

同时核查 `result.json` 与 Markdown 报告：
- **标识符白名单**：输出中出现的全部 DOI 与专利公开号必须真实存在于 `/input/*`，杜绝凭记忆外推。
- **三大越界拦截（否定感知）**：拦截“已实时检索在线库”“已达全球/全网召回”“人工专家已完成复核并批准”等失实表述；包含明确否定限定词（如“不主张”“未执行”“仅基于本地有限快照”“待人工复核”）的合规免责句零误杀。

## 四、`<= 22,528 B` 引文安全无损压紧

超限时先切换紧凑 JSON 序列化；若仍超 `22,528 B`，仅缩减非保护长叙事字段并引导查阅报告正文，全量保护 `quote`、`source`、`locator`、`record_id`、`doi`、`publication_number`、`path`、`case_id`、`status` 及所有数值分数。
