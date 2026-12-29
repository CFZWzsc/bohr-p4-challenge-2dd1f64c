# 多格式净化摄取、五级去重聚类与确定性排序规范

> 对应实现模块：`scripts/litscreen_core/source_harvester.py`、`scripts/litscreen_core/identity_merger.py`、`scripts/litscreen_core/relevance_ranker.py`。

## 1. 多格式语料净化与零 RIS 残余约束

- 支持离线解析 JSON、JSONL、CSV、TSV、BibTeX（`.bib` 及内嵌 BibTeX 文本）、RIS（`.ris`/`.enw`/`.nbib` 及内嵌 `TY  - ... ER  -` 文本）、Markdown、TXT 与 PDF（`fitz`/`pypdf` 采用 `try/except ImportError` 安全包裹并具纯标准库降级）。
- 所有字段均经过 RIS 标签清洗器处理，剥离行首与行内 `TY  -`、`TI  -`、`AB  -`、`AU  -`、`PY  -`、`DO  -`、`ER  -` 标记，确保任何原始标签残余都不会污染题名、作者、摘要、短引或导出表格。
- 扫描件 PDF 若无法提取有效文本层，自动登记 `no_pdf_text_layer` 并转入 `pending_human_review`（`REV-META`），绝不编造摘要内容。

## 2. 五级确定性去重与规范主记录优选

采用路径压缩并查集按以下顺序构建等价研究簇，并记录所有主从字段差异（年份、DOI、公开号、期刊名、摘要完整度）：

1. **`D1_EXPLICIT_LINK`**：读取输入显式标注的 `duplicate_of`、`preprint_of`、`published_version_id`、`same_study_as`。
2. **`D2_EXACT_IDENTIFIER`**：规范化 DOI、PMID、PMCID、arXiv ID 或标准专利公开号完全一致。
3. **`D3_PATENT_FAMILY`**：相同 `family_id`/`docdb_family` 或相同规范化优先权号 `priority_number`，防止同族 `CN`/`WO`/`US`/`EP` 专利重复占榜。
4. **`D4_PREPRINT_PUBLISHED_MIRROR`**：至少一方为预印本（arXiv/bioRxiv/medRxiv/ChemRxiv/SSRN/Research Square），题名归一化 Dice 相似度 `>= 0.78` 且年份差 `<= 3`。
5. **`D5_FUZZY_TITLE_AUTHOR_YEAR`**：题名归一化 Dice 相似度 `>= 0.86` 且首作者姓氏或年份一致；**安全保护**：双方若存在互异的非预印本 DOI 或互异非同族专利号则禁止合并。

主记录选择遵循严格全序：非合成重复导出 > 非预印本正式发表版 > 证据类型等级（原创实证 > 专利 > 方法 > 综述 > 社论） > 有完整摘要且长度更长 > 元数据完整度更高 > 年份更新 > `record_id` 字典序升序。

## 3. 专利 IPC/CPC、权利要求与日期窗核验

- **IPC/CPC 校验**：按 `^[A-HY]\d{2}[A-Z](?:\d+/\d+)?$` 标准化去除空白并分离合法码与非法码，非法分类号记入 `invalid_ipc_cpc_codes` 与不确定性清单。
- **独立权利要求拆解**：按前序与 `(a)/(b)`、`comprising`、`wherein`、分号边界切分技术特征要素，纳入方法实证维度评估。
- **有效日期窗**：专利优先按有效优先权年份（无优先权日则按公开年份）核对课题时间窗，区分 `within_window`、`prior_to_window`、`after_window` 与 `date_missing`。

## 4. 反标题陷阱五维模型与六级平局阶梯

| 维度 | 满分 | 评分口径 |
| --- | --- | --- |
| `F1` 研究问题契合度 | 30 | 摘要/权利要求覆盖权重为标题的 `2.2` 倍，启用中英科学概念桥接；命中课题定量阈值加权 |
| `F2` 体系与分类匹配 | 20 | 核对目标对象/材料/人群与合法 IPC/CPC；命中排除体系或 `rather than`/`而非` 对照排除时压低至 `<= 3.0` |
| `F3` 实证与方法严谨度 | 20 | 检测样本量 `n=`、定量指标、统计检验、长期老化/循环数据、对照设计及权利要求特征要素数 |
| `F4` 文献类型权重 | 20 | 原创实证 `20` > 专利披露 `18` > 方法基准 `14` > 未审预印本 `10` > 缺元数据 `8` > 综述 `6` > 社论 `0` |
| `F5` 时间窗与元数据 | 10 | 符合时间窗 `6` 分（缺年份 `2` 分、超窗 `0` 分）+ 元数据五项完整度 `4` 分 |

独立排序严格按六级确定性阶梯执行：`tier_priority DESC → composite_score DESC → evidence_type_weight DESC → (F1+F2) DESC → year DESC → record_id ASC`，并在 `dedup_and_ranking_audit.json` 输出 `tie_groups` 与 `top_k_composition`。
