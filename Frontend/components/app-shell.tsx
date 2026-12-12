"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { Activity, Apple, BarChart3, Bell, Building2, CircleUser, ClipboardList, CreditCard, Dumbbell, IdCard, LayoutDashboard, LogOut, Menu, QrCode, Settings, Users, X } from "lucide-react";
import { logout as endSession } from "@/lib/api";
import { hasSavedLanguage, useI18n } from "@/lib/i18n";
import { homeFor, useSession } from "@/lib/session";
import type { Role } from "@/lib/types";
import { Button } from "@/components/ui";

type NavItem = { href: string; key: Parameters<ReturnType<typeof useI18n>["t"]>[0]; icon: typeof Users; roles: Role[] };

const NAV: NavItem[] = [
  { href: "/admin", key: "nav.admin", icon: Building2, roles: ["super_admin"] },
  { href: "/dashboard", key: "nav.dashboard", icon: LayoutDashboard, roles: ["gym_owner", "receptionist", "trainer"] },
  { href: "/members", key: "nav.members", icon: Users, roles: ["gym_owner", "receptionist", "trainer"] },
  { href: "/memberships", key: "nav.memberships", icon: ClipboardList, roles: ["gym_owner", "receptionist", "trainer"] },
  { href: "/attendance", key: "nav.attendance", icon: QrCode, roles: ["gym_owner", "receptionist", "trainer"] },
  { href: "/payments", key: "nav.payments", icon: CreditCard, roles: ["gym_owner", "receptionist"] },
  { href: "/notifications", key: "nav.notifications", icon: Bell, roles: ["gym_owner", "receptionist", "trainer"] },
  { href: "/me", key: "nav.me", icon: IdCard, roles: ["member"] },
  { href: "/nutrition", key: "nav.nutrition", icon: Apple, roles: ["gym_owner", "trainer", "member"] },
  { href: "/strength", key: "nav.strength", icon: Dumbbell, roles: ["gym_owner", "trainer", "member"] },
  { href: "/reports", key: "nav.reports", icon: BarChart3, roles: ["gym_owner", "receptionist", "trainer"] },
  { href: "/settings", key: "nav.settings", icon: Settings, roles: ["gym_owner"] },
  { href: "/account", key: "nav.account", icon: CircleUser, roles: ["super_admin", "gym_owner", "receptionist", "trainer", "member"] }
];

// Pages reached from other pages (not in the menu) that a role may still open.
const HIDDEN: { href: string; roles: Role[] }[] = [{ href: "/invoices", roles: ["gym_owner", "receptionist"] }];

const matches = (pathname: string, href: string) => pathname === href || pathname.startsWith(`${href}/`);

export function AppShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const router = useRouter();
  const { user, loading } = useSession();
  const { t, lang, setLang } = useI18n();
  const [open, setOpen] = useState(false);

  useEffect(() => {
    if (!loading && !user) router.replace("/login");
  }, [loading, user, router]);

  // First visit: use the gym's language until the person picks one.
  useEffect(() => {
    if (user?.gym && !hasSavedLanguage() && user.gym.language !== lang) setLang(user.gym.language);
  }, [user, lang, setLang]);

  const role = user?.role.name;
  const items = NAV.filter((item) => role && item.roles.includes(role));

  useEffect(() => {
    if (!role) return;
    const allowed = [...items, ...HIDDEN.filter((h) => h.roles.includes(role))].some((i) => matches(pathname, i.href));
    if (!allowed) router.replace(homeFor(role));
  }, [role, pathname, items, router]);

  useEffect(() => setOpen(false), [pathname]);

  if (loading || !user) {
    return <div className="grid min-h-screen place-items-center text-sm text-muted">{t("loading")}</div>;
  }

  async function logout() {
    await endSession();
    window.location.href = "/login";
  }

  return (
    <div className="min-h-screen bg-surface">
      {open ? <div className="fixed inset-0 z-20 bg-slate-900/30 md:hidden" onClick={() => setOpen(false)} /> : null}
      <aside className={`fixed inset-y-0 left-0 z-30 flex w-64 flex-col print:hidden border-r border-border bg-white px-4 py-5 transition-transform ${open ? "translate-x-0" : "-translate-x-full md:translate-x-0"}`}>
        <div className="mb-6 flex items-center gap-3 px-2">
          <div className="flex h-10 w-10 items-center justify-center rounded-md bg-brand text-white"><Activity size={22} /></div>
          <div className="min-w-0">
            <div className="text-lg font-bold text-ink">GymFlow</div>
            <div className="truncate text-xs font-medium text-muted">{user.gym?.name ?? "Platform admin"}</div>
          </div>
          <button className="ml-auto rounded-md p-1 md:hidden" onClick={() => setOpen(false)} aria-label="Close menu"><X size={18} /></button>
        </div>
        <nav className="flex-1 space-y-1 overflow-y-auto">
          {items.map((item) => {
            const active = matches(pathname, item.href);
            const Icon = item.icon;
            return (
              <Link key={item.href} href={item.href} className={`flex h-10 items-center gap-3 rounded-md px-3 text-sm font-semibold ${active ? "bg-teal-50 text-brand" : "text-slate-600 hover:bg-slate-100"}`}>
                <Icon size={18} />
                {t(item.key)}
              </Link>
            );
          })}
        </nav>
        <Button className="mt-4 w-full bg-slate-900 hover:bg-slate-700" onClick={logout}><LogOut size={16} />{t("signOut")}</Button>
      </aside>
      <div className="md:pl-64 print:pl-0">
        <header className="sticky top-0 z-10 flex h-16 print:hidden items-center justify-between gap-3 border-b border-border bg-white/95 px-4 backdrop-blur md:px-8">
          <button className="rounded-md border border-border p-2 md:hidden" onClick={() => setOpen(true)} aria-label="Open menu"><Menu size={20} /></button>
          <div className="min-w-0">
            <div className="truncate text-sm font-semibold text-ink">{user.name}</div>
            <div className="text-xs text-muted">{role?.replace("_", " ")}{user.gym ? ` · ${user.gym.subscription_tier}` : ""}</div>
          </div>
          <Button variant="ghost" className="h-9 px-3" onClick={() => setLang(lang === "en" ? "hi" : "en")}>{t("language")}</Button>
        </header>
        <main className="px-4 py-6 md:px-8 print:p-0">{children}</main>
      </div>
    </div>
  );
}
