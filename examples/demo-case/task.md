# 演示案例任务书（虚构合成微数据，仅用于离线接口与自检验证）

## 筛选主题与参数
- 研究主题：2020–2025 年间 NASICON 型固态钠离子电池电解质的晶界改性与室温离子电导率提升策略（`> 1.5 mS cm-1` 与枝晶抑制）。
- 截断参数：`cutoff_k: 5`。

## 核验要点
1. 对快照内全部 14 条原始候选记录逐条定级、赋码并验证 `N_raw = N_canonical + N_merged` 精确守恒；
2. 正确解析 JSON、RIS 格式文本、BibTeX 与专利 CSV，确保零 `TY  -` / `ER  -` RIS 残余；
3. 折叠预印本镜像、RIS/BibTeX 精确 DOI 重复导出及 DOCDB 同族专利；
4. 严格执行次级文献上限：关键词密集的综述必须排在核心原创实证与实质专利之后；
5. 识别 `rather than` 锂电 LLZO 体系对照陷阱并赋 `EX-SYS`，将分歧夹具与缺摘要记录转入 `pending_human_review`（`pending_unexecuted`）。
