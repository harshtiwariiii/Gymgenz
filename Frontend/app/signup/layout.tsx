import type { Metadata } from "next";

export const metadata: Metadata = {
  title: "Create your gym",
  description: "Gym owners: create your GymFlow account in two minutes. Members, renewals, UPI and dues, WhatsApp reminders, QR check-in, calorie and strength trackers.",
  alternates: { canonical: "/signup" },
};

export default function SignupLayout({ children }: { children: React.ReactNode }) {
  return children;
}
