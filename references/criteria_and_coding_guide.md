# 相关性定级、五层筛选体系、次级文献上限与排因编码指南

> 本指南供科研人员离线复核与跨课题复用，正式运行时无需占用智能体上下文窗口。

## 1. 五档相关性标签定义

| 枚举代码 | 中文含义 | 适用判定准则 |
| --- | --- | --- |
| `directly_relevant` | 直接相关 | 研究问题、核心研究对象/材料体系、实证或专利披露方法及限定时间窗全面契合 |
| `indirectly_relevant` | 间接相关 | 主题具参考意义，但属综述/评述、未审独立预印本或相邻体系方法迁移 |
| `not_relevant` | 不相关 | 研究对象、文献类型、时间窗或应用工况实质偏离核心研究问题 |
| `undetermined_needs_review` | 待定（信息不足或分歧） | 存在输入审稿意见分歧夹具、空摘要/无 PDF 文本层或处于边界阈值无法客观裁断 |
| `not_applicable_duplicate` | 不适用（已归并镜像） | 已被折叠归并至唯一规范主记录的重复导出、预印本镜像或同族专利从属件 |

## 2. 五层处置队列与优先级顺序

1. **`retain_core_evidence`（优先级 4）**：直接相关的同行评审原创实证论文、具备明确技术特征的专利披露及核心实测基准。
2. **`retain_secondary_context`（优先级 3）**：主题相关的系统/叙述综述、方法背景与未审预印本。
3. **`pending_human_review`（优先级 2）**：输入显式分歧夹具、缺失摘要或无 PDF 文本层条目、边界存疑记录，固定标记 `human_review_status: "pending_unexecuted"`。
4. **`exclude_out_of_scope`（优先级 1）**：明确违反纳排条件的社论评论、错配体系、超窗文献或无关工况噪声。
5. **`merged_duplicate`（优先级 0）**：重复导出、预印本镜像及 DOCDB 同族专利成员，仅在归并簇与总台账中留痕，不进入独立排序 `ranking.ordered`。

## 3. 次级文献硬上限规则（防综述与预印本越级）

- **综述/评述硬天花板**：任何综述、进展报告、视角评述或无新实验数据的汇总文章，最高仅可评定为 `retain_secondary_context`，绝对不得进入 `retain_core_evidence`；其五维综合分受双重封顶约束：既不超过 `70.0`，也严格低于当前快照中核心实证记录最低分至少 `4.0` 分。
- **未审独立预印本上限**：未检出正式发表对应版本的独立预印本综合分封顶 `<= 76.0`，并在理由与不确定性清单中如实注明尚未经同行评审。

## 4. 机器可读排因与待审码（PRISMA 对齐，台账零空白格）

| 代码 | 适用层级 | 语义说明 |
| --- | --- | --- |
| `EX-DUP` | `merged_duplicate` | 重复导出、预印本镜像或 DOCDB 简单同族专利成员已归并 |
| `EX-TYPE` | `exclude_out_of_scope` | 社论、新闻评论、勘误、政策随笔等非实质研究 |
| `EX-SYS` | `exclude_out_of_scope` | 材料体系、研究物种、器件架构或对照人群错配（含 `rather than`/`而非` 对照排除） |
| `EX-METH` | `exclude_out_of_scope` | 实验方案或研究设计不符合课题方法学要求 |
| `EX-TIME` | `exclude_out_of_scope` | 发表年份或有效优先权年份超出课题时间窗 |
| `EX-SCOPE` | `exclude_out_of_scope` | 应用工况偏离或仅标题词面偶发重合、摘要实质无关 |
| `REV-CONFLICT` | `pending_human_review` | 输入文件含显式标注的评审/筛选分歧意见夹具 |
| `REV-META` | `pending_human_review` | 缺失摘要、扫描件 PDF 无文本层或核心标识空白 |
| `REV-BORDERLINE` | `pending_human_review` | 综合分处于边界区间或关键指标未明示，需人工确认 |

## 5. 全量数量守恒闭合条件

每次筛选必须在主结果 JSON 与辅助 CSV/JSON 账本中同时验证以下两条闭合等式（`silent_drops = 0`）：
- `N_raw == N_canonical + N_merged`
- `N_canonical == N_core + N_secondary + N_pending + N_excluded`
