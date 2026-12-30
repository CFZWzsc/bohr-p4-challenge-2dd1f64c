# ScholarSieveRanker（R2 精炼版）：离线文献筛选、多级归并与可复算排序工作流

## 问题痛点与任务定位

面对来自多源文献库与专利系统的离线检索快照，直接依赖标题词频或人工粗略浏览往往引发五类系统性偏差：
1. **词面误导与对照反转**：部分综述、社论或异体系文章在题名中密集覆盖检索词，甚至在摘要里以“而非（rather than）”显式排除了目标体系，却在朴素排序中挤占前排；
2. **版本重复与专利族膨胀**：同一项成果的预印本与期刊正式发表稿、不同文献库导出的 BibTeX/RIS 重复件以及共享优先权的 DOCDB 同族专利未被统一折叠，导致前排配额失真；
3. **跨学科异构 Schema 解析脆弱**：实际快照中常混合 `input.json`/`case.json`、字典或单侧时间窗、列表型或字典型 `output_contract`、CSL-JSON 作者字典数组、CSV 布尔字符串 `"false"` 以及内嵌 RIS 标签文本，极易造成漏读或残余字符污染；
4. **边界分歧黑箱处理**：存在双人评审意见冲突、缺摘要或无文本层 PDF 的记录被主观拍板或静默丢弃；
5. **多产物口径割裂与超长截断**：主结果 JSON 与辅助 CSV/JSON 审计表分值或条数不一致，且大快照易突破字节上限或破坏逐字原文引文。

本作品聚焦**离线有限快照下的透明定级、全量数量守恒归并、反标题陷阱五维排序、人工待审分流与动态契约原子交付**，使科研人员能迅速锁定高质量原创实证与核心专利披露，同时每一条保留、待定、排除与归并判断均具备可回溯原文依据。

## 架构设计与关键方法

**ScholarSieveRanker**（`scholar-sieve-ranker` v2.1）完全基于 Python 标准库运行（对可选 `fitz`/`pypdf` 解析后端实施 `try/except ImportError` 安全隔离与 stderr 静默保护，内置纯标准库回退），通过统一入口 `scripts/run_skill_safe.py` 编排 `scripts/litscreen_core/` 下五个高内聚模块：

- **异构语料净化摄取（`source_harvester.py` + `schema_types.py`）**：统一支持 JSON/JSONL、CSV/TSV（自动分流专利表与评审分歧表）、BibTeX、RIS（含内嵌 RIS 块文本）、Markdown/TXT/RST 与 PDF；兼容 `case.json`/`input.json`、字典/数组/字符串时间窗、字典或列表型 `output_contract`、竖线状态枚举与 CSL-JSON 作者结构；内置 RIS 标签清除器、严格布尔解析器（杜绝 CSV `"false"` 误判）及纯文本辅助文档跳过护栏，并对专利执行 IPC/CPC 正则校验与中英文独立权利要求要素拆解。
- **防塌缩五级去重聚类（`identity_merger.py`）**：采用路径压缩并查集依次执行显式关联（D1）、精确 DOI/PMID/PMCID/arXiv/公开号（D2）、DOCDB 同族与优先权（D3）、预印本单一最优匹配（D4，含异作者高阈值保护）及归一化题名模糊归并（D5）；全连通分量护栏严禁跨正式 DOI 或跨非同族专利误并；主记录择优遵循“正式发表 > 国家授权件优于 PCT `WO` 件 > 正文完整度 > 年份新旧”全序，完整登记字段差异。
- **反标题陷阱五维排序与次级封顶（`relevance_ranker.py`）**：结合中英科学概念桥接分词与 `2.2×` 摘要/权利要求权重计算 `F1–F5` 五维得分；支持动态领域排他词组（`EX-SYS`）、纯计算模拟排他（`EX-METH`）以及基线白名单保护下的对照语句陷阱识别（保留 `"rather than PEDOT:PSS"`、拦截 `"rather than perovskite"`）；对综述施加双重次级硬封顶（`<= 70.0` 且严格低于核心最低分至少 `4.0` 分）并透明输出 `raw_score_sum`；独立榜单仅含非镜像簇，严格按六级平局阶梯排序并输出 `tie_groups` 与 `top_k_composition`。
- **非破坏性契约终审与原子交付（`delivery_gate.py`）**：支持 `analyze`、`audit --autofix`、`--case`、`--agent-json` 与 `--selftest` 模式。终审阶段完整保留智能体中文 `reason_zh`，执行三层递归根键提升与 **Byte-0 契约键置顶排序**、状态枚举对齐、显式引文逐字回正、快照外伪造标识符拦截（放行通配前缀说明）、否定感知离线红线核查以及四级引文安全压紧（严守 `<= 20,500 B` 且引文零 `"..."`/`"…"` 截断），最终由单一终审态原子同步落盘 `result.json`、`screening-ranking-report.md`、`screening_ledger.csv`、`human_review_queue.csv` 与 `dedup_and_ranking_audit.json`。
- **可复用配套资产**：随包附带三份渐进披露方法参考（`references/`）、两份机器可读规则与契约蓝图（`assets/`）以及一套虚构固态钠电 NASICON 多格式演示快照（`examples/demo-case/`）。

## 离线验证与实测表现

全部功能、兼容性与极端压力边界均在离线本地环境完成可复现核验（不虚构任何平台线上分数或排名）：

| 核验套件 | 覆盖场景与关键指标 | 离线实测结论 |
| --- | --- | --- |
| 内置 16 项对抗自检（`--selftest`） | 数量守恒、零 RIS 残余、预印本/DOCDB 归并、综述封顶算术、对照陷阱与 `PEDOT:PSS` 回归、60 条防塌缩与压紧、通配 DOI 放行、跨文件分值对齐、Byte-0 置顶/三层提升/列表契约/动态 `EX-SYS`&`EX-METH`/CSL 作者/国家专利优于 `WO` | `16/16` 全项通过，`pyflakes` 零告警 |
| 三态边界烟测（`smoke_three_state`） | 正常演示快照、缺失路径输入、空壳 `{}` 输入 | 三态均退出码 `0`，输出合法 JSON，缺失/空态诚实返回 `missing_input`/`insufficient_evidence` |
| 跨主题三套端到端回放 | 固态钠电 NASICON（14 条含 RIS/BibTeX/专利/分歧）、钙钛矿 SAM（13 条）、亚北极冻土甲烷（6 条） | 全量 `output_contract` 根键 100% 覆盖且居 Byte-0、`status="answered"`、`result.json <= 20.5 KB`、主结果与辅助台账零口径偏差 |
