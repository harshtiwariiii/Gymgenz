/**
 * Public website settings. Everything that names the business or a contact comes from
 * NEXT_PUBLIC_* variables set at build time, so nothing personal is in the code.
 */
export const SITE = {
  name: "GymFlow",
  url: (process.env.NEXT_PUBLIC_SITE_URL || "http://localhost:3000").replace(/\/$/, ""),
  company: process.env.NEXT_PUBLIC_COMPANY_NAME || "GymFlow",
  supportEmail: process.env.NEXT_PUBLIC_SUPPORT_EMAIL || "",
  supportPhone: process.env.NEXT_PUBLIC_SUPPORT_PHONE || "",
  grievanceOfficer: process.env.NEXT_PUBLIC_GRIEVANCE_OFFICER || "",
  legalUpdated: "13 December 2026",
};

/** Keep in step with Backend/app/core/saas.py (the server enforces these limits). */
export const PLANS = [
  {
    code: "free",
    name: "Starter",
    price: 0,
    members: "Up to 50 members",
    staff: "1 staff login",
    blurb: "For a new gym, or to try GymFlow with real members.",
    extras: [] as string[],
  },
  {
    code: "basic",
    name: "Basic",
    price: 299,
    members: "Up to 300 members",
    staff: "3 staff logins",
    blurb: "For a running gym that wants renewals to collect themselves.",
    extras: ["WhatsApp renewal reminders", "UPI payment links"],
  },
  {
    code: "pro",
    name: "Pro",
    price: 599,
    members: "Unlimited members",
    staff: "Unlimited staff logins",
    blurb: "For bigger gyms and owners who want the numbers in Excel.",
    extras: ["WhatsApp renewal reminders", "UPI payment links", "CSV export of members, payments and visits"],
  },
];

export const INCLUDED = [
  "Members, plans and renewals",
  "QR check-in at the desk",
  "Payments, dues and GST invoices",
  "Calorie tracker by bowl grams",
  "Strength tracker per muscle, per week",
  "Hindi and English",
  "Member app login",
];
