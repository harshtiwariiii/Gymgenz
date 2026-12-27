// DRAFT written from how the software actually handles data. Have a lawyer familiar with
// the Digital Personal Data Protection Act, 2023 review it before launch, and set
// NEXT_PUBLIC_COMPANY_NAME, NEXT_PUBLIC_SUPPORT_EMAIL and NEXT_PUBLIC_GRIEVANCE_OFFICER.
import type { Metadata } from "next";
import Link from "next/link";
import { LegalPage, contactLine } from "@/components/site-chrome";
import { SITE } from "@/lib/site";

export const metadata: Metadata = {
  title: "Privacy policy",
  description: "What personal data GymFlow holds, why, for how long, and how to see, correct or delete it.",
  alternates: { canonical: "/privacy" },
};

export default function PrivacyPage() {
  return (
    <LegalPage title="Privacy policy">
      <p>{SITE.company} (&quot;we&quot;) runs GymFlow, software that gyms use to manage members, payments and attendance, and that members use to track food and workouts. This policy explains what personal data is held, why, and the choices you have.</p>

      <h2>Who is responsible for your data</h2>
      <ul>
        <li><strong>If you are a member of a gym:</strong> your gym decides what is recorded about you and why. Under the Digital Personal Data Protection Act, 2023 the gym is the Data Fiduciary and we process the data on its behalf, only to run GymFlow for it.</li>
        <li><strong>If you own or work at a gym, or asked us for a demo:</strong> we are the Data Fiduciary for your account and contact details.</li>
      </ul>

      <h2>What is held</h2>
      <ul>
        <li>Gym account: gym name, address, city, contact numbers, email, GSTIN if given, UPI ID if given, and the names, emails and roles of staff logins.</li>
        <li>Members, as entered by the gym: name, mobile number, and if given email, address, emergency contact and body weight; join date, plans, check-ins, payments and invoices.</li>
        <li>Member trackers, if used: foods and gram amounts logged, and workout sets (exercise, weight, reps).</li>
        <li>Demo requests from this website: name, gym name, city, phone, and optionally email, member count and message.</li>
        <li>Security data: the IP address and browser of sign-ins and password-reset requests, kept to stop password guessing; a record of money actions (payments, voids, refunds) and data deletions, with who did them.</li>
        <li>If you install a future GymFlow phone app: a device token so the app can receive notifications.</li>
      </ul>

      <h2>Why it is used</h2>
      <ul>
        <li>To run the gym: memberships, check-in, payments, dues and invoices, including GST invoices the law requires.</li>
        <li>To send renewal reminders, only to members the gym marked as having agreed to WhatsApp reminders. The gym sends these from its own WhatsApp; WhatsApp&apos;s own terms and privacy policy apply to that message.</li>
        <li>To show members their calories and strength progress.</li>
        <li>To keep accounts secure and to send password-reset emails.</li>
        <li>To reply to demo requests.</li>
      </ul>
      <p>We do not sell personal data, show advertising, or use advertising or analytics trackers. The only cookies are the two sign-in cookies needed to keep you logged in. A member&apos;s phone also keeps a copy of their own QR card, so it opens without internet; signing out removes it.</p>

      <h2>Who it is shared with</h2>
      <p>Only the service providers needed to run GymFlow (hosting and database, and email for password resets), under contract and only for that purpose, and authorities where Indian law requires it. A gym never sees another gym&apos;s data.</p>

      <h2>How long it is kept</h2>
      <ul>
        <li>Gym and member records: while the gym uses GymFlow, or until deleted as described below.</li>
        <li>Invoices and payment amounts and dates: as long as tax law requires, even after a member&apos;s personal details are deleted.</li>
        <li>Sign-in attempt records: about one day. Sign-in sessions: until they expire or you sign out everywhere.</li>
        <li>Backups: the last 14 days, after which older copies are deleted, so deleted data disappears from backups within 14 days.</li>
      </ul>

      <h2>How it is protected</h2>
      <p>Connections are encrypted (HTTPS). Passwords are stored only as salted, slow hashes. Each staff login sees only what its role needs, repeated wrong passwords are blocked, and signing in elsewhere with a stolen session ends all sessions. Every money action is logged.</p>

      <h2>Your rights</h2>
      <ul>
        <li><strong>See your data:</strong> members can download everything held about them from <em>My account</em> in the app, or ask their gym.</li>
        <li><strong>Correct it:</strong> ask your gym to fix your details, or contact us.</li>
        <li><strong>Delete it:</strong> members can request deletion from <em>My account</em>. See <Link href="/delete-account" className="underline">delete your account or data</Link>.</li>
        <li><strong>Withdraw consent</strong> to reminders: tell your gym, and they will stop.</li>
        <li><strong>Nominate</strong> someone to exercise these rights if you die or cannot act, and <strong>complain</strong> to us, and if not resolved, to the Data Protection Board of India.</li>
      </ul>

      <h2>Children</h2>
      <p>A gym adding a member under 18 must first get verifiable consent from a parent or guardian. Members under 18 are not sent marketing.</p>

      <h2>Contact and grievances</h2>
      <p>
        {SITE.grievanceOfficer ? <>Grievance officer: {SITE.grievanceOfficer}. </> : null}
        Write to {contactLine()}. We reply within the time the law sets.
      </p>

      <h2>Changes</h2>
      <p>If this policy changes in a way that matters, we will show a notice in the app before it applies.</p>
    </LegalPage>
  );
}
