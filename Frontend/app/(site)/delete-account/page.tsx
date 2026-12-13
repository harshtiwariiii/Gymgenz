// The account-deletion page app stores ask for (Google Play requires a web link).
import type { Metadata } from "next";
import Link from "next/link";
import { LegalPage, contactLine } from "@/components/site-chrome";
import { SITE } from "@/lib/site";

export const metadata: Metadata = {
  title: "Delete your account or data",
  description: "How GymFlow members and gym owners delete their account and personal data, what is deleted and what must be kept.",
  alternates: { canonical: "/delete-account" },
};

export default function DeleteAccountPage() {
  return (
    <LegalPage title="Delete your account or data">
      <h2>If you are a gym member</h2>
      <ol className="mt-3 list-decimal space-y-1 pl-6">
        <li>Sign in at <Link href="/login" className="underline">GymFlow</Link> (or in the app) with the login your gym gave you.</li>
        <li>Open <strong>My account</strong>.</li>
        <li>Optionally choose <strong>Download my data</strong> to keep a copy.</li>
        <li>Choose <strong>Ask the gym to delete my data</strong>. Your gym is told straight away and completes the deletion.</li>
      </ol>
      <p>No login, or can&apos;t sign in? Ask your gym&apos;s front desk, or write to {contactLine()} with your gym&apos;s name and your mobile number, and we will pass it to your gym and follow it up.</p>

      <h2>What is deleted</h2>
      <ul>
        <li>Your name, mobile number, email, address, emergency contact and body weight</li>
        <li>Your food logs and workout logs</li>
        <li>Your login, sign-in sessions, app notifications and devices</li>
        <li>Your QR check-in code (it stops working)</li>
      </ul>

      <h2>What is kept, and why</h2>
      <p>Invoices and payments stay with amounts and dates only, no name or contact details, because tax law requires a gym to keep its accounts. Check-in dates and times stay without your name so the gym&apos;s attendance totals remain correct. Backups holding your data are deleted within 14 days.</p>

      <h2>If you own a gym</h2>
      <p>To close your gym&apos;s account and delete its data, write to {contactLine()} from the email on the account. You can first export members, payments and visits{SITE.pricingEnabled ? " (Pro plan)" : ""} from Reports, or ask us for an export. We delete everything except what tax law requires us to keep, and confirm by email.</p>
    </LegalPage>
  );
}
