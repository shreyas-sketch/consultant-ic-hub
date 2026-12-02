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
      msg: "Good morning! Here's what needs you today.",
      card: ["Approve 2 replies to new enquiries", "Confirm ₹2,25,000 from Verma Retail", "11:00 am call with Kapoor Foods"],
      reply: "Thank you. Let's go.",
      done: "Have a good day.",
    },
  },
  {
    role: "Content Strategist", engine: "auth", icon: PenLine, time: "Monday 7:10 am",
    line: "No more blank page for your weekly post.",
    sub: "Writes a weekly post in your name, from your own work.",
    chat: {
      msg: "This week's post is ready for LinkedIn.",
      quote: "Most delays don't start in the warehouse. They start at the order desk.",
      reply: "Post it on Monday.",
      done: "Set for Monday, 9 am.",
    },
  },
  {
    role: "Book and PR Manager", engine: "auth", icon: BookOpen, time: "11:00 am",
    line: "No more waiting for the right people to find you.",
    sub: "Sends your book to decision-makers, with a personal note.",
    chat: {
      msg: "5 notes are ready for this month's book outreach.",
      card: ["To: heads of operations at mid-size manufacturers"],
      reply: "Approve all 5.",
      done: "Sent from your email.",
    },
  },
  {
    role: "Case Study Writer", engine: "auth", icon: Award, time: "5:30 pm",
    line: "No more great results that nobody hears about.",
    sub: "Turns each finished project into a success story.",
    chat: {
      msg: "A success story is ready from Iyer Textiles' results.",
      card: ["Dispatch time cut from 9 days to 4", "Client name hidden until they agree"],
      reply: "Publish it.",
      done: "Added to your proof page.",
    },
  },
  {
    role: "Lead Manager", engine: "rev", icon: Inbox, time: "9:12 am",
    line: "No more enquiries waiting days for a reply.",
    sub: "Replies to every new enquiry within the hour, in your tone.",
    chat: {
      msg: "New enquiry from Ananya Rao, Rao Pharma. I've written your reply.",
      quote: "Thank you for writing, Ananya. I have two times free on Thursday for a short call…",
      reply: "Yes, send it.",
      done: "Sent at 9:38 am.",
    },
  },
  {
    role: "Follow-up Executive", engine: "rev", icon: BellRing, time: "10:05 am",
    line: "No more leads that quietly go cold.",
    sub: "Follows up politely until each lead says yes or no.",
    chat: {
      msg: "Kapoor Foods hasn't replied in 6 days. Shall I send a gentle reminder?",
      quote: "Hello Mr Kapoor, I wanted to check whether you had a chance to look at the proposal…",
      reply: "Yes, please.",
      done: "Sent. I'll check again on Monday.",
    },
  },
  {
    role: "Proposal Specialist", engine: "rev", icon: FileSignature, time: "3:40 pm",
    line: "No more week-long proposal writing.",
    sub: "Turns your call notes into a proposal with 3 packages, the same day.",
    chat: {
      msg: "The proposal for Sharma Logistics is ready.",
      card: ["Basic: ₹1,50,000", "Standard: ₹4,50,000", "Premium: ₹1,20,000 a month"],
      reply: "Looks good. Send it.",
      done: "Sent at 4:10 pm.",
    },
  },
  {
    role: "Accounts Manager", engine: "rev", icon: IndianRupee, time: "10:00 am",
    line: "No more awkward chasing for payments.",
    sub: "Sends invoices and polite reminders, and keeps track of every payment.",
    chat: {
      msg: "Kapoor Foods' invoice of ₹75,000 is due on Friday. Send a reminder?",
      card: ["A polite reminder, with your UPI and bank details"],
      reply: "Yes.",
      done: "Reminder sent.",
    },
  },
  {
    role: "Client Growth Manager", engine: "rev", icon: TrendingUp, time: "11:20 am",
    line: "No more missing the moment to offer more.",
    sub: "Spots when a client is ready for the next level, and drafts the offer.",
    chat: {
      msg: "Iyer Textiles just reached their target. A good time to offer ongoing support?",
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
      msg: "Verma Retail's plan is ready: 3 phases and 6 milestones.",
      card: ["Goal: dispatch time from 9 days to 4", "First review: 15 January"],
      reply: "Approved.",
      done: "Shared on their client page.",
    },
  },
  {
    role: "Reporting Analyst", engine: "succ", icon: Send, time: "Friday 3:30 pm",
    line: "No more “what's the status?” calls.",
    sub: "Sends each client a progress update every Friday.",
    chat: {
      msg: "Friday updates for your 6 clients are ready.",
      card: ["What was done this week", "What's next", "What's waiting on them"],
      reply: "Send all 6.",
      done: "All sent.",
    },
  },
  {
    role: "Project Coordinator", engine: "succ", icon: ListChecks, time: "12:05 pm",
    line: "No more forgotten promises.",
    sub: "Notes every promise from your meetings and reminds you in time.",
    chat: {
      msg: "From today's call, you promised Sharma Logistics the cost sheet by Thursday.",
      card: ["Reminder set for Wednesday, 10 am"],
      reply: "Thank you.",
      done: "I'll remind you.",
    },
  },
  {
    role: "Research Analyst", engine: "succ", icon: Search, time: "4:45 pm",
    line: "No more running out of work with a good client.",
    sub: "Finds the next problem you can solve, before the current work ends.",
    chat: {
      msg: "I found 2 more problems in Verma Retail's meeting notes.",
      card: ["Stock is counted by hand every week", "Orders are re-typed into two systems"],
      reply: "Add them to the next proposal.",
      done: "Added.",
    },
  },
];
