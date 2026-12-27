/* A fill-in template for the 1930 complaint. No AI: it only rearranges what was said on the call.
 * (The full version drafts this with Gemini.) */
import type { Complaint } from "../types";
import { PLAYBOOKS } from "./heuristics";

export interface ComplaintInput {
  transcript: string[];
  scam_type: string;
  red_flags: string[];
  victim_name: string;
  victim_phone: string;
  money_lost: string;
}

const ORGANISATIONS: [RegExp, string][] = [
  [/\bcbi\b|central bureau of investigation|सीबीआई/i, "CBI"],
  [/cyber\s*crime|साइबर\s*क्राइम/i, "Cyber Crime Branch"],
  [/narcotics|\bncb\b/i, "Narcotics Control Bureau"],
  [/customs|कस्टम/i, "Customs"],
  [/police|पुलिस/i, "Police"],
  [/\brbi\b|आरबीआई/i, "RBI"],
  [/fedex/i, "FedEx"],
  [/phonepe/i, "PhonePe"],
  [/paytm/i, "Paytm"],
  [/hdfc/i, "HDFC Bank"],
];

const unique = (xs: string[]) => [...new Set(xs)];

export function draftComplaint(req: ComplaintInput): Complaint {
  const text = req.transcript.join("\n");
  const known = req.scam_type && !["None", "Unknown"].includes(req.scam_type) ? req.scam_type : "";
  const lost = req.money_lost.startsWith("Yes");
  const playbook = PLAYBOOKS.find((p) => p.name === known);
  const phones = text.match(/(?:\+91[\s-]?)?\b[6-9]\d{9}\b/g) ?? [];
  const upi = text.match(/[\w.-]{2,}@[a-z]{2,}/gi) ?? [];
  const orgs = ORGANISATIONS.filter(([rx]) => rx.test(text)).map(([, name]) => name);

  return {
    title: known ? `Suspected fraud call: ${known}` : "Suspicious phone call",
    incident_category: known || "Suspicious call (type not identified)",
    summary: [
      "I received a phone call that I believe was an attempt to defraud me.",
      orgs.length ? `The caller mentioned: ${orgs.join(", ")}.` : "",
      req.red_flags.length ? `Suspicious phrases used on the call: ${req.red_flags.map((q) => `"${q}"`).join("; ")}.` : "",
      "The words spoken are listed in order in the timeline below.",
      lost ? "I have suffered a loss or shared sensitive details, as stated under money status." : "I did not lose any money.",
    ]
      .filter(Boolean)
      .join(" "),
    timeline: req.transcript.map((t) => `Said on the call: "${t}"`),
    suspect_identifiers: [
      ...unique(phones).map((p) => `Phone number mentioned: ${p}`),
      ...unique(upi).map((u) => `UPI ID mentioned: ${u}`),
      ...orgs.map((o) => `Organisation mentioned by the caller: ${o}`),
    ],
    money_status: req.money_lost,
    evidence_to_attach: [
      "Screenshot of the call log showing the caller's number and time",
      "Any messages, documents or links the caller sent",
      ...(lost ? ["Bank or UPI statement showing the transaction, with its reference number (UTR)"] : []),
    ],
    immediate_actions: unique([
      lost ? "Call 1930 immediately (the sooner, the higher the chance of freezing the money)" : "Do not send any money; report the number at cybercrime.gov.in",
      ...(lost ? ["Ask your bank to block the account, card or UPI ID that was used"] : []),
      ...(playbook?.what_to_do ?? ["Hang up and tell a family member"]),
    ]),
  };
}
