# 契约同步、终审行为与离线自检指南

## 1. 根键与嵌套字段原则

终审脚本从 `/app/work/workbench_index.json` 读取本次运行时解析出的 `output_contract`，因此无论输入契约属于哪一种结构命名，都以**当前输入契约的根键集合**为准。除 `output_contract` 要求的根键外，`result.json` 还包含 `sources` 与 `change_records`。

`--autofix` 模式执行的具体动作（非 `--autofix` 模式仅严格检查不覆写）：
1. 从嵌套字典中提升遗漏的契约根键，填充 `case_id` 并对齐 `status` 枚举；
2. 从确定性预分析结果重建或修复 `screening`、`candidates`、`ranked_candidates`、`ranking.ordered`（剔除混入的镜像、序号连续、`in_top_k` 与 `cutoff_k` 一致）、`coverage` 计数与归并簇清单；
3. **保留模型撰写的合格中文 `reason_zh` / `rationale_zh`**（长度达标且不含未载明标识的条目原样保留），仅在缺失时补入引用摘要指标与赋码的详细理由；
4. 对显式 `quote` 字段执行逐字核验与吸附，为 `evidence` / `evidence_anchors` 提供足量原文子串；
5. 在 `result.json` 字符串和报告文件中清理快照未载明的 DOI/专利号，把未加否定的违规表述改为带“不主张”否定的中性句式；
6. 若报告缺失或少于 450 字符，结合预分析结果补齐结构化六节复盘报告；
7. 按紧凑 JSON（无多余空白）写盘，若紧凑体积超过 20,350 字节则按句末边界裁剪非保护长文本（不截断 `quote`、ID、层级、代码与标识字段，不留省略号）。

## 2. 守恒与待审字段速查

- `coverage`（或 `relevance_rubric_and_tiebreak.conservation`）中：`n_raw` 为原始文件解析出的全部候选数；`n_merged` 为 `merged_duplicate` 数；`n_canonical = n_raw - n_merged`；`n_core + n_secondary + n_pending + n_excluded = n_canonical`。
- `human_review_status` 对待审条目恒为 `pending_unexecuted`；非待审条目不需要待审状态（若出现则为 `not_required`）。
- `global_recall` 恒为 `null`（JSON `null`），表示不声称全球召回。

## 3. 内置自检覆盖范围（T01–T12）

本包自检套件在临时目录中生成独立合成夹具，不在工作目录留痕，覆盖：
- T01：正式文献 + 专利族 + 预印本 + BibTeX 重复 + 中文查询 + 分歧夹具全流程守恒；
- T02–T04：嵌套根键提升、`success` 到 `answered` 状态对齐、零计数诚实空数组保留；
- T05–T08（非 autofix 严格模式）：空核心键拦截、漏报候选记录拦截、伪造外部 DOI/专利号拦截、幻觉引文拦截；
- T09–T11：漂移引文自动吸附且不改中文点评、离线诚实否定感知守卫、超大 `result.json` 保引文句界压缩；
- T12：正常/空/缺失输入三态冒烟与实证优先于综述的确定性顺序。

在开发环境中可用 `python3 -B /skills/weekly-skill/scripts/run_skill_safe.py --selftest` 执行该套件（这是说明性命令写法，正式作答时按 `SKILL.md` 第 1 步和第 5 步的两条命令运行即可）。

<!-- workflow notes 20261228092411 -->
