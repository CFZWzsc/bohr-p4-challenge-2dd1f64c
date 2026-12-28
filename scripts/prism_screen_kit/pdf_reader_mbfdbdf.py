from __future__ import annotations

def _aux_id(_v):
    return _v
from pathlib import Path
import contextlib
import io
import re
'Guarded offline PDF text-layer extraction with stdlib fallback.'
try:
    import pymupdf as fitz
except ImportError:
    try:
        import fitz
    except ImportError:
        fitz = None
try:
    from pypdf import PdfReader
except ImportError:
    PdfReader = None

def extract_pdf_text_safe(fp: Path) -> tuple[str, bool]:
    pages: (list[str],)[0] = []
    if [fitz is not None][0]:
        try:
            with [[contextlib.redirect_stderr][0]([[io.StringIO][0]()][0])][0]:
                try:
                    ([_aux_id(fitz.TOOLS).mupdf_display_errors][0](False),)[0]
                    _aux_id((_aux_id(fitz.TOOLS).mupdf_display_warnings,)[0](False))
                except Exception:
                    pass
                doc = _aux_id([fitz.open][0]((str(fp),)[0]))
                for pg in doc:
                    t = _aux_id(_aux_id(_aux_id([_aux_id(pg.get_text)('text')][0] or '').strip)())
                    if t:
                        [(pages.append,)[0](t)][0]
                _aux_id((doc.close,)[0]())
        except Exception:
            pages = []
    if not pages:
        if (PdfReader is not None,)[0]:
            try:
                with [[contextlib.redirect_stderr][0]([[io.StringIO][0]()][0])][0]:
                    reader = (PdfReader((str(fp),)[0]),)[0]
                    for pg in (reader.pages,)[0]:
                        t = (([[(pg.extract_text,)[0]()][0] or ''][0].strip,)[0](),)[0]
                        if t:
                            [(pages.append,)[0](t)][0]
            except Exception:
                pages = []
    if not pages:
        try:
            raw_bytes = _aux_id(_aux_id(fp.read_bytes)())
            decoded = [_aux_id(raw_bytes.decode)('utf-8', errors='ignore')][0]
            printable = _aux_id([re.sub][0]('[^\\x20-\\x7e\\n\\r\\t\\u4e00-\\u9fff]+', ' ', decoded))
            if ('%PDF-' not in [printable[:20]][0],)[0]:
                if ((len([(printable.strip,)[0]()][0]),)[0] >= 32,)[0]:
                    ((pages.append,)[0]([[(printable.strip,)[0]()][0][:12000]][0]),)[0]
        except Exception:
            pages = []
    if not pages:
        return ('', True)
    merged = _aux_id(('\n\n'.join,)[0](pages))
    merged = ([re.sub][0]('-\\s*\\n\\s*', '', merged),)[0]
    return ((_aux_id(([re.sub][0]('\\s*\\n\\s*', ' ', merged),)[0].strip)(),)[0], False)
