import Link from "next/link";
import { Activity } from "lucide-react";
import { Card } from "@/components/ui";

/** Frame for the sign-in, forgot-password and reset-password screens. */
export function AuthCard({ title, sub, children }: { title: string; sub: string; children: React.ReactNode }) {
  return (
    <main className="grid min-h-screen place-items-center bg-surface px-4">
      <Card className="w-full max-w-md p-6">
        <div className="mb-6 flex items-center gap-3">
          <Link href="/" aria-label="GymFlow home" className="flex h-11 w-11 items-center justify-center rounded-md bg-brand text-white"><Activity /></Link>
          <div>
            <h1 className="text-2xl font-bold text-ink">{title}</h1>
            <p className="text-sm text-muted">{sub}</p>
          </div>
        </div>
        {children}
      </Card>
    </main>
  );
}
