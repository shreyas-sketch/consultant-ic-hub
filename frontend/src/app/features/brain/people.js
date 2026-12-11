// The 13 employees as the Brain screen draws them: icon, colour of their engine, where their work is,
// and which parts of the brain's knowledge they are briefed with (the same areas brain.get counts).
import {
  Sun, PenLine, BookOpen, Award, Inbox, BellRing, FileSignature, IndianRupee, TrendingUp, ClipboardList, Send, ListChecks, Search,
} from "lucide-react";

export const ENGINE_COLOUR = { office: "#F2EEE6", authority: "#E0C06A", revenue: "#3FE6C8", success: "#F2AABD" };
export const GOLD = "#F0D98A";
// The same engines in Neel's block-print inks, for light pages: haldi, neel, madder, and indigo-black.
export const INK_COLOUR = { office: "#5B6478", authority: "#E0A84F", revenue: "#5B8DEF", success: "#D9776A" };

// In the order they sit round the brain: the Chief of Staff next to You, then Authority, Revenue and Client Success clockwise.
export const PEOPLE = [
  { key: "daily_brief", icon: Sun, engine: "office", link: "/", uses: ["calendar", "money", "clients"] },
  { key: "content_strategist", icon: PenLine, engine: "authority", link: "/content", uses: ["tone", "results", "notes"] },
  { key: "book_pr", icon: BookOpen, engine: "authority", link: "/book", uses: ["results", "tone"] },
  { key: "case_study", icon: Award, engine: "authority", link: "/proof", uses: ["results", "clients"] },
  { key: "lead", icon: Inbox, engine: "revenue", link: "/projects?journey=enquiry", uses: ["tone", "services", "calendar"] },
  { key: "followup", icon: BellRing, engine: "revenue", link: "/projects", uses: ["clients", "tone"] },
  { key: "proposal", icon: FileSignature, engine: "revenue", link: "/projects?stage=Proposal sent", uses: ["packages", "notes", "services"] },
  { key: "collections", icon: IndianRupee, engine: "revenue", link: "/payments", uses: ["money", "clients"] },
  { key: "client_growth", icon: TrendingUp, engine: "revenue", link: "/growth", uses: ["clients", "results", "packages"] },
  { key: "engagement", icon: ClipboardList, engine: "success", link: "/projects?journey=start", uses: ["notes", "clients"] },
  { key: "reporting", icon: Send, engine: "success", link: "/updates", uses: ["notes", "clients", "results"] },
  { key: "meeting", icon: ListChecks, engine: "success", link: "/promises", uses: ["notes", "calendar"] },
  { key: "research", icon: Search, engine: "success", link: "/growth?view=next-problems", uses: ["notes", "clients"] },
];
export const PERSON = Object.fromEntries(PEOPLE.map((p, i) => [p.key, { ...p, i }]));
