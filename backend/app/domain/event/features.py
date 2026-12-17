"""The 13 event features as data: one machine (engine.py), thirteen forms and document templates.

Each feature:
- fields: what the participant types, in workbook order, with the workbook's own prompt as the label.
    type: text (a box) | line (one line) | list (n boxes) | stages (3-6 names) | stagepick (questions, each with a stage)
          | weeks (one line a week) | date | number | photo | choices (from a list, plus their own)
    need: a required field; words: fewer words than this is "too thin to write from", and `ask` is the question we put.
- reads: what it uses that the participant already gave (profile, levels, dream client, earlier features).
- research: looks things up on the public web (features 2 and 12 only).
- outputs: the documents it makes. Each has a layout (a4 | onepage | deck | text) and sections. A section's kind decides the
  shape the AI must return and how it is drawn:
    para (paragraphs) | bullets | quote (one line) | facts ([{text, source}]) | qa ([{q, why, listen}]) | pairs ([{a, b}])
    | steps ([{title, text}]) | rows (table rows, `cols`) | slide ({headline, points}) | lines ([{label, text}])
  `code` sections are filled by code, never by the AI (fees, names, sources, the trade table from the inputs).
- musts: checks that need code (check.py).
"""

DAYS = {1: "Day 1 · Wednesday 16 December", 2: "Day 2 · Thursday 17 December", 3: "Day 3 · Friday 18 December",
        4: "Day 4 · Saturday 19 December"}

FEATURES = [
    {"key": "origin_story", "n": 1, "day": 1, "by": "9:00 PM", "name": "Origin Story", "doc": "origin story kit",
     "purpose": "Your Origin Story Kit: your story as a 60-second version, a one-page version, a 20-second version and a one-liner, "
                "with where and how to use each one.",
     "reads": ["profile"], "own_gate": True, "no_cover": True, "parts": {"page": "One-page story"},
     "fields": [
         {"key": "problem", "type": "text", "label": "The problem I saw again and again in my career was…", "need": True, "words": 8,
          "hint": "The problem you kept seeing, in the first person.", "example": "Every year in manufacturing, the order book was full, but we didn't have cash to pay salaries on the 28th.",
          "ask": "What problem did you see again and again in your career, and who did it happen to?"},
         {"key": "tension", "type": "text", "label": "It cost them… and the moment I knew something had to change was…", "need": True, "words": 10,
          "hint": "What it cost (money, time, people or reputation), and one moment you can see: a day, a meeting, a phone call.",
          "example": "One March, ₹40 crore was stuck with customers and I was on the phone with the bank for an extension to pay 600 people.",
          "ask": "Tell me the one day you saw this most clearly. Where were you, and what happened?"},
         {"key": "resolution", "type": "text", "label": "That is why today I help… to…", "need": True, "words": 6,
          "hint": "Who exactly you help (what kind of company, and which person in it), and what changes for them.",
          "example": "Now I help growing manufacturers get paid on time.",
          "ask": "Who exactly do you help: what kind of company, and which person in it?"},
         {"key": "number", "type": "line", "label": "One number that proves it",
          "hint": "A result you got when you fixed this: days saved, money released, people kept. Not your years or how many clients.",
          "example": "Money stuck with customers: 92 days down to 54",
          "ask": "What is one result you got when you fixed this? Days saved, money released, people kept?"},
         {"key": "sentence", "type": "line", "label": "The one sentence I want a client to repeat to their boss", "need": True, "words": 4,
          "hint": "We weave it into your story in your own words.", "example": "Profitable on paper, broke in the bank.",
          "ask": "What is the one sentence you want a client to repeat to their boss about you?"},
         {"key": "photo", "type": "photo", "label": "Your photo", "hint": "A clear, recent photo. Square works best.", "example": ""},
     ],
     "rules": [
         "Order every version: the problem, then the tension, then the resolution.",
         "The problem is told in the first person (\"For twenty years I sat in…\", \"I kept seeing…\"), never as a description of a category (\"Business owners struggle with…\").",
         "The tension is what it cost, then the one moment, told so the listener is in the room. It is the heart of the story and gets the most words.",
         "The resolution says why they do this work now, who they help, what changes for that client, and the one number.",
         "The client is the hero. The consultant is the one who has seen this before.",
         "One villain, and make it specific: \"the 28th of the month\" is a villain; \"working capital challenges\" is not.",
         "Keep their own words for the moment, the number and the underlined sentence. Sharpen everything else.",
         "Weave the underlined sentence in as a natural line of the story, ideally straight after the moment. Never write \"My aim is that clients say…\", never write \"I want to hear…\" or anything like it, never put it in quotation marks, never put their name in the third person. "
         "In the one-page story it is already the headline, so the paragraphs don't repeat it.",
         "Credentials get one clause at most (\"In fifteen years and 150 business owners, I've seen…\"). They never replace the outcome number. Never open with \"I have X years of experience\".",
         "Say each point once.",
         "Short sentences that are easy to say out loud. Warm, direct Indian English.",
         "End on what changes for the client, in plain words: not \"a strong foundation for AI\", but \"so their team actually uses what they paid for\".",
         "Cut every sentence any consultant in India could say.",
         "Never use these words: passionate, value addition, result-oriented, seasoned professional, synergy, dynamic, leverage, solutions, best practices. Never a list of skills.",
         "Never invent a fact, number, client, result or moment. Never use years, client counts or industries in place of an outcome number. If there is no outcome number, use a plain outcome in words. Never write placeholders in square brackets.",
         "The profile is only to understand them: never add a claim from it that is not in their notes.",
         "If they are still in a job, keep the employer's name out and round the numbers.",
         "If the notes are in Hindi or a mix of languages, write in English but keep any phrase of theirs that carries the feeling.",
         "If they tell several stories, use the problem people called them about most often, not the most impressive one.",
         "Write in the first person, as them talking. Never about them in the third person.",
     ],
     "outputs": [
         {"key": "spoken", "title": "Your 60-second story", "layout": "text", "speak": True,
          "sections": [{"key": "script", "title": "", "kind": "para", "words": [120, 160], "speak": True,
                        "note": "120 to 160 words, in short paragraphs that follow the breath, first person, no bullet points. "
                                "Write [pause] exactly once, right after the moment. Weave the underlined sentence in straight after it."},
                       {"key": "line", "title": "", "kind": "quote", "hidden": True,
                        "note": "The one sentence of the script that carries the underlined sentence, copied character for character from the script."},
                       {"key": "short", "title": "Your 20-second version", "kind": "para", "words": [40, 55], "speak": True,
                        "note": "40 to 55 words, one paragraph: the problem, the underlined sentence, and who they help. For rooms where everyone introduces themselves."},
                       {"key": "oneliner", "title": "Your one-liner", "kind": "quote", "words": [5, 20],
                        "note": "20 words or fewer, for a LinkedIn headline, a WhatsApp introduction or an email signature."},
                       {"key": "moment_cue", "title": "", "kind": "quote", "words": [3, 14], "hidden": True, "optional": True,
                        "note": "The moment, in a few of their own words, as a memory cue (e.g. \"One March, ₹40 crore stuck with customers\")."}]},
         {"key": "page", "title": "Your one-page story", "layout": "onepage",
          "sections": [{"key": "help_line", "title": "", "kind": "quote", "words": [6, 25],
                        "note": "One line: \"I help [who] to [what changes].\" It starts with \"I help\"."},
                       {"key": "problem", "title": "The problem I kept seeing", "kind": "para", "words": [40, 80], "count": 1},
                       {"key": "moment", "title": "The moment it became clear", "kind": "para", "words": [50, 100], "count": 1, "optional": True,
                        "note": "The one moment in their notes, with only what they wrote about it. If they gave none, leave this empty."},
                       {"key": "why_now", "title": "Why I do this now", "kind": "para", "words": [40, 90], "count": 1},
                       {"key": "figure", "title": "", "kind": "quote", "words": [1, 8],
                        "note": "Their number as a short figure to set apart (e.g. \"92 to 54\"). With no number, a plain outcome in at most eight words."},
                       {"key": "caption", "title": "", "kind": "quote", "words": [3, 22],
                        "note": "One line under the figure saying what it is (e.g. \"days of money stuck with customers, brought down in my last company\")."}]},
         {"key": "use", "title": "Where to use it, and how", "layout": "a4",
          "sections": [{"key": "where", "title": "Where to use it, and how", "kind": "rows", "count": [6, 9],
                        "cols": ["Situation", "Which version", "How long", "How to lead in", "How to hand over"],
                        "note": "At least these rows, in this order, written for this consultant and their kind of client: a first client meeting, after "
                                "the greetings and before any insight or questions (60-second; one minute; \"Before we start, let me tell you why I do this work.\"; "
                                "\"Does any of that sound familiar here?\"); someone asks \"So what do you do?\" at an event, a dinner or a family function "
                                "(20-second; 20 seconds; no lead-in needed; a question back: \"What about you?\"); being introduced as a speaker or on a panel "
                                "(one-page, sent to the host in advance; the host reads the one-liner and the first paragraph; none; begin with the problem, not the CV); "
                                "LinkedIn (one-liner as the headline, one-page text as the About section; n/a; n/a; n/a); an email or letter to someone new "
                                "(the problem and the repeatable sentence, in two sentences; the first two lines of the email; then the reason for writing; a clear next step); "
                                "a proposal (one line on the \"How we'll work\" slide; one line; n/a; n/a). Each row has exactly five cells; no header row."},
                       {"key": "not_when", "title": "When not to use it", "kind": "bullets", "code": True},
                       {"key": "say", "title": "How to say it", "kind": "bullets", "code": True},
                       {"key": "checks", "title": "The check", "kind": "checks", "count": 9, "hidden": True,
                        "note": "One item for each of the nine points, in order (n 1 to 9), judged honestly against the finished 60-second story you wrote, not the notes: "
                                + "; ".join(f"{i + 1}. {p}" for i, p in enumerate([
                                    "Starts with the problem, not the designation", "Has one moment you can see",
                                    "Has a cost: money, time, people or reputation", "Has one outcome number (not years or client counts)",
                                    "Makes the client the hero", "Ends with who they help and what changes for them",
                                    "Has one sentence a client would repeat to their boss", "Takes 30 to 60 seconds out loud",
                                    "Sounds like them talking, not like a brochure"]))
                                + ". For a point not met: what is missing, and the one question that would fix it, both said to the consultant as \"you\". "
                                  "For a point met, both empty; and where their notes lacked it but the story now has it, fixed: \"You wrote X; your story now says Y.\""},
                       {"key": "practice", "title": "Your practice for today", "kind": "bullets", "code": True}]},
     ],
     "musts": []},
    {"key": "client_brief", "n": 2, "day": 2, "by": "10:20 AM", "name": "Client Brief", "doc": "client brief",
     "purpose": "Whether this dream client is worth pursuing, who to approach, why now, what it could be worth to them, and exactly "
                "what to say and send. Private: it is never sent to the company.",
     "reads": ["profile", "levels", "origin_story"], "research": True, "dream": True, "max_tokens": 14000, "loose_schema": True,
     "audience": "This is a private preparation document for the consultant. It is never sent to the company.",
     "voice": "Speak to the consultant as \"you\" in all guidance. Write the openings, messages and letter in the consultant's own first-person voice.",
     "fields": [
         {"key": "company", "type": "line", "label": "Company name", "need": True, "hint": "A real company you would love to work with. We never contact them.",
          "example": "Tata Steel", "ask": "Which company is your dream client?"},
         {"key": "website", "type": "line", "label": "Company website", "hint": "It helps the research find the right company.", "example": "tatasteel.com"},
         {"key": "place", "type": "line", "label": "City or country", "hint": "Optional.", "example": "Jamshedpur, India"},
         {"key": "role", "type": "line", "label": "The decision-maker: their role", "need": True, "hint": "For example CFO, founder, head of operations.",
          "example": "Chief Financial Officer", "ask": "Who is the decision-maker you want to reach? Their role is enough."},
         {"key": "person", "type": "line", "label": "Their name, if you know it", "hint": "Optional.", "example": ""},
         {"key": "measured", "type": "text", "label": "What they are measured on", "hint": "The numbers their boss or board judges them by.",
          "example": "Cash flow, cost per tonne, the month-end close date."},
         {"key": "worries", "type": "text", "label": "What keeps them up at night", "hint": "As you imagine it.",
          "example": "Missing the guidance the market was given."},
         {"key": "decides", "type": "text", "label": "How they decide", "hint": "Alone, with the board, on data, on trust…",
          "example": "Builds a case with the team, then takes it to the MD."},
         {"key": "dials", "type": "dials", "label": "The four dials for this person", "need": True, "hint": "Pick one side of each dial.",
          "example": "", "ask": "Set the four dials for this person: trust, saying it, deciding and time.",
          "dials": [{"key": "trust", "label": "Trust", "options": [["relationship", "Relationship first"], ["task", "Task first"]]},
                    {"key": "saying", "label": "Saying it", "options": [["softly", "Softly"], ["straight", "Straight"]]},
                    {"key": "deciding", "label": "Deciding", "options": [["top", "The top decides"], ["group", "The group decides"]]},
                    {"key": "time", "label": "Time", "options": [["flexible", "Flexible"], ["fixed", "Fixed"]]}]},
         {"key": "problem", "type": "text", "label": "Their biggest problem, in their words", "need": True, "words": 8,
          "hint": "As the client would say it, not as you would.", "example": "Our numbers come in so late that we are always explaining last month.",
          "ask": "What is the biggest problem this decision-maker has, said the way they would say it?"},
         {"key": "way_in", "type": "text", "label": "Your way in: who in your network knows someone there", "hint": "A name, and how they know them. Leave it empty if no one.",
          "example": "Rakesh Menon, my old colleague, now in their procurement team."},
         {"key": "first_line", "type": "text", "label": "Your first line to this person", "hint": "What you would say first.",
          "example": "Most finance teams I meet spend the first week of every month rebuilding last month."},
     ],
     "rules": [
         "Facts about the company and the people in it come only from <facts>, each cited with its id; never from memory.",
         "Date every fact you use. A fact marked old (over a year) is called old where it is used.",
         "Where the facts say sources disagree, say so and don't quote either figure as fact.",
         "Never invent a number, a quote, a person or an event. An estimate is labelled as an estimate, with its working and assumptions shown.",
         "About the decision-maker, only professional, public information: role, career, and what they said publicly. Nothing about family, health, home, personal life or politics.",
         "The reality check: compare the company with the consultant's niche and offer. If the company is far larger than their niche, say so plainly and "
         "kindly, and suggest the realistic way in: a division, subsidiary, plant or business unit that matches the niche, or the company's suppliers or dealers.",
         "If the named decision-maker is out of reach for a first approach (a CFO or CEO of a very large group), name the better first contact by role, "
         "and by name only if a fact gives it.",
         "Never tell the consultant to drop their dream client: give an honest fit view and a better way in, and leave the choice to them.",
         "Never write anything that suggests the brief is for the company. Nothing in it is sent or scheduled.",
         "The consultant's first line (if they gave one) is kept as the first line of the opening when it is good.",
         "Wikipedia and wiki sites only when nothing better exists, and say so.",
     ],
     "outputs": [
         {"key": "brief", "title": "Client Brief", "layout": "a4",
          "sections": [
              {"key": "summary", "title": "The brief on one page", "kind": "summary",
               "note": "fit: strong, medium or stretch (compare their niche, the size of this company's problem, how reachable the decision-maker is), "
                       "fit_why one line; why_now: the single best reason to approach this month, tied to a dated event from <facts> (cite it in source); "
                       "start_with: the person or role to approach first; first_move: one sentence; worth: the rough figure from the value hypothesis, "
                       "called an estimate."},
              {"key": "glance", "title": "The company at a glance", "kind": "facts", "count": [0, 6],
               "note": "Four to six short facts: what they sell and to whom, size, ownership, leadership, key locations."},
              {"key": "changed", "title": "What has changed recently, and why it matters to you", "kind": "events", "count": [0, 5],
               "note": "Three to five dated events from <facts>; for each, one line on what it means for the consultant's problem: the angle, not the news."},
              {"key": "mention", "title": "", "kind": "quote", "words": [0, 40], "note": "The one event to mention when they reach out, and why."},
              {"key": "person", "title": "The decision-maker", "kind": "para", "words": [30, 120],
               "note": "The named person (or the role): role, career path, years in role, from <facts> only. If nothing is public, say so."},
              {"key": "said", "title": "What they have said publicly", "kind": "facts", "count": [0, 3],
               "note": "Two or three things the decision-maker said publicly that touch the consultant's problem, each with its source; empty if nothing public."},
              {"key": "measured", "title": "What they are likely measured on, and what likely worries them", "kind": "para", "words": [30, 110]},
              {"key": "dials", "title": "The four dials for this person", "kind": "dialrows", "count": 4,
               "note": "Trust, Saying it, Deciding, Time, in that order: the setting (start from the consultant's own), the reason, and differs: true "
                       "where the research suggests a different setting (then say so gently in the reason)."},
              {"key": "others", "title": "Who else matters", "kind": "people", "count": [2, 3],
               "note": "Two or three other roles who influence the decision or could be a better first contact; a name only if <facts> gives it (cite it)."},
              {"key": "hypotheses", "title": "Where your problem shows up", "kind": "hypotheses", "count": 3,
               "note": "Three hypotheses to test (never findings) about where the consultant's problem lives in this company, each with the public sign behind it."},
              {"key": "value", "title": "What it could be worth to them", "kind": "value", "estimate": True,
               "note": "The value hypothesis: a rough estimate, in the company's own numbers from <facts> (cite them in the working), of what solving it could "
                       "be worth. figure: the estimate, said as an estimate, as a rupee figure or range; working: the steps, each with its numbers; assumptions: "
                       "every assumption, marked. Where a number isn't public, choose a modest, conservative assumption yourself (a range is fine), "
                       "label it as an assumption and carry it through: the figure is always reached, never a blank."},
              {"key": "opening", "title": "A 60-second opening for this person", "kind": "para", "words": [110, 170], "speak": True,
               "note": "Built from the consultant's origin story and set to the four dials, first person, said aloud. Keep their own first line first if it is good."},
              {"key": "first_lines", "title": "Three other first lines", "kind": "firstlines", "count": 3,
               "note": "One question, one observation from the research (cite it), one from the consultant's experience."},
              {"key": "dont", "title": "Three things not to say to this person", "kind": "pairs", "count": 3, "cols": ["Don't say", "Why"]},
              {"key": "connect", "title": "How they connect", "kind": "para", "words": [0, 80],
               "note": "Only if the consultant named someone in their way in: how that person likely connects to the company. Otherwise empty."},
              {"key": "intro", "title": "Your introduction request", "kind": "quote", "words": [0, 90], "copy": True,
               "note": "Only if they named someone: a ready-to-copy WhatsApp message to that person, three or four lines, warm, with the one reason now. Otherwise empty."},
              {"key": "routes", "title": "Two realistic routes in", "kind": "pairs", "count": [0, 2], "cols": ["Route", "How"],
               "note": "Only if they named no one: two realistic routes (second-degree connections, an industry association, a conference where this person "
                       "speaks, the company's auditors or bankers). Otherwise empty."},
              {"key": "letter", "title": "Your approach letter", "kind": "letter", "copy": True,
               "note": "To the first contact, under 250 words: why_company opens with one researched insight with a real number (cite it in source); "
                       "why_you: two lines from the origin story ending with their outcome number (if they have one); discuss: three short points from the "
                       "hypotheses. The next step is added for you."},
              {"key": "find_out", "title": "What to find out in the first meeting", "kind": "bullets", "count": [3, 5],
               "note": "Three to five questions that would confirm or kill the hypotheses."},
              {"key": "alternatives", "title": "If this isn't the right first client", "kind": "alternatives", "count": [0, 3],
               "note": "Two or three real companies from <facts> (about: alternative) that fit the niche better or are easier to reach, each with one line "
                       "on why and its source. Empty if the fit is strong."},
          ]},
     ],
     "musts": []},
    {"key": "meeting_brief", "n": 3, "day": 2, "by": "11:35 AM", "name": "Meeting Brief", "doc": "meeting brief",
     "purpose": "A plan to hold before you walk into the first meeting: what to say, what to ask, what to listen for, what they will ask you, "
                "how to close and what to send afterwards. Private: it is never sent to the company.",
     "reads": ["profile", "levels", "dream_client", "client_brief", "origin_story"], "max_tokens": 12000, "loose_schema": True, "facts_from": "client_brief",
     "allow_numbers": "70% 30%",              # they talk seventy percent, you talk thirty: the session's own rule, not a claim
     "audience": "This is a private preparation document for the consultant's first meeting. It is never sent to the company.",
     "voice": "Speak to the consultant as \"you\" in all guidance. Write anything they will say or send in their own first-person voice.",
     "fields": [
         {"key": "next_step", "type": "line", "label": "The one next step I want from this meeting", "need": True,
          "hint": "Name it as your diagnostic: what, and how long.", "example": "Agreement to a two-week review of month-end close",
          "ask": "What is the one next step you want from this meeting?"},
         {"key": "first_line", "type": "text", "label": "My first line", "need": True, "hint": "The first thing you will say, about them.",
          "example": "Most finance teams I meet spend the first week of every month rebuilding last month.",
          "ask": "What is the first line you will say when the meeting starts?"},
         {"key": "insight", "type": "text", "label": "My one insight", "need": True, "words": 8,
          "hint": "Something you have noticed about their world, and what you have seen many times.",
          "example": "Most delays aren't in the plant; they're in the approval chain above it.",
          "ask": "What is the one insight you will bring to this meeting?"},
         {"key": "questions", "type": "list", "n": 7, "label": "My seven questions", "need": True, "hint": "Seven separate questions.",
          "example": "What happens today when a plant head wants to change a process?",
          "ask": "Please write all seven questions you plan to ask."},
         {"key": "fee_answer", "type": "text", "label": "What I will say if asked my fee", "hint": "Park it calmly until you understand enough.",
          "example": "It depends on what we find today. Let me understand the problem first, and I'll come back with a clear figure."},
     ],
     "rules": [
         "Trust is earned before you speak: the introduction is never longer than 60 seconds (about 140 words).",
         "The insight has three parts: \"I noticed…\" (a specific fact from the client's world, with a number or a name, from <facts> or the Client "
         "Brief, cited), \"In my experience…\" (a pattern the consultant has seen many times), and \"Is that what you're seeing?\" (always a question, "
         "never a verdict). A general belief is not an insight: rewrite it into the three parts with a real fact.",
         "The seven questions climb a ladder in this order: Context, Priority, Problem, Cost, Tried, People, Success. Keep every one of the "
         "consultant's questions in their own wording (sharpen at most), each on its rung. If a rung is missing, above all Cost or Success, "
         "add a question for it, marked suggested.",
         "They talk seventy percent, you talk thirty. Don't solve it in the first meeting: the next step is always the diagnostic, Level 1 of "
         "the offer, with its name, a fixed length and a fixed fee.",
         "Hard questions are answered honestly with a short story from the consultant's own career: acknowledge, tell the story with a number, "
         "bridge it to their business, then check \"Does that answer it?\". Never claim experience the consultant does not have.",
         "Don't repeat the Client Brief, and don't fill space with facts the decision-maker already knows about their own company: use the "
         "research only where it sharpens the insight or a question.",
         "If the Client Brief recommended a different first contact (for example a business-unit finance head rather than the group CFO), "
         "write the meeting for that person.",
         "Never invent facts, numbers, clients or experience. Never send or schedule anything.",
     ],
     "outputs": [
         {"key": "brief", "title": "Meeting Brief", "layout": "a4",
          "sections": [
              {"key": "summary", "title": "The meeting on one page", "kind": "msummary",
               "note": "name and role: the person this meeting is with (the Client Brief's recommended first contact; a name only if it is known); "
                       "dials: the four dials in one line, e.g. \"Task first, straight, the group decides, time fixed\"; next_step: Box 1 named as "
                       "their diagnostic; insight: the insight in one line; listen_for: the one signal that the problem is real for them."},
              {"key": "plan", "title": "The plan: 45 minutes in five moves", "kind": "moves", "count": 5,
               "note": "Open, The insight, Seven questions, Play it back, One next step, in that order: what you do, and what you say (first person). "
                       "The minutes are fixed (2, 3, 25, 5 and 5): never another number of minutes in what you do."},
              {"key": "first_line", "title": "The first line", "kind": "firstline",
               "note": "theirs: Box 2 word for word; about_them: true if it is about the client; better: if it is about the consultant, the same "
                       "line rewritten to be about the client, else empty."},
              {"key": "intro", "title": "Your 60-second introduction", "kind": "para", "words": [70, 140], "speak": True,
               "note": "From the origin story, set to this person's four dials: task first and straight, lead with the problem and the number "
                       "and keep the story to two sentences; relationship first, begin with respect for what they have built."},
              {"key": "handover", "title": "Then hand over to them", "kind": "quote", "words": [6, 30],
               "note": "One sentence, e.g. \"Before I say more, I'd like to hear how it looks from your side.\""},
              {"key": "insight", "title": "The insight", "kind": "insight3", "copy": True,
               "note": "noticed: \"I noticed…\" with a real fact, number or name (source: its fact id); experience: \"In my experience…\"; "
                       "question: \"Is that what you're seeing?\" or close to it, always a question."},
              {"key": "behind", "title": "The facts behind it", "kind": "facts", "count": [1, 3],
               "note": "The sourced, dated facts the insight rests on."},
              {"key": "if_agree", "title": "If they agree", "kind": "quote", "words": [5, 35], "note": "The follow-up question."},
              {"key": "questions", "title": "Your seven questions", "kind": "ladder", "count": [7, 9],
               "note": "Every one of their questions, on its rung, in ladder order; a question you add for a missing rung has own: false."},
              {"key": "asked", "title": "What they will ask you", "kind": "pairs", "count": [5, 7], "cols": ["They may ask", "Your answer"],
               "note": "Always: \"What will this cost?\" (park it calmly with Box 5; if they insist, the Level 1 diagnostic fee only, once set); "
                       "\"Have you worked with a company our size?\" (honest, a short story from their career, bridged to why the diagnostic "
                       "starts small); the insider question (name who the company already uses, such as the group's IT company, its auditors "
                       "or a large firm, then why you and not them, criticising no one); and, where their work touches tools, \"Are you tied "
                       "to any software vendor?\". Answers in the first person, short and honest, from their own notes on vendor ties and the "
                       "largest companies they have worked with (vendor_ties and larger_clients in <profile>); where those aren't given, leave that answer empty."},
              {"key": "dont", "title": "What not to say", "kind": "pairs", "count": [3, 5], "cols": ["Don't say", "Why"]},
              {"key": "short", "title": "If the meeting is cut to 15 minutes", "kind": "short15", "copy": True,
               "note": "The first line, the insight in one or two sentences, the three most important questions (normally Problem, Cost and "
                       "Success), and the next step."},
              {"key": "followup", "title": "After the meeting: your follow-up note", "kind": "email", "copy": True,
               "note": "Same-day email, under 150 words, first person: subject; thanks (one line); heard: three bullets with gaps in square "
                       "brackets for their exact words, e.g. \"[their words on …]\"; next_step: the next step agreed, with a gap for its date; "
                       "others: one line naming who else they mentioned should be involved, with a gap; close: the sign-off with the name."},
          ]},
     ],
     "musts": []},
    {"key": "diagnostic", "n": 4, "day": 2, "by": "1:50 PM", "name": "My Diagnostic", "doc": "diagnostic",
     "purpose": "Your framework as a paid product: the first level of your offer, with your name on it, that you could sell to a client "
                "next week. A one-page product sheet, your guide to running it, the one-page report and a short pre-read.",
     "reads": ["profile", "levels", "dream_client", "client_brief", "meeting_brief", "origin_story"], "max_tokens": 9000, "loose_schema": True,
     "voice": "In the guide, speak to the consultant as \"you\". The product sheet, the report and the pre-read are the consultant's own "
              "client documents, in their voice (\"we\" for their practice).",
     "no_event_labels": True, "parts": {"sheet": "Product sheet"},
     "fields": [
         {"key": "framework", "type": "line", "label": "Framework name", "need": True, "hint": "Your Signature Framework.", "example": "The Founder-Free Plant",
          "ask": "What is your framework called?", "prefill": "method"},
         {"key": "stages", "type": "stages", "label": "The stages of my framework", "need": True, "hint": "Three to five stages, each with a name.",
          "example": "Decide", "ask": "Please name each stage of your framework (three to five)."},
         {"key": "questions", "type": "stagepick", "n": 10, "label": "My ten client questions", "need": True,
          "hint": "For each, pick the stage it belongs to.", "example": "Who signs off on a change under ₹5 lakh?",
          "ask": "Please write all ten questions and pick a stage for each."},
         {"key": "name", "type": "line", "label": "Name for my diagnostic", "hint": "Optional. Otherwise it is your framework's name plus Diagnostic.", "example": ""},
     ],
     "rules": [
         "A diagnostic is not a free survey the client fills in: it is a fixed-length, fixed-fee piece of work the consultant runs (interviews, "
         "data, analysis and a one-page report). Everything must make it look and feel worth paying for.",
         "It must match the next step promised in the Meeting Brief (in <earlier_work>), if there is one: same focus, same length.",
         "The ten questions, checked against the rules taught: every stage has at least two; each gets a number, a process or a story; at "
         "least four get a number and at least two a story; one is about after (what they would do once it is solved); the client's words, "
         "no jargon; every question feeds a line of the report.",
         "Yes/no questions and 1-to-5 ratings collect opinions, not evidence: keep the consultant's version and give a stronger version beside "
         "it (a number or a story). Never silently replace a question.",
         "No event labels anywhere: no \"Day 2\", no \"My Diagnostic\", nothing that shows it was made at a workshop.",
         "Never a square-bracket placeholder on the product sheet. In the report, a figure nobody knows is left empty (it shows as \"from the "
         "diagnostic\"); a likely finding from the Client Brief or Meeting Brief is marked to_confirm.",
         "Never invent a client fact, number or finding. The report's recommended next step is Level 2 or Level 3 of their offer, never Level 1.",
         "Read every sentence for this consultant's own field: no words left over from other examples or industries.",
     ],
     "outputs": [
         {"key": "product", "title": "How my diagnostic works", "layout": "a4",
          "sections": [
              {"key": "question", "title": "The question it answers", "kind": "quote", "words": [8, 35],
               "note": "One line, written for their kind of client."},
              {"key": "length", "title": "How long it takes", "kind": "quote", "words": [1, 6],
               "note": "Two to four weeks, matching the Meeting Brief's promise, e.g. \"Three weeks\"."},
              {"key": "weeks", "title": "What happens, week by week", "kind": "pairs", "count": [2, 4], "cols": ["Week", "What happens"]},
              {"key": "gets", "title": "What you get", "kind": "bullets", "count": 3,
               "note": "The one-page report, the three priorities in order of value, and a findings conversation, in their words."},
              {"key": "needs", "title": "What we need from you", "kind": "bullets", "count": 3,
               "note": "A named contact person, access to the listed documents, and two or three hours of the team's time."},
              {"key": "preread", "title": "Before we meet: a short pre-read", "kind": "bullets", "count": [3, 5],
               "note": "At most five questions the client answers before the first conversation, using the stories and numbers from the ten "
                       "questions, never ratings."},
          ]},
         {"key": "guide", "title": "The diagnostic guide", "layout": "a4",
          "sections": [
              {"key": "questions", "title": "Your ten questions", "kind": "dguide", "count": [10, 14],
               "note": "Every one of their questions, in their words, under its stage (own: true); type: number, process, story, yes_no or "
                       "rating; for a yes_no or rating, stronger: the stronger version and stronger_type, else both empty. Add a question "
                       "(own: false) for anything the checks find missing: a stage with fewer than two, fewer than four numbers, fewer than "
                       "two stories, no after question."},
              {"key": "data", "title": "The data request", "kind": "pairs", "count": [5, 8], "cols": ["Ask for on day one", "Stage"],
               "note": "Documents or numbers to ask the client for on day one, each tied to a stage."},
          ]},
         {"key": "report", "title": "The one-page report", "layout": "a4",
          "sections": [
              {"key": "question", "title": "The question", "kind": "quote", "words": [6, 35], "note": "What this diagnostic answered for the dream client."},
              {"key": "today", "title": "Where you are", "kind": "rnums", "count": [2, 3],
               "note": "Two or three numbers that describe today; value empty when unknown; to_confirm true for a likely figure."},
              {"key": "target", "title": "Where you could be", "kind": "quote", "words": [5, 35], "note": "The target, with a date."},
              {"key": "found", "title": "What we found", "kind": "rfound",
               "note": "One block per framework stage, in order: score out of 5 (0 when not yet known), one line of likely evidence, to_confirm true."},
              {"key": "costing", "title": "What it is costing", "kind": "quote", "words": [0, 30],
               "note": "In rupees, per month or per year, only if the Client Brief gives the basis; else empty."},
              {"key": "priorities", "title": "The three priorities", "kind": "rprio", "count": 3,
               "note": "In order of value, each with its stage and the result to expect."},
              {"key": "owners", "title": "Who owns what", "kind": "pairs", "count": [2, 4], "cols": ["Owner", "What they own"], "optional": True,
               "note": "a: the role on the client's side (a role, never \"add name\"); b: the one thing they own, in a short line tied to a priority. Never "
                       "a role with nothing beside it."},
              {"key": "watch", "title": "The three numbers to watch", "kind": "bullets", "count": 3},
              {"key": "next", "title": "The recommended next step", "kind": "quote", "words": [8, 40],
               "note": "Level 2 or Level 3 of their offer, by its name; never Level 1."},
          ]},
     ],
     "musts": []},
    {"key": "proposal", "n": 5, "day": 2, "by": "3:55 PM", "name": "Proposal", "doc": "proposal",
     "purpose": "Your storyboard as a proposal deck the client would want to say yes to: their story as problem, tension and resolution, "
                "with you in one line near the end. Plus a private note on what to fix, how to present it and the email to send after.",
     "reads": ["profile", "levels", "dream_client", "client_brief", "meeting_brief", "diagnostic", "origin_story"], "levels": True,
     "max_tokens": 11000, "loose_schema": True, "parts": {"note": "Private note"},
     "voice": "The deck is the consultant's own, written to the client: \"you\" is the client, \"we\" or \"I\" the consultant. The private "
              "note speaks to the consultant as \"you\".",
     "fields": [
         {"key": "storyboard", "type": "storyboard", "n": 10, "label": "My ten-slide storyboard", "need": True,
          "hint": "For each slide, the headline (a full sentence that makes a point) and the one line under it.",
          "slides": ["Title: the outcome, with a number and a time", "What you told us", "What it is costing", "What we found",
                     "The cost of waiting", "The way forward", "What changes for you", "How we'll work", "Ways forward",
                     "One decision, and a date"],
          "example": "Closing month-end in 6 days instead of 10, starting with one business unit, by June.",
          "ask": "Please write all ten headlines of your storyboard, a full sentence each, with the line under each."},
     ],
     "rules": [
         "A proposal is not a quotation: it is the client's story with a happy ending, problem, tension, resolution. The client is the hero; "
         "the consultant appears in one line, near the end (slide 8).",
         "Keep the consultant's headlines. Sharpen one only if it is a label (\"How we get there\", \"12 weeks\", \"Why me\") or breaks a rule. "
         "Every headline is a full sentence that makes a point; read alone, the ten headlines tell the whole story.",
         "Their words before yours: slide 2 quotes the client. If the consultant has not recorded what the client said, use the problem from "
         "the Client Brief, framed as what we understand (told: false).",
         "Every number has a source: the client, the diagnostic, or the Client Brief with its working shown. Never invent one, and never "
         "present the consultant's assumptions as the client's facts.",
         "The deck never shows square brackets, \"add…\", \"to confirm\" or instructions. If a number is missing, write the sentence so it "
         "reads well without it, and list the gap in the private note.",
         "Keep everything consistent with the earlier documents: the diagnostic's name, length and focus as the Meeting Brief promised; the "
         "engagement length as in the level descriptions. If they conflict, use the latest and flag it in the private note.",
         "Write only for this client's world: no words left over from other industries or examples.",
         "Keep the scope believable: a one-person practice does not promise to fix every plant of a large group in twelve weeks. If the scope is "
         "too big for one consultant or for the fee, write the deck around a believable first scope (one process, one unit or one plant) and "
         "say why in the private note.",
         "Never write the consultant in the third person. Never change the fees: they are added for you.",
     ],
     "outputs": [
         {"key": "deck", "title": "Proposal", "layout": "deck",
          "sections": [
              {"key": "s1", "title": "Title", "kind": "pslide", "note": "The client's outcome, with a number and a time. sub: who it is for, in one line."},
              {"key": "s2", "title": "What you told us", "kind": "pslide",
               "note": "quote: the client's own words (told: true), or the problem from the Client Brief framed as what we understand (told: false)."},
              {"key": "s3", "title": "What it is costing", "kind": "pslide",
               "note": "In numbers the client can check; big and big_label: the one large number; working: how it is worked out, if it is an estimate."},
              {"key": "s4", "title": "What we found", "kind": "pslide",
               "note": "The insight from the diagnostic; as no diagnostic has been run with this client, say plainly the diagnostic will confirm it."},
              {"key": "s5", "title": "The cost of waiting", "kind": "pslide", "note": "What another year like this costs."},
              {"key": "s6", "title": "The way forward", "kind": "stagesfor",
               "note": "Their Signature Framework applied to this client, stage by stage: what happens for this client at each stage."},
              {"key": "s7", "title": "What changes for you", "kind": "beforeafter",
               "note": "Before and after, measure by measure, with numbers and a date (by)."},
              {"key": "s8", "title": "How we'll work", "kind": "howwework",
               "note": "Phases with weeks, what we do and what your team does in each, the meeting rhythm, who owns what, and me_line: the "
                       "consultant in one first-person line, their origin one-liner plus their outcome number."},
              {"key": "s9", "title": "Ways forward", "kind": "waysforward",
               "note": "headline; recommended: the name of the level you recommend; how_long: for each level, its exact name, how long it takes, and "
                       "gets: what this client gets from it in one or two lines, the same promise in their world (the consultant's own wording may come "
                       "from another industry: no trucks, sites or shop floors unless this client has them). The names and fees are added for you."},
              {"key": "s10", "title": "One decision, and a date", "kind": "pslide",
               "note": "One decision with a date, e.g. \"A yes to the two-week diagnostic by 20 December, so we start on 6 January\". Never \"a short conversation\"."},
          ]},
         {"key": "note", "title": "Before you send", "layout": "a4",
          "sections": [
              {"key": "gaps", "title": "Gaps to fill before presenting", "kind": "bullets", "count": [0, 6],
               "note": "e.g. \"Ask the CFO how many days close takes today. Slide 3 is stronger with it.\""},
              {"key": "fee_scope", "title": "Checks on the fee and the scope", "kind": "bullets", "count": [1, 4],
               "note": "If a fee is far below a tenth of the value, or below what a client this size sees as credible, or the scope is too big for "
                       "the fee or for one person, say so plainly and suggest the change. Never change the fee."},
              {"key": "consistency", "title": "Consistency with your earlier documents", "kind": "bullets", "count": [0, 4]},
              {"key": "present", "title": "How to present it: ten minutes", "kind": "pairs", "count": 10, "cols": ["Slide", "What you do"],
               "note": "Slide by slide. Linger on 2, 3 and 7; stop talking after 5; on 9 point to the recommended level, say its fee once, then stop; "
                       "ask for the decision on 10."},
              {"key": "email_subject", "title": "Subject", "kind": "quote", "words": [3, 12]},
              {"key": "email", "title": "Your cover email, to send after presenting", "kind": "para", "words": [40, 120], "copy": True,
               "note": "Under 120 words, with no blanks (open with \"Hello,\" when no name is known): thanks; one line on why this matters, in the client's words "
                       "only if they said them (never \"you said\" otherwise); the recommended level and the decision date; "
                       "the PDF attached. First person, with your name at the end."},
          ]},
     ],
     "musts": ["levels_ready"]},
    {"key": "fee_sheet", "n": 6, "day": 2, "by": "5:10 PM", "name": "Fee and Answers Sheet", "doc": "fee and answers sheet", "private": True,
     "purpose": "The one page you keep in front of you in every fee conversation: what the work is worth to this client, your fees as a "
                "small share of it, the exact words to say them, and calm, honest answers to the questions you dread.",
     "reads": ["profile", "levels", "dream_client", "client_brief", "meeting_brief", "diagnostic", "proposal", "origin_story"], "levels": True,
     "max_tokens": 8000, "loose_schema": True,
     "voice": "The card is the consultant's own, in the first person (\"I\", \"my\"). The private flags speak to them as \"you\".",
     "fields": [
         {"key": "fees", "type": "list", "n": 3, "label": "My fee for each level", "prefill": "level_fees",
          "hint": "From Settings › Levels. Change them here if you like; this sheet uses what you write, exactly.",
          "example": "Diagnostic: ₹3,00,000", "ask": "Please write your fee for each level, such as \"Diagnostic: ₹3,00,000\"."},
         {"key": "value_line", "type": "text", "label": "What my work is worth to my dream client", "need": True, "words": 6,
          "hint": "In rupees, in the first year, and how you got there.", "example": "Closing four days faster frees about ₹2 crore of working capital a year.",
          "ask": "What is your work worth to your dream client in the first year, in rupees, and how do you get there?"},
         {"key": "fee_sentence", "type": "text", "label": "The sentence I will use to say my fee", "need": True, "words": 6,
          "example": "The review is two weeks. The fee is ₹3 lakh plus GST.", "ask": "What is the sentence you will use to say your fee?"},
         {"key": "fears", "type": "list", "n": 3, "label": "The three questions I fear most", "need": True, "hint": "For example \"Why are you so expensive?\"",
          "example": "Why are you so expensive?", "ask": "Please write the three questions you fear most."},
         {"key": "stories", "type": "list", "n": 3, "label": "A story from my career for each", "need": True, "words": 8,
          "hint": "A real situation, what happened, and one number.", "example": "A ₹400 crore auto-parts maker…",
          "ask": "Please write a real story from your career for each question: the situation, what happened, and one number."},
         {"key": "dream", "type": "line", "label": "My dream number: the yearly income I want", "need": True, "prefill": "dream_number",
          "hint": "From your settings, if saved.", "example": "₹1,50,00,000", "ask": "What is your dream number: the yearly income you want from your practice?"},
     ],
     "rules": [
         "The page makes one thing obvious: the fee is a small share of what the work is worth to this client.",
         "Each answer uses the consultant's real story: the situation, what happened and the number. Never write a story for them, and never "
         "invent a client, an event, a result, a time period or a number. Where they gave no story, write an honest answer without one "
         "(has_story: false).",
         "Use the fees exactly as set (they are added for you). Describe what the client gets in this client's world. Make the lengths match "
         "the diagnostic and the proposal; if they conflict, use the latest and flag it.",
         "Leave out negotiation tactics, trading scope and walk-away points: they come in the Negotiation Sheet later.",
         "No event labels, no workshop wording, and no square-bracket placeholder on the front: gaps go in the private flags.",
         "Never write the consultant in the third person.",
     ],
     "outputs": [
         {"key": "sheet", "title": "Fee and Answers Sheet", "layout": "a4",
          "sections": [
              {"key": "fees", "title": "My fee, by level", "kind": "levels", "code": True, "hidden": True},
              {"key": "worth", "title": "What it's worth", "kind": "worth",
               "note": "figure: the value to this client in the first year, in rupees (a range is fine), from their value line, the diagnostic or "
                       "the Client Brief's value estimate; working: one line, saying where each figure came from; estimate: true if any figure is one."},
              {"key": "levels_rows", "title": "My three levels", "kind": "lvrows", "count": 3,
               "note": "For each level, in order: gets (what this client gets, in their world, at most 12 words) and how_long (matching the diagnostic and proposal)."},
              {"key": "payment", "title": "How payment works", "kind": "quote", "words": [8, 45],
               "note": "One line, split by phase, e.g. \"Level 1: half at the start, half on the report. Level 2: a third at the start, then a third at each milestone.\""},
              {"key": "say", "title": "How I say it", "kind": "sayit", "count": 3,
               "note": "For each level, the exact words to say aloud: \"[Name] is [length]. The fee is ₹X lakh, plus GST. For that, you get [the result in "
                       "the client's terms].\" Use the real name, length and fee; no hedge words (only, just, approximately, roughly, we can discuss, "
                       "I'm flexible, since you're one of my first clients, I know it sounds like a lot)."},
              {"key": "answers", "title": "My three answers", "kind": "answers4", "count": 3,
               "note": "For each feared question, in order: acknowledge (\"Fair question.\" never arguing), story (their real story in their words, shortened to at most "
                       "60 words, with the situation, what happened and the number; never a detail they didn't write: no vendors, steps, counts or results added), bridge (to this client's business today), check (\"Does that answer it?\"), "
                       "short: the ten-second version; has_story: false if they gave no story or it has no number."},
              {"key": "more", "title": "Two more you may hear", "kind": "pairs", "count": 2, "cols": ["They may ask", "My answer"],
               "note": "Two questions likely from this client, from the Meeting Brief, each with a short honest first-person answer. If it needs a "
                       "story they haven't given, say so in the flags instead of inventing one."},
              {"key": "flags", "title": "Private flags", "kind": "bullets", "count": [0, 6],
               "note": "Short and plain, to the consultant: fee against client size (if so low it may look like a small vendor, say so and suggest "
                       "what to look at; never change it), scope against fee (more than one person can deliver), consistency with the diagnostic, "
                       "proposal and Meeting Brief."},
          ]},
     ],
     "musts": ["levels_ready"]},
    {"key": "engagement_plan", "n": 7, "day": 2, "by": "8:15 PM", "name": "Engagement Kit", "doc": "engagement kit",
     "purpose": "Everything to run your first engagement from the first day to the handover, already drafted: the plan, the kick-off, "
                "every update, and every hard conversation prepared.",
     "reads": ["profile", "levels", "dream_client", "client_brief", "meeting_brief", "diagnostic", "proposal", "fee_sheet", "origin_story"],
     "max_tokens": 16000, "loose_schema": True,
     "voice": "The consultant's voice: \"I\" for what they do, \"you\" or the team's name for the client's work. Never the third person. "
              "The \"for you\" documents speak to the consultant as \"you\".",
     "fields": [
         {"key": "weeks", "type": "weekplan", "label": "My plan, week by week", "need": True, "max": 16,
          "hint": "For each week: the phase it belongs to, what I do, what the client does, what they will see, and the number I watch.",
          "example": "Interviews with the MD and the six plant heads", "ask": "Please write your plan week by week: what you do and what the client does."},
         {"key": "rhythm", "type": "text", "label": "How we meet", "need": True, "words": 6,
          "hint": "Your weekly working meeting (day, time, length, who) and how you update the sponsor.",
          "example": "Tuesdays 10 am, 45 minutes, with the plant heads; an update to the MD every two weeks.",
          "ask": "How will you meet: your weekly working meeting (day, time, length, who) and the sponsor update?"},
         {"key": "scope", "type": "text", "label": "My rule for scope creep", "need": True, "words": 5, "hint": "What I do when the client asks for more.",
          "example": "I write it down and we price it before I start.", "ask": "What do you do when the client asks for more than was agreed?"},
         {"key": "bad_news", "type": "text", "label": "My rule for bad news", "need": True, "words": 5, "hint": "How and when I tell the client something they will not like.",
          "example": "Within 24 hours, in person, with what we do next.", "ask": "How and when do you tell a client bad news?"},
         {"key": "pushback", "type": "text", "label": "My rule for pushback", "need": True, "words": 5, "hint": "What I do when the client disagrees with a finding.",
          "example": "I show the evidence and ask what would change their mind.", "ask": "What do you do when a client disagrees with a finding?"},
         {"key": "scope_request", "type": "text", "label": "The scope change they are most likely to ask for", "need": True, "words": 4,
          "example": "Add the third plant to the review.", "ask": "What is the one scope change this client is most likely to ask for?"},
     ],
     "rules": [
         "Match the proposal exactly: the same level, scope, length and measures. If the handwritten plan conflicts with it, follow the proposal "
         "and list the conflict in \"before\".",
         "Keep the scope believable for one consultant. If the plan promises more than one person can deliver in the time, narrow it (one "
         "process, one business unit, one plant) and say why in \"before\".",
         "Every measure has a starting point and a target with a date. If the starting number is unknown, write \"measured in week 1\" and add "
         "getting it to the week 1 checklist. Never invent a client number.",
         "Every phase names the client's work as well as the consultant's.",
         "Use roles and names from the Meeting Brief and Client Brief: sponsor, owner, day-to-day contact. Where a name isn't known, use the role.",
         "Write only for this client's world: no words left over from other industries or examples.",
         "Never put a square bracket, a placeholder or an instruction in a client-facing document (plan, kickoff agenda and data request, "
         "running, handover). Gaps go in glance.before.",
         "Never promise more than the proposal promised. The scope-change note never offers a lower fee for the same scope.",
     ],
     "outputs": [
         {"key": "plan", "title": "The engagement plan", "layout": "a4",
          "sections": [
              {"key": "goal", "title": "The goal", "kind": "quote", "words": [12, 40], "note": "One sentence: the outcome, a number and a date."},
              {"key": "measures", "title": "How we'll measure success", "kind": "measures3", "count": 3},
              {"key": "roles", "title": "Who does what", "kind": "roles", "count": [4, 7],
               "note": "Sponsor, engagement owner, day-to-day contact, the consultant (\"Me\"), and any other team the plan needs; one line each."},
              {"key": "phases", "title": "The plan", "kind": "phases", "count": [2, 5],
               "note": "The phases with their weeks, and a milestone at the end of each that the sponsor signs off."},
              {"key": "weeks", "title": "Week by week", "kind": "weekplan",
               "note": "One row for each week entered, in order: i_do, team (what your team does), receive (what you receive)."},
              {"key": "scope_in", "title": "What's in", "kind": "bullets", "count": [3, 5]},
              {"key": "scope_out", "title": "What's not", "kind": "bullets", "count": [3, 5]},
              {"key": "meet", "title": "How we meet", "kind": "meetings", "count": 4,
               "note": "The weekly working meeting (day, time, length, who); the update to the sponsor every two weeks (three numbers, one "
                       "decision); the mid-point review; the results review."},
              {"key": "rules", "title": "How we handle the hard moments", "kind": "lines", "count": 3,
               "note": "The consultant's three rules (scope creep, bad news, pushback), in their words, as commitments to the client."},
              {"key": "payment", "title": "Payment by phase", "kind": "quote", "optional": True, "words": [6, 50], "note": "From the fee sheet."},
          ]},
         {"key": "kickoff", "title": "The kick-off pack", "layout": "a4",
          "sections": [
              {"key": "agenda", "title": "Kick-off meeting agenda", "kind": "agenda", "count": [5, 8], "note": "60 minutes in all, item by item with timings."},
              {"key": "attendees", "title": "Who attends", "kind": "bullets", "count": [3, 8]},
              {"key": "decisions", "title": "The decisions to leave with", "kind": "bullets", "count": [2, 4]},
              {"key": "data", "title": "The data and access request", "kind": "datareq", "count": [4, 10],
               "note": "Every document, data source and access needed, each with the client-side owner and the date needed by."},
              {"key": "checklist", "title": "Your week 1 checklist", "kind": "bullets", "count": [6, 14],
               "note": "For the consultant: every task in order, including the calendar invites to send, the people to meet, and the starting numbers to capture."},
          ]},
         {"key": "running", "title": "Running it", "layout": "a4",
          "sections": [
              {"key": "weekly", "title": "Weekly update email", "kind": "updemail", "note": "Filled in for week 1 as an example."},
              {"key": "sponsor", "title": "Sponsor update, every two weeks", "kind": "sponsor"},
              {"key": "mid_agenda", "title": "Mid-point review: agenda", "kind": "bullets", "count": [3, 5]},
              {"key": "mid_judged", "title": "Mid-point review: what will be judged", "kind": "bullets", "count": [2, 4]},
              {"key": "results_next", "title": "Results review: what's next", "kind": "bullets", "count": [2, 4]},
          ]},
         {"key": "hard", "title": "When it gets hard", "layout": "a4",
          "sections": [
              {"key": "scope", "title": "Scope-change note", "kind": "scopenote",
               "note": "Pre-filled for the request they named, ready to send: what's asked, why it matters, what it changes in time, fee and outcome, "
                       "three options (add it now; park it for later; swap it for something in scope at no extra fee), who decides and by when."},
              {"key": "bad", "title": "Bad news, prepared", "kind": "badnews",
               "note": "The bad news most likely in this engagement (from the diagnostic's findings or the plan's risks), in five steps."},
              {"key": "push", "title": "Pushback, prepared", "kind": "pushback",
               "note": "The role most likely to resist (the person who loses something if the plan works)."},
              {"key": "risks", "title": "Risk list", "kind": "risks", "count": 5},
          ]},
         {"key": "handover", "title": "The handover pack", "layout": "a4",
          "sections": [
              {"key": "items", "title": "What you receive at the end", "kind": "pairs", "count": 5, "cols": ["What you receive", "What it is for"],
               "note": "The guides, the owners list, the measures dashboard, a 90-day plan for running it without me, a one-page summary of the results."},
          ]},
         {"key": "glance", "title": "Your engagement at a glance", "layout": "a4",
          "sections": [
              {"key": "calendar", "title": "Week by week", "kind": "calendar",
               "note": "One row for each week entered: the key meeting, the deliverable and the decision."},
              {"key": "payments", "title": "Payment milestones", "kind": "pairs", "count": [1, 5], "cols": ["Milestone", "Invoice date"]},
              {"key": "before", "title": "Before kick-off", "kind": "bullets", "count": [0, 10],
               "note": "Every gap to fill: starting numbers, names, any conflict with the proposal, any narrowing of scope and why."},
              {"key": "next_step", "title": "After the handover", "kind": "quote", "words": [8, 40],
               "note": "One line for the consultant on the natural next step: the next level of their offer, or a monthly review with this client."},
          ]},
     ],
     "musts": ["weeks_match"]},
    {"key": "profile_pack", "n": 8, "day": 3, "by": "11:20 AM", "name": "Profile Kit", "doc": "profile kit",
     "purpose": "What a conference organiser, a CXO's office or a prospective client receives when they ask \"Send me something about you\": "
                "a profile, intro slides, a host's script and bios, each its own file.",
     "reads": ["profile", "levels", "origin_story", "diagnostic"], "max_tokens": 11000, "loose_schema": True,
     "parts": {"slides": "Intro slides", "script": "Host introduction script", "bios": "Bios", "guide": "Private guide to your kit"},
     "voice": "The profile and the slides are in the first person. The host script and the bios are in the third person, using the "
              "consultant's name, and only the pronoun they chose (see the note on how to refer to them); never \"they\" for them.",
     "fields": [
         {"key": "photo", "type": "photo", "label": "Your photo", "hint": "Essential: the profile is built around it. Your Origin Story photo is used if you gave one there.",
          "example": ""},
         {"key": "headline", "type": "line", "label": "My headline", "need": True, "words": 5,
          "hint": "One line.", "example": "I help mid-sized consumer companies cut inventory without losing sales", "ask": "What is your one-line headline?"},
         {"key": "result", "type": "text", "label": "One career result, as a client story", "need": True, "words": 15,
          "hint": "The client's situation, what I did, the result with a number. Name the client only if you're allowed to.", "example": "",
          "ask": "Tell one result as a client story: their situation, what you did, and the result with a number."},
         {"key": "topics", "type": "list", "n": 3, "label": "My three topics", "need": True, "hint": "Subjects I can speak or advise on.", "example": "",
          "ask": "What are the three topics you can speak or advise on?"},
         {"key": "testimonials", "type": "text", "label": "Testimonials",
          "hint": "Two or three short lines from clients, colleagues or seniors you're allowed to quote, each with their name and role. Leave it empty if you have none.",
          "example": ""},
         {"key": "years", "type": "line", "label": "Years in my field", "hint": "Optional, if it adds something.", "example": "26 years in the CFO's chair"},
         {"key": "future", "type": "text", "label": "What I see coming in my field", "hint": "Optional. The next three to five years.", "example": ""},
         {"key": "pronounce", "type": "line", "label": "How to say my name", "hint": "Optional, if people often get it wrong.", "example": "MEE-ra EYE-er"},
     ],
     "rules": [
         "It must read like the profile of a senior advisor from a serious firm, not a workshop handout.",
         "Never invent a testimonial, a client, a result or a credential. Testimonials only as entered, with the name and role given.",
         "Name the client only if their story names them; otherwise describe them (\"a ₹240 crore auto-components maker\").",
         "Numbers: real ones only, from their story, their Origin Story or what they entered. No placeholder anywhere: if a number is "
         "missing, write the result in plain words.",
         "The headline appears once on each page or slide and is never the opening line of the About text.",
         "No event labels and no workshop wording.",
     ],
     "outputs": [
         {"key": "profile", "title": "Profile", "layout": "a4",
          "sections": [
              {"key": "hero", "title": "", "kind": "quote", "words": [6, 22], "optional": True,
               "note": "Page 1's headline: their customer's story with the feeling in it, ending in what changes for the client's team (e.g. \"Family "
                       "manufacturers whose plants run on their own, so approvals stop waiting for the owner\"). It must say something different from "
                       "their one-liner, which sits beneath it."},
              {"key": "numbers", "title": "", "kind": "numbers3", "count": [1, 3], "optional": True,
               "note": "Three numbers in a row, real ones only: the outcome number from the Origin Story, plus years and a count only if they "
                       "were given and add something (e.g. \"₹21 crore released\", \"26 years in the CFO's chair\", \"3 sectors\")."},
              {"key": "about", "title": "About", "kind": "para", "words": [100, 135], "count": 1,
               "note": "Their one-page Origin Story cut to about 120 words, first person, starting with the problem, not the CV."},
              {"key": "framework", "title": "How I work", "kind": "fwstages",
               "note": "Their Signature Framework's stages, in order, each with one line on what happens for the client."},
              {"key": "case", "title": "A client story", "kind": "casebox", "optional": True,
               "note": "Only the career result they entered. If they entered none, every field is empty. figure: the result, as a number only if it is "
                       "an outcome (days, ₹, %, from … to …); a count from the problem (\"5 plants\") is never the figure: then the result in a few words."},
              {"key": "offer", "title": "What clients get", "kind": "lvlines", "count": 3, "note": "Their three levels, one line each. No fees."},
              {"key": "testimonials", "title": "What people say", "kind": "pairs", "count": [0, 3], "cols": ["Said", "Name and role"],
               "note": "Only the testimonials entered, word for word or lightly trimmed; none if none were entered."},
              {"key": "talks", "title": "What I speak and write about", "kind": "talks", "count": 3,
               "note": "One talk per topic: a title that makes people curious (not a topic label), a two-line abstract, who it's for, and "
                       "the formats it suits (keynote, panel, workshop, boardroom session)."},
              {"key": "future", "title": "What I see coming", "kind": "para", "words": [50, 95], "count": 1,
               "note": "Three or four sentences on their field over the next three to five years, with one specific, defensible claim."},
          ]},
         {"key": "slides", "title": "Intro slides", "layout": "deck",
          "sections": [
              {"key": "problem", "title": "The problem I solve", "kind": "probslide",
               "note": "One sentence, and one striking number from their story or Origin Story (empty if there is none)."},
              {"key": "notes", "title": "Speaker notes", "kind": "notes6",
               "note": "Six items, one for each slide (1 name and headline, 2 the problem, 3 the framework, 4 the result, 5 the three talks, "
                       "6 contact): what to say, so the two minutes flows."},
          ]},
         {"key": "script", "title": "Host introduction script", "layout": "a4",
          "sections": [{"key": "script", "title": "", "kind": "para", "words": [105, 150],
                        "note": "45 to 60 seconds read aloud, third person, built from the problem, the result and why they matter to this "
                                "audience. Write EVENT_NAME and TALK_TITLE exactly where the organiser fills in the event and the talk."}]},
         {"key": "bios", "title": "Bios", "layout": "a4",
          "sections": [{"key": "b50", "title": "50 words", "kind": "para", "words": [42, 58], "count": 1, "copy": True},
                       {"key": "b100", "title": "100 words", "kind": "para", "words": [88, 112], "count": 1, "copy": True},
                       {"key": "b200", "title": "200 words", "kind": "para", "words": [180, 220], "copy": True,
                        "note": "Third person, problem-first, with the outcome number."}]},
     ],
     "musts": ["headline_same"]},
    {"key": "negotiation", "n": 9, "day": 3, "by": "3:20 PM", "name": "Negotiation Prep Pack", "doc": "negotiation prep pack", "private": True,
     "purpose": "A private, thorough preparation for the fee conversation with this client: every likely question already heard, what you "
                "will trade and what you won't, and what to say at each moment. Trade scope, never value.",
     "reads": ["profile", "levels", "dream_client", "client_brief", "meeting_brief", "diagnostic", "proposal", "fee_sheet", "engagement_plan"],
     "levels": True, "research": True, "max_tokens": 16000, "loose_schema": True,
     "allow_numbers": "15% 10% 20% 5% 30 45 60 90 days 50% one third two thirds",
     "voice": "Speak to the consultant as \"you\"; every line they will say aloud is in the first person, word for word.",
     "fields": [
         {"key": "tactics", "type": "choices", "n": 3, "label": "The three tactics I will use", "need": True, "hint": "From the tactics taught in the session.",
          "example": "", "ask": "Which three tactics will you use?"},
         {"key": "trades", "type": "list", "n": 4, "label": "What I am willing to trade", "need": True,
          "hint": "Things you can add or remove: timeline, number of sessions, a deliverable, payment terms.", "example": "Two fewer site visits",
          "ask": "What could you add or remove in return for a change: timeline, sessions, a deliverable, payment terms?"},
         {"key": "walkaway", "type": "line", "label": "My walk-away point", "need": True, "hint": "The lowest fee or smallest scope you will accept.",
          "example": "₹6 lakh for the diagnostic alone", "ask": "What is the lowest fee or smallest scope you will accept?"},
         {"key": "next_best", "type": "line", "label": "If there's no deal, my next best route", "hint": "Optional: the next client or route, so you never negotiate from need.",
          "example": "The second company on my Client Brief list"},
     ],
     "rules": [
         "Never suggest lowering the fee for the same scope. Every concession changes scope, terms or timing, and every give has a get.",
         "Never invent a client policy. Procurement practices are labelled as typical for companies like this one (inferred: true) unless a "
         "fact confirms them; cite a fact by its id (source).",
         "Never leave a placeholder. Where a value depends on the client (a date, a split), suggest a default and list it in the checklist.",
         "Fees are the consultant's own, plus GST; they are added for you.",
     ],
     "outputs": [
         {"key": "pack", "title": "Negotiation Prep Pack", "layout": "a4",
          "sections": [
              {"key": "fees", "title": "My levels", "kind": "levels", "code": True, "hidden": True},
              {"key": "deal", "title": "The deal on one page", "kind": "deal",
               "note": "The deal is the one level the proposal recommends, at its own fee: never mix in another level's scope, length or fee, here or in "
                       "the follow-up email. walkaway_sentence: the words to say, word for word; alternative: the best route if "
                       "there's no deal (from their next-best route or the Client Brief's alternatives); protect: the three things that must not "
                       "move (e.g. the fee per stage, the outcome, payment before work starts)."},
              {"key": "who", "title": "Who you're negotiating with", "kind": "whoneg",
               "note": "The decision-maker and the four dials, and what that means for how to negotiate; who else may join (procurement, legal, "
                       "finance, a sponsor), what each cares about and how they usually push."},
              {"key": "buying", "title": "How they are likely to buy", "kind": "buying", "count": [5, 12], "estimate": True,
               "note": "Short points under: signoff (who signs off), procurement (vendor registration, POs, comparison quotes, payment terms of 45 "
                       "to 90 days, MSME rules, TDS, liability, confidentiality and IP clauses: say which apply), budget (where today falls in "
                       "their April-March year, and what it means), pressure (cost-cutting, debt, results, leaders, deals, and how each may show "
                       "up), alternatives (own team, group IT company, Big 4, software vendors, with rough costs labelled as estimates)."},
              {"key": "questions", "title": "The likely questions and pushbacks", "kind": "negq", "count": [15, 24],
               "note": "At least 15, grouped: Price, Value and risk, Scope, Terms, Comparison, Stalling, and This client (any others their data "
                       "suggests). Each: the question, why they're likely to ask it (tied to the research or their data), the answer word for "
                       "word, and what you trade, if anything (\"Nothing\" is fine)."},
              {"key": "trades", "title": "Your trade table", "kind": "tradetbl", "count": [4, 8],
               "note": "From their tradeables and the likely questions. Every row has a get. never: what must not move."},
              {"key": "ladder", "title": "The concession ladder", "kind": "ladder2", "count": [3, 6],
               "note": "In order, from the cheapest to give and most valuable to the client to the most costly (e.g. a longer timeline, remote "
                       "days, a payment split, a smaller first stage, a reduced scope). Never a lower fee for the same scope."},
              {"key": "moves", "title": "Moves in the room", "kind": "moves2", "count": 5,
               "note": "Opening, Anchoring, Silence, Labelling the worry, Conditional language: short guidance with exact words."},
              {"key": "signals", "title": "Signals to read", "kind": "signals", "count": [4, 6],
               "note": "From the Reading the Room session: leaning in, checking a phone, crossed arms, a sudden question about timelines (a buying signal)."},
              {"key": "tough", "title": "When it turns", "kind": "pairs", "count": 3, "cols": ["If", "Do this"],
               "note": "When they go quiet; when they get angry; when procurement is brought in mid-meeting."},
              {"key": "phrases", "title": "Phrases to use, and phrases to avoid", "kind": "phrases",
               "note": "Eight each. Use: \"Let's look at what you'd like to change in the scope.\" Avoid: \"Let me see what I can do on the price.\""},
              {"key": "close", "title": "Closing and after", "kind": "closing",
               "note": "how: summarise what's agreed, confirm the start date, the first payment and the signatory; the follow-up email, ready to "
                       "send, with the agreed scope, fee, payment terms and start date; if there's no deal: the graceful exit line, and when to follow up."},
              {"key": "checklist", "title": "Before you go in", "kind": "bullets", "count": [0, 10],
               "note": "Any defaults you suggested (dates, splits) for the consultant to confirm, and any gaps."},
          ]},
     ],
     "musts": ["levels_ready"]},
    {"key": "retainer", "n": 10, "day": 3, "by": "4:55 PM", "name": "Retainer Proposal", "doc": "retainer proposal",
     "purpose": "Move one client to a monthly partnership: a proposal ready to send, every term filled in, and a private playbook on when "
                "and how to use it, the objections to expect, and how to keep and renew it.",
     "reads": ["profile", "levels", "dream_client", "client_brief", "meeting_brief", "proposal", "fee_sheet", "engagement_plan", "findings"],
     "max_tokens": 14000, "loose_schema": True, "parts": {"playbook": "Private playbook"}, "after": {"playbook": "proposal"},
     "voice": "The proposal is in the consultant's voice (\"I\", \"we\" for the partnership, \"you\" for the client). The playbook speaks to "
              "the consultant as \"you\".",
     "fields": [
         {"key": "monthly", "type": "list", "n": 5, "label": "What the client gets every month", "need": True, "hint": "A list.",
          "example": "Two working sessions", "ask": "What does the client get every month?"},
         {"key": "results", "type": "text", "label": "What we have achieved so far",
          "hint": "Each measure, before and after, as the client would agree it. Leave it empty if there are no results yet: the proposal never claims any for you.",
          "example": "Days to approve a change: 19 before, 3 now"},
         {"key": "option_fees", "type": "list", "n": 3, "label": "The monthly fee for each option", "need": True, "prefill": "retainer_fees",
          "hint": "Care keeps it running; Grow adds one new improvement each quarter; Partner adds a monthly leadership session. Before GST.",
          "example": "Grow: ₹1,50,000", "ask": "What is the monthly fee for each option: Care, Grow and Partner?"},
         {"key": "recommend", "type": "line", "label": "The option I recommend", "hint": "Care, Grow or Partner.", "example": "Grow"},
         {"key": "invoicing", "type": "line", "label": "Invoicing and payment", "need": True, "prefill": "terms_invoicing", "words": 3,
          "hint": "Your standard terms: set once, used every time.", "example": "", "ask": "How do you invoice a retainer, and when is it payable?"},
         {"key": "min_term", "type": "line", "label": "Minimum term", "need": True, "prefill": "terms_min_term", "example": "", "ask": "What is the minimum term?"},
         {"key": "notice", "type": "line", "label": "Notice", "need": True, "prefill": "terms_notice", "words": 3, "example": "", "ask": "What notice does either side give?"},
         {"key": "fee_review", "type": "line", "label": "Fee review", "need": True, "prefill": "terms_fee_review", "example": "", "ask": "How often is the fee reviewed?"},
         {"key": "response", "type": "line", "label": "Response time", "need": True, "prefill": "terms_response", "words": 3, "example": "",
          "ask": "How quickly do you respond to urgent and other issues?"},
         {"key": "out_of_scope", "type": "text", "label": "Out of scope", "need": True, "prefill": "terms_out_of_scope", "words": 3, "example": "",
          "ask": "What is out of scope for a retainer?"},
     ],
     "rules": [
         "The proposal is ready to send: never a placeholder in it. Gaps go in the playbook's \"before you send\".",
         "Never invent results. Results come only from what the consultant wrote under \"What we have achieved so far\": a target or a plan is "
         "not a result.",
         "Never offer a lower fee for the same option. Fees are the consultant's own, plus GST; they are added for you.",
         "The monthly list is built from exactly what was entered.",
     ],
     "outputs": [
         {"key": "proposal", "title": "Retainer proposal", "layout": "a4",
          "sections": [
              {"key": "title", "title": "", "kind": "quote", "words": [6, 18],
               "note": "A title that names the outcome, e.g. \"Keeping Tata Steel's month-end close at 6 days, and getting faster.\""},
              {"key": "achieved", "title": "What we achieved together", "kind": "baresults", "count": [1, 4], "optional": True,
               "note": "The measures, before and after, exactly as the consultant wrote them under \"What we have achieved so far\". None if they wrote none."},
              {"key": "risks", "title": "What's at risk without ongoing care", "kind": "slips", "count": 3,
               "note": "Three specific points for this client (systems change, people move, small faults bring back manual work), each with the cost "
                       "of slipping back where a number is known (else \"\")."},
              {"key": "next", "title": "What's next", "kind": "bullets", "count": [2, 3], "note": "Opportunities the engagement uncovered but did not cover."},
              {"key": "options", "title": "Three ways to keep going", "kind": "options3", "count": 3,
               "note": "Care, Grow, Partner, in that order, built from the monthly list: includes (bullets: what they get, never the fee or the terms) and suits "
                       "(who it suits)."},
              {"key": "quarters", "title": "A year with us", "kind": "quarters", "count": 4,
               "note": "For each quarter: the planned improvement."},
              {"key": "month", "title": "Every month", "kind": "howmonth"},
              {"key": "quarterly", "title": "Every quarter", "kind": "quote", "words": [12, 50],
               "note": "The business review with the sponsor, and the next improvement agreed."},
              {"key": "contact", "title": "Your contact", "kind": "quote", "words": [3, 30], "note": "Who the client's contact is, and how to reach them."},
              {"key": "from_you", "title": "What we need from you", "kind": "bullets", "count": 3,
               "note": "A named owner, data access, and time for the monthly sessions, for this client."},
              {"key": "confidentiality", "title": "Confidentiality", "kind": "quote", "words": [10, 45]},
              {"key": "ownership", "title": "Who owns the work", "kind": "quote", "words": [10, 45]},
          ]},
         {"key": "playbook", "title": "Retainer Playbook", "layout": "a4",
          "sections": [
              {"key": "signals", "title": "Signals this client is ready", "kind": "bullets", "count": [3, 5]},
              {"key": "proof", "title": "Gather the proof", "kind": "bullets", "count": [2, 4]},
              {"key": "slips", "title": "The risks of slipping back", "kind": "bullets", "count": [3, 5]},
              {"key": "why_option", "title": "Why this option", "kind": "quote", "words": [10, 50]},
              {"key": "three", "title": "Rehearse three sentences", "kind": "lines", "count": 3,
               "note": "label: What we achieved / What's at risk / What I recommend; text: the sentence."},
              {"key": "flow", "title": "How to present it", "kind": "moves2", "count": [5, 7],
               "note": "In the results review or a dedicated 30 minutes, never by email first: celebrate the results; ask \"What would worry "
                       "you about the next six months?\"; listen; show the options; recommend one; stop. Exact words."},
              {"key": "email", "title": "The follow-up email", "kind": "email2", "note": "After the meeting, ready to send with the proposal attached."},
              {"key": "objections", "title": "Objections, and what to say", "kind": "pairs", "count": [10, 14], "cols": ["They say", "You say"]},
              {"key": "report", "title": "The monthly report", "kind": "bullets", "count": [3, 5], "note": "A template: three numbers and one improvement."},
              {"key": "review", "title": "The quarterly review agenda", "kind": "bullets", "count": [4, 6]},
              {"key": "renewal", "title": "Renewal", "kind": "quote", "words": [15, 60]},
              {"key": "referral", "title": "Asking for a referral", "kind": "quote", "words": [15, 60],
               "note": "At the first quarterly review, and how, with the exact words."},
              {"key": "before", "title": "Before you send", "kind": "bullets", "count": [0, 8]},
          ]},
     ],
     "musts": []},
    {"key": "findings", "n": 11, "day": 3, "by": "5:55 PM", "name": "Findings Deck", "doc": "findings deck",
     "purpose": "A deck a busy senior executive can understand in five minutes, trust because every claim has evidence, and act on because it "
                "ends with one decision; with a private guide to presenting it.",
     "reads": ["profile", "dream_client", "client_brief", "meeting_brief", "diagnostic", "proposal", "fee_sheet", "engagement_plan"],
     "max_tokens": 14000, "loose_schema": True, "after": {"guide": "deck"},
     "parts": {"guide": "Private presenter guide", "leave": "One-page summary"},
     "voice": "The deck speaks to the client (\"you\", \"we\"). The guide speaks to the consultant as \"you\"; words to say aloud are in the first person.",
     "fields": [
         {"key": "findings", "type": "findings", "n": 3, "label": "My findings", "need": True,
          "hint": "One to three findings: what I found, why it is happening, what it means. Put a number from the client in each: days, hours, ₹, a count or a percentage.",
          "example": "", "ask": "Please write at least one finding: what you found, why it is happening, and so what."},
         {"key": "numbers", "type": "text", "label": "The numbers behind them", "hint": "Every figure you have from the client. Charts are drawn only from numbers written here or above.",
          "example": "Close takes 10 days: 4 reconciling, 3 waiting for approvals, 3 posting"},
         {"key": "basis", "type": "text", "label": "Where the numbers came from", "hint": "The data you reviewed, who you spoke to, and the period.",
          "example": "Close calendar and ERP logs, April to September; five interviews"},
     ],
     "rules": [
         "Every slide title is an action title: a full sentence stating the point, which the slide proves. The titles alone tell the whole story.",
         "A finding's title states the finding, never a recommendation: \"Close takes 10 days; 4 of them are spent reconciling plant "
         "spreadsheets\", not \"Connect the data sources\".",
         "Never invent data. Every figure comes from what the consultant entered or earlier work. If a number isn't there, write the finding "
         "without it. Never a placeholder, an instruction or a highlighted gap in the deck.",
         "At most 30 words of body text on a slide, besides the exhibit.",
         "Use the latest figure for anything counted (stores, staff, plants). A figure a year older than the rest says its date on the slide.",
         "One timeline: the roadmap is 30, 60 and 90 days, and the title, the answer and the guide say the same.",
         "No event labels and no workshop wording.",
     ],
     "outputs": [
         {"key": "deck", "title": "Findings", "layout": "deck",
          "sections": [
              {"key": "title", "title": "", "kind": "quote", "words": [8, 30],
               "note": "The answer, not \"What we found\": what can change, from what to what, by fixing what, starting when (only with numbers given)."},
              {"key": "answer", "title": "The answer on one page", "kind": "fanswer",
               "note": "The main message; lines: one for each finding, the finding alone in at most 18 words, with its number; the recommendation; the decision needed."},
              {"key": "looked", "title": "What we looked at", "kind": "looked", "optional": True,
               "note": "Only what the consultant wrote under \"Where the numbers came from\". Never name people spoken to or data reviewed that they didn't "
                       "write: leave the part empty."},
              {"key": "findings", "title": "Findings", "kind": "finding4", "count": [1, 3],
               "note": "One per finding entered, in order. what: the fact. why: the root cause. so_what: the cost in ₹ or days, or the risk. "
                       "About ten words each. exhibit: one chart built only from the client's numbers (bars: a ranked list; waterfall: where "
                       "time or money goes, parts that add to a total; before_after: two bars); highlight the key bar. Never a rise and a fall "
                       "in one chart: show the amounts instead. With fewer than two numbers, give no items. source: where the data came from, and the period."},
              {"key": "cost", "title": "What it is costing", "kind": "costsum", "estimate": True, "optional": True,
               "note": "The findings added up into one number for a year. rows: each finding's cost with the working shown from the numbers "
                       "entered. If the numbers don't support a cost, give no rows."},
              {"key": "waiting", "title": "The cost of waiting", "kind": "fslide", "optional": True, "note": "What another quarter or year costs, and what gets harder."},
              {"key": "recommend", "title": "What we recommend", "kind": "recs",
               "note": "Three actions in order, each linked to the finding it fixes (fixes: its number), with benefit and effort from 1 to 5."},
              {"key": "roadmap", "title": "The roadmap", "kind": "road90", "note": "30, 60 and 90 days: the milestone, and the measure that will show progress."},
              {"key": "decision", "title": "The decision we need", "kind": "decide",
               "note": "One decision, the owner on their side, and the date. Use defaults from the engagement plan."},
              {"key": "appendix", "title": "Appendix", "kind": "bullets", "count": [0, 5], "note": "Optional: method and assumptions."},
          ]},
         {"key": "guide", "title": "Presenter guide", "layout": "a4",
          "sections": [
              {"key": "notes", "title": "What to say on each slide", "kind": "fnotes",
               "note": "Two or three sentences for each slide: title, answer, looked, finding1 (finding2, finding3), cost, waiting, recommend, roadmap, decision."},
              {"key": "qa", "title": "Likely CXO questions", "kind": "pairs", "count": [6, 9], "cols": ["They may ask", "You say"],
               "note": "Where did this number come from? Is this true across all plants? Why didn't my team see this? What would you do first if "
                       "you were me? What does it cost? What's the risk if we do nothing? Put them in this client's world; answer honestly from the evidence."},
              {"key": "pushback", "title": "If they question the data", "kind": "quote", "words": [15, 70],
               "note": "The exact words: acknowledge it, show the source, offer to check it together. Never argue."},
              {"key": "email", "title": "The follow-up email", "kind": "email2", "note": "A summary, the decision agreed and the next step."},
          ]},
     ],
     "musts": ["findings_count"]},

    {"key": "outlook", "n": 12, "day": 4, "by": "10:25 AM", "name": "Industry Outlook Paper", "doc": "industry outlook paper",
     "purpose": "A short paper in your name that a CEO, CFO or owner reads and thinks: this person understands where my industry is going. With a "
                "private kit of emails, posts and a talk to use it.",
     "reads": ["profile", "origin_story", "diagnostic", "profile_pack"], "research": True, "max_tokens": 16000, "loose_schema": True,
     "parts": {"kit": "Private paper kit"}, "after": {"kit": "paper"},
     "audience": "The paper is read by a CEO, CFO or business owner who has never met the consultant.",
     "voice": "The paper is in the author's own voice (\"I\", \"we\" for the industry, \"you\" for the reader). The messages, posts and talk are in the first person.",
     "fields": [
         {"key": "industry", "type": "line", "label": "My industry", "need": True, "hint": "Pre-filled from your niche.", "example": "", "prefill": "niche",
          "ask": "Which industry is this paper about?"},
         {"key": "trends", "type": "list", "n": 3, "label": "Three trends", "need": True, "words": 3,
          "hint": "Three separate forces: for example one about technology, one about buyers or regulation, one about money or people.", "example": "",
          "ask": "Please write the three trends you see."},
         {"key": "signal", "type": "text", "label": "One weak signal", "need": True, "words": 5, "hint": "Something small today that could matter a lot later.",
          "example": "", "ask": "What is one small thing today that could matter a lot later?"},
         {"key": "scenarios", "type": "list", "n": 2, "label": "Two scenarios", "need": True, "words": 5,
          "hint": "Two different ways the next three to five years could go.", "example": "", "ask": "Please describe two different ways the next few years could go."},
         {"key": "examples", "type": "list", "n": 4, "label": "Examples I have seen",
          "hint": "Two lines each, for your three trends and the weak signal, if you've seen them happen. Leave out the company name if it's confidential.", "example": ""},
         {"key": "horizon", "type": "line", "label": "Time horizon", "hint": "Optional.", "example": "the next three years"},
     ],
     "rules": [
         "Find the thesis: one argument, in one sentence, that the three trends make together. It becomes the title.",
         "The trends, the signal and the scenarios are the author's: support them, never replace them. Each trend is a separate force. If two make the same "
         "point, keep both and draw out how they differ.",
         "Every figure is exactly as its source states it: never subtract, add or convert to get a new one. Cite with the fact's id in source, never in the text.",
         "No doubts about sources in the paper. If a source is weak, drop the claim; put the doubt in the kit's notes.",
         "Use the author's own examples as given. With none, use a public example from a fact, with its source. Never invent an example or a quote.",
         "It earns trust by being useful: never a sales brochure. No event labels, no placeholder.",
         "With no Origin Story, write the bio from the niche and the problem in the profile. With no framework, build the readiness check on the "
         "three trends. Write around anything else that is missing.",
         "In the kit, write PAPER_TITLE wherever the paper's title goes.",
     ],
     "outputs": [
         {"key": "paper", "title": "Outlook paper", "layout": "a4",
          "sections": [
              {"key": "title", "title": "", "kind": "quote", "words": [8, 26], "note": "The thesis as a title that makes the point, e.g. \"Fix the foundation first: why the "
                       "next three years of AI in mid-sized Indian businesses will reward owners, not tools\". Never a topic label."},
              {"key": "thesis", "title": "The argument", "kind": "para", "words": [35, 80], "count": 1},
              {"key": "numbers", "title": "Three numbers", "kind": "numcite", "count": 3, "optional": True},
              {"key": "actions", "title": "What to do this year", "kind": "bullets", "count": 3, "note": "One line each."},
              {"key": "trends", "title": "The three trends", "kind": "trend3", "count": 3,
               "note": "In the author's order. title: an action title. globally, then india: two or three cited sentences each. exhibit: figures from "
                       "one or more sources that can be compared (or a single figure). means: for the reader. example: concrete. watch: one sign the "
                       "trend is speeding up or slowing down."},
              {"key": "signal", "title": "The weak signal", "kind": "signal1", "note": "confirm: what would confirm it over the next 12 months."},
              {"key": "scenarios", "title": "Two scenarios", "kind": "scen2",
               "note": "uncertainty: the one question that decides between them. For each: what it looks like at the end of the period, what would have to be "
                       "true, early signs. both: two or three moves that work in either."},
              {"key": "ready", "title": "Where does your business stand?", "kind": "ready",
               "note": "Eight to ten questions, each scored 0, 1 or 2, following the author's Signature Framework; three bands, lowest first (name and meaning only: the scores are worked out for you). Useful on its own."},
              {"key": "agenda", "title": "The next 12 months", "kind": "agenda3"},
              {"key": "bio", "title": "About the author", "kind": "para", "words": [80, 115], "count": 1,
               "note": "Third person, from the Origin Story. Lead with the problem they solve, not a CV line."},
          ]},
         {"key": "kit", "title": "Paper kit", "layout": "a4",
          "sections": [
              {"key": "messages", "title": "Messages, ready to send", "kind": "msgs", "count": 6,
               "note": "In this order: Email to a former boss; Email to a peer; Email to a past client (each: a personal line, why you're sending it, one finding "
                       "they'll care about, a soft ask for 20 minutes); Follow-up after 7 days (one new line from the paper and a question); LinkedIn "
                       "message (short); Pitch to an event organiser (a talk based on the paper). Open with \"Hi,\"."},
              {"key": "posts", "title": "Six LinkedIn posts", "kind": "posts6", "count": 6,
               "note": "In order: one per trend, the weak signal, the scenarios, the readiness check. A hook line, three to six short lines, one question."},
              {"key": "talk", "title": "The 20-minute talk", "kind": "talk20", "note": "The opening uses their origin story. Eight to ten slide headlines."},
              {"key": "first", "title": "When someone replies", "kind": "bullets", "count": [3, 5],
               "note": "How to run the first conversation: use the Meeting Brief, start from the readiness check."},
              {"key": "help", "title": "When they ask \"Can you help us with this?\"", "kind": "quote", "words": [20, 80], "note": "The exact words to say."},
              {"key": "notes", "title": "Notes on sources", "kind": "bullets", "count": [0, 6], "note": "Any limits of the sources."},
          ]},
     ],
     "musts": []},

    {"key": "ninety_days", "n": 13, "day": 4, "by": "3:15 PM", "name": "First 90 Days", "doc": "launch plan", "private": True,
     "purpose": "Your launch plan: the targets and the maths behind them, the work week by week, every message ready to send, and a way to "
                "track it. With a one-page wall plan to pin up.",
     "reads": ["profile", "all"], "levels": True, "max_tokens": 16000, "loose_schema": True, "parts": {"wall": "Private wall plan"},
     "voice": "First person (\"I\") in the plan and in every message.",
     "fields": [
         {"key": "practice", "type": "line", "label": "My practice name", "need": True, "hint": "The name you will say aloud when you launch.", "example": "", "prefill": "practice",
          "ask": "What is your practice called?"},
         {"key": "launch", "type": "date", "label": "My launch date", "need": True, "hint": "A date.", "example": "", "ask": "When do you launch?"},
         {"key": "hours", "type": "number", "label": "Hours I can give each week", "need": True, "hint": "A number.", "example": "15", "ask": "How many hours a week can you give?"},
         {"key": "notes", "type": "text", "label": "My first 90 days, as I wrote them", "need": True, "words": 15, "hint": "Rough notes are fine.", "example": "",
          "ask": "Please type your notes for the first 90 days, however rough."},
         {"key": "network", "type": "number", "label": "People I would be comfortable writing to", "need": True,
          "hint": "Roughly how many: former bosses, colleagues, clients, vendors, alumni.", "example": "60",
          "ask": "Roughly how many people in your network would you be comfortable writing to: former bosses, colleagues, clients, vendors, alumni?"},
         {"key": "revenue", "type": "line", "label": "What I want to earn in these 90 days", "hint": "Optional. Left empty, the plan aims for two paid diagnostics and one engagement.",
          "example": "₹10 lakh"},
         {"key": "people", "type": "text", "label": "Names I will start with", "hint": "Optional, one a line, with how you know them. They go in your tracker and stay private.",
          "example": "Ravi Shah, former boss"},
     ],
     "rules": [
         "This is the plan for a business, not a to-do list. The targets, the maths and each week's numbers are added for you: never state "
         "a count of messages, conversations or diagnostics, and never promise income.",
         "Use the same diagnostic name, length and fee as their diagnostic. A short free check is labelled free and kept apart from the "
         "paid diagnostic; never call a 20-minute questionnaire the paid diagnosis.",
         "Never build the plan around one prospect. From week 5 at least three prospects move at the same time.",
         "Outreach never stops: new people every week. Approach event organisers in weeks 1 to 3, so a talk lands in weeks 10 to 13.",
         "Two LinkedIn posts every week, built from the Outlook Paper and its kit.",
         "Each week's focus goes on the wall plan, where others read it: it names the work, with no week number and nothing private (a move, "
         "health, money, family).",
         "No event labels and no placeholder: a message opens \"Hi,\" when there is no name.",
     ],
     "outputs": [
         {"key": "plan", "title": "Launch Plan", "layout": "a4",
          "sections": [
              {"key": "help", "title": "I help", "kind": "quote", "words": [5, 24], "note": "\"I help [who] to [outcome].\" It starts with \"I help\"."},
              {"key": "three", "title": "Three things I do every week, whatever happens", "kind": "bullets", "count": 3},
              {"key": "blocks", "title": "The three blocks", "kind": "blocks3", "count": 3,
               "note": "Days 1 to 30, Open doors (outreach, LinkedIn launch, first conversations, event organisers). Days 31 to 60, Convert (propose "
                       "diagnostics, run the first paid one, present findings). Days 61 to 90, Win and be seen (proposal, first engagement, "
                       "speaking, second round of outreach, review). done: what \"done\" looks like at the end."},
              {"key": "weeks", "title": "Week by week", "kind": "launchweeks", "count": 13,
               "note": "Each a few words: the focus, then one action a track, and the Office document used that week."},
              {"key": "when", "title": "When each block happens", "kind": "pairs", "count": [4, 6], "cols": ["When", "What"],
               "note": "Around their job if they're still employed, e.g. two early mornings, one evening, Saturday morning. Give the hours in each "
                       "row; together they add up to exactly the hours a week they gave."},
              {"key": "messages", "title": "Messages, ready to send", "kind": "msgs", "count": 7,
               "note": "In their voice, from their real documents, in this order: First note to a warm contact (with the Outlook Paper); Follow-up "
                       "after 7 days; Asking for a 20-minute conversation; Proposing the diagnostic after a good conversation; Asking for an "
                       "introduction or referral; Pitch to an event organiser; Re-opening a conversation that has gone quiet."},
              {"key": "review", "title": "My Friday review", "kind": "bullets", "count": 5, "note": "Five questions to ask every Friday."},
              {"key": "off", "title": "When things go off plan", "kind": "pairs", "count": [6, 8], "cols": ["If", "Then"],
               "note": "No replies after two weeks; the job takes over for a week; a prospect asks for free work; a prospect asks for a discount "
                       "(point to the Negotiation Prep Pack); a prospect goes quiet after the findings; I feel stuck."},
          ]},
     ],
     "musts": []},
]

BY_KEY = {f["key"]: f for f in FEATURES}

# The contents of the documents changed on 15 Dec 2026. A version carries this number; one saved before it is shown in a plain
# layout (render.r_saved), since the new layouts expect parts it doesn't have. The first two features kept their contents.
SHAPE_NOW = 2
SAME_SHAPE = ("origin_story", "client_brief")


def is_older(key: str, version: dict) -> bool:
    return key not in SAME_SHAPE and int((version or {}).get("shape") or 1) < SHAPE_NOW


# The tactics for feature 9 until Akshat's team enters theirs (Event room > Controls). Plain and widely taught.
DEFAULT_TACTICS = ["Anchor with the top level first", "Trade, never give: every concession gets something back",
                   "Silence after stating the fee", "Offer a smaller first stage, not a lower price", "Change the payment terms, not the fee",
                   "Name the walk-away point to yourself before the meeting", "Ask what the budget is for, before discussing it"]

REMEMBER = "Change the scope, never the value."


def public(f: dict) -> dict:
    """What the screens need to draw the form and the list."""
    return {k: f.get(k) for k in ("key", "n", "day", "by", "name", "doc", "purpose", "reads", "research", "dream", "private", "levels", "parts")} | {
        "fields": f["fields"], "outputs": [{"key": o["key"], "title": o["title"], "layout": o["layout"], "speak": o.get("speak", False),
                                            "sections": [{x: sec.get(x) for x in ("key", "title", "speak", "copy", "hidden", "code") if sec.get(x) is not None}
                                                         for sec in o["sections"]]}
                                           for o in f["outputs"]]}
