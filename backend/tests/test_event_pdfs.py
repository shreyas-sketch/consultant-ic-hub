"""Every feature's PDF, and each of its separate files, prints (on Linux, where WeasyPrint has its libraries): slides and A4 pages never
share a file. With EVENT_PDF_DIR set, the files are kept there to look at."""
import io
import os

import pytest

from app.domain.event.features import FEATURES
from tests.test_event_work import _make, _participant


async def test_every_file_prints_in_one_page_size():
    try:
        from weasyprint import HTML
        HTML(string="<p>x</p>").write_pdf()
    except Exception:
        pytest.skip("WeasyPrint can't render here; runs on Linux")
    from pypdf import PdfReader
    c, ws = await _participant()
    for f in FEATURES:
        _, g = await _make(c, f["key"])
        assert g["status"] == "ready", f["key"]
    keep = os.environ.get("EVENT_PDF_DIR")
    for f in FEATURES:
        for part in [None, *(f.get("parts") or {})]:
            r = await c.get(f"/api/event/doc/{f['key']}/pdf" + (f"?part={part}" if part else ""))
            assert r.status_code == 200 and r.content[:4] == b"%PDF", (f["key"], part)
            pages = PdfReader(io.BytesIO(r.content)).pages
            sizes = {(round(float(p.mediabox.width)), round(float(p.mediabox.height))) for p in pages}
            assert len(sizes) == 1, (f["key"], part, sizes)
            if keep:
                os.makedirs(keep, exist_ok=True)
                open(f"{keep}/{f['key']}{'-' + part if part else ''}.pdf", "wb").write(r.content)
