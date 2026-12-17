"""The output review of 16 Dec 2026: three general fixes (no missing profile field on a page, one set of facts for the chain,
no broken sentences) and the fixes for each output. Made-up data only."""
from datetime import date

from app.domain.event import brief, chain, engagement, fees, findings, meeting, negotiation, ninety, outlook, profile, proposal, retainer
from app.domain.event.sample import INPUTS
from tests.conftest import act
from tests.test_event_work import _make, _participant

K = {"name": "Meera Iyer", "practice": "Iyer Operations Advisory", "pronouns": "she",
     "levels": [{"n": 1, "name": "Plant Review", "fee": "₹3,00,000", "fee_paise": 30000000, "monthly": False},
                {"n": 2, "name": "Plant Reset", "fee": "₹7,00,000", "fee_paise": 70000000, "monthly": False},
                {"n": 3, "name": "Plant Partner", "fee": "₹1,00,000", "fee_paise": 10000000, "monthly": True}]}


def _doc(feature, outputs, inputs=None):
    return {"feature": feature, "current": 1, "inputs": inputs or {}, "versions": [{"n": 1, "outputs": outputs, "inputs": inputs or {}}]}


# ---------------- fix C: no broken sentences ----------------

def test_a_half_built_sentence_is_left_out_never_printed():
    for bad in ("Level 3:.", "Together we have, and the process now runs on its own.", "We agree what the team can take on., by At the next update."):
        s, gone = chain.mend(f"We start in week one. {bad}")
        assert s == "We start in week one." and gone, bad
    assert chain.mend("Budget is set in April.. Plan for it.")[0] == "Budget is set in April. Plan for it."
    for fine in ("Plan A. Then e.g., the close starts at 10 a.m. on Monday.", "Weeks 1 to 3: we map the process.", "It is what the team can take on.",
                 "The cost shows up as waiting, not as a failure anyone can point to.", "Six months is too long to commit to.",
                 "Ask them to read the paper and, if they can, to score the questions.", "Two posts: what plant heads wait for, and what changes."):
        assert chain.mend(fine) == (fine, []), fine


def test_a_sentence_pointing_at_one_left_out_goes_too():
    s, gone = proposal.strip("Agree the scope by [add the date]. If that works, I will send a short scope note today. Thank you.")
    assert s == "Thank you." and len(gone) == 2


def test_a_private_gap_is_in_plain_words_never_a_bracket_string_in_quotes():
    line = chain.gap_line("Left out", "Weeks 13 to [confirm: 21] are for the build.")
    assert "[" not in line and "Weeks 13 to …" in line and "check 21" in line


def test_the_engine_leaves_out_broken_sentences_and_lists_them_privately():
    from app.domain.event import engine
    from app.domain.event.features import BY_KEY
    out = engine.mended(BY_KEY["retainer"], {"proposal": {"next": ["Together we have, and it runs.", "A quarterly review."]}, "playbook": {"before": []}})
    assert out["proposal"]["next"] == ["A quarterly review."]
    assert any("Together we have" in x and "unfinished" in x for x in out["playbook"]["before"])


# ---------------- fix A: the consultant on the page ----------------

def test_every_channel_shows_once():
    k = {"email": "m@example.in", "phone": "+91 90000 00000", "website": "9000000000", "linkedin": "linkedin.com/in/m", "city": "Pune"}
    got = chain.contacts(k)
    assert [lab for lab, _ in got] == ["Email", "Phone", "LinkedIn", "City"]
    assert chain.contact_line(k).count("90000") == 1


def test_the_consultant_is_their_name_or_their_pronoun_never_they():
    assert "never write \"he\", \"she\" or \"they\"" in chain.refer_note({"name": "Ravi Kumar"})
    assert "\"she\"" in chain.refer_note({"name": "Meera Iyer", "pronouns": "she/her"})
    out = {"script": {"script": ["An introduction."]}, "profile": {}, "slides": {}, "bios": {}}
    profile.assemble(out, {"headline": "Plants that run without the founder"}, {"name": "Ravi Kumar"}, {})
    assert "welcome Ravi Kumar for" in " ".join(out["script"]["script"]) and "welcome them" not in " ".join(out["script"]["script"])


def test_the_profile_questions_are_asked_once():
    k = {"name": "Meera", "practice": "", "email": "", "linkedin": "", "city": ""}
    qs = chain.setup_questions(k, has_photo=False)
    assert len(qs) == 2 and "full name, practice name, email, LinkedIn URL and city" in qs[0] and "she, he or they" in qs[0] and "photo" in qs[1]
    done = K | {"email": "a", "linkedin": "b", "city": "c", "name": "Meera Iyer", "vendor_ties": "No", "larger_clients": "A large group"}
    assert chain.setup_questions(done, True) == []


async def test_only_the_profile_kit_asks_for_the_profile_and_once():
    """Asked for on 16 Dec, during the Origin Story session: an empty profile never stops the Origin Story, or any other document."""
    from app.db import get_db
    c, ws = await _participant()
    await get_db().workspaces.update_one({"_id": ws["_id"]}, {"$set": {"profile": {"consultant_name": "Meera", "practice_name": "Meera practice"}}})
    for key in ("origin_story", "client_brief", "meeting_brief"):
        _, g = await _make(c, key, {a: b for a, b in INPUTS[key].items() if a != "photo"})
        assert g["status"] == "ready", (key, g["questions"])
    _, g = await _make(c, "profile_pack")
    assert g["status"] == "needs_more" and any("Pronouns" in q for q in g["questions"])
    _, g = await _make(c, "profile_pack")
    assert g["status"] == "ready"


async def test_no_photo_means_no_picture_block_and_no_stand_in():
    c, ws = await _participant()
    await _make(c, "origin_story", {k: v for k, v in INPUTS["origin_story"].items() if k != "photo"})
    inputs = {k: v for k, v in INPUTS["profile_pack"].items() if k != "photo"}
    await act(c, "event.save_inputs", {"key": "profile_pack", "inputs": inputs})
    _, g = await _make(c, "profile_pack", inputs)
    if g["status"] == "needs_more":                       # the photo is asked for once
        _, g = await _make(c, "profile_pack", inputs)
    html = (await c.get("/api/event/doc/profile_pack/preview")).text
    assert "<svg" not in html.split('class="pf-hero')[1][:400] and 'pf-hero solo' in html


def test_page_one_never_shows_two_lines_that_say_the_same():
    assert profile.close_lines("I help owners step out of every approval", "I help owners step out of every approval.")
    out = {"profile": {"hero": "I help owners step out of every approval."}, "slides": {}, "script": {}, "bios": {}}
    docs = {"origin_story": _doc("origin_story", {"spoken": {"oneliner": "I help owners step out of every approval"}})}
    profile.assemble(out, {"headline": "x"}, {"name": "Meera Iyer"}, docs)
    assert out["profile"]["hero"] == ""


def test_a_count_from_the_problem_is_never_the_client_storys_big_number():
    out = {"profile": {"case": {"client": "A retailer", "problem": "Five plants waiting on one owner", "did": "One flow", "figure": "5 plants",
                                "figure_label": "approvals stopped waiting for the owner"}}, "slides": {}, "script": {}, "bios": {}}
    profile.assemble(out, {"headline": "x", "result": "Five plants waited on the owner for every approval. Now they don't."}, {"name": "Meera Iyer"}, {})
    assert out["profile"]["case"]["figure"] == "Approvals stopped waiting for the owner"


def test_the_pronunciation_guide_is_only_what_they_typed():
    out = {"profile": {}, "slides": {}, "script": {}, "bios": {}}
    profile.assemble(out, {"headline": "x"}, {"name": "Meera Iyer"}, {})
    assert out["script"]["pronounce"] == ""


# ---------------- fix B: one set of facts ----------------

def test_level_one_carries_the_diagnostics_name_and_each_level_its_terms():
    docs = {"diagnostic": _doc("diagnostic", {"product": {"name": "The Founder-Free Diagnostic"}}),
            "fee_sheet": _doc("fee_sheet", {"sheet": {"table": [{"n": 3, "how_long": "12 months", "terms": "Monthly, in advance"}]}})}
    k = chain.apply(K, docs)
    assert k["levels"][0]["name"] == "The Founder-Free Diagnostic" and k["levels"][0]["own_name"] == "Plant Review"
    assert "a month plus GST, for 12 months (₹12 lakh in all)" in chain.level_meaning(k["levels"][2])
    assert "in total" in chain.level_meaning(k["levels"][1])
    assert "The Founder-Free Diagnostic" in chain.notes({"key": "proposal", "reads": ["diagnostic"]}, k, docs)


def test_the_documents_are_addressed_to_the_meeting_briefs_person():
    docs = {"client_brief": _doc("client_brief", {}, {"company": "Acme Foods", "role": "Managing Director"}),
            "meeting_brief": _doc("meeting_brief", {"brief": {"summary": {"name": "Asha Rao", "role": "Chief Financial Officer"}}})}
    assert chain.addressee_line(docs) == "Asha Rao, Chief Financial Officer"
    out = {"deck": {"decision": {"decision": "A yes to the review", "date": "At this meeting"}}, "guide": {}}
    findings.assemble(out, {"findings": [{"what": "Close takes 9 days"}], "basis": "Close calendar"}, {}, docs)
    de = out["deck"]["decision"]
    assert de["owner"] == "Asha Rao, Chief Financial Officer" and de["date"] and any("default" in x for x in out["guide"]["before"])


def test_today_is_q3_in_december():
    assert chain.fiscal_quarter(date(2026, 12, 16)).startswith("Q3 of FY2026-27")
    assert chain.fiscal_quarter(date(2027, 2, 1)).startswith("Q4 of FY2026-27")


# ---------------- each output ----------------

def test_the_fee_sheet_never_prints_a_level_without_terms():
    out = {"sheet": {"fees": [{"n": i + 1, "name": lv["name"], "fee": lv["fee"], "monthly": lv["monthly"]} for i, lv in enumerate(K["levels"])],
                     "payment": "Plant Review: half at the start, half on the report. Level 3:.", "levels_rows": [], "say": [], "answers": []}}
    fees.assemble(out, {"value_line": "₹90 lakh a year"}, K)
    pay = out["sheet"]["payment"]
    assert "Level 3:." not in pay and "Plant Partner: monthly, in advance." in pay and all(r["terms"] for r in out["sheet"]["table"])


def test_the_meeting_plan_has_one_set_of_minutes_and_asks_vendor_ties_once():
    out = {"brief": {"plan": [{"do": "Spend 3 minutes on the greeting"}, {"do": "Spend 5 minutes"}, {"do": "Spend 7 minutes on questions"}],
                     "asked": [{"a": "Are you tied to any software vendor?", "b": "[add your answer]"}]}}
    meeting.assemble(out, {"questions": []}, [])
    b = out["brief"]
    assert b["plan"][0]["do"] == "Spend 2 minutes on the greeting" and b["plan"][2]["do"] == "Spend 25 minutes on questions"
    assert b["asked"] == [] and "software vendor" in b["before"][0]


def test_an_alternative_whose_source_is_about_another_company_is_dropped():
    facts = [{"id": "S1", "url": "https://example.com/a", "text": "Brand Two raised funds in 2026."},
             {"id": "S2", "url": "https://example.com/b", "text": "Brand One opened 40 stores."}]
    out = {"brief": {"alternatives": [{"company": "Brand One", "why": "x", "source": "S1"}, {"company": "Brand Two", "why": "y", "source": "S1"}]}}
    brief.assemble(out, {}, facts)
    assert [a["company"] for a in out["brief"]["alternatives"]] == ["Brand Two"]


def test_the_proposal_never_asks_to_confirm_the_fee_with_the_client_and_acts_on_its_own_note():
    out = {"deck": {}, "note": {"gaps": ["Confirm the fee for the recommended level with the client's finance team."], "fee_scope": []}}
    proposal.assemble(out, {}, K, {})
    assert not any("finance team" in g for g in out["note"]["gaps"])
    raw = {"deck": {"s8": {"me_line": "I help family manufacturers grow."}},
           "note": {"fee_scope": ["Drop \"I help family manufacturers\" on slide 8: this client is far larger."]}}
    assert any("make that change in the deck" in p for p in proposal.raw_problems(raw, {}))


def test_the_engagement_kit_is_for_the_diagnostic_when_the_proposal_recommends_it():
    docs = {"proposal": _doc("proposal", {"deck": {"s9": {"levels": [{"name": "Plant Review", "how_long": "Three weeks", "recommended": True}]}}}),
            "diagnostic": _doc("diagnostic", {"product": {"weeks": [{"a": "Week 1", "b": "Interviews"}, {"a": "Week 2", "b": "Data"}, {"a": "Week 3", "b": "Report"}]}})}
    inputs = {"weeks": [{"i_do": f"Build step {i}"} for i in range(12)]}
    out = {"plan": {"roles": [{"role": "Data lead", "name": "Data lead"}, {"role": "Me", "name": ""}],
                    "rules": [{"label": "", "text": "I write it down."}, {"label": "", "text": "Within a day."}, {"label": "", "text": "I show the data."}],
                    "measures": [{"measure": "Days to close", "start": "", "target": "6", "by": "Week 3"}]},
           "kickoff": {"checklist": ["Capture the baseline for days to close", "Send the invites"]}, "glance": {}, "hard": {}}
    engagement.assemble(out, inputs, K, docs)
    pl = out["plan"]
    assert pl["n_weeks"] == 3 and [w["i_do"] for w in pl["weeks"]] == ["Interviews", "Data", "Report"]
    assert pl["roles"][0]["name"] == "Named in week 1" and pl["roles"][1]["name"] == "Meera Iyer"
    assert [r["label"] for r in pl["rules"]] == ["A new request", "Bad news", "Pushback"]
    ck = out["kickoff"]["checklist"]
    assert ck == ["Send the invites", "Capture the starting number for \"Days to close\"."]
    assert "Plant Reset" in out["glance"]["next_step"]
    assert any("six months" in p for p in engagement.raw_problems({"plan": {"goal": "Results in six months."}}, inputs, K, docs))


def test_the_negotiation_pack_counts_to_five_and_knows_the_quarter():
    out = {"pack": {"moves": [{"move": "Silence", "words": "Count slowly to ten."}]}}
    negotiation.assemble(out, {}, K, {}, [])
    assert out["pack"]["moves"][0]["words"] == "count to five."
    q = chain.fiscal_quarter()[:2]
    wrong = "Q4" if q != "Q4" else "Q1"
    raw = {"pack": {"buying": [{"topic": "budget", "point": f"Today falls in {wrong} of FY27."}]}}
    assert any("of the Indian financial year" in p for p in negotiation.raw_problems(raw, {}, K, {}))


def test_the_retainer_options_differ_and_the_objections_are_the_right_way_round():
    out = {"proposal": {"options": [{"name": "Care", "includes": ["Two working sessions", "A monthly report"]},
                                    {"name": "Grow", "includes": ["Two working sessions", "A monthly report"]},
                                    {"name": "Partner", "includes": ["Two working sessions", "A monthly report"]}]},
           "playbook": {"objections": [{"a": "I understand. What it took to build is what it takes to keep.", "b": "We can do this ourselves now that it is built."}]}}
    retainer.assemble(out, {"option_fees": ["Care: ₹50,000", "Grow: ₹1,00,000", "Partner: ₹1,50,000"], "monthly": ["Two working sessions"]}, K, {})
    o = {x["name"]: x["includes"] for x in out["proposal"]["options"]}
    assert any("improvement" in x for x in o["Grow"]) and any("leadership" in x for x in o["Partner"])
    assert not any("leadership" in x or "improvement" in x for x in o["Care"]) and len(o["Partner"]) > len(o["Grow"])
    assert out["playbook"]["objections"][0]["a"].startswith("We can do this ourselves")
    assert any("options differ" in p for p in retainer.raw_problems({"playbook": {"flow": [{"move": "Show", "words": "Each option includes two working sessions."}]}}, {}))


def test_the_launch_plan_counts_the_next_level_and_the_win_and_its_hours_add_up():
    m = ninety.maths({"revenue": "₹13 lakh"}, K, {})
    nums = ninety.numbers(m)
    assert sum(x["proposed"] for x in nums[10:]) == 0 and nums[10]["next"] == m["wins"] and nums[11]["won"] == m["wins"]
    assert "proposal for Plant Reset sent" in ninety.by_friday(nums[10], "Plant Reset") and "engagement won" in ninety.by_friday(nums[11])
    pl = {"when": [{"a": "Mon and Wed, 6 am", "b": "2 hours of outreach"}, {"a": "Saturday", "b": "3 hours of writing"}]}
    assert ninety.week_hours(pl["when"]) == 5 and ninety.fit_hours(pl, 12) == "" and len(pl["when"]) == 3 and ninety.week_hours(pl["when"]) == 12
    assert "7 hours" in pl["when"][-1]["b"]


def test_the_paper_kit_notes_describe_the_paper_as_it_is():
    facts = [{"id": "S1", "url": "https://example.gov.in/a", "text": "42% of plants share one approval log.", "date": "2026-05"}]
    out = {"paper": {"trends": [{"title": "Logs", "globally": [{"text": "42% of plants share one approval log.", "source": "S1"}], "india": []}]},
           "kit": {"notes": ["The approval-log survey was not used.", "One source is a survey."],
                   "messages": [{"name": "Email to a peer", "body": "Approvals now take 3 hours in 17 plants."},
                                {"name": "Email to a former boss", "body": "Could we talk for 20 minutes next week?"}]}}
    outlook.assemble(out, {"trends": ["Logs"]}, {}, {}, facts)
    notes = out["kit"]["notes"]
    assert "One source is a survey." in notes and not any("not used" in x for x in notes)
    assert any("isn't in the paper" in x and "peer" in x for x in notes) and not any("former boss" in x for x in notes)
