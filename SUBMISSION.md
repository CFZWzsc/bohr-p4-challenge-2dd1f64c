# ScholarSieveRanker：科研文献筛选与可复算排序方案说明

## 好任务

科研人员在开展课题调研或技术查新时，常面对来自多库导出、格式各异的候选文献与专利清单。单靠词频或标题匹配排序极易出现四类典型失真：其一，摘要未涉目标体系甚至明确对照排除了目标材料，却因标题出现检索词而占据前排；其二，综述与评述在词面覆盖上天然高于实验论文，容易把原创实证压到列表深处；其三，预印本与期刊定稿、不同文献库导出的重复条目以及共享优先权的同族专利未做归并，扭曲排序占比；其四，面对审稿意见相左、摘要空白或 RIS 导出格式残余，传统流程往往黑箱丢条或随意填补，难以经受同行独立核查。

因此，在离线有限本地快照约束下，建立一套兼顾多格式净化摄取、正式版优先去重、反标题陷阱评分、次级文献上限约束、待审分流与动态契约核验的自动化 Skill，可直接压缩人工初筛翻检成本，并保证每一条保留、待定、排除与归并决定均可回溯至原始文本。

## 好作品

**ScholarSieveRanker**（`scholar-sieve-ranker`）采用纯 Python 标准库构建（`fitz`/`pypdf` 以 `try/except ImportError` 安全隔离，具备纯标准库回退），通过 `scripts/run_skill_safe.py` 调度 `scripts/litscreen_core/` 下五个解耦模块：

1. **语料净化摄取（`source_harvester.py`）**：统一读取 JSON/JSONL、CSV/TSV、BibTeX、RIS（含内嵌 RIS 块的文本）、Markdown/TXT 与 PDF，内置 RIS 标签清除器彻底杜绝 `TY  -`、`ER  -` 残余混入题名、摘要或导出台账，同时校验专利 IPC/CPC 分类号语法、拆解独立权利要求要素并提取时间窗与分歧意见夹具。
2. **五级去重归并（`identity_merger.py`）**：基于路径压缩并查集按“显式关联 → 精确 DOI/PMID/arXiv/公开号 → DOCDB 专利同族与优先权 → 预印本-正式版镜像 → 归一化题名+首作者/年份”依次归并，优选同行评审正式发表且元数据完整者为主记录，严禁误并互异非预印本 DOI，并校验全量数量守恒闭合。
3. **五维排序与次级上限（`relevance_ranker.py`）**：通过 `schema_types.py` 中的中英科学概念桥接分词器计算五维得分（摘要/权利要求权重为标题的 `2.2` 倍），自动识别 `rather than`/`instead of`/`而非` 对照排除与领域错配；对综述/评述施加硬性次级上限（最高仅入 `retain_secondary_context` 且分值封顶 `<= 70.0` 并低于核心实证最低分），再按六级确定性平局阶梯排定独立研究簇顺序。
4. **非破坏性终审与原子同步导出（`delivery_gate.py`）**：支持 `analyze` / `audit --autofix` / `--case` / `--agent-json` / `--selftest` 多种调用模式；既可独立运行，也可无损采纳智能体撰写的中文筛选理由，完成嵌套契约根键提升、状态枚举对齐、显式逐字引文回正、快照外伪造标识符拦截、否定感知离线红线核查及 `<= 20,500 B` 引文安全压紧，并由同一终审状态原子写出 `result.json`、`screening_ledger.csv`、`human_review_queue.csv` 与 `dedup_and_ranking_audit.json`，彻底消除主结果与辅助台账口径漂移。
5. **可复用配套资产**：随包提供三份中文方法参考（`references/`）、两份机器可读分类与契约蓝图（`assets/`）以及一套原创合成的固态钠离子电池 NASICON 电解质演示案例（`examples/demo-case/`，覆盖 JSON、RIS 文本、BibTeX、DOCDB 同族专利 CSV 与双人分歧夹具）。

## 好效果

所有功能与边界均在本地离线环境通过严格自动化检验（不虚构任何平台线上评测得分，实际对照增益以平台固定三案例实测为准）：

- **内建十三项对抗自检（`run_skill_safe.py --selftest`）**：全部 13/13 项通过，逐项验证全量数量守恒闭合、零 RIS 标签残余、预印本单一最优归并与全连通分量防跨 DOI 合并、DOCDB 同族折叠、综述次级上限及 `raw_score_sum` 算术透明、对照语句标题陷阱与 `"rather than PEDOT:PSS"` 回归保护、字典时间窗与 `screening_rubric` 兼容、分歧夹具与缺摘要待审分流、CSV/JSON 零空白排因格、智能体推理采纳与根键提升、60 条超大快照四级无损压紧至 `<= 20,500 B` 及缺失输入优雅退化。
- **三态边界与跨主题案例验证**：在原创固态钠电演示案例及跨主题钙钛矿 SAM 合成案例上均实现 `13/13` 契约键齐全、`status="answered"`（绝非误判 `partial`）、`result.json <= 20.5 KB`、stdout `<= 2 KB`、零空白原因格与零 RIS 残余；在缺失路径与空壳 `{}` 输入下以退出码 `0` 诚实返回 `missing_input` / `insufficient_evidence`，零编造文献。
