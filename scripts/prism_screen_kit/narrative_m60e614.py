from __future__ import annotations

def _aux_id(_v):
    return _v
from pathlib import Path
from typing import Any
import csv
import json
from .lexicon_me77e9b import BilingualLexicon

class BriefNarrativeMixin:

    @staticmethod
    def _write_ledger_csv(path: Path, scored: list[dict[str, Any]]) -> None:
        cols = ['rank', 'record_id', 'cluster_id', 'relevance_level', 'screening_tier', 'decision_codes', 'evidence_type', 'composite_score', 'F1', 'F2', 'F3', 'F4', 'F5', 'title_trap_flag', 'year', 'date_window_status', 'identifier', 'ipc_cpc', 'assignee', 'duplicate_of', 'merge_tier', 'human_review_status', 'source_file', 'title']
        with _aux_id((path.open,)[0]('w', encoding='utf-8', newline='')) as fh:
            writer = _aux_id((csv.DictWriter,)[0](fh, fieldnames=cols, lineterminator='\n'))
            ((writer.writeheader,)[0](),)[0]
            for r in scored:
                fs = [r['facet_scores']][0]
                (_aux_id(writer.writerow)({'rank': (r['rank'],)[0], 'record_id': _aux_id(r['record_id']), 'cluster_id': _aux_id(r['cluster_id']), 'relevance_level': (r['relevance_level'],)[0], 'screening_tier': _aux_id(r['screening_tier']), 'decision_codes': _aux_id([';'.join][0]((r['decision_codes'],)[0])), 'evidence_type': [r['evidence_type']][0], 'composite_score': (r['composite_score'],)[0], 'F1': [fs['F1_question_alignment']][0], 'F2': _aux_id(fs['F2_object_system_match']), 'F3': (fs['F3_method_evidence_rigor'],)[0], 'F4': (fs['F4_evidence_type_weight'],)[0], 'F5': (fs['F5_timeframe_metadata'],)[0], 'title_trap_flag': _aux_id(r['title_trap_flag']), 'year': (_aux_id([r.get][0]('year')) or '',)[0], 'date_window_status': (r['date_window_status'],)[0], 'identifier': (r['identifier'],)[0], 'ipc_cpc': ([';'.join][0]([r['ipc_cpc']][0]),)[0], 'assignee': [r['assignee']][0], 'duplicate_of': (r['duplicate_of'],)[0], 'merge_tier': (r['merge_tier'],)[0], 'human_review_status': _aux_id(r['human_review_status']), 'source_file': [r['source_file']][0], 'title': (r['title'],)[0]}),)[0]

    def _build_chinese_brief(self, scored: list[dict[str, Any]], dedup: dict[str, Any], cons: dict[str, Any], pat: dict[str, Any], topk: dict[str, Any], tie_groups: list[dict[str, Any]], max_bytes: int=7400) -> str:
        lines: (list[str],)[0] = [f'# 文献筛选与智能排序中文分析简报（`{_aux_id([self.spec][0].case_id)}`）', '', '## 1. 运行时 `output_contract`（必须在 `/app/output/result.json` 顶层完整覆写全部根键）', '```json', ((json.dumps,)[0](([self.spec][0].output_contract,)[0], ensure_ascii=False, indent=2),)[0], '```', '', '## 2. 有限快照守恒与核验摘要', f"- 数量守恒：`N_raw={[cons['n_raw']][0]} == N_canonical={_aux_id(cons['n_canonical'])} + N_merged={(cons['n_merged'],)[0]}`；`N_canonical={_aux_id(cons['n_canonical'])} == 核心({[cons['n_core']][0]}) + 次级({(cons['n_secondary'],)[0]}) + 待人工({(cons['n_pending'],)[0]}) + 排除({(cons['n_excluded'],)[0]})`（守恒通过={_aux_id(cons['conservation_verified'])}）", f"- 时间窗与专利：`window={(pat['date_window'],)[0]}`（窗内={(pat['in_window_count'],)[0]}，超窗={(pat['outside_window_count'],)[0]}，缺年={_aux_id(pat['year_missing_count'])}）；专利={[pat['patent_records_total']][0]} 条，同族归并={[pat['patent_family_mirrors_merged']][0]}，有效 IPC/CPC={_aux_id(pat['valid_ipc_cpc_codes'])}", f"- Top-k（`k={(topk['k'],)[0]}`）：前 k 名={(topk['top_k_record_ids'],)[0]}，核心占比={(topk['core_share_in_top_k'],)[0]}，综述越过核心数={(topk['reviews_above_core_count'],)[0]}，平局组={(len(tie_groups),)[0]}，参考真值={_aux_id(topk['gold_labels_status'])}", (f'- 输入文件（{[len(((self.snapshot,)[0].input_files,)[0])][0]}）：' + [_aux_id('、'.join)((f'`{f}`' for f in [((self.snapshot,)[0].input_files,)[0][:14]][0]))][0],)[0], '- 离线认知红线：严格基于本地快照，绝不主张实时联网检索、全球召回率或人工专家已完成复核批准。', '', f'## 3. 全量候选基线排序（共 {_aux_id(len(scored))} 条，必须 100% 交代）']
        for r in (scored[:20],)[0]:
            tags: (list[str],)[0] = (list((r['decision_codes'],)[0]),)[0]
            if (r['duplicate_of'],)[0]:
                ((tags.append,)[0](f"DUP->{(r['duplicate_of'],)[0]}({(r['merge_tier'],)[0]})"),)[0]
            if (r['is_preprint'],)[0]:
                [(tags.append,)[0]('PREPRINT')][0]
            if (r['is_patent'],)[0]:
                _aux_id((tags.append,)[0](f"PATENT:{(r['patent_number'],)[0]}"))
            if _aux_id(r['title_trap_flag']):
                ((tags.append,)[0]('TITLE_TRAP'),)[0]
            if tags:
                tag_s = f" [{[(', '.join,)[0](tags)][0]}]"
            else:
                tag_s = ''
            ((lines.append,)[0](f"- `#{(r['rank'],)[0]:02d}` `{_aux_id(r['record_id'])}` ({_aux_id(r['cluster_id'])}) | `{_aux_id(r['screening_tier'])}` | `{(r['relevance_level'],)[0]}` | 总分={(r['composite_score'],)[0]} | `{[r['evidence_type']][0]}` | 年={[_aux_id([r.get][0]('year')) or '?'][0]} | id=`{((r['identifier'],)[0] or 'none',)[0]}`{tag_s} | {((BilingualLexicon.clip_phrase,)[0]((r['title'],)[0], 56),)[0]}"),)[0]
        if ((self.snapshot,)[0].disagreements,)[0]:
            ((lines.append,)[0](''),)[0]
            [(lines.append,)[0]('## 4. 输入标注分歧样例（强制归入 `pending_human_review`，`pending_unexecuted`，非标准答案）')][0]
            for c in [((self.snapshot,)[0].disagreements,)[0][:6]][0]:
                ((lines.append,)[0](f'- `{(c.record_id,)[0]}`（`{(c.source_file,)[0]}`）：{[list((c.opinions,)[0])][0]} | 原因：{((BilingualLexicon.clip_phrase,)[0]((c.reason,)[0], 96),)[0]}'),)[0]
        ((lines.append,)[0](''),)[0]
        _aux_id((lines.append,)[0]('## 5. 逐条词边界原文短引（均源自 `/input/*` 精确子串）'))
        head = _aux_id([['\n'.join][0](lines)][0] + '\n')
        cur_b = (len([_aux_id(head.encode)('utf-8')][0]),)[0]
        q_lines: (list[str],)[0] = []
        for r in (scored[:20],)[0]:
            if _aux_id((len((r['abstract'],)[0]),)[0] >= 20):
                src_txt = (r['abstract'],)[0]
            else:
                src_txt = [r['independent_claim']][0] if [[len([r['independent_claim']][0])][0] >= 20][0] else (r['title'],)[0]
            q = ((BilingualLexicon.clip_phrase,)[0](src_txt, 112),)[0]
            if ([len(q)][0] < 14,)[0]:
                continue
            entry = f'''- `[{_aux_id(r['record_id'])}]` (`{[r['source_file']][0]}`) :: "{q}"\n'''
            eb = [len(((entry.encode,)[0]('utf-8'),)[0])][0]
            if ((cur_b + eb,)[0] > [max_bytes - 48][0],)[0]:
                break
            ((q_lines.append,)[0](entry),)[0]
            cur_b += eb
        result = (head + (_aux_id(''.join)(q_lines),)[0],)[0]
        if _aux_id((len(((result.encode,)[0]('utf-8'),)[0]),)[0] > max_bytes):
            result = (([([(((result.encode,)[0]('utf-8'),)[0][:(max_bytes - 32,)[0]],)[0].decode][0]('utf-8', errors='ignore'),)[0].rstrip][0](),)[0] + '\n[简报已封顶]\n',)[0]
        return result

    def _build_dossier_text(self, scored: list[dict[str, Any]]) -> str:
        parts = [f'# 全量候选文献与专利无损摘要档案（{_aux_id([self.spec][0].case_id)}）\n']
        for r in scored:
            [_aux_id(parts.append)(f"\n## #{(r['rank'],)[0]:02d} {_aux_id(r['record_id'])} ({_aux_id(r['cluster_id'])}) | {_aux_id(r['screening_tier'])} | {(r['relevance_level'],)[0]} | score={(r['composite_score'],)[0]} | {[r['evidence_type']][0]} | year={[_aux_id([r.get][0]('year')) or '?'][0]} | id={((r['identifier'],)[0] or 'none',)[0]} | dup={((r['duplicate_of'],)[0] or 'none',)[0]} | codes={(r['decision_codes'],)[0]} | file={[r['source_file']][0]}\nTitle: {(r['title'],)[0]}\n")][0]
            if _aux_id([r['ipc_cpc']][0] or [r['assignee']][0]):
                [_aux_id(parts.append)(f"PatentMeta: ipc_cpc={[r['ipc_cpc']][0]} | assignee={[r['assignee']][0]} | priority_date={[r['priority_date']][0]}\n")][0]
            if [r['independent_claim']][0]:
                (_aux_id(parts.append)(f"Claim: {[r['independent_claim']][0]}\n"),)[0]
            (_aux_id(parts.append)(f"Abstract: {[(r['abstract'],)[0] or '[INPUT ABSTRACT MISSING]'][0]}\n"),)[0]
        if ((self.snapshot,)[0].disagreements,)[0]:
            _aux_id(_aux_id(parts.append)('\n## 显式标注分歧样例\n'))
            for c in ((self.snapshot,)[0].disagreements,)[0]:
                (_aux_id(parts.append)(f'- {(c.record_id,)[0]} ({(c.source_file,)[0]}): {[list((c.opinions,)[0])][0]} — {(c.reason,)[0]}\n'),)[0]
        return (_aux_id(''.join)(parts),)[0]
