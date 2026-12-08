"""The Practice Brief: upload the niche document, check it, build the account; then improve it with AI, never with new facts."""
import base64
import copy
import json

from conftest import act, login
from app.agents import compose
from app.db import get_db
from app.domain.workspace import brief as B
from app.integrations import llm

MD = """# Niche Recommendation for Natesh Pathange

## The niche we recommend
"I help finance leaders make order-to-cash and receivables transformations stick, so the team actually adopts the change."

## The problem, in the client's words
- "We went live, and the team keeps going back to the old way."
- "We trained everyone once and expected it to stick. It didn't."
"""

SMITA = B.normalise({
    "consultant_name": "Smita Sinha", "practice_name": "", "headline": "Delivery Leader for Energy-Technology Projects",
    "positioning": "I help oil-and-gas and energy-technology companies get complex technical and software projects delivered on time, "
                   "to quality and with the client satisfied.",
    "stop_saying": ["I am a technology manager with twenty-nine years at SLB, exploring consulting."],
    "who": {"segments": [{"name": "Oilfield services companies", "why": "deadlines, quality and margin", "priority": "first"}],
            "buyers": ["Head of delivery"], "company_size": "", "locations": ["India", "South-East Asia"]},
    "problems": [{"label": "From a service company", "quote": "Our projects are technically good, but they run late."}],
    "offers": [{"name": "Delivery health check", "stage": "entry", "what": "A fixed-scope review", "duration": "", "price": "₹2–4 lakh",
                "fee_low_rupees": 200000, "fee_high_rupees": 400000, "monthly": False},
               {"name": "Delivery recovery", "stage": "rescue", "what": "Bring a slipping project back", "duration": "", "price": "₹5–12 lakh",
                "fee_low_rupees": 500000, "fee_high_rupees": 1200000, "monthly": False},
               {"name": "Fractional delivery lead", "stage": "retainer", "what": "Part-time senior delivery role", "duration": "",
                "price": "₹2–4 lakh a month", "fee_low_rupees": 200000, "fee_high_rupees": 400000, "monthly": True}],
    "method": {"name": "", "steps": [{"name": "Standardise", "what": ""}, {"name": "Parallelise", "what": ""},
                                     {"name": "Assure", "what": ""}, {"name": "Govern", "what": ""}]},
    "proof": [{"title": "Turning around a delivery centre", "when": "2010–2012", "story": "Moved from a negative position to about US$8M.",
               "figures": ["~US$8M"], "role": "led"}],
    "never_claim": ["Do not name clients publicly without permission.", "Do not lead with AI."],
    "keywords": ["oilfield services delivery", "project recovery"],
    "sources": [{"field": "positioning", "page": 6}],
})


def data_url(text, mime="text/markdown"):
    return f"data:{mime};base64," + base64.b64encode(text.encode()).decode()


def model(monkeypatch, *, brief=None, changes=None, options=None):
    """The real-model path with canned answers, chosen by the shape asked for. Other AI calls get their own fallback."""
    seen = []
    monkeypatch.setattr(llm, "live", lambda: True)

    async def cj(size, system, prompt, fake, max_tokens=2000, strict=False, schema=None, effort=None, timeout=120):
        seen.append({"schema": schema, "prompt": prompt, "effort": effort, "size": size})
        if any(schema is s for s in B.READ_SCHEMAS):
            return {k: copy.deepcopy(brief[k]) for k in schema["properties"]}, {"cost_paise": 20}
        if schema is B.CHANGE_SCHEMA:
            return changes, {"cost_paise": 5}
        if schema is B.OPTIONS_SCHEMA:
            return options, {"cost_paise": 5}
        return fake, {"cost_paise": 1}
    monkeypatch.setattr(llm, "complete_json", cj)
    return seen


async def onboarded(monkeypatch, phone="+919822200301"):
    c = await login(phone, "Smita Sinha")
    seen = model(monkeypatch, brief=SMITA)
    pdf = "data:application/pdf;base64," + base64.b64encode(b"%PDF-1.7 niche").decode()
    d = await act(c, "brief.read", {"data_url": pdf, "name": "Niche_Recommendation_Smita_Sinha.pdf"})
    out = await act(c, "brief.confirm", {"draft_id": d["draft_id"], "answers": {"payment": "50% advance, rest in 30 days", "call": "45 minutes, Mon–Fri 7am–10am", "tone": "Formal"}})
    return c, d, out, seen


async def test_markdown_document_reads_into_a_draft_without_the_ai():
    c = await login("+919822200300", "Natesh Pathange")
    d = await act(c, "brief.read", {"data_url": data_url(MD), "name": "Niche recommendation for Natesh Pathange.md"})
    assert d["brief"]["positioning"].startswith("I help finance leaders")
    assert len(d["brief"]["problems"]) == 2 and "changes" not in d
    assert (await act(c, "brief.get"))["brief"] is None          # a draft changes nothing until it's confirmed


async def test_pdf_is_read_by_the_large_model_and_builds_the_account(monkeypatch):
    c, d, out, seen = await onboarded(monkeypatch)
    reads = [s for s in seen if any(s["schema"] is r for r in B.READ_SCHEMAS)]
    assert len(reads) == 3                                     # the document is read in three parts at once
    read = reads[0]
    assert read["size"] == "large" and read["effort"] == "high" and read["prompt"][0]["type"] == "document"
    assert read["prompt"][0]["source"]["media_type"] == "application/pdf"
    assert out["version"] == 1
    ws = await get_db().workspaces.find_one({"profile.consultant_name": "Smita Sinha"})
    assert ws["setup"]["brief"]["positioning"] == SMITA["positioning"] and ws["setup"]["tone"] == "Formal"
    assert [lv["fee_paise"] for lv in ws["levels"]] == [20000000, 50000000, 20000000] and ws["levels"][2]["monthly"]
    st = await get_db().session_types.find_one({"workspace_id": ws["_id"], "key": "discovery"})
    assert st["duration"] == 45 and st["availability"]["0"] == [{"start": "07:00", "end": "10:00"}]


async def test_every_employee_gets_the_brief(monkeypatch):
    from app.agents.runtime import context_pack
    from app.core.context import system_ctx
    c, *_ = await onboarded(monkeypatch)
    ws = await act(c, "workspace.get")
    pack = await context_pack(system_ctx(ws["id"]))
    b = pack["practice"]["brief"]
    assert b["positioning"] == SMITA["positioning"] and "Do not lead with AI." in b["never_claim"]
    assert b["problems_in_clients_words"] == ["Our projects are technically good, but they run late."]


async def test_never_say_lines_are_refused_by_the_checker():
    line = "I am a technology manager with twenty-nine years at SLB, exploring consulting."
    probs = compose.check(["As you know, I am a technology manager with twenty-nine years at SLB, exploring consulting options."], never_say=[line])
    assert "never to say" in " ".join(probs)
    assert compose.check(["I help energy companies deliver projects on time."], never_say=[line]) == []


async def test_a_change_is_only_proposed_until_accepted_and_new_numbers_are_refused(monkeypatch):
    c, *_ = await onboarded(monkeypatch)
    who = dict(SMITA["who"], buyers=["Head of delivery", "Programme sponsor at an operator"])
    proof = SMITA["proof"] + [{"title": "Cost cut", "when": "", "story": "Cut delivery cost by 40%.", "figures": ["40%"], "role": "led"}]
    model(monkeypatch, changes={"changes": [{"field": "who", "after_json": json.dumps(who), "why": "Add operators' sponsors"},
                                            {"field": "proof", "after_json": json.dumps(proof), "why": "Add the saving"}], "refused": ""})
    p = await act(c, "brief.suggest", {"instruction": "Also sell to programme sponsors at operators, and add that I cut costs a lot."})
    assert [x["field"] for x in p["changes"]] == ["who"] and p["changes"][0]["before"]["buyers"] == ["Head of delivery"]
    assert "40" in " ".join(p["refused"])                                      # an invented figure never reaches the brief
    assert (await act(c, "brief.get"))["version"] == 1                         # nothing changes until accepted
    r = await act(c, "brief.accept", {"proposal_id": p["proposal_id"]})
    assert r["version"] == 2 and "who you serve" in r["note"]
    ws = await act(c, "workspace.get")
    w = await get_db().workspaces.find_one({"_id": ws["id"]})
    assert "Programme sponsor at an operator" in w["setup"]["ideal_client"]  # the next task uses the new version
    await act(c, "brief.accept", {"proposal_id": p["proposal_id"]}, status=404)  # a proposal is applied once
    u = await act(c, "brief.undo")
    g = await act(c, "brief.get")
    assert u["version"] == 3 and g["brief"]["who"]["buyers"] == ["Head of delivery"] and len(g["versions"]) == 3


async def test_the_consultants_own_figure_is_allowed(monkeypatch):
    c, *_ = await onboarded(monkeypatch)
    offers = copy.deepcopy(SMITA["offers"])
    offers[0].update(price="₹3 lakh", fee_low_rupees=300000, fee_high_rupees=300000)
    model(monkeypatch, changes={"changes": [{"field": "offers", "after_json": json.dumps(offers), "why": "New price"}], "refused": ""})
    p = await act(c, "brief.suggest", {"instruction": "I now charge ₹3 lakh (300000) for the health check."})
    assert p["changes"] and not p["refused"]
    await act(c, "brief.accept", {"proposal_id": p["proposal_id"]})
    w = await get_db().workspaces.find_one({"profile.consultant_name": "Smita Sinha"})
    assert w["levels"][0]["fee_paise"] == 30000000


async def test_write_with_ai_gives_options_and_drops_invented_numbers(monkeypatch):
    c, *_ = await onboarded(monkeypatch)
    model(monkeypatch, options={"options": [{"value_json": json.dumps("I get energy-technology projects delivered on time."), "why": "Shorter"},
                                            {"value_json": json.dumps("I rescue 90% of late projects."), "why": "Bold"},
                                            {"value_json": json.dumps(["not", "a", "string"]), "why": "Wrong shape"}]})
    r = await act(c, "brief.write_field", {"field": "positioning", "notes": "shorter"})
    assert [o["value"] for o in r["options"]] == ["I get energy-technology projects delivered on time."]
    await act(c, "brief.set", {"field": "positioning", "value": r["options"][0]["value"]})
    assert (await act(c, "brief.get"))["brief"]["positioning"] == "I get energy-technology projects delivered on time."
    await act(c, "brief.set", {"field": "offers", "value": "not a list"}, status=400)


async def test_a_revised_document_shows_only_what_changed(monkeypatch):
    c, *_ = await onboarded(monkeypatch)
    revised = copy.deepcopy(SMITA)
    revised["headline"] = "Delivery leader for energy technology"
    model(monkeypatch, brief=revised)
    pdf = "data:application/pdf;base64," + base64.b64encode(b"%PDF-1.7 revised").decode()
    d = await act(c, "brief.read", {"data_url": pdf, "name": "Revised.pdf"})
    assert [x["field"] for x in d["changes"]] == ["headline"]
    await act(c, "brief.accept", {"proposal_id": d["proposal_id"], "fields": ["headline"]})
    assert (await act(c, "brief.get"))["brief"]["headline"] == "Delivery leader for energy technology"


async def test_another_practice_cannot_see_or_accept_a_brief(monkeypatch):
    c, d, *_ = await onboarded(monkeypatch)
    model(monkeypatch, changes={"changes": [], "refused": "Tell me more."})
    p = await act(c, "brief.suggest", {"instruction": "Make it warmer."})
    other = await login("+919822200399", "Someone Else")
    assert (await act(other, "brief.get"))["brief"] is None
    await act(other, "brief.accept", {"proposal_id": p["proposal_id"]}, status=404)
    await act(other, "brief.confirm", {"draft_id": d["draft_id"]}, status=404)


async def test_unreadable_and_word_files_are_refused():
    c = await login("+919822200302")
    await act(c, "brief.read", {"data_url": data_url("x", "application/msword"), "name": "niche.docx"}, status=400)
    await act(c, "brief.read", {"data_url": "not a file", "name": "a.pdf"}, status=400)
    await act(c, "brief.read", {"data_url": data_url("x", "image/png"), "name": "a.png"}, status=400)


async def test_a_changed_positioning_reaches_the_proposal_template():
    from app.core.context import system_ctx
    from app.db import get_db
    from app.domain.workspace.brief import normalise, sync_workspace
    from test_consultants_office import office_owner
    from conftest import act
    c, _ = await office_owner("+919822200701")
    ws = await act(c, "workspace.get")
    ctx = system_ctx(ws["id"])
    await ctx.data.templates.insert({"kind": "file", "name": "My proposal", "by_setup": True,
                                     "body": {"pages": [{"blocks": [{"type": "text", "html": "<h1>Proposal</h1><p>Hi {{client.first_name}}, old line.</p>"}]}]}})
    await sync_workspace(ctx, normalise({"positioning": "I help hospital CFOs recover lost revenue"}), 2)
    for t in await get_db().templates.find({"workspace_id": ws["id"], "by_setup": True, "kind": "file"}).to_list(None):
        heads = [b["html"] for pg in t["body"]["pages"] for b in pg["blocks"] if "<h1>Proposal</h1>" in (b.get("html") or "")]
        assert heads and all("I help hospital CFOs recover lost revenue." in h and "{{client.first_name}}" in h for h in heads)
