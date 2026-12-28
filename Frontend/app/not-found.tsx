"use client";

import Link from "next/link";
import { AuthCard } from "@/components/auth-card";
import { useTr } from "@/lib/hindi";

export default function NotFound() {
  const tr = useTr();
  return (
    <AuthCard title={tr("This page isn't here")} sub={tr("The link may be old or typed wrong.")}>
      <Link href="/login" className="inline-flex h-12 w-full items-center justify-center rounded-full bg-brand font-semibold text-brand-ink hover:bg-brand-hover">{tr("Go to GymFlow")}</Link>
    </AuthCard>
  );
}
