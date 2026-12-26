// DRAFT: have a lawyer review before launch (refund policy, liability cap, jurisdiction).
import type { Metadata } from "next";
import Link from "next/link";
import { LegalPage, contactLine } from "@/components/site-chrome";
import { SITE } from "@/lib/site";

export const metadata: Metadata = {
  title: "Terms of service",
  description: "The terms for gyms and members using GymFlow.",
  alternates: { canonical: "/terms" },
};

export default function TermsPage() {
  return (
    <LegalPage title="Terms of service">
      <p>These terms are an agreement between {SITE.company} and the gym that signs up for GymFlow, and cover the staff and members the gym gives logins to. Using GymFlow means accepting them.</p>

      <h2>The service</h2>
      <p>GymFlow helps a gym manage members, memberships, attendance, payments, invoices and reminders, and gives members calorie and strength trackers. We may improve or change features; we will not remove a paid feature in the middle of a period you have paid for.</p>

      <h2>Your account</h2>
      <ul>
        <li>Keep passwords private and switch off the login of anyone who leaves. You are responsible for what your staff logins do.</li>
        <li>Tell us straight away at {contactLine()} if you think an account has been misused.</li>
      </ul>

      <h2>The gym&apos;s responsibilities</h2>
      <ul>
        <li>Enter only member data you are allowed to hold, and get consent before sending reminders. For members under 18, get a parent or guardian&apos;s consent first.</li>
        <li>Check your invoices: you are responsible for your GSTIN, GST rate and tax filings. GymFlow calculates GST from the settings you enter.</li>
        <li>Don&apos;t use GymFlow to send spam, break the law, or try to reach another gym&apos;s data.</li>
      </ul>

      <h2>Plans and payment</h2>
      {SITE.pricingEnabled ? (
      <ul>
        <li>Starter is free with the limits shown on the <Link href="/pricing" className="underline">pricing page</Link>. Basic and Pro are charged per month, start with a 14-day trial, and are paid in advance.</li>
        <li>If a payment is not made, the gym moves to Starter. Nothing is deleted, but members beyond the Starter limit can&apos;t be added until you upgrade.</li>
        <li>Moving to a bigger plan keeps the value of the days already paid for. Fees for a month already started are not refunded, except where the law requires.</li>
        <li>We will give at least 30 days&apos; notice before changing prices.</li>
      </ul>
      ) : (
      <ul>
        <li>GymFlow is free during the pilot. Every feature is included, there are no member or staff limits, and we will not charge you or ask for card or UPI details.</li>
        <li>If we introduce paid plans, we will tell you at least 30 days before. You then choose whether to continue; nothing you have entered is deleted, and you can export your data first.</li>
      </ul>
      )}

      <h2>Your data</h2>
      <p>The gym owns its data. You can export it while you use GymFlow. If you stop, ask us and we will delete it, except invoices and payment records that the law requires to be kept. Our <Link href="/privacy" className="underline">privacy policy</Link> explains how data is handled.</p>

      <h2>Health information</h2>
      <p>Calorie counts and strength figures (such as estimated one-rep max) are estimates for motivation and tracking, not medical or nutrition advice. Members should consult a doctor before starting a new diet or training plan.</p>

      <h2>Availability and liability</h2>
      <p>We work to keep GymFlow running and take daily backups, but we can&apos;t promise it will never be down. To the extent the law allows, our total liability for any claim is limited to the fees the gym paid us in the three months before the claim, and we are not liable for lost profits or indirect losses.</p>

      <h2>Suspension and ending</h2>
      <p>You can stop using GymFlow at any time. We may suspend an account that breaks these terms or harms other users, and will tell you why unless the law prevents it.</p>

      <h2>Law</h2>
      <p>These terms are governed by the laws of India. Disputes will first be discussed in good faith; if not settled, they go to the courts of India with jurisdiction.</p>

      <h2>Contact</h2>
      <p>Questions about these terms: {contactLine()}.</p>
    </LegalPage>
  );
}
