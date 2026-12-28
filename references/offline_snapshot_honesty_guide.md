# 离线有限快照与证据诚实操作指南

## 1. 唯一事实源与禁止事项

PrismScreenRank Studio 的所有判断仅来自运行时 `/input` 目录中实际存在的文件。技能自带的 `references/`、`assets/` 与 `samples/` 是离线复用、团队培训与自查材料，**不是**当前任务的事实输入。

禁止在报告、`result.json` 或最终回复中出现以下越界主张（肯定句式会被终审拦截或中性化）：
- 宣称已经实时连接或查询了 PubMed、Scopus、Web of Science、Crossref、USPTO 等在线数据库；
- 宣称“全球召回已确认”“覆盖全网文献”或给出非 null 的 `global_recall`；
- 宣称人工专家已完成复核、批准或仲裁了分歧；
- 写入本地快照中不存在的 DOI 或专利公开号。

推荐的规范表述（否定式安全句式）：
> “本结论仅基于 `/input` 本地有限快照得出，不主张实时联网检索、全球文献召回率或已完成人工专家复核批准；分歧与缺摘要条目均标记 `pending_unexecuted`。”

## 2. 逐字引文规范

- 显式引文键（如 `quote`）的长度超过 12 字符时，必须是 `/input` 某个文件原文的精确子串（含原始标点、连字符和化学式写法）。
- 不要把个人总结写进 `quote`；个人总结放入 `reason_zh`、`reason` 或 `rationale_zh`。终审脚本只检查显式引文键，不会把中文分析误当引文。
- 若模型引文存在轻微空格或破折号漂移（相似度 ≥ 0.88），终审会吸附回原文；若完全无法在快照中定位，在 `--autofix` 模式下会替换为该记录摘要或标题的原文逐字段落。

## 3. 最小说明性示例（以下均为虚构示意数据，非真实评测记录）

假设某说明性目录包含如下片段（示意）：

```json
{
  "case_id": "DEMO-H1",
  "research_question": "示例：某薄膜材料在特定温度区间的稳定性（示意）",
  "output_contract": {"case_id": "原样保留 case_id", "status": "answered|partial", "ranked_candidates": "候选数组", "evidence": "证据数组"}
}
```

调用方式（示意路径请替换为本地测试目录）：按 `SKILL.md` 第 1 步执行 `analyze` 生成简报，写入报告与 `result.json` 后运行 `audit --autofix`。示意终审输出节选如下（数字仅为演示）：

```json
{
  "ok": true,
  "stop_recommended": true,
  "blocking_issues": [],
  "metrics": {"status": "answered", "quotes_verified": 6, "result_json_bytes": 10932}
}
```

## 4. 变更记录写法建议

`change_records` 建议写 3–6 条简短中文说明，每条聚焦一类可核验变更：例如“将镜像条目 `M-1` 归并至正式发表记录 `P-1`”“将含 `opinion_a`/`opinion_b` 的条目转入待人工复核并赋 `REV-CONFLICT`”“为排除项补齐 `EX-TIME` 赋码与超窗年份依据”。避免在变更记录中堆砌长篇段落。

<!-- workflow notes 20261228092411 -->
