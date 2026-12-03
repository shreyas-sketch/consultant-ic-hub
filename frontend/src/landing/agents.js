// The 13 assistants shown in the hero, in the order they rotate: the Chief of Staff,
// then the Authority, Revenue and Client Success Engines, as on the rest of the page.
// Each one: what it takes off the consultant's plate (line), what it does (sub),
// and a short example conversation for the phone.
import {
  Sun, Inbox, BellRing, FileSignature, IndianRupee, TrendingUp, ClipboardList, Send, ListChecks,
  Search, PenLine, BookOpen, Award,
} from "lucide";

export const ENGINES = {
  office: "Runs your day",
  rev: "Revenue Engine",
  succ: "Client Success Engine",
  auth: "Authority Engine",
};

export const AGENTS = [
  {
    role: "Chief of Staff", engine: "office", icon: Sun, time: "7:45 am",
    line: "No more starting the day unsure of what matters.",
    sub: "Sends you a short plan every morning at 7:45.",
    chat: {
      msg: "Good morning! Your team is already at work. Just 2 things need you today.",
      card: ["Confirm ₹2,25,000 from Verma Retail", "11:00 am call with Kapoor Foods"],
      done: "Everything else is handled.",
    },
  },
  {
    role: "Content Strategist", engine: "auth", icon: PenLine, time: "Monday 7:10 am",
    line: "No more blank page for your weekly post.",
    sub: "Writes a weekly post in your name, from your own work.",
    chat: {
      msg: "This week's post is live on LinkedIn.",
      quote: "Most delays don't start in the warehouse. They start at the order desk.",
      done: "Posted on its own, Monday 9 am.",
    },
  },
  {
    role: "Book and PR Manager", engine: "auth", icon: BookOpen, time: "11:00 am",
    line: "No more waiting for the right people to find you.",
    sub: "Sends your book to decision-makers, with a personal note.",
    chat: {
      msg: "This month's book notes have gone out.",
      card: ["5 notes to heads of operations at mid-size manufacturers"],
      done: "Sent on its own from your email.",
    },
  },
  {
    role: "Case Study Writer", engine: "auth", icon: Award, time: "5:30 pm",
    line: "No more great results that nobody hears about.",
    sub: "Turns each finished project into a success story.",
    chat: {
      msg: "A new success story is on your proof page.",
      card: ["Dispatch time cut from 9 days to 4", "Client name hidden until they agree"],
      done: "Published on its own.",
    },
  },
  {
    role: "Lead Manager", engine: "rev", icon: Inbox, time: "9:12 am",
    line: "No more enquiries waiting days for a reply.",
    sub: "Replies to every new enquiry within the hour, in your tone.",
    chat: {
      msg: "New enquiry from Ananya Rao, Rao Pharma. I replied in your tone.",
      quote: "Thank you for writing, Ananya. I have two times free on Thursday for a short call…",
      done: "Sent on its own, 14 minutes after she wrote.",
    },
  },
  {
    role: "Follow-up Executive", engine: "rev", icon: BellRing, time: "10:05 am",
    line: "No more leads that quietly go cold.",
    sub: "Follows up politely until each lead says yes or no.",
    chat: {
      msg: "Kapoor Foods went quiet for 6 days, so I sent a gentle reminder.",
      quote: "Hello Mr Kapoor, I wanted to check whether you had a chance to look at the proposal…",
      done: "They replied: \u201cLet's talk on Thursday.\u201d",
    },
  },
  {
    role: "Proposal Specialist", engine: "rev", icon: FileSignature, time: "3:40 pm",
    line: "No more week-long proposal writing.",
    sub: "Turns your call notes into a proposal with 3 packages, the same day.",
    chat: {
      msg: "After your call with Sharma Logistics, I sent the proposal.",
      card: ["Basic: ₹1,50,000", "Standard: ₹4,50,000", "Premium: ₹1,20,000 a month"],
      done: "Sent on its own at 4:10 pm.",
    },
  },
  {
    role: "Accounts Manager", engine: "rev", icon: IndianRupee, time: "10:00 am",
    line: "No more awkward chasing for payments.",
    sub: "Sends invoices and polite reminders, and keeps track of every payment.",
    chat: {
      msg: "Verma Retail says they paid ₹2,25,000 by UPI. Money always waits for you: did it arrive?",
      card: ["Kapoor Foods' invoice was sent on its own"],
      reply: "Yes, it arrived.",
      done: "Receipt sent, and the work can start.",
    },
  },
  {
    role: "Client Growth Manager", engine: "rev", icon: TrendingUp, time: "11:20 am",
    line: "No more missing the moment to offer more.",
    sub: "Spots when a client is ready for the next level, and drafts the offer.",
    chat: {
      msg: "Iyer Textiles reached their target. I've prepared a next-level offer. Shall I send it?",
      card: ["Offer drafted: Premium, ₹1,20,000 a month"],
      reply: "Yes, send it.",
      done: "Sent to Mr Iyer.",
    },
  },
  {
    role: "Engagement Manager", engine: "succ", icon: ClipboardList, time: "2:15 pm",
    line: "No more vague starts to a new project.",
    sub: "Makes a clear plan and success measures in the first week.",
    chat: {
      msg: "Verma Retail's plan is ready, and shared with them.",
      card: ["Goal: dispatch time from 9 days to 4", "First review: 15 January"],
      done: "Shared on its own on their client page.",
    },
  },
  {
    role: "Reporting Analyst", engine: "succ", icon: Send, time: "Friday 3:30 pm",
    line: "No more “what's the status?” calls.",
    sub: "Sends each client a progress update every Friday.",
    chat: {
      msg: "Friday updates went out to your 6 clients.",
      card: ["What was done this week", "What's next", "What's waiting on them"],
      done: "Sent on its own at 5 pm.",
    },
  },
  {
    role: "Project Coordinator", engine: "succ", icon: ListChecks, time: "12:05 pm",
    line: "No more forgotten promises.",
    sub: "Notes every promise from your meetings and reminds you in time.",
    chat: {
      msg: "From today's call, you promised Sharma Logistics the cost sheet by Thursday.",
      card: ["I'll remind you on Wednesday at 10 am"],
      done: "Tracked. You'll only hear from me if it's still open.",
    },
  },
  {
    role: "Research Analyst", engine: "succ", icon: Search, time: "4:45 pm",
    line: "No more running out of work with a good client.",
    sub: "Finds the next problem you can solve, before the current work ends.",
    chat: {
      msg: "I found 2 more problems in Verma Retail's notes and added them to the next proposal.",
      card: ["Stock is counted by hand every week", "Orders are re-typed into two systems"],
      done: "Done on its own.",
    },
  },
];
