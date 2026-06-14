"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { Activity, Bell, CreditCard, LayoutDashboard, LogOut, Menu, QrCode, Users, ClipboardList, BarChart3 } from "lucide-react";
import { clearToken } from "@/lib/api";
import { Button } from "@/components/ui";
import { useState } from "react";

const nav = [
  { href: "/dashboard", label: "Dashboard", icon: LayoutDashboard },
  { href: "/members", label: "Members", icon: Users },
  { href: "/memberships", label: "Memberships", icon: ClipboardList },
  { href: "/attendance", label: "Attendance", icon: QrCode },
  { href: "/payments", label: "Payments", icon: CreditCard },
  { href: "/notifications", label: "Notifications", icon: Bell },
  { href: "/reports", label: "Reports", icon: BarChart3 }
];

export function AppShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const router = useRouter();
  const [open, setOpen] = useState(false);

  function logout() {
    clearToken();
    router.push("/login");
  }

  return (
    <div className="min-h-screen bg-surface">
      <aside className={`fixed inset-y-0 left-0 z-30 w-68 border-r border-border bg-white px-4 py-5 transition md:w-64 ${open ? "translate-x-0" : "-translate-x-full md:translate-x-0"}`}>
        <div className="mb-7 flex items-center gap-3 px-2">
          <div className="flex h-10 w-10 items-center justify-center rounded-md bg-brand text-white"><Activity size={22} /></div>
          <div>
            <div className="text-lg font-bold text-ink">GymFlow</div>
            <div className="text-xs font-medium text-muted">Smart Gym SaaS</div>
          </div>
        </div>
        <nav className="space-y-1">
          {nav.map((item) => {
            const active = pathname === item.href;
            const Icon = item.icon;
            return (
              <Link key={item.href} href={item.href} className={`flex h-10 items-center gap-3 rounded-md px-3 text-sm font-semibold ${active ? "bg-teal-50 text-brand" : "text-slate-600 hover:bg-slate-100"}`}>
                <Icon size={18} />
                {item.label}
              </Link>
            );
          })}
        </nav>
        <Button className="mt-8 w-full bg-slate-900 hover:bg-slate-700" onClick={logout}><LogOut size={16} />Sign out</Button>
      </aside>
      <div className="md:pl-64">
        <header className="sticky top-0 z-20 flex h-16 items-center justify-between border-b border-border bg-white/95 px-4 backdrop-blur md:px-8">
          <button className="rounded-md border border-border p-2 md:hidden" onClick={() => setOpen(!open)} aria-label="Toggle menu"><Menu size={20} /></button>
          <div>
            <div className="text-sm font-semibold text-muted">Demo Gym</div>
            <div className="text-xs text-muted">Multi-tenant owner workspace</div>
          </div>
        </header>
        <main className="px-4 py-6 md:px-8">{children}</main>
      </div>
    </div>
  );
}
