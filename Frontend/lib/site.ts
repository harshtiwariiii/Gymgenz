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
  /**
   * Pricing switch for the website, baked in at build time. Off (the default) during the
   * pilot with local gyms: no prices anywhere, /pricing sends people to sign-up, and the
   * site says GymFlow is free while in pilot. Turn on together with the API's PRICING_ENABLED.
   */
  pricingEnabled: process.env.NEXT_PUBLIC_PRICING_ENABLED === "true",
  /** Self sign-up page. Keep in step with the API's SELF_SIGNUP_ENABLED. */
  signupEnabled: process.env.NEXT_PUBLIC_SIGNUP_ENABLED !== "false",
};

/** Where "Get started" buttons go: sign-up when it is open, else the demo form. */
export const START_HREF = SITE.signupEnabled ? "/signup" : "/contact";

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
