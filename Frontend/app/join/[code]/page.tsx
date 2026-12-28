import type { Metadata } from "next";
import { JoinPage } from "@/components/join-page";

export const metadata: Metadata = { title: "Join the gym", robots: { index: false, follow: false } };

/** The page behind the gym's joining poster. No login. */
export default async function Page({ params }: { params: Promise<{ code: string }> }) {
  const { code } = await params;
  return <JoinPage code={code} />;
}
