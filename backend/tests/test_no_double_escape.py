"""No page shows escaped text twice ("Let&#x27;s" on the page): every feature, every part."""
from app.domain.event.features import FEATURES
from tests.test_event_work import _make, _participant


async def test_no_feature_escapes_its_text_twice():
    c, ws = await _participant()
    for f in FEATURES:
        await _make(c, f["key"])
    for f in FEATURES:
        for part in [None, *(f.get("parts") or {})]:
            page = (await c.get(f"/api/event/doc/{f['key']}/preview" + (f"?part={part}" if part else ""))).text
            assert "&amp;#x27;" not in page and "&amp;amp;" not in page and "&amp;quot;" not in page, (f["key"], part)
