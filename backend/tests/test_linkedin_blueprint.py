"""The LinkedIn Client Blueprint: an admin adds one per participant (or imports a zip), the speaker shows anyone's, a participant
sees theirs locked until it is opened for them. Made-up people and made-up files only."""
import base64
import io
import zipfile

from app.core import settings
from app.db import get_db
from app.domain.event import blueprint
from tests.conftest import login
from tests.test_event_work import _participant

PAGE = b"<!doctype html><html><head><title>x</title></head><body><section>Hello</section><img src='REPLACE-PHOTO'></body></html>"


def _pdf(pages):
    """A small real PDF: each page a list of text lines."""
    objs, kids = [], []
    font = 3 + 2 * len(pages)
    for i, lines in enumerate(pages):
        body = "BT /F1 11 Tf 40 780 Td 14 TL " + " ".join(f"({ln}) Tj T*" for ln in lines) + " ET"
        page_id, content_id = 3 + 2 * i, 4 + 2 * i
        kids.append(f"{page_id} 0 R")
        objs.append((page_id, f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Contents {content_id} 0 R /Resources << /Font << /F1 {font} 0 R >> >> >>"))
        objs.append((content_id, f"<< /Length {len(body)} >>\nstream\n{body}\nendstream"))
    objs = [(1, "<< /Type /Catalog /Pages 2 0 R >>"), (2, f"<< /Type /Pages /Kids [{' '.join(kids)}] /Count {len(pages)} >>")] + objs
    objs.append((font, "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>"))
    out, offs = io.BytesIO(), {}
    out.write(b"%PDF-1.4\n")
    for n, o in sorted(objs):
        offs[n] = out.tell()
        out.write(f"{n} 0 obj\n{o}\nendobj\n".encode("latin-1"))
    x = out.tell()
    out.write(f"xref\n0 {len(objs) + 1}\n0000000000 65535 f \n".encode())
    for n in range(1, len(objs) + 1):
        out.write(f"{offs[n]:010d} 00000 n \n".encode())
    out.write(f"trailer << /Size {len(objs) + 1} /Root 1 0 R >>\nstartxref\n{x}\n%%EOF".encode())
    return out.getvalue()


BLUEPRINT = _pdf([
    ["LINKEDIN CLIENT BLUEPRINT", "Your next clients are", "already in your network."],
    ["01 \xb7 WHERE YOU STAND", "What your LinkedIn says about you today", "We read your profile the way a buyer would. It is strong."],
    ["02 \xb7 YOUR NETWORK", "Six warm pools, worked in order", "Start with the people who already know your work."],
    ["Full copy for the ads", "More text"],
    ["03 \xb7 STEP BY STEP", "How to run each search", "Open the filters first."],
])


def _url(data, kind):
    return f"data:{kind};base64," + base64.b64encode(data).decode()


async def _admin(monkeypatch):
    monkeypatch.setattr(settings, "ADMIN_PHONES", ["+919800000900"])
    return await login("+919800000900", "Admin")


def test_the_pdfs_sections_are_read():
    r = blueprint.read_pdf(BLUEPRINT)
    assert r["pages"] == 5 and r["headline"].startswith("Your next clients are already in your network")
    assert [(s["n"], s["label"], s["page"]) for s in r["sections"]] == [(1, "WHERE YOU STAND", 2), (2, "YOUR NETWORK", 3), (3, "STEP BY STEP", 5)]
    assert r["sections"][0]["title"] == "What your LinkedIn says about you today"
    assert r["sections"][0]["line"].startswith("We read your profile")
    assert blueprint.read_pdf(b"%PDF-broken") == {}                                                 # unreadable: shown without steps


def test_names_match_only_when_it_is_clear():
    ps = [{"id": "a", "name": "Meera Iyer"}, {"id": "b", "name": "CA Ravi Shah"}, {"id": "c", "name": "Rohit Rao"},
          {"id": "d", "name": "Anil"}, {"id": "e", "name": "Kiran Das"}, {"id": "f", "name": "Kiran Dasgupta"}, {"id": "g", "name": "Tara Shah"}]
    assert blueprint.match("Meera K Iyer", ps) == "a"                    # a middle initial in one of them
    assert blueprint.match("Ravi Shah", ps) == "b"                       # "CA" is a title, not a name
    assert blueprint.match("Rohiit Rao", ps) == "c"                     # one letter more
    assert blueprint.match("Anil Kumar", ps) == "d"                      # the account has a first name only
    assert blueprint.match("Kiran Das", ps) == "e"
    assert blueprint.match("Neha Shah", ps) == ""                        # a shared surname is never enough
    assert blueprint.match("Meera Nair", ps) == ""                       # same first name, different surname
    assert blueprint.match("Kiran", ps) == ""                            # two people fit: the admin chooses


async def test_admin_adds_it_the_speaker_shows_it_the_participant_sees_it_locked(monkeypatch):
    c, ws = await _participant()
    c2, ws2 = await _participant(phone="+919800000102", name="Ravi Shah")
    await get_db().workspaces.update_one({"_id": ws2["_id"]}, {"$set": {"profile.consultant_name": "Ravi Shah"}})
    admin = await _admin(monkeypatch)
    w = ws["_id"]
    assert (await c.post(f"/api/admin/blueprints/{w}", json={"pdf": _url(BLUEPRINT, "application/pdf")})).status_code == 403
    r = await admin.post(f"/api/admin/blueprints/{w}", json={"pdf": _url(BLUEPRINT, "application/pdf"), "html": _url(PAGE, "text/html")})
    assert r.status_code == 200 and r.json()["pdf"] and r.json()["page"] and not r.json()["open"]
    assert len(r.json()["read"]["sections"]) == 3

    m = (await c.get("/api/blueprint/mine")).json()                                 # the participant: there, and locked
    assert m == {"exists": True, "open": False, "name": ""}
    for path in (f"/api/blueprint/{w}", f"/api/blueprint/{w}/pdf", f"/api/blueprint/{w}/page", "/api/blueprint/list"):
        assert (await c.get(path)).status_code == 403
    assert (await c2.get("/api/blueprint/mine")).json() == {"exists": False, "open": False}

    rows = (await admin.get("/api/blueprint/list")).json()["rows"]                   # the speaker's list: only who has one
    assert [x["id"] for x in rows] == [w] and rows[0]["sections"] == 3
    pdf = await admin.get(f"/api/blueprint/{w}/pdf")
    assert pdf.status_code == 200 and pdf.content == BLUEPRINT and pdf.headers["content-type"] == "application/pdf"
    assert "inline" in pdf.headers["content-disposition"]
    page = await admin.get(f"/api/blueprint/{w}/page")
    csp = page.headers["content-security-policy"]
    assert "sandbox allow-scripts" in csp and "allow-same-origin" not in csp and "connect-src" not in csp and "form-action 'none'" in csp
    assert "<section>Hello</section>" in page.text and "display:none" in page.text                 # placeholders hidden

    assert (await admin.post(f"/api/admin/blueprints/{w}/open", json={"open": True})).status_code == 200     # opened for them
    m = (await c.get("/api/blueprint/mine")).json()
    assert m["open"] and m["blueprint"]["id"] == w
    assert (await c.get(f"/api/blueprint/{w}/pdf")).status_code == 200
    assert (await c2.get(f"/api/blueprint/{w}/pdf")).status_code == 403                             # never someone else's
    assert (await c.get("/api/blueprint/list")).status_code == 403

    r = await admin.post(f"/api/admin/blueprints/{w}", json={"html": _url(b"<html><body><div>New</div></body></html>", "text/html")})
    assert r.json()["pdf"] and r.json()["open"]                                                      # replacing one file keeps the rest
    assert "New" in (await admin.get(f"/api/blueprint/{w}/page")).text

    assert (await admin.delete(f"/api/admin/blueprints/{w}")).status_code == 200
    assert (await c.get("/api/blueprint/mine")).json() == {"exists": False, "open": False}
    log = [x["what"] async for x in get_db().admin_changes.find({})]
    assert sum(1 for x in log if x.startswith("LinkedIn Blueprint for")) == 4


async def test_wrong_files_are_refused(monkeypatch):
    c, ws = await _participant()
    admin = await _admin(monkeypatch)
    w = ws["_id"]
    assert (await admin.post(f"/api/admin/blueprints/{w}", json={"pdf": _url(PAGE, "application/pdf")})).status_code == 400
    assert (await admin.post(f"/api/admin/blueprints/{w}", json={"html": _url(b"just text", "text/html")})).status_code == 400
    assert (await admin.post(f"/api/admin/blueprints/{w}", json={})).status_code == 400
    assert (await admin.post("/api/admin/blueprints/nobody", json={"html": _url(PAGE, "text/html")})).status_code == 404
    assert await get_db().linkedin_blueprints.count_documents({}) == 0


def _zip(files):
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z:
        for name, data in files.items():
            z.writestr(name, data)
    return b.getvalue()


async def test_the_zip_is_matched_then_checked_by_the_admin(monkeypatch):
    c, ws = await _participant()
    c2, ws2 = await _participant(phone="+919800000102", name="Ravi Shah")
    await get_db().workspaces.update_one({"_id": ws2["_id"]}, {"$set": {"profile.consultant_name": "Ravi Shah"}})
    admin = await _admin(monkeypatch)
    data = _zip({
        "Set/Overview.pdf": BLUEPRINT,
        "Set/Coach One/Coach notes - Coach One.pdf": BLUEPRINT,
        "Set/Coach One/Meera K Iyer/LinkedIn Client Blueprint - Meera K Iyer.pdf": BLUEPRINT,
        "Set/Coach One/Meera K Iyer/Meera K Iyer - LinkedIn Ads Landing Page.html": PAGE,
        "Set/Coach Two/Someone Else/LinkedIn Client Blueprint - Someone Else.pdf": BLUEPRINT,
        "__MACOSX/Set/._x.pdf": b"junk",
    })
    assert (await c.post("/api/admin/blueprints/import", content=data, headers={"content-type": "application/zip"})).status_code == 403
    r = await admin.post("/api/admin/blueprints/import", content=data, headers={"content-type": "application/zip"})
    assert r.status_code == 200
    d = r.json()
    rows = {x["name"]: x for x in d["rows"]}
    assert set(rows) == {"Meera K Iyer", "Someone Else"}                                            # notes and overview left out
    assert rows["Meera K Iyer"]["match"] == ws["_id"] and rows["Meera K Iyer"]["coach"] == "Coach One"
    assert rows["Meera K Iyer"]["pdf"] and rows["Meera K Iyer"]["page"]
    assert rows["Someone Else"]["match"] == "" and not rows["Someone Else"]["page"]
    assert await get_db().linkedin_blueprints.count_documents({}) == 0                              # nothing saved yet

    pairs = {x["folder"]: x["match"] for x in d["rows"]}
    both = {k: ws["_id"] for k in pairs}
    assert (await admin.post(f"/api/admin/blueprints/import/{d['token']}", json={"pairs": both})).status_code == 400   # one person twice
    pairs[rows["Someone Else"]["folder"]] = ws2["_id"]                                              # the admin chooses the other
    r = await admin.post(f"/api/admin/blueprints/import/{d['token']}", json={"pairs": pairs})
    assert r.status_code == 200 and r.json() == {"saved": 2, "skipped": 0}
    b = await get_db().linkedin_blueprints.find_one({"_id": ws["_id"]})
    assert b["name"] == "Meera K Iyer" and b["coach"] == "Coach One" and b["html_key"] and not b["open"]
    assert (await admin.post(f"/api/admin/blueprints/import/{d['token']}", json={"pairs": pairs})).status_code == 404  # used once


async def test_a_bad_zip_is_refused(monkeypatch):
    admin = await _admin(monkeypatch)
    r = await admin.post("/api/admin/blueprints/import", content=b"not a zip", headers={"content-type": "application/zip"})
    assert r.status_code == 400
    r = await admin.post("/api/admin/blueprints/import", content=_zip({"a.txt": b"x"}), headers={"content-type": "application/zip"})
    assert r.status_code == 400
