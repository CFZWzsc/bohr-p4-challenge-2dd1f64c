# 并查集五级去重、专利核验与反标题陷阱排序规程

## 一、并查集（Union-Find）五级归并逻辑

归并后的规范主记录按以下顺序选定：**正式同行评审实证论文 > 公开/授权主专利 > 方法基准/综述正式版 > 预印本 > 合成重复导出**；同级比较元数据完整度，再按 `record_id` 升序锁定。

1. **`L1_EXPLICIT_RELATION`**：输入记录自带 `duplicate_of`、`preprint_of`、`published_version_id` 或 `synthetic_duplicate_of` 显式指向。
2. **`L2_EXACT_IDENTIFIER`**：清洗末尾标点并小写化后的 DOI、PMID、arXiv 编号或专利公开号完全一致。
3. **`L3_PATENT_FAMILY`**：共享同一 `family_id`/`docdb_family` 或同一规范化优先权号 `priority_number`，防止同族 `CN`/`EP`/`US`/`WO` 重复占据前排。
4. **`L4_PREPRINT_MIRROR`**：双方恰有一方来自预印本源（arXiv/bioRxiv/medRxiv/ChemRxiv/SSRN/Research Square），双语题名 Dice 相似度 `>= 0.72` 且年份差 `<= 3`。
5. **`L5_TITLE_AUTHOR_NEAR`**：双语题名 Dice 相似度 `>= 0.85` 且首作者姓氏或年份相同（若双方均为非预印本且拥有互异 DOI，则禁止误并）。

## 二、专利与技术文献专项核查

- **分类号语法**：采用 `^[A-HY]\d{2}[A-Z](?:\s*\d+/\d+)?$` 校验 IPC/CPC 并去除内部空白，非法格式写入异常清单。
- **独立权利要求拆解**：按 `comprising`、`wherein`、分号与条款编号切分前序与限定技术特征，作为实质相关性依据。
- **双日期窗核对**：专利同步核查 `priority_date` 优先权年份与 `year` 公开年份；学术论文按发表年份核查目标时间窗。

## 三、双语分词与反标题词面陷阱五维评分（`0–100`）

针对中英文混合语料，同时抽取英文词元与中文二字连续切片，按五维合成确定性总分：

1. **`F1` 问题契合（`0–30`）**：摘要与独立权利要求权重为题名的 **`2.25` 倍**；题名高频重合但摘要匮乏或属综述时标记 `title_trap_flag = true`。
2. **`F2` 对象体系与分类契合（`0–20`）**：核验核心体系关键词与有效 IPC/CPC，命中排除对象特征时施加错配惩罚并赋 `EX-SYS`。
3. **`F3` 方法与定量严谨度（`0–20`）**：统计定量指标（`%`、`°C`、`h`、`Tm`、`n=`、`p` 值、`kcat/Km` 等）、对照实验及权利要求参数。
4. **`F4` 证据类型权重（`0–20`）**：原创实证 `20` > 专利披露 `18` > 方法基准 `14` > 缺元数据 `8` > 综述 `6` > 社论 `0`。
5. **`F5` 时间窗与元数据完整度（`0–10`）**：窗内 `6` 分 + 摘要/标识符/年份/作者完整度 `4` 分。

## 四、六级确定性平局阶梯与参考集指标

全量条目按固定六元组排序，跨次运行 100% 可复现：
`tier_priority DESC -> composite_score DESC -> evidence_type_weight DESC -> (F1 + F2) DESC -> year DESC -> record_id ASC`

所有综合分相同条目写入 `tie_groups` 并说明打破平局的层级。仅当输入显式提供冻结 `reference_set` 时核算 `coverage`、`Precision@k`、`Recall@k`、`NDCG@k` 与遗漏归因；否则诚实标为 `not_provided_in_snapshot`，严禁以候选集自充参考分母。
